"""
Rapport d'exploitation pour l'administrateur (cahier des charges, 3.4 : l'agent IA « rédige les rapports destinés à
l'administrateur »).

Les chiffres sont calculés par le backend (GET /parkings/{id}/stats et /forecast) et recopiés par le code : le modèle
ne fait que rédiger la synthèse, à partir de ces chiffres seulement. Les points d'attention viennent de règles
écrites dans le code. Si la synthèse contient un chiffre absent des chiffres fournis, elle est remplacée par une
synthèse calculée.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

from . import prompts, tracing
from .explain import LABEL, TUNIS
from .graph import Llm, LlmUnavailable
from .guards import invented_numbers

ALERT_LIMIT = 200   # plafond de GET /alerts
PERIOD = {24: "les dernières 24 heures", 168: "les 7 derniers jours", 720: "les 30 derniers jours"}


def pct(rate: float) -> str:
    return f"{round(rate * 100)} %"


def duration(seconds: int | None) -> str:
    if not seconds:
        return "non mesurée"
    minutes = round(seconds / 60)
    if minutes < 1:
        return "moins d'une minute"
    h, m = divmod(minutes, 60)
    return f"{h} h {m:02d}" if h else f"{m} min"


def money(amount: Any) -> str:
    value = float(amount or 0)
    text = f"{value:.3f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{text} dinar{'s' if value >= 2 else ''}"


def open_count(alerts: list[dict]) -> str:
    """Les alertes sont lues avec status=open et une limite de ALERT_LIMIT (plafond de l'API)."""
    n = sum(1 for a in alerts if a.get("status") == "open")
    return f"{n} ou plus" if n >= ALERT_LIMIT else str(n)


def key_figures(parking: dict, stats: dict, forecast: dict, alerts: list[dict]) -> list[tuple[str, str]]:
    incidents = stats.get("incidents") or {}
    detail = ", ".join(f"{LABEL.get(t, t)} : {n}" for t, n in sorted(incidents.items(), key=lambda x: -x[1]) if n)
    history = forecast.get("history") or []
    peak = max(history, key=lambda p: p.get("rate", 0), default=None)
    following = (forecast.get("forecast") or [None])[0]
    open_alerts = open_count(alerts)
    figures = [
        ("Entrées", str(stats.get("entries", 0))),
        ("Sorties", str(stats.get("exits", 0))),
        ("Entrées refusées", str(stats.get("refused", 0))),
        ("Durée moyenne de stationnement", duration(stats.get("averageStaySeconds"))),
        ("Rotation", f"{str(stats.get('rotation', 0)).replace('.', ',')} voiture(s) par place"),
        ("Recettes", money(stats.get("revenue"))),
        ("Occupation actuelle", f"{pct(stats.get('occupancyRate', 0))} "
                                f"({stats.get('freeSlots', 0)} places libres sur {stats.get('totalSlots', 0)})"),
        ("Incidents", f"{stats.get('incidentsTotal', 0)}{f' ({detail})' if detail else ''}"),
        ("Alertes encore ouvertes (toutes dates)", open_alerts),
    ]
    if peak:
        start = datetime.fromisoformat(peak["t"].replace("Z", "+00:00")).astimezone(TUNIS)
        end = start + timedelta(hours=1)   # historique par tranches d'une heure
        figures.append(("Pic d'occupation des dernières 24 h",
                        f"{pct(peak['rate'])} entre {start.strftime('%Hh')} et {end.strftime('%Hh')}"))
    if following:
        figures.append(("Occupation prévue dans une heure", pct(following.get("rate", 0))))
    return figures


def attention(stats: dict, forecast: dict, alerts: list[dict]) -> list[str]:
    """Points d'attention : règles simples et vérifiables, écrites dans le code."""
    points = []
    open_alerts = open_count(alerts)
    entries, refused = stats.get("entries", 0), stats.get("refused", 0)
    incidents = stats.get("incidents") or {}
    if open_alerts != "0":
        points.append(f"{open_alerts} alerte(s) encore ouverte(s) à traiter (ou à prendre en compte) dans l'onglet Alertes.")
    if entries and refused * 5 > entries:
        points.append(f"Beaucoup d'entrées refusées ({refused} pour {entries} entrées) : vérifier les motifs dans "
                      "l'onglet Passages (parking complet, plaques illisibles, liste noire).")
    if incidents.get("wrong_parking"):
        points.append(f"{incidents['wrong_parking']} mauvais stationnement(s) : vérifier la lisibilité du marquage "
                      "au sol des places concernées.")
    if incidents.get("unauthorized_access"):
        points.append(f"{incidents['unauthorized_access']} tentative(s) d'accès non autorisée(s) : contrôler les "
                      "plaques en cause (liste noire, plaque possiblement clonée).")
    if incidents.get("thing_offline"):
        points.append(f"{incidents['thing_offline']} coupure(s) d'objet connecté : vérifier l'alimentation et le réseau.")
    following = (forecast.get("forecast") or [None])[0]
    if following and following.get("rate", 0) >= 0.9:
        points.append("Occupation prévue proche du complet dans l'heure : encourager la réservation.")
    return points or ["Aucun point d'attention particulier sur la période."]


def computed_synthesis(period: str, figures: list[tuple[str, str]]) -> str:
    f = dict(figures)
    return (f"Sur {period}, le parking a enregistré {f['Entrées']} entrées et {f['Sorties']} sorties, "
            f"avec {f['Entrées refusées']} entrées refusées et une durée moyenne de stationnement de "
            f"{f['Durée moyenne de stationnement']}. L'occupation actuelle est de {f['Occupation actuelle']}. "
            f"Incidents relevés : {f['Incidents']}.")


@tracing.observe(name="rapport")
def build(parking: dict, stats: dict, forecast: dict, alerts: list[dict], hours: int, llm: Llm | None) -> dict[str, Any]:
    period = PERIOD.get(hours, f"les dernières {hours} heures")
    figures = key_figures(parking, stats, forecast, alerts)
    points = attention(stats, forecast, alerts)
    fact_text = "\n".join(f"- {label} : {value}" for label, value in figures)
    synthesis, mode, version = computed_synthesis(period, figures), "computed", None
    if llm is not None:
        prompt = prompts.get("report")
        version = prompt.version
        content = (f"<chiffres>\nParking : {parking.get('name', parking.get('id'))}\nPériode : {period}\n{fact_text}\n"
                   f"</chiffres>\n\nRédige la synthèse.")
        try:
            with tracing.using_prompt(prompt):
                text, stop = llm(prompt.text, [{"role": "user", "content": content}])
            text = (text or "").strip()
            invented = invented_numbers(text, content)
            if text and stop not in ("length", "max_tokens", "refusal") and not invented:
                synthesis, mode = text, "generated"
                tracing.score("synthese_controlee", 1)
            else:
                tracing.score("synthese_controlee", 0, comment=f"remplacée (inventés : {sorted(invented)})")
        except LlmUnavailable:
            pass
    generated = datetime.now(timezone.utc)
    title = f"Rapport d'exploitation — {parking.get('name', parking.get('id'))} — {period}"
    text = "\n".join([
        title,
        f"Établi le {generated.astimezone(TUNIS).strftime('%d/%m/%Y à %Hh%M')} (heure de Tunis)",
        "", "Chiffres clés", *(f"- {label} : {value}" for label, value in figures),
        "", "Synthèse", synthesis,
        "", "Points d'attention", *(f"- {p}" for p in points),
    ])
    return {"title": title, "period": period, "generatedAt": generated.isoformat().replace("+00:00", "Z"),
            "figures": [{"label": label, "value": value} for label, value in figures],
            "synthesis": synthesis, "attention": points, "mode": mode, "promptVersion": version, "text": text}
