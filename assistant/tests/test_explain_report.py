from mawqif_assistant import explain, prompts, report
from mawqif_assistant.config import settings
from mawqif_assistant.graph import LlmUnavailable
from mawqif_assistant.guards import invented_numbers
from mawqif_assistant.knowledge import Index, load_chunks

INDEX = Index(load_chunks(settings.knowledge_dir))
NOTIF = {"id": "n1", "type": "wrong_parking", "plate": "777 TUN 2026", "slot": 4, "evidence": True,
         "message": "véhicule sur deux places", "createdAt": "2026-12-08T09:30:00Z"}


def fake(text, stop="end_turn"):
    calls = []

    def llm(system, messages):
        calls.append((system, messages))
        return text, stop
    llm.calls = calls
    return llm


def test_nombres_inventes():
    assert invented_numbers("Place 4 à 10h30 [1]", "Place : 4, le 08/12/2026 à 10h30") == set()
    assert invented_numbers("Amende de 50 dinars", "Place : 4") == {"50"}


def test_explication_sans_modele():
    r = explain.explain(NOTIF, "driver", INDEX, None)
    assert r["mode"] == "computed"
    assert "777 TUN 2026" in r["explanation"] and "10h30" in r["explanation"]   # heure de Tunis (UTC+1)
    assert r["actions"][0].startswith("Garez")


def test_explication_du_modele_gardee_si_fidele():
    llm = fake("Votre véhicule était sur deux places, sur la place 4 [1].")
    r = explain.explain(NOTIF, "driver", INDEX, llm)
    assert r["mode"] == "generated" and r["promptVersion"] == prompts.registry()["explain-driver"]["version"]
    assert "<faits>" in llm.calls[0][1][0]["content"]


def test_explication_remplacee_si_chiffre_invente():
    r = explain.explain(NOTIF, "driver", INDEX, fake("Vous devez payer 50 dinars d'amende."))
    assert r["mode"] == "computed" and "50" not in r["explanation"]


def test_explication_si_modele_indisponible():
    def down(system, messages):
        raise LlmUnavailable("arrêté")
    assert explain.explain(NOTIF, "operator", INDEX, down)["mode"] == "computed"


def test_actions_exploitant():
    r = explain.explain({**NOTIF, "evidence": None, "evidenceSha256": "ab"}, "operator", INDEX, None)
    assert any("photo" in a for a in r["actions"])


STATS = {"entries": 40, "exits": 35, "refused": 12, "averageStaySeconds": 5400, "rotation": 4.0, "revenue": 70.0,
         "occupancyRate": 0.5, "freeSlots": 5, "totalSlots": 10, "incidents": {"wrong_parking": 2},
         "incidentsTotal": 2}
FORECAST = {"history": [{"t": "2026-12-08T10:00:00Z", "rate": 0.9}], "forecast": [{"rate": 0.95}]}
ALERTS = [{"status": "open"}, {"status": "acknowledged"}]


def test_rapport_calcule():
    r = report.build({"id": "p1", "name": "Parking 1"}, STATS, FORECAST, ALERTS, 24, None)
    figures = {f["label"]: f["value"] for f in r["figures"]}
    assert figures["Entrées"] == "40" and figures["Durée moyenne de stationnement"] == "1 h 30"
    assert figures["Recettes"] == "70 dinars" and figures["Pic d'occupation des dernières 24 h"] == "90 % entre 11h et 12h"
    assert r["mode"] == "computed"
    assert any("refusées" in p for p in r["attention"]) and any("1 alerte" in p for p in r["attention"])
    assert any("complet" in p for p in r["attention"])
    assert "Chiffres clés" in r["text"]


def test_rapport_synthese_du_modele():
    ok = report.build({"id": "p1"}, STATS, FORECAST, ALERTS, 24, fake("40 entrées et 12 refus : forte demande."))
    assert ok["mode"] == "generated"
    bad = report.build({"id": "p1"}, STATS, FORECAST, ALERTS, 24, fake("Hausse de 37 % des entrées."))
    assert bad["mode"] == "computed" and "37" not in bad["synthesis"]
