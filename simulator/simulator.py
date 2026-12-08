#!/usr/bin/env python3
"""
Simulateur Mawqif : envoie de faux événements MQTT (entrée d'une voiture,
place occupée, place libérée, mauvais stationnement...) pour tester le backend
sans caméras ni Raspberry Pi.

Utilisation (depuis la racine du dépôt) :
    pip install -r simulator/requirements.txt
    python simulator/simulator.py                  # MQTT simple, port 1883
    python simulator/simulator.py --tls            # MQTT sécurisé, port 1882
    python simulator/simulator.py --count 20       # s'arrête après 20 événements

Le nom d'utilisateur et le mot de passe sont lus dans le fichier .env
(MQTT_USER et MQTT_PASSWORD).

Topics utilisés (même convention que le backend du prof) :
    things/<objet>/status            état d'un objet (online / offline)
    things/<objet>/datum             données : voiture détectée, état d'une place...
    alerts/<parking>/<type>          alertes : parking_full, wrong_parking (avec photo de preuve PNG)

Pour la démonstration des notifications : réserver une plaque dans la PWA automobiliste, puis lancer
    python simulator/simulator.py --plates "123 TUN 4567"
la moitié des voitures qui arrivent portent alors une de ces plaques.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import random
import ssl
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt

import snapshot

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path) -> None:
    """Lit un fichier .env simple (CLE=valeur) sans écraser les variables déjà définies."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def random_plate() -> str:
    return f"{random.randint(100, 999)} TUN {random.randint(1000, 9999)}"


