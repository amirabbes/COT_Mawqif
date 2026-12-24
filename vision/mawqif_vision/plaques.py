"""Format des plaques tunisiennes standard : « 123 TUN 4567 ».

Le modèle OCR (entraîné pour Mawqif, voir vision/entrainement) écrit le mot arabe تونس sous la forme d'un seul
caractère « T » : il lit donc « 123T4567 ». Ce module transforme cette lecture en plaque du contrat MQTT, ou la
refuse (plaque d'un autre format, lecture incomplète) : une plaque refusée est traitée comme illisible.
"""
from __future__ import annotations

import re

# série : 1 à 3 chiffres ; numéro : 1 à 4 chiffres ; jamais de zéro en tête
_LECTURE = re.compile(r"^([1-9]\d{0,2})T([1-9]\d{0,3})$")
_PLAQUE = re.compile(r"^([1-9]\d{0,2}) TUN ([1-9]\d{0,3})$")


def depuis_ocr(texte: str | None) -> str | None:
    """« 123T4567 » -> « 123 TUN 4567 » ; None si la lecture n'est pas une plaque tunisienne standard."""
    if not texte:
        return None
    m = _LECTURE.match(texte.strip().rstrip("_").upper())
    return f"{m.group(1)} TUN {m.group(2)}" if m else None


def vers_ocr(plaque: str) -> str:
    """« 123 TUN 4567 » -> « 123T4567 » (étiquette d'entraînement)."""
    m = _PLAQUE.match(plaque.strip())
    if not m:
        raise ValueError(f"plaque non conforme : {plaque!r}")
    return f"{m.group(1)}T{m.group(2)}"


def est_valide(plaque: str | None) -> bool:
    return bool(plaque) and _PLAQUE.match(plaque) is not None
