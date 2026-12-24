import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from coap_gateway import rules
from coap_gateway.rules import Refused

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "docs" / "contracts" / "mqtt-messages.schema.json")
                    .read_text(encoding="utf-8"))


def contract(name: str) -> Draft202012Validator:
    return Draft202012Validator({"$ref": f"#/$defs/{name}", "$defs": SCHEMA["$defs"]}, format_checker=FormatChecker())


def b(obj) -> bytes:
    return json.dumps(obj).encode()


SLOT = {"event": "slot_state", "parking": "parking-1", "slot": 3, "state": "occupied", "plate": "123 TUN 4567",
        "ts": "2026-12-12T10:00:00Z"}
DIST = {"event": "distance_reading", "parking": "parking-1", "distance_cm": 42.5, "ts": "2026-12-12T10:00:00Z"}


def test_devices_are_sensors_only():
    assert rules.devices(3) == ["capteur-distance", "place-01", "place-02", "place-03"]


def test_psk_is_per_device_stable_and_fits_tinydtls():
    # 16 octets : au-delà de 18, la poignée de main tinydtls échoue
    a, b2 = rules.device_psk("s3cret", "place-01"), rules.device_psk("s3cret", "place-02")
    assert a != b2 and len(bytes.fromhex(a)) == 16 and a == rules.device_psk("s3cret", "place-01")
    assert rules.device_psk("autre", "place-01") != a
    with pytest.raises(ValueError):
        rules.device_psk("", "place-01")


def test_credentials_labels_give_the_identity_back():
    creds = rules.credentials("s3cret", 2)
    assert set(creds) == {":capteur-distance", ":place-01", ":place-02"}
    assert creds[":place-01"]["dtls"]["client-identity"] == {"ascii": "place-01"}
    assert rules.identity_from_claims([":place-01"]) == "place-01"
    assert rules.identity_from_claims([]) is None
    assert rules.identity_from_claims(None) is None


def test_a_sensor_cannot_write_for_another():
    rules.check_sender("place-03", "place-03", allow_plain=False)
    with pytest.raises(Refused) as e:
        rules.check_sender("place-05", "place-03", allow_plain=False)
    assert e.value.code == "4.03"


def test_plain_coap_needs_explicit_permission():
    with pytest.raises(Refused) as e:
        rules.check_sender("place-03", None, allow_plain=False)
    assert e.value.code == "4.01"
    rules.check_sender("place-03", None, allow_plain=True)


def test_accepted_messages_respect_the_mqtt_contract():
    assert rules.check_datum("place-03", b(SLOT)) == SLOT
    assert rules.check_datum("capteur-distance", b(DIST)) == DIST
    contract("datum").validate(SLOT)
    contract("datum").validate(DIST)
    status = rules.check_status(b({"state": "online", "ts": "2026-12-12T10:00:00Z"}))
    contract("status").validate(status)


@pytest.mark.parametrize("thing_id, payload, hint", [
    ("place-03", b"pas du json", "JSON"),
    ("place-03", b("[1]"), "objet"),
    ("place-03", b(DIST), "slot_state"),                         # mauvais type d'événement pour une place
    ("capteur-distance", b(SLOT), "distance_reading"),
    ("place-03", b({**SLOT, "parking": None}), "parking"),
    ("place-03", b({k: v for k, v in SLOT.items() if k != "ts"}), "ts"),
    ("place-03", b({**SLOT, "slot": 5}), "place 3"),             # place-03 ne décrit pas la place 5
    ("place-03", b({**SLOT, "slot": "3"}), "entier"),
    ("place-03", b({**SLOT, "slot": True}), "entier"),
    ("place-03", b({**SLOT, "state": "maybe"}), "free"),
    ("capteur-distance", b({**DIST, "distance_cm": -1}), "positif"),
    ("capteur-distance", b({**DIST, "distance_cm": "loin"}), "positif"),
])
def test_invalid_datum_is_refused(thing_id, payload, hint):
    with pytest.raises(Refused) as e:
        rules.check_datum(thing_id, payload)
    assert e.value.code == "4.00" and hint in str(e.value)


def test_invalid_status_is_refused():
    with pytest.raises(Refused):
        rules.check_status(b({"state": "dormant"}))


def test_watchdog_replaces_the_mqtt_last_will():
    w = rules.Watchdog(timeout=60)
    w.seen("place-01", now=0)
    w.seen("place-02", now=50)
    assert w.expired(now=61) == ["place-01"]
    assert w.expired(now=62) == []                  # signalé une seule fois
    assert w.seen("place-01", now=70) is True       # il revient : la passerelle le republie online
    assert w.seen("place-01", now=71) is False
    w.gone("place-02")                              # a annoncé offline lui-même : plus surveillé
    assert w.expired(now=500) == ["place-01"]



def test_simulator_derives_the_same_keys():
    """Le simulateur (comme la Raspberry Pi) doit calculer la même clé que la passerelle."""
    import importlib.util
    import sys
    sim_dir = Path(__file__).resolve().parents[2] / "simulator"
    sys.path.insert(0, str(sim_dir))  # simulator.py importe snapshot.py
    try:
        spec = importlib.util.spec_from_file_location("mawqif_simulator", sim_dir / "simulator.py")
        simulator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(simulator)
    finally:
        sys.path.remove(str(sim_dir))
    for thing in rules.devices(3):
        assert simulator.device_psk("s3cret", thing) == rules.device_psk("s3cret", thing)
