"""
Serveur CoAPS de la passerelle Mawqif (cahier des charges : « Serveur CoAPS » de la passerelle Raspberry Pi).

Les capteurs (places, capteur de distance) envoient leurs mesures en CoAP sur DTLS 1.2 (clé par capteur) ;
la passerelle vérifie l'émetteur et le message, puis les republie sur MQTT selon le contrat
(things/<objet>/datum et things/<objet>/status). Node-RED et le backend lisent MQTT : rien ne change pour eux.

Ressources (découverte : GET /.well-known/core) :
    POST  /things/<objet>/datum    mesure du capteur (JSON du contrat)        -> things/<objet>/datum
    GET   /things/<objet>/datum    dernière mesure ; Observe pris en charge (abonnement CoAP)
    PUT   /things/<objet>/status   {"state":"online"|"offline"}               -> things/<objet>/status (retenu)

Variables d'environnement : COAP_PSK_SECRET (obligatoire), COAP_SLOTS (10), COAP_ALLOW_PLAIN (false : CoAP sans
DTLS refusé), COAP_OFFLINE_AFTER_S (60), COAP_BIND (adresse IP de la machine), MQTT_HOST, MQTT_PORT, MQTT_USER, MQTT_PASSWORD,
MQTT_CA, MQTT_CERT, MQTT_KEY (si MQTT_CERT est défini : TLS 1.3 mutuel, l'identité est le certificat client).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
import ssl
import time
from datetime import datetime, timezone

import aiocoap
import aiocoap.resource as resource
import paho.mqtt.client as mqtt
from aiocoap.credentials import CredentialsMap
from aiocoap.numbers.codes import Code
from aiocoap.numbers.contentformat import ContentFormat

from . import rules

LOG = logging.getLogger("coap-gateway")
JSON = ContentFormat.JSON
CODES = {"4.00": Code.BAD_REQUEST, "4.01": Code.UNAUTHORIZED, "4.03": Code.FORBIDDEN}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "oui")


class Bridge:
    """Publication MQTT et surveillance des capteurs, partagées par toutes les ressources."""

    def __init__(self, client: mqtt.Client, allow_plain: bool, offline_after: float):
        self.client = client
        self.allow_plain = allow_plain
        self.watchdog = rules.Watchdog(offline_after)

    def publish(self, topic: str, payload: bytes, retain: bool = False) -> None:
        if not self.client.is_connected():
            raise ConnectionError("broker MQTT injoignable")
        info = self.client.publish(topic, payload, qos=1, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError(f"publication MQTT refusée ({info.rc})")
        LOG.info("-> %s  %s", topic, payload.decode("utf-8", "replace"))

    def publish_status(self, thing_id: str, state: str) -> None:
        self.publish(f"things/{thing_id}/status", json.dumps({"state": state, "ts": now_iso()}).encode(), retain=True)

    def seen(self, thing_id: str) -> None:
        if self.watchdog.seen(thing_id, time.monotonic()):
            LOG.info("%s parle de nouveau", thing_id)
            self.publish_status(thing_id, "online")


def refused(e: rules.Refused) -> aiocoap.Message:
    LOG.warning("refusé (%s) : %s", e.code, e)
    return aiocoap.Message(code=CODES[e.code], payload=str(e).encode())


def unavailable(e: Exception) -> aiocoap.Message:
    LOG.error("MQTT : %s", e)
    return aiocoap.Message(code=Code.SERVICE_UNAVAILABLE, payload=str(e).encode())


def sender(request) -> str | None:
    return rules.identity_from_claims(getattr(request.remote, "authenticated_claims", None))


class DatumResource(resource.ObservableResource):
    """Mesures d'un capteur : POST pour publier, GET (et Observe) pour lire la dernière."""

    rt = "mawqif.datum"

    def __init__(self, bridge: Bridge, thing_id: str):
        super().__init__()
        self.bridge, self.thing_id = bridge, thing_id
        self.last: bytes | None = None

    def get_link_description(self):
        return {**super().get_link_description(), "rt": self.rt, "ct": str(int(JSON))}

    async def render_get(self, request):
        if self.last is None:
            return aiocoap.Message(code=Code.NOT_FOUND, payload=b"aucune mesure pour l'instant")
        return aiocoap.Message(payload=self.last, content_format=JSON)

    async def render_post(self, request):
        try:
            rules.check_sender(self.thing_id, sender(request), self.bridge.allow_plain)
            rules.check_datum(self.thing_id, request.payload)
            self.bridge.publish(f"things/{self.thing_id}/datum", request.payload)
            self.bridge.seen(self.thing_id)
        except rules.Refused as e:
            return refused(e)
        except ConnectionError as e:
            return unavailable(e)
        self.last = request.payload
        self.updated_state()  # prévient les abonnés Observe
        return aiocoap.Message(code=Code.CHANGED)


