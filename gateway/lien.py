"""Connexion MQTT permanente d'un objet à un broker (contrat : docs/contracts/mqtt-contract.md)."""
import json
import logging
import os
import socket
import ssl
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import paho.mqtt.client as mqtt

VERSION = "gateway-2.0"
PORTS = {"mqtt": 1883, "mqtts": 8883, "ws": 80, "wss": 443}
log = logging.getLogger("mawqif-gateway")


def maintenant() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Lien:
    def __init__(self, nom: str, url: str, user: str, mdp: str, objet: str, parking: str):
        u = urlparse(url)
        if u.scheme not in PORTS or not u.hostname:
            raise ValueError(f"{nom}_URL invalide : {url} (mqtt://, mqtts://, ws:// ou wss://)")
        self.nom, self.url, self.objet, self.parking = nom, url, objet, parking
        self.hote, self.port = u.hostname, u.port or PORTS[u.scheme]
        self.sur_commande = None  # fonction(lien, payload) : seulement pour la barrière
        self._dernier_echec = 0.0

        ws = u.scheme in ("ws", "wss")
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"{objet}-{socket.gethostname()}-{nom.lower()}",
                                  transport="websockets" if ws else "tcp")
        if ws:
            self.client.ws_set_options(path=u.path or "/mqtt")
        if u.scheme in ("wss", "mqtts"):
            # <NOM>_CA : autorité privée (broker de test). Vide = certificats publics du système (Let's Encrypt).
            self.client.tls_set(ca_certs=os.environ.get(f"{nom}_CA") or None, cert_reqs=ssl.CERT_REQUIRED)
        self.client.username_pw_set(user, mdp)
        self.client.will_set(f"things/{objet}/status", self._statut("offline"), qos=1, retain=True)
        self.client.reconnect_delay_set(min_delay=1, max_delay=5)
        self.client.on_connect = self._connecte
        self.client.on_disconnect = self._deconnecte
        self.client.on_connect_fail = self._echec
        self.client.on_message = lambda _c, _u, m: self.sur_commande(self, m.payload)

    def _statut(self, etat: str) -> str:
        return json.dumps({"state": etat, "parking": self.parking, "fw": VERSION})

    def demarrer(self) -> None:
        self.client.connect_async(self.hote, self.port, keepalive=5)  # Pi coupée : le broker le voit en 7 s environ
        self.client.loop_start()  # réessaie sans fin, y compris si le nom ne se résout pas encore

    def annoncer(self) -> None:
        if self.client.is_connected():
            self.client.publish(f"things/{self.objet}/status", self._statut("online"), qos=1, retain=True)

    def publier(self, canal: str, message: dict) -> None:
        """canal : datum ou ack. Broker injoignable : paho garde le message et l'envoie au retour."""
        self.client.publish(f"things/{self.objet}/{canal}", json.dumps({**message, "ts": maintenant()}), qos=1)

    def arreter(self) -> None:
        if self.client.is_connected():
            info = self.client.publish(f"things/{self.objet}/status", self._statut("offline"), qos=1, retain=True)
            try:
                info.wait_for_publish(3)
            except (RuntimeError, ValueError):
                pass
            self.client.disconnect()
        self.client.loop_stop()

    def _connecte(self, client, _userdata, _flags, code, _props) -> None:
        if code.is_failure:
            log.warning("%s/%s : connexion refusée (%s), vérifier le mot de passe", self.nom, self.objet, code)
            return
        log.info("%s/%s : connecté", self.nom, self.objet)
        if self.sur_commande:
            client.subscribe(f"things/{self.objet}/cmd", qos=1)
        self.annoncer()

    def _deconnecte(self, _client, _userdata, _flags, code, _props) -> None:
        log.warning("%s/%s : déconnecté (%s)", self.nom, self.objet, code)

    def _echec(self, _client, _userdata) -> None:
        if time.monotonic() - self._dernier_echec > 300 or not self._dernier_echec:  # un message toutes les 5 minutes
            self._dernier_echec = time.monotonic()
            log.warning("%s/%s : broker injoignable pour l'instant (%s)", self.nom, self.objet, self.url)
