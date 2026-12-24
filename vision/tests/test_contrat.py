"""Les messages publiés respectent le contrat MQTT (docs/contracts/mqtt-messages.schema.json)."""
import json
from pathlib import Path

import jsonschema
import pytest

from mawqif_vision.publication import VERSION, maintenant, message
from mawqif_vision.suivi import ENTREE, SORTIE, Evenement

SCHEMA = json.loads((Path(__file__).resolve().parents[2] / "docs/contracts/mqtt-messages.schema.json")
                    .read_text(encoding="utf-8"))


def valider(definition: str, msg: dict) -> None:
    jsonschema.validate(msg, {**SCHEMA, "$ref": f"#/$defs/{definition}"})


@pytest.mark.parametrize("type_", [ENTREE, SORTIE])
def test_passage_conforme(type_):
    msg = message(Evenement(type_, "123 TUN 4567", 1, 3, 0.987654), "parking-1", maintenant())
    valider("datum_vehicle", msg)
    valider("datum", msg)
    assert msg["confidence"] == 0.988


def test_statut_conforme():
    valider("status", {"state": "online", "fw": VERSION, "ts": maintenant()})
    valider("status", {"state": "offline"})
