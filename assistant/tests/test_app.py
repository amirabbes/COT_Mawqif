from fastapi.testclient import TestClient

from mawqif_assistant import app as app_module
from mawqif_assistant.app import Turn, app, clean_history


def test_history_is_cleaned():
    turns = [Turn(role="assistant", content="a"), Turn(role="user", content="q1"), Turn(role="user", content="q2"),
             Turn(role="assistant", content="r"), Turn(role="user", content="sans réponse")]
    assert clean_history(turns) == [{"role": "user", "content": "q2"}, {"role": "assistant", "content": "r"}]


def test_ask_requires_a_token():
    client = TestClient(app)
    assert client.post("/v1/ask", json={"question": "Bonjour"}).status_code == 401
    assert client.get("/v1/health").json()["status"] == "UP"


def test_rate_limit(monkeypatch):
    caller = app_module.Caller("u-rate", "x")
    app_module._calls.pop("u-rate", None)
    monkeypatch.setattr(app_module, "settings", app_module.settings.__class__(rate_limit=2))
    for _ in range(2):
        app_module.check_rate(caller)
        app_module.record_call(caller)
    try:
        app_module.check_rate(caller)
        raise AssertionError("la 3e question aurait dû être refusée")
    except app_module.HTTPException as e:
        assert e.status_code == 429


def test_admin_non_limite(monkeypatch):
    admin = app_module.Caller("u-admin", "admin", 4)
    monkeypatch.setattr(app_module, "settings", app_module.settings.__class__(rate_limit=0))
    app_module.check_rate(admin)   # ne lève pas


def test_cle_vide_retiree_de_l_environnement(monkeypatch):
    import importlib
    import os

    from mawqif_assistant import config
    monkeypatch.setenv("ANTHROPIC_API_KEY", "  ")
    importlib.reload(config)
    assert "ANTHROPIC_API_KEY" not in os.environ
