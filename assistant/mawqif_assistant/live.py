"""Disponibilités en direct, lues sur l'API publique du backend (GET /parkings). Lecture seule."""
import json
import urllib.request
from typing import Any


def fetch_parkings(api_url: str, timeout: float = 3.0) -> list[dict[str, Any]] | None:
    """Liste des parkings, ou None si le backend ne répond pas (l'assistant le dira)."""
    try:
        with urllib.request.urlopen(f"{api_url}/parkings", timeout=timeout) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def describe(parkings: list[dict[str, Any]] | None) -> str:
    if parkings is None:
        return "Disponibilités indisponibles pour le moment (le serveur ne répond pas)."
    if not parkings:
        return "Aucun parking n'est enregistré pour le moment : le nombre de places libres est inconnu."
    lines = []
    # Pas l'état de la barrière : « fermée » est l'état normal entre deux voitures, un petit modèle le prend pour « complet ».
    for p in parkings:
        free, total = p.get("freeSlots", 0), p.get("totalSlots", 0)
        name = p.get("name", p.get("id"))
        if free <= 0:
            lines.append(f"- {name} : complet, aucune place libre sur {total}.")
        else:
            lines.append(f"- {name} : il reste {free} place{'s' if free > 1 else ''} libre{'s' if free > 1 else ''} sur {total}.")
    return "\n".join(lines)
