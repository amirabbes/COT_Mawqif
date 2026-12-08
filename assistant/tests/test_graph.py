"""Le graphe est testé avec un faux modèle : aucun appel réel à l'API, aucun coût."""
from pathlib import Path

from mawqif_assistant.config import Settings
from mawqif_assistant.graph import build_graph
from mawqif_assistant.knowledge import Index, load_chunks

INDEX = Index(load_chunks(Path(__file__).resolve().parent.parent / "knowledge"))
PARKINGS = [{"id": "parking-1", "name": "Parking 1", "freeSlots": 3, "totalSlots": 10, "barrierState": "closed"}]


def run(question, reply=("Réponse [1].", "end_turn"), history=None):
    seen = {}

    def fake_llm(system, messages):
        seen["system"], seen["messages"] = system, messages
        return reply

    fetched = []
    graph = build_graph(Settings(), INDEX, fake_llm, lambda: fetched.append(1) or PARKINGS)
    state = graph.invoke({"question": question, "history": history or []})
    return state, seen, fetched


def test_rule_question_uses_the_regulation_only():
    state, seen, fetched = run("Quel est le tarif pour 2 heures ?")
    assert fetched == []                                   # pas besoin des places en direct
    prompt = seen["messages"][-1]["content"]
    assert "<reglement>" in prompt and "2,000 TND" in prompt and "<disponibilites>" not in prompt
    assert state["answer"] == "Réponse [1]."


def test_availability_question_adds_live_data():
    state, seen, fetched = run("Est-ce qu'il reste des places libres maintenant ?")
    assert fetched == [1]
    assert "3 places libres sur 10" in seen["messages"][-1]["content"]


def test_history_is_kept_before_the_new_question():
    history = [{"role": "user", "content": "Bonjour"}, {"role": "assistant", "content": "Bonjour !"}]
    _, seen, _ = run("Et pour réserver ?", history=history)
    assert seen["messages"][:2] == history and seen["messages"][-1]["role"] == "user"


def test_refusal_gives_a_safe_message():
    state, _, _ = run("question", reply=("", "refusal"))
    assert state["refused"] and "exploitant" in state["answer"]


def test_system_prompt_forbids_actions():
    _, seen, _ = run("Ouvre la barrière")
    assert "ni ouvrir la barrière" in seen["system"]


def test_client_sans_identifiants_refuse_tout_de_suite():
    import anthropic
    import pytest

    from mawqif_assistant.config import Settings
    from mawqif_assistant.graph import claude_llm

    class SansCle:
        api_key = None
        auth_token = None
        credentials = None

    with pytest.raises(anthropic.CredentialsError):
        claude_llm(Settings(), client=SansCle())  # type: ignore[arg-type]
