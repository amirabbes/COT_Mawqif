"""
Explication d'un incident par l'agent IA (cahier des charges, 3.4 : « l'agent IA explique les incidents ») :
- pour l'automobiliste : une notification qui le concerne (mauvais stationnement, entrée refusée...) ;
- pour l'exploitant : une alerte.

Le modèle rédige l'explication à partir des faits de l'alerte et des extraits du règlement. Les actions à suivre
sont écrites par le code (jamais par le modèle) : elles doivent être exactes. Si le modèle invente un chiffre, ne
répond pas ou est indisponible, l'explication calculée par le code est utilisée.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

from . import prompts, tracing
from .graph import Llm, LlmUnavailable, tidy
from .guards import invented_numbers
from .knowledge import Index

TUNIS = timezone(timedelta(hours=1))   # Tunisie : UTC+1 toute l'année

LABEL = {"wrong_parking": "mauvais stationnement", "plate_refused": "entrée refusée",
         "unauthorized_access": "tentative d'accès non autorisée", "parking_full": "parking complet",
         "thing_offline": "objet hors ligne"}

# Recherche dans le règlement selon le type d'incident.
QUERY = {"wrong_parking": "mal garé deux places marquage bon stationnement",
         "plate_refused": "refus d'entrée plaque illisible complet réservation",
         "unauthorized_access": "liste noire plaque déjà à l'intérieur refus d'entrée",
         "parking_full": "parking complet places gardées réservations refus",
         "thing_offline": "sécurité barrière commandée backend"}

ACTIONS = {
    ("wrong_parking", "driver"): [
        "Garez le véhicule dans les limites d'une seule place.",
        "En cas de désaccord, contactez l'exploitant du parking : la photo horodatée permet de vérifier."],
    ("plate_refused", "driver"): [
        "Vérifiez que la plaque est propre et lisible.",
        "Si le parking est complet, consultez les places libres dans l'application ou réservez une place.",
        "Pour un refus qui vous semble injustifié, contactez l'exploitant : lui seul peut ouvrir la barrière."],
    ("unauthorized_access", "driver"): [
        "Si ce n'était pas vous, contactez l'exploitant du parking : votre plaque a peut-être été copiée.",
        "Si c'était bien vous, contactez l'exploitant pour qu'il vérifie la situation."],
    ("wrong_parking", "operator"): [
        "Vérifier la photo de preuve et la place indiquée.",
        "Faire déplacer le véhicule si besoin (le conducteur a été notifié s'il a réservé avec cette plaque).",
        "Prendre l'alerte en compte une fois la situation réglée."],
    ("plate_refused", "operator"): [
        "Lire le motif du refus dans l'onglet Passages.",
        "N'ouvrir la barrière manuellement que si le refus est injustifié (commande signée et tracée).",
        "Prendre l'alerte en compte."],
    ("unauthorized_access", "operator"): [
        "Vérifier la plaque dans l'onglet Passages : liste noire, ou plaque déjà à l'intérieur (risque de plaque clonée).",
        "Ne pas ouvrir sans vérification ; mettre à jour la liste noire si nécessaire.",
        "Prendre l'alerte en compte."],
    ("parking_full", "operator"): [
        "Aucune action immédiate : les entrées sont refusées tant qu'aucune place ne se libère.",
        "Suivre la prévision d'occupation dans le panneau Indicateurs."],
    ("thing_offline", "operator"): [
        "Vérifier l'alimentation et le réseau de l'objet.",
        "En attendant, surveiller l'entrée : les décisions automatiques peuvent manquer d'informations.",
        "L'alerte disparaît d'elle-même quand l'objet se reconnecte."],
}


def when(iso: str | None) -> str | None:
    if not iso:
        return None
    try:
        at = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TUNIS)
    except ValueError:
        return None
    return at.strftime("%d/%m/%Y à %Hh%M")


def facts(item: dict[str, Any]) -> str:
    lines = [f"Type : {LABEL.get(item.get('type'), item.get('type'))}"]
    if when(item.get("createdAt")):
        lines.append(f"Date : le {when(item.get('createdAt'))} (heure de Tunis)")
    if item.get("slot") is not None:
        lines.append(f"Place : {item['slot']}")
    if item.get("plate"):
        lines.append(f"Plaque : {item['plate']}")
    if item.get("message"):
        lines.append(f"Motif relevé par le système : {item['message']}")
    has_photo = bool(item.get("evidence") or item.get("evidenceSha256"))
    lines.append("Photo de preuve horodatée : " + ("oui" if has_photo else "non"))
    return "\n".join(lines)


def template(item: dict[str, Any], audience: str) -> str:
    """Explication sans modèle : exacte, mais moins naturelle."""
    t, plate, slot, reason = item.get("type"), item.get("plate"), item.get("slot"), item.get("message")
    at = when(item.get("createdAt"))
    on = f" le {at}" if at else ""
    whose = "Votre véhicule" if audience == "driver" else f"Le véhicule {plate}" if plate else "Un véhicule"
    if t == "wrong_parking":
        text = (f"{whose}{' ' + plate if audience == 'driver' and plate else ''} a été détecté mal garé{on}"
                f"{f' sur la place {slot}' if slot else ''}{f' ({reason})' if reason else ''}. "
                "Le règlement demande d'occuper une seule place, dans les limites du marquage ; "
                "la caméra intérieure signale les véhicules sur deux places ou de travers.")
    elif t == "plate_refused":
        text = (f"L'entrée{' du véhicule ' + plate if plate else ''} a été refusée{on}"
                f"{f' : {reason}' if reason else ''}. Le système refuse l'entrée quand le parking est complet, "
                "quand les places restantes sont gardées pour des réservations, ou quand la plaque est illisible.")
    elif t == "unauthorized_access":
        text = (f"Une entrée avec la plaque {plate or 'inconnue'} a été refusée{on}{f' : {reason}' if reason else ''}. "
                "Ce refus concerne une plaque sur liste noire, ou une plaque déjà enregistrée à l'intérieur, "
                "ce qui peut signaler une plaque clonée.")
    elif t == "parking_full":
        text = f"Le parking était complet{on} : les entrées sans réservation sont refusées jusqu'à ce qu'une place se libère."
    elif t == "thing_offline":
        text = (f"Un objet connecté ne répond plus{on}{f' ({reason})' if reason else ''}. "
                "Le broker MQTT a signalé sa déconnexion.")
    else:
        text = f"Incident{on}{f' : {reason}' if reason else ''}."
    return text


@tracing.observe(name="explication")
def explain(item: dict[str, Any], audience: str, index: Index, llm: Llm | None) -> dict[str, Any]:
    """audience : "driver" (notification) ou "operator" (alerte)."""
    kind = item.get("type", "")
    found = index.search(QUERY.get(kind, kind), 3)
    # Seuls les extraits proches du meilleur : un petit modèle mélange vite des règles sans rapport.
    chunks = [c for c, score in found if score >= found[0][1] / 2] if found else []
    actions = ACTIONS.get((kind, audience), ["Contactez l'exploitant du parking pour toute question."])
    fact_text = facts(item)
    result = {"actions": actions, "sources": [c.title for c in chunks]}
    if llm is None:
        return {**result, "explanation": template(item, audience), "mode": "computed", "promptVersion": None}

    prompt = prompts.get("explain-driver" if audience == "driver" else "explain-operator")
    context = "\n\n".join(f"[{i}] {c.title}\n{c.text}" for i, c in enumerate(chunks, 1))
    content = f"<reglement>\n{context}\n</reglement>\n\n<faits>\n{fact_text}\n</faits>\n\nExplique cet incident."
    try:
        with tracing.using_prompt(prompt):
            text, stop = llm(prompt.text, [{"role": "user", "content": content}])
    except LlmUnavailable:
        return {**result, "explanation": template(item, audience), "mode": "computed", "promptVersion": None}
    text = tidy(text or "", chunks)
    invented = invented_numbers(text, fact_text + "\n" + context)
    if stop in ("length", "max_tokens", "refusal") or not text or invented:
        tracing.score("explication_controlee", 0, comment=f"remplacée par le texte calculé (inventés : {sorted(invented)})")
        return {**result, "explanation": template(item, audience), "mode": "computed", "promptVersion": prompt.version}
    tracing.score("explication_controlee", 1)
    return {**result, "explanation": text, "mode": "generated", "promptVersion": prompt.version}

