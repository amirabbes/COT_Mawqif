#!/usr/bin/env python3
"""
Passerelle Mawqif (Raspberry Pi) : présence auprès d'un ou deux brokers MQTT (backend local et backend AWS).

La passerelle se connecte elle-même aux brokers : son adresse IP n'a aucune importance. À chaque connexion elle publie
things/<objet>/status = online (retenu) ; son Last Will publie offline si le courant ou le réseau est coupé. Le backend
crée alors l'objet tout seul (contrat : docs/contracts/mqtt-contract.md).

Réglages : variables d'environnement (voir gateway.env.example).
"""
import json
import logging
import os
import signal
import socket
import ssl
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

# paho-mqtt : paquet système (python3-paho-mqtt) ou copie dans vendor/ quand le Pi n'a pas d'accès à Internet.
sys.path.append(str(Path(__file__).resolve().parent / "vendor"))
import paho.mqtt.client as mqtt  # noqa: E402

VERSION = "gateway-1.0"
DEFAULT_PORTS = {"mqtt": 1883, "mqtts": 8883, "ws": 80, "wss": 443}
log = logging.getLogger("mawqif-gateway")


class Link:
    """Une connexion permanente à un broker."""

    def __init__(self, name: str, url: str, user: str, password: str, thing: str, parking: str):
        u = urlparse(url)
        if u.scheme not in DEFAULT_PORTS or not u.hostname:
            raise ValueError(f"{name}_URL invalide : {url} (mqtt://, mqtts://, ws:// ou wss://)")
        self.name, self.url, self.parking = name, url, parking
        self.host, self.port = u.hostname, u.port or DEFAULT_PORTS[u.scheme]
        self.topic = f"things/{thing}/status"
        self.last_failure_logged = 0.0

        websocket = u.scheme in ("ws", "wss")
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"{thing}-{socket.gethostname()}-{name.lower()}",
                                  transport="websockets" if websocket else "tcp")
        if websocket:
            self.client.ws_set_options(path=u.path or "/mqtt")
        if u.scheme in ("wss", "mqtts"):
            # <NOM>_CA : autorité privée (broker de test). Vide = certificats publics du système (Let's Encrypt).
            self.client.tls_set(ca_certs=os.environ.get(f"{name}_CA") or None, cert_reqs=ssl.CERT_REQUIRED)
        self.client.username_pw_set(user, password)
        self.client.will_set(self.topic, self.payload("offline"), qos=1, retain=True)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_connect_fail = self.on_connect_fail

    def payload(self, state: str) -> str:
        return json.dumps({"state": state, "parking": self.parking, "fw": VERSION})

    def start(self) -> None:
        log.info("%s : connexion à %s", self.name, self.url)
        self.client.connect_async(self.host, self.port, keepalive=30)
        self.client.loop_start()  # réessaie sans fin, y compris si le nom ne se résout pas encore

    def announce(self) -> None:
        if self.client.is_connected():
            self.client.publish(self.topic, self.payload("online"), qos=1, retain=True)

    def on_connect(self, _client, _userdata, _flags, reason_code, _properties) -> None:
        if reason_code.is_failure:
            log.warning("%s : connexion refusée (%s), vérifier l'identifiant et le mot de passe", self.name, reason_code)
            return
        log.info("%s : connecté", self.name)
        self.announce()

    def on_disconnect(self, _client, _userdata, _flags, reason_code, _properties) -> None:
        log.warning("%s : déconnecté (%s), nouvelle tentative", self.name, reason_code)

    def on_connect_fail(self, _client, _userdata) -> None:
        if time.monotonic() - self.last_failure_logged > 300:  # au plus un message toutes les 5 minutes
            self.last_failure_logged = time.monotonic()
            log.warning("%s : broker injoignable pour l'instant (%s)", self.name, self.url)

    def stop(self) -> None:
        if self.client.is_connected():
            try:
                self.client.publish(self.topic, self.payload("offline"), qos=1, retain=True).wait_for_publish(3)
            except (RuntimeError, ValueError):
                pass
            self.client.disconnect()
        self.client.loop_stop()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    thing = os.environ.get("THING_ID") or "passerelle"
    parking = os.environ.get("PARKING_ID") or "parking-1"
    user = os.environ.get("MQTT_USER") or "gateway"

    links = []
    for name in ("LOCAL", "CLOUD"):
        url, password = os.environ.get(f"{name}_URL"), os.environ.get(f"{name}_PASSWORD")
        if url and password:
            links.append(Link(name, url, user, password, thing, parking))
        else:
            log.info("%s : non configuré (%s_URL et %s_PASSWORD)", name, name, name)
    if not links:
        sys.exit("Aucun broker configuré : voir /etc/mawqif-gateway.env")

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    for link in links:
        link.start()
    while not stop.wait(60):  # battement : met à jour « vu pour la dernière fois »
        for link in links:
            link.announce()
    for link in links:
        link.stop()


if __name__ == "__main__":
    main()
