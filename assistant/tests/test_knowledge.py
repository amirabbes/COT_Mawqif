from pathlib import Path

from mawqif_assistant.knowledge import Index, load_chunks, tokenize

KNOWLEDGE = Path(__file__).resolve().parent.parent / "knowledge"


def test_tokenize_ignores_accents_case_and_plural():
    assert tokenize("Les Réservations") == ["reservation"]


def test_every_section_is_loaded():
    titles = [c.title for c in load_chunks(KNOWLEDGE)]
    assert "Tarifs" in titles and "Réservations" in titles and "Sortie" in titles


def top_title(question: str) -> str:
    index = Index(load_chunks(KNOWLEDGE))
    return index.search(question, 1)[0][0].title


def test_finds_the_right_section():
    assert top_title("combien coûte une heure de stationnement ?") == "Tarifs"
    assert top_title("Combien de temps à l'avance puis-je réserver ?") == "Réservations"
    assert top_title("Pourquoi la barrière ne s'est pas ouverte, ma plaque est refusée") == "Refus d'entrée"
    assert top_title("liste noire") == "Liste noire"


def test_unrelated_question_finds_nothing():
    index = Index(load_chunks(KNOWLEDGE))
    assert index.search("xyzzy quantique", 3) == []


def test_mots_cles_indexes_mais_pas_dans_le_texte():
    chunks = load_chunks(KNOWLEDGE)
    assert all("<!--" not in c.text for c in chunks)
    assert top_title("Combien de temps puis-je rester gratuitement ?") == "Tarifs"
    assert top_title("Reste-t-il des places maintenant ?") == "Disponibilités en temps réel"
    assert top_title("Pourquoi la barrière ne s'est pas ouverte ?") == "Refus d'entrée"
