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


def test_explain_et_report(monkeypatch):
    client = TestClient(app)
    seen = []

    def api(path, authorization):
        seen.append((path, authorization))
        if path.startswith("/notifications"):
            return [{"id": "n1", "type": "plate_refused", "plate": "123 TUN 1", "message": "parking complet"}]
        return {"/parkings/p1": {"id": "p1", "name": "Parking 1"}, "/alerts?parkingId=p1&status=open&limit=200": []}.get(
            path, {"entries": 3, "incidents": {}})
    monkeypatch.setattr(app_module, "api_get", api)
    monkeypatch.setattr(app_module, "llm", lambda: None)
    driver = app_module.Caller("d1", "driver", 1)
    monkeypatch.setattr(app_module, "caller_of", lambda authorization: driver)

    assert client.post("/v1/explain", json={}).status_code == 400
    r = client.post("/v1/explain", json={"notificationId": "n1"}, headers={"Authorization": "Bearer t"})
    assert r.status_code == 200 and "123 TUN 1" in r.json()["explanation"]
    assert seen[0] == ("/notifications?limit=100", "Bearer t")          # jeton de l'appelant transmis
    assert client.post("/v1/explain", json={"notificationId": "autre"}).status_code == 404

    assert client.post("/v1/report", json={"parkingId": "p1"}).status_code == 403   # automobiliste
    monkeypatch.setattr(app_module, "caller_of", lambda authorization: app_module.Caller("o1", "operator", 2))
    r = client.post("/v1/report", json={"parkingId": "p1"})
    assert r.status_code == 200 and r.json()["figures"][0] == {"label": "Entrées", "value": "3"}