class StatusResource(resource.Resource):
    """État en ligne / hors ligne annoncé par le capteur (publié retenu, comme en MQTT)."""

    rt = "mawqif.status"

    def __init__(self, bridge: Bridge, thing_id: str):
        super().__init__()
        self.bridge, self.thing_id = bridge, thing_id

    def get_link_description(self):
        return {**super().get_link_description(), "rt": self.rt, "ct": str(int(JSON))}

    async def render_put(self, request):
        try:
            rules.check_sender(self.thing_id, sender(request), self.bridge.allow_plain)
            state = rules.check_status(request.payload)["state"]
            self.bridge.publish(f"things/{self.thing_id}/status", request.payload, retain=True)
        except rules.Refused as e:
            return refused(e)
        except ConnectionError as e:
            return unavailable(e)
        if state == "offline":
            self.bridge.watchdog.gone(self.thing_id)
        else:
            self.bridge.watchdog.seen(self.thing_id, time.monotonic())
        return aiocoap.Message(code=Code.CHANGED)


def connect_mqtt() -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mawqif-coap-gateway")
    if os.environ.get("MQTT_CERT"):
        # mTLS : le broker de la passerelle fait du CN (coap-gateway) l'identité et applique son ACL
        client.tls_set(ca_certs=os.environ.get("MQTT_CA"), certfile=os.environ["MQTT_CERT"],
                       keyfile=os.environ.get("MQTT_KEY"), cert_reqs=ssl.CERT_REQUIRED,
                       tls_version=ssl.PROTOCOL_TLS_CLIENT)
    elif os.environ.get("MQTT_USER"):
        client.username_pw_set(os.environ["MQTT_USER"], os.environ.get("MQTT_PASSWORD"))
    client.on_connect = lambda _c, _u, _f, rc, _p: LOG.info("MQTT connecté (%s)", rc)
    client.on_disconnect = lambda _c, _u, _f, rc, _p: LOG.warning("MQTT déconnecté (%s)", rc)
    client.connect_async(os.environ.get("MQTT_HOST", "localhost"), int(os.environ.get("MQTT_PORT", "1883")))
    client.loop_start()  # reconnexion automatique
    return client


def build_site(bridge: Bridge, slots: int) -> resource.Site:
    site = resource.Site()
    site.add_resource([".well-known", "core"], resource.WKCResource(site.get_resources_as_linkheader))
    for thing_id in rules.devices(slots):
        site.add_resource(["things", thing_id, "datum"], DatumResource(bridge, thing_id))
        site.add_resource(["things", thing_id, "status"], StatusResource(bridge, thing_id))
    return site


def bind_address() -> str:
    """Le transport DTLS d'aiocoap refuse « toutes les interfaces » (0.0.0.0, ::) : on écoute sur l'adresse de la
    machine (celle du conteneur dans Docker, vers laquelle Docker redirige les ports publiés)."""
    bind = os.environ.get("COAP_BIND", "").strip()
    return bind or socket.gethostbyname(socket.gethostname())


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # close_notify DTLS (alerte de niveau 1, code 0) : fin normale d'une session, pas un incident
    logging.getLogger("coap-server").addFilter(lambda r: r.getMessage() != "Unhandled alert level 1 code 0")
    secret = os.environ.get("COAP_PSK_SECRET", "")
    if not secret:
        raise SystemExit("COAP_PSK_SECRET manquant (fichier .env) : il sert à calculer la clé DTLS de chaque capteur.")
    slots = int(os.environ.get("COAP_SLOTS", "10"))
    allow_plain = env_bool("COAP_ALLOW_PLAIN")

    bridge = Bridge(connect_mqtt(), allow_plain, float(os.environ.get("COAP_OFFLINE_AFTER_S", "60")))
    server_credentials = CredentialsMap()
    server_credentials.load_from_dict(rules.credentials(secret, slots))

    transports = ["tinydtls_server"] + (["udp6"] if allow_plain else [])
    await aiocoap.Context.create_server_context(
        build_site(bridge, slots), bind=(bind_address(), None),
        transports=transports, server_credentials=server_credentials)
    LOG.info("CoAPS (DTLS 1.2, PSK) sur %s, port UDP 5684%s ; %d capteurs connus", bind_address(),
             " ; CoAP sans DTLS sur 5683 (développement)" if allow_plain else "", len(rules.devices(slots)))

    while True:
        await asyncio.sleep(5)
        for thing_id in bridge.watchdog.expired(time.monotonic()):
            LOG.warning("%s muet depuis %ss : déclaré hors ligne", thing_id, bridge.watchdog.timeout)
            try:
                bridge.publish_status(thing_id, "offline")
            except ConnectionError as e:
                LOG.error("statut offline de %s non publié : %s", thing_id, e)


if __name__ == "__main__":
    asyncio.run(main())
