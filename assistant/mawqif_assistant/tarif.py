"""
Calcul exact du prix, fait par le code et non par le modèle : un petit modèle se trompe dans les calculs.
Même règle que le backend (AccessRules.fee) : les 15 premières minutes sont gratuites, puis chaque heure
commencée est due en entier. Mêmes réglages que WildFly (mawqif.tariff.hourly-rate et free-minutes).
"""
import math
import os
import re

from .knowledge import normalize

HOURLY_RATE = float(os.environ.get("MAWQIF_TARIFF_HOURLY_RATE", "2"))
FREE_MINUTES = int(os.environ.get("MAWQIF_TARIFF_FREE_MINUTES", "15"))

WORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
         "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "quinze": 15, "vingt": 20, "trente": 30, "quarante": 40,
         "quarante-cinq": 45, "cinquante": 50}
NUM = r"(\d+|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
HOURS = re.compile(NUM + r"\s*(?:h(?=\d|\b)|heures?\b)(?:\s*(?:et\s+)?" + NUM + r"\s*(?:min(?:ute)?s?\b)?)?")
MINUTES = re.compile(NUM + r"\s*min(?:ute)?s?\b")
HALF = re.compile(r"\bdemi[- ]?heure\b")
PRICE = re.compile(r"\b(cout\w*|prix|pay\w*|paie\w*|tarif\w*|combien|montant|gratuit\w*|dinars?|tnd)\b")


def _number(token: str) -> int:
    return int(token) if token.isdigit() else WORDS[token]


def duration_minutes(text: str) -> int | None:
    """Durée en minutes lue dans la question (« 2 heures », « 1h30 », « 1 heure et 10 minutes », « 45 min »...)."""
    t = normalize(text)
    match = HOURS.search(t)
    if match:
        return _number(match.group(1)) * 60 + (_number(match.group(2)) if match.group(2) else 0)
    match = MINUTES.search(t)
    if match:
        return _number(match.group(1))
    if HALF.search(t):
        return 30
    return None


def fee(minutes: int) -> float:
    return 0.0 if minutes <= FREE_MINUTES else math.ceil(minutes / 60) * HOURLY_RATE


def _fmt_duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    parts = ([f"{h} heure{'s' if h > 1 else ''}"] if h else []) + ([f"{m} minute{'s' if m > 1 else ''}"] if m else [])
    return " et ".join(parts) or "0 minute"


def _fmt_money(amount: float) -> str:
    value = f"{amount:g}".replace(".", ",")
    return f"{value} dinar{'s' if amount >= 2 else ''}"


def price_fact(question: str, history: list[dict[str, str]]) -> str | None:
    """Phrase de calcul si la question (ou la question précédente, pour « et pour 3 heures ? ») porte sur un prix."""
    minutes = duration_minutes(question)
    if minutes is None:
        return None
    previous = next((t["content"] for t in reversed(history) if t["role"] == "user"), "")
    if not (PRICE.search(normalize(question)) or PRICE.search(normalize(previous))):
        return None
    amount = fee(minutes)
    result = "gratuit (0 dinar)" if amount == 0 else _fmt_money(amount)
    return (f"{_fmt_duration(minutes)} de stationnement : {result}. "
            f"(Règle : {FREE_MINUTES} premières minutes gratuites, puis {_fmt_money(HOURLY_RATE)} par heure commencée.)")