class Simulator:
    DEVICES = ["camera-entree", "camera-interieure", "capteur-distance", "barriere"]

    def __init__(self, client: mqtt.Client, parking: str, slots: int, plates: list[str] | None = None,
                 gateway_rules: bool = True):
        self.client = client
        # Vrai : le simulateur joue aussi la passerelle (alerte parking_full). Faux : Node-RED s'en charge.
        self.gateway_rules = gateway_rules
        self.parking = parking
        self.slots = slots
        self.plates = plates or []  # plaques réservées dans la PWA, pour la démonstration
        self.occupied: dict[int, str] = {}  # numéro de place -> plaque

    def next_plate(self) -> str:
        inside = set(self.occupied.values())
        candidates = [p for p in self.plates if p not in inside]
        return random.choice(candidates) if candidates and random.random() < 0.5 else random_plate()

    def publish(self, topic: str, payload: dict) -> None:
        text = json.dumps(payload, ensure_ascii=False)
        self.client.publish(topic, text, qos=1).wait_for_publish(timeout=5)
        print(f"-> {topic}  {text}")

    def heartbeat(self) -> None:
        for device in self.DEVICES:
            self.publish(f"things/{device}/status", {"state": "online", "ts": now()})

    def free_slots(self) -> list[int]:
        return [n for n in range(1, self.slots + 1) if n not in self.occupied]

    def car_arrives(self) -> None:
        plate = self.next_plate()
        self.publish("things/camera-entree/datum",
                     {"event": "vehicle_entered", "parking": self.parking,
                      "plate": plate, "ts": now()})
        free = self.free_slots()
        if not free:
            if self.gateway_rules:
                self.publish(f"alerts/{self.parking}/parking_full",
                             {"plate": plate, "message": "Parking complet", "ts": now()})
            return
        time.sleep(0.5)  # le temps de rejoindre la place
        slot = random.choice(free)
        self.occupied[slot] = plate
        self.publish(f"things/place-{slot:02d}/datum",
                     {"event": "slot_state", "parking": self.parking, "slot": slot,
                      "state": "occupied", "plate": plate, "ts": now()})

    def car_leaves(self) -> None:
        slot = random.choice(list(self.occupied))
        plate = self.occupied.pop(slot)
        self.publish(f"things/place-{slot:02d}/datum",
                     {"event": "slot_state", "parking": self.parking, "slot": slot,
                      "state": "free", "plate": plate, "ts": now()})
        time.sleep(0.5)
        self.publish("things/camera-entree/datum",
                     {"event": "vehicle_exited", "parking": self.parking,
                      "plate": plate, "ts": now()})

    # ---------- la barrière : reçoit les commandes signées du backend ----------

    def on_command(self, payload: bytes) -> None:
        """things/<barrière>/cmd : vérifie signature et expiration (comme le fera le vrai matériel), répond, puis lève la barrière."""
        try:
            cmd = json.loads(payload)
            data = "|".join([cmd["cmdId"], cmd["command"], cmd["parking"], cmd["issuedAt"], cmd["expiresAt"]])
        except (ValueError, KeyError):
            print("!! commande illisible ignorée")
            return
        key = os.environ.get("COMMAND_SIGNING_KEY", "dev-only-change-me").encode()
        expected = base64.urlsafe_b64encode(hmac.new(key, data.encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
        expired = datetime.fromisoformat(cmd["expiresAt"].replace("Z", "+00:00")) < datetime.now(timezone.utc)
        if not hmac.compare_digest(expected, cmd.get("sig", "")) or expired:
            reason = "commande expirée" if expired else "signature invalide"
            self.publish("things/barriere/ack", {"cmdId": cmd["cmdId"], "result": "rejected", "reason": reason, "ts": now()})
            return
        self.publish("things/barriere/ack", {"cmdId": cmd["cmdId"], "result": "executed", "ts": now()})
        self.publish("things/barriere/datum", {"event": "barrier_state", "parking": cmd["parking"], "state": "open", "ts": now()})
        time.sleep(3)  # le temps que la voiture passe
        self.publish("things/barriere/datum", {"event": "barrier_state", "parking": cmd["parking"], "state": "closed", "ts": now()})

    def wrong_parking(self, slot: int | None = None) -> None:
        slot = slot if slot is not None else random.choice(list(self.occupied))
        ts = now()
        photo = snapshot.wrong_parking(self.slots, self.occupied, slot, self.occupied[slot], ts, self.parking)
        payload = {"slot": slot, "plate": self.occupied[slot],
                   "reason": random.choice(["deux places occupées", "mal garé (angle)"]), "ts": ts,
                   "evidence": {"contentType": "image/png", "capturedAt": ts,
                                "data": base64.b64encode(photo).decode()}}
        text = json.dumps(payload, ensure_ascii=False)
        self.client.publish(f"alerts/{self.parking}/wrong_parking", text, qos=1).wait_for_publish(timeout=5)
        shown = {**payload, "evidence": f"<PNG {len(photo)} octets>"}
        print(f"-> alerts/{self.parking}/wrong_parking  {json.dumps(shown, ensure_ascii=False)}")

    def step(self) -> None:
        """Choisit au hasard un événement réaliste."""
        roll = random.random()
        if self.occupied and roll < 0.05:
            self.wrong_parking()
        elif self.occupied and roll < 0.40:
            self.car_leaves()
        else:
            self.car_arrives()


def connect(args) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="mawqif-simulator")
    user, password = os.environ.get("MQTT_USER"), os.environ.get("MQTT_PASSWORD")
    if user:
        client.username_pw_set(user, password)
    if args.tls:
        client.tls_set(ca_certs=str(args.ca), cert_reqs=ssl.CERT_REQUIRED)
    if args.passerelle == "simulateur":
        client.will_set("things/passerelle/status", json.dumps({"state": "offline"}), qos=1)

    connected = threading.Event()
    result = {}

    def on_connect(_client, _userdata, _flags, reason_code, _properties):
        result["rc"] = reason_code
        connected.set()

    client.on_connect = on_connect
    try:
        client.connect(args.host, args.port)
    except Exception as e:  # noqa: BLE001
        sys.exit(f"Impossible de se connecter à {args.host}:{args.port} : {e}\n"
                 "Les conteneurs tournent-ils ?  (docker compose ps)")
    client.loop_start()
    if not connected.wait(timeout=10) or result["rc"].is_failure:
        client.loop_stop()
        sys.exit(f"Connexion refusée ou sans réponse ({result.get('rc')}).\n"
                 "Vérifiez MQTT_USER / MQTT_PASSWORD dans .env.")
    print(f"Connecté à {args.host}:{args.port} ({'TLS' if args.tls else 'sans TLS'})")
    return client


def main() -> None:
    load_env(ROOT / ".env")
    p = argparse.ArgumentParser(description="Simulateur d'événements MQTT pour Mawqif")
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, help="1883 par défaut, 1882 avec --tls")
    p.add_argument("--tls", action="store_true", help="connexion sécurisée (TLS 1.3)")
    p.add_argument("--ca", type=Path, default=ROOT / "infra" / "certs" / "ca.crt")
    p.add_argument("--parking", default="parking-1")
    p.add_argument("--slots", type=int, default=10, help="nombre de places")
    p.add_argument("--interval", type=float, default=3.0, help="secondes entre deux événements")
    p.add_argument("--count", type=int, default=0, help="nombre d'événements (0 = sans fin)")
    p.add_argument("--seed", type=int, help="pour obtenir toujours la même séquence")
    p.add_argument("--plates", default="", help="plaques réservées à utiliser souvent, séparées par des virgules")
    p.add_argument("--passerelle", choices=["simulateur", "nodered"], default="simulateur",
                   help="qui applique les règles en périphérie (parking complet, statut de la passerelle) : "
                        "le simulateur, ou Node-RED (docker compose --profile gateway up -d)")
    args = p.parse_args()
    args.port = args.port or (1882 if args.tls else 1883)
    if args.seed is not None:
        random.seed(args.seed)

    client = connect(args)
    sim = Simulator(client, args.parking, args.slots, [p.strip().upper() for p in args.plates.split(",") if p.strip()],
                    gateway_rules=args.passerelle == "simulateur")
    # La barrière simulée écoute ses commandes ; on répond dans un autre fil pour ne pas bloquer la boucle MQTT.
    client.message_callback_add(
        "things/+/cmd", lambda _c, _u, msg: threading.Thread(target=sim.on_command, args=(msg.payload,), daemon=True).start())
    client.subscribe("things/+/cmd", qos=1)
    sim.heartbeat()
    if sim.gateway_rules:
        sim.publish("things/passerelle/status", {"state": "online", "ts": now()})
    else:
        print("Règles en périphérie et statut de la passerelle : Node-RED.")
    print("Simulation en cours (Ctrl+C pour arrêter)...")

    sent, last_beat = 0, time.time()
    try:
        while args.count == 0 or sent < args.count:
            sim.step()
            sent += 1
            if time.time() - last_beat > 15:
                sim.heartbeat()
                last_beat = time.time()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nArrêt demandé.")
    finally:
        if sim.gateway_rules:
            sim.publish("things/passerelle/status", {"state": "offline", "ts": now()})
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()