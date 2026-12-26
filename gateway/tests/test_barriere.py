"""python -m pytest -q   (depuis gateway/) : la barrière sans GPIO ni broker."""
import base64
import hashlib
import hmac
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from barriere import Barriere  # noqa: E402

CLE = "cle-de-test"


class FauxServo:
    def __init__(self):
        self.mouvements = []

    def tourner(self, ouvrir):
        self.mouvements.append(ouvrir)


class FauxLien:
    nom = "LOCAL"

    def __init__(self):
        self.messages = []

    def publier(self, canal, message):
        self.messages.append((canal, message))


def commande(cmd_id="c1", cle=CLE, expire_dans=10, command="open_barrier"):
    t = datetime.now(timezone.utc)
    cmd = {"cmdId": cmd_id, "command": command, "parking": "parking-1", "issuedAt": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "expiresAt": (t + timedelta(seconds=expire_dans)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    donnees = "|".join(cmd.values()).encode()
    cmd["sig"] = base64.urlsafe_b64encode(hmac.new(cle.encode(), donnees, hashlib.sha256).digest()).rstrip(b"=").decode()
    return json.dumps(cmd).encode()


def jouer(*payloads, cles=None, duree=0.1, attente=0.4):
    servo, lien = FauxServo(), FauxLien()
    porte = Barriere(servo, [lien], {"LOCAL": CLE} if cles is None else cles, "parking-1", duree)
    for p in payloads:
        porte.commande(lien, p)
    time.sleep(attente)
    return servo.mouvements, lien.messages


def test_commande_valable_ouvre_puis_referme():
    mouvements, messages = jouer(commande())
    assert mouvements == [True, False]
    assert messages[0] == ("ack", {"cmdId": "c1", "result": "executed"})
    assert [m["state"] for c, m in messages if c == "datum"] == ["open", "closed"]


def test_mauvaise_signature_expiree_ou_inconnue_refusee():
    for p in (commande(cle="autre"), commande(expire_dans=-5), commande(command="close")):
        mouvements, messages = jouer(p, attente=0.05)
        assert mouvements == [] and messages[0][1]["result"] == "rejected"


def test_sans_cle_configuree_rien_ne_s_ouvre():
    mouvements, messages = jouer(commande(cle=""), cles={}, attente=0.05)
    assert mouvements == [] and messages[0][1]["result"] == "rejected"


def test_commande_rejouee_n_ouvre_qu_une_fois():
    p = commande()
    assert jouer(p, p)[0] == [True, False]


def test_deux_backends_une_seule_ouverture():
    assert jouer(commande("c1"), commande("c2"))[0] == [True, False]


def test_message_illisible_ignore():
    assert jouer(b"pas du json", b"[]", b'{"cmdId": 3}', attente=0.05) == ([], [])
