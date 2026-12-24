"""Publication MQTT des passages, comme la vraie caméra d'entrée (`camera-entree`).

  things/<camera>/datum   {"event": "vehicle_entered", "parking", "plate", "confidence", "ts"}   QoS 1
  things/<camera>/status  {"state": "online"} retenu, Last Will {"state": "offline"}

En mTLS (MQTT_CERT défini) le broker de la passerelle fait du CN du certificat l'identité, et son ACL ne laisse
`camera-entree` écrire que sur ses propres topics : la vision ne peut ni commander la barrière ni parler pour
un autre objet. Le backend reste seul à décider (ouvrir, refuser).
"""
from __future__ import annotations

import json
import logging
import os
import ssl
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

from .suivi import Evenement

LOG = logging.getLogger("vision.mqtt")
VERSION = "mawqif-vision 1.0 (yolo-v9-t-384 + ocr plaques-tn)"


def maintenant() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def message(e: Evenement, parking: str, ts: str) -> dict:
    return {"event": e.type, "parking": parking, "plate": e.plaque, "confidence": round(e.confiance, 3), "ts": ts}


class Publication:
    def __init__(self, camera: str, parking: str):
        self.camera, self.parking = camera, parking
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"mawqif-vision-{camera}")
        self.client.will_set(f"things/{camera}/status", json.dumps({"state": "offline"}), qos=1, retain=True)
        if os.environ.get("MQTT_CERT"):
            self.client.tls_set(ca_certs=os.environ.get("MQTT_CA"), certfile=os.environ["MQTT_CERT"],
                                keyfile=os.environ.get("MQTT_KEY"), cert_reqs=ssl.CERT_REQUIRED,
                                tls_version=ssl.PROTOCOL_TLS_CLIENT)
        elif os.environ.get("MQTT_USER"):
            self.client.username_pw_set(os.environ["MQTT_USER"], os.environ.get("MQTT_PASSWORD"))
        self.client.on_connect = self._connecte
        self.client.on_disconnect = lambda _c, _u, _f, rc, _p: LOG.warning("MQTT déconnecté (%s)", rc)
        self.client.connect_async(os.environ.get("MQTT_HOST", "localhost"), int(os.environ.get("MQTT_PORT", "1883")))
        self.client.loop_start()  # reconnexion automatique

    def _connecte(self, client, _u, _f, rc, _p):
        LOG.info("MQTT connecté (%s)", rc)
        if not rc.is_failure:
            client.publish(f"things/{self.camera}/status",
                           json.dumps({"state": "online", "fw": VERSION, "ts": maintenant()}), qos=1, retain=True)

    def publier(self, e: Evenement) -> dict:
        msg = message(e, self.parking, maintenant())
        info = self.client.publish(f"things/{self.camera}/datum", json.dumps(msg), qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            LOG.warning("passage non envoyé (MQTT %s), paho le renverra à la reconnexion", info.rc)
        return msg

    def fermer(self) -> None:
        self.client.publish(f"things/{self.camera}/status", json.dumps({"state": "offline", "ts": maintenant()}),
                            qos=1, retain=True).wait_for_publish(2)
        self.client.loop_stop()
        self.client.disconnect()
