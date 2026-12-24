"""
Règles de la passerelle CoAP, sans réseau (testables seules).

- Quels objets parlent CoAP : les capteurs (places et capteur de distance). Les caméras (photos) et la barrière
  (commandes signées) restent en MQTT, comme le prévoit le cahier des charges.
- Clé DTLS de chaque capteur : dérivée d'un secret commun, pour qu'une clé volée sur un capteur ne donne pas les autres.
- Contrôle des messages : mêmes champs obligatoires que le contrat MQTT (docs/contracts/mqtt-contract.md).
- Détection des capteurs muets : CoAP n'a pas de Last Will, la passerelle le remplace.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass

DISTANCE_SENSOR = "capteur-distance"
_PLACE = re.compile(r"^place-(\d{2,3})$")

# Événements autorisés pour chaque objet CoAP et leurs champs obligatoires (en plus de event, parking, ts).
EVENTS = {
    "slot_state": ("slot", "state"),
    "distance_reading": ("distance_cm",),
}


def devices(slots: int) -> list[str]:
    """Objets CoAP connus de la passerelle : le capteur de distance et place-01 … place-NN."""
    return [DISTANCE_SENSOR] + [f"place-{n:02d}" for n in range(1, slots + 1)]


def device_psk(secret: str, identity: str) -> str:
    """Clé DTLS du capteur, en hexadécimal : les 16 premiers octets de HMAC-SHA256(secret, identité) (128 bits).

    16 octets et pas plus : au-delà de 18 octets, la poignée de main de tinydtls (DTLSSocket 0.2.3) échoue
    (alerte 80, vérifié). Le simulateur et la Raspberry Pi calculent la même clé à partir du même secret.
    """
    if not secret:
        raise ValueError("COAP_PSK_SECRET est vide")
    return hmac.new(secret.encode(), identity.encode(), hashlib.sha256).digest()[:16].hex()


def credentials(secret: str, slots: int) -> dict:
    """Table des clés pour aiocoap (serveur) : une entrée ':<objet>' par capteur.

    aiocoap renvoie ensuite le nom de l'entrée (':place-03') dans request.remote.authenticated_claims.
    """
    return {f":{d}": {"dtls": {"psk": {"hex": device_psk(secret, d)}, "client-identity": {"ascii": d}}}
            for d in devices(slots)}


def identity_from_claims(claims) -> str | None:
    """':place-03' -> 'place-03' ; None si la requête n'est pas authentifiée (CoAP sans DTLS)."""
    for claim in claims or ():
        if isinstance(claim, str) and claim.startswith(":"):
            return claim[1:]
    return None


class Refused(Exception):
    """Message refusé : code CoAP et explication renvoyée au capteur."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code  # "4.00", "4.03", "4.15"


def check_sender(thing_id: str, identity: str | None, allow_plain: bool) -> None:
    """L'identité DTLS doit être celle de l'URI : place-03 ne peut pas écrire pour place-05."""
    if identity is None:
        if not allow_plain:
            raise Refused("4.01", "DTLS obligatoire")
        return
    if identity != thing_id:
        raise Refused("4.03", f"l'identité {identity} ne peut pas écrire pour {thing_id}")


def _load(payload: bytes) -> dict:
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Refused("4.00", "JSON UTF-8 attendu") from None
    if not isinstance(data, dict):
        raise Refused("4.00", "objet JSON attendu")
    return data


def check_datum(thing_id: str, payload: bytes) -> dict:
    """Valide un message datum d'un capteur CoAP et le renvoie (prêt à publier sur things/<id>/datum)."""
    data = _load(payload)
    event = data.get("event")
    expected = "distance_reading" if thing_id == DISTANCE_SENSOR else "slot_state"
    if event != expected:
        raise Refused("4.00", f"{thing_id} publie seulement des événements {expected}")
    missing = [f for f in ("parking", "ts", *EVENTS[event]) if data.get(f) in (None, "")]
    if missing:
        raise Refused("4.00", "champs manquants : " + ", ".join(missing))
    if not isinstance(data["parking"], str) or not isinstance(data["ts"], str):
        raise Refused("4.00", "parking et ts sont des chaînes")

    if event == "slot_state":
        place = _PLACE.match(thing_id)
        if not isinstance(data["slot"], int) or isinstance(data["slot"], bool) or data["slot"] < 1:
            raise Refused("4.00", "slot est un entier positif")
        if place and int(place.group(1)) != data["slot"]:
            raise Refused("4.00", f"{thing_id} ne peut décrire que la place {int(place.group(1))}")
        if data["state"] not in ("free", "occupied"):
            raise Refused("4.00", "state vaut free ou occupied")
    else:
        d = data["distance_cm"]
        if isinstance(d, bool) or not isinstance(d, (int, float)) or d < 0:
            raise Refused("4.00", "distance_cm est un nombre positif")
    return data


def check_status(payload: bytes) -> dict:
    data = _load(payload)
    if data.get("state") not in ("online", "offline"):
        raise Refused("4.00", "state vaut online ou offline")
    return data


@dataclass
class Watchdog:
    """Remplace le Last Will MQTT : un capteur muet depuis timeout secondes est déclaré hors ligne (une seule fois)."""
    timeout: float

    def __post_init__(self):
        self._last: dict[str, float] = {}
        self._offline: set[str] = set()

    def seen(self, thing_id: str, now: float) -> bool:
        """Note l'activité ; vrai si l'objet était déclaré hors ligne (il revient)."""
        self._last[thing_id] = now
        if thing_id in self._offline:
            self._offline.discard(thing_id)
            return True
        return False

    def gone(self, thing_id: str) -> None:
        """Le capteur a annoncé lui-même offline : ne plus le surveiller."""
        self._last.pop(thing_id, None)
        self._offline.discard(thing_id)

    def expired(self, now: float) -> list[str]:
        """Capteurs devenus muets depuis le dernier appel."""
        out = [t for t, last in self._last.items() if t not in self._offline and now - last > self.timeout]
        self._offline.update(out)
        return sorted(out)
