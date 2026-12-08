"""
Contrôles des textes rédigés par le modèle. Un petit modèle invente parfois un chiffre ou une heure : tout nombre
du texte doit figurer dans les faits fournis, sinon le texte est remplacé par la version calculée par le code.
"""
import re

NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def numbers(text: str) -> set[str]:
    return {n.replace(",", ".").rstrip("0").rstrip(".") if "." in n.replace(",", ".") else n
            for n in NUMBER.findall(text)}


def invented_numbers(text: str, facts: str) -> set[str]:
    """Nombres du texte absents des faits (les citations [1], [2]... ne comptent pas)."""
    cited = set(re.findall(r"\[(\d+)\]", text))
    without_citations = re.sub(r"\[\d+\]", "", text)
    return numbers(without_citations) - numbers(facts) - cited
