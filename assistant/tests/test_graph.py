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
    assert "<reglement>" in prompt and "2 dinars" in prompt and "<disponibilites>" not in prompt
    assert state["answer"] == "Réponse [1]."


def test_availability_question_adds_live_data():
    state, seen, fetched = run("Est-ce qu'il reste des places libres maintenant ?")
    assert fetched == [1]
    assert "il reste 3 places libres sur 10" in seen["messages"][-1]["content"]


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


def test_mode_extractive_sans_modele():
    graph = build_graph(Settings(), INDEX, None, lambda: PARKINGS)
    state = graph.invoke({"question": "Reste-t-il des places libres ?", "history": []})
    assert state["mode"] == "extract"
    assert "il reste 3 places libres sur 10" in state["answer"] and "[1]" in state["answer"]


def test_ollama_envoie_le_systeme_et_lit_la_reponse():
    from mawqif_assistant.graph import ollama_llm

    sent = {}

    def fake_post(url, body):
        sent["url"], sent["body"] = url, body
        return {"message": {"content": " Le tarif est de 4,000 TND [1]. "}, "done_reason": "stop",
                "prompt_eval_count": 500, "eval_count": 20}

    graph = build_graph(Settings(), INDEX, ollama_llm(Settings(), post=fake_post), lambda: PARKINGS)
    state = graph.invoke({"question": "Combien coûte 2 heures ?", "history": []})
    assert sent["url"].endswith("/api/chat") and sent["body"]["stream"] is False
    assert sent["body"]["messages"][0]["role"] == "system"
    assert state["answer"] == "Le tarif est de 4,000 TND [1]." and state["mode"] == "generated"


def test_ollama_arrete_repli_sur_le_reglement():
    from mawqif_assistant.graph import LlmUnavailable, ollama_llm

    def down(url, body):
        raise LlmUnavailable("Ollama injoignable")

    graph = build_graph(Settings(), INDEX, ollama_llm(Settings(), post=down), lambda: PARKINGS)
    state = graph.invoke({"question": "Combien coûte 2 heures ?", "history": []})
    assert state["mode"] == "extract" and "indisponible" in state["answer"] and "Tarifs" in state["answer"]


def test_tidy_retire_les_titres_de_sources_en_tete():
    from mawqif_assistant.graph import tidy

    chunks = [c for c, _ in INDEX.search("tarif", 1)]
    assert tidy("[1] Tarifs\n\nDeux heures coûtent 4 dinars [1].", chunks) == "Deux heures coûtent 4 dinars [1]."
