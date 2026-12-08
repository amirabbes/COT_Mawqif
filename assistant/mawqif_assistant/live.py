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
        return "Aucun parking enregistré."
    lines = []
    for p in parkings:
        state = {"open": "ouverte", "closed": "fermée"}.get(p.get("barrierState"), "état inconnu")
        lines.append(f"- {p.get('name', p.get('id'))} : {p.get('freeSlots', 0)} places libres sur "
                     f"{p.get('totalSlots', 0)} (barrière {state})")
    return "\n".join(lines)
