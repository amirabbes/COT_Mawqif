"""
Génère infra/nodered/flows/flows.json : les règles en périphérie de la passerelle Mawqif (Node-RED).

    python infra/nodered/generer_flux.py

Le fichier généré est versionné ; ce script garde le code des nœuds « function » lisible (JSON = une seule ligne
par fonction). Modifier ici puis régénérer, ou modifier dans l'éditeur Node-RED (http://localhost:1880) : il
enregistre directement dans flows/flows.json.
"""
import json
from pathlib import Path

TAB = "mawqif-passerelle"

# ---------- code des nœuds function (JavaScript exécuté par Node-RED) ----------

INIT_SLOTS = r"""
// Réponse de GET /parkings (API publique) : capacité de chaque parking, puis état des places pour partir
// d'une occupation exacte après un redémarrage de la passerelle.
const parkings = Array.isArray(msg.payload) ? msg.payload : [];
const capacity = {};
for (const p of parkings) capacity[p.id] = p.totalSlots;
flow.set("capacity", capacity);
node.status({ fill: "green", shape: "dot", text: `${parkings.length} parking(s) connus` });
if (!parkings.length) return null;
// Un message par parking, envoyés à la suite sur la sortie unique.
return [parkings.map(p => ({ parkingId: p.id, url: `${env.get("MAWQIF_API_URL")}/parkings/${encodeURIComponent(p.id)}/slots` }))];
"""

SEED_OCCUPANCY = r"""
// Réponse de GET /parkings/{id}/slots : places occupées au démarrage.
const slots = Array.isArray(msg.payload) ? msg.payload : [];
const occupied = flow.get("occupied") || {};
occupied[msg.parkingId] = slots.filter(s => s.state === "occupied").map(s => s.number);
flow.set("occupied", occupied);
const cap = (flow.get("capacity") || {})[msg.parkingId];
node.status({ fill: "blue", shape: "dot", text: `${msg.parkingId} : ${occupied[msg.parkingId].length}/${cap ?? "?"} occupées` });
return null;
"""

OCCUPANCY = r"""
// Règle 1 (état local) : occupation de chaque parking tenue à jour par les capteurs de place (slot_state).
// Ne publie rien : sert aux règles suivantes, même si le backend est injoignable.
const d = msg.payload;
if (!d || d.event !== "slot_state" || !d.parking || !Number.isInteger(d.slot)) return null;
const occupied = flow.get("occupied") || {};
const set = new Set(occupied[d.parking] || []);
if (d.state === "occupied") set.add(d.slot); else if (d.state === "free") set.delete(d.slot); else return null;
occupied[d.parking] = [...set].sort((a, b) => a - b);
flow.set("occupied", occupied);
const cap = (flow.get("capacity") || {})[d.parking];
node.status({ fill: set.size >= cap ? "red" : "green", shape: "dot", text: `${d.parking} : ${set.size}/${cap ?? "?"} occupées` });
return null;
"""

PARKING_FULL = r"""
// Règle 2 : une voiture se présente alors que toutes les places sont occupées -> alerte parking_full
// (contrat MQTT : alerts/<parking>/parking_full). La passerelle observe seulement : c'est le backend qui refuse
// l'entrée et commande la barrière.
const d = msg.payload;
if (!d || d.event !== "vehicle_entered" || !d.parking) return null;
const cap = (flow.get("capacity") || {})[d.parking];
const taken = ((flow.get("occupied") || {})[d.parking] || []).length;
if (!cap || taken < cap) return null;
node.status({ fill: "red", shape: "ring", text: `complet : ${d.plate || "plaque ?"} à ${new Date().toLocaleTimeString("fr-FR")}` });
return {
    topic: `alerts/${d.parking}/parking_full`,
    payload: { plate: d.plate, message: `Parking complet (${taken}/${cap} places), détecté par la passerelle`, ts: new Date().toISOString() }
};
"""

BARRIER_WATCHDOG = r"""
// Règle 3 : chien de garde de la barrière. Ouverte depuis plus de BARRIER_MAX_OPEN_S secondes sans repasser
// « closed » -> alerte thing_offline pour l'objet « barriere » (bloquée ou capteur de position en panne).
const d = msg.payload;
if (!d || d.event !== "barrier_state" || !d.parking) return null;
const timers = context.get("timers") || {};
clearTimeout(timers[d.parking]);
delete timers[d.parking];
if (d.state === "open") {
    const limit = Number(env.get("BARRIER_MAX_OPEN_S") || 30);
    timers[d.parking] = setTimeout(() => {
        node.status({ fill: "red", shape: "dot", text: `${d.parking} : barrière ouverte > ${limit} s` });
        node.send({ topic: `alerts/${d.parking}/thing_offline`,
                    payload: { thing: "barriere", message: `Barrière restée ouverte plus de ${limit} s (bloquée ?), signalé par la passerelle`, ts: new Date().toISOString() } });
    }, limit * 1000);
    node.status({ fill: "yellow", shape: "ring", text: `${d.parking} : ouverte` });
} else {
    node.status({ fill: "green", shape: "dot", text: `${d.parking} : fermée` });
}
context.set("timers", timers);
return null;
"""

CONTRACT = r"""
// Règle 4 : contrôle du contrat. Un message datum illisible ou incomplet est compté et signalé dans le journal de
// la passerelle (onglet Debug) : utile pour repérer un capteur mal configuré. Le message n'est pas modifié.
const required = { vehicle_entered: ["parking", "plate", "ts"], vehicle_exited: ["parking", "plate", "ts"],
                   slot_state: ["parking", "slot", "state", "ts"], distance_reading: ["parking", "distance_cm", "ts"],
                   barrier_state: ["parking", "state", "ts"] };
const thing = msg.topic.split("/")[1];
const d = msg.payload;
let problem = null;
if (typeof d !== "object" || d === null) problem = "JSON illisible";
else if (!required[d.event]) problem = `événement inconnu « ${d.event} »`;
else {
    const missing = required[d.event].filter(k => d[k] === undefined || d[k] === null);
    if (missing.length) problem = `champs manquants : ${missing.join(", ")}`;
}
if (!problem) return null;
const count = (context.get("count") || 0) + 1;
context.set("count", count);
node.status({ fill: "yellow", shape: "ring", text: `${count} message(s) hors contrat` });
return { topic: msg.topic, payload: `${thing} : ${problem}` };
"""


def function(node_id: str, name: str, code: str, x: int, y: int, wires: list, outputs: int = 1) -> dict:
    return {"id": node_id, "type": "function", "z": TAB, "name": name, "func": code.strip() + "\n",
            "outputs": outputs, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
            "x": x, "y": y, "wires": wires}


def comment(node_id: str, name: str, info: str, x: int, y: int) -> dict:
    return {"id": node_id, "type": "comment", "z": TAB, "name": name, "info": info, "x": x, "y": y, "wires": []}


nodes = [
    {"id": TAB, "type": "tab", "label": "Passerelle Mawqif : règles en périphérie", "disabled": False,
     "info": "Règles exécutées sur la passerelle (Raspberry Pi), au plus près des capteurs.\n\n"
             "La passerelle **observe et signale** : elle ne commande jamais la barrière (seul le backend envoie des "
             "commandes signées). Contrat : docs/contracts/mqtt-contract.md."},
    {"id": "broker", "type": "mqtt-broker", "name": "Mosquitto (passerelle)",
     "broker": "${MQTT_HOST}", "port": "${MQTT_PORT}", "clientid": "passerelle-nodered", "autoConnect": True,
     # mTLS : Node-RED présente le certificat passerelle-nodered (nœud "tls" ci-dessous) ; le broker en fait son
     # identité et limite ses topics (infra/mosquitto-passerelle/acl : il ne peut pas publier de commande).
     "usetls": True, "tls": "tls", "protocolVersion": "5", "keepalive": "30", "cleansession": True, "autoUnsubscribe": True,
     # Statut de la passerelle (contrat : things/<thingId>/status, retenu) ; Last Will = hors ligne -> alerte backend.
     "birthTopic": "things/passerelle-nodered/status", "birthQos": "1", "birthRetain": "true",
     "birthPayload": "{\"state\":\"online\",\"fw\":\"node-red\"}", "birthMsg": {},
     "closeTopic": "things/passerelle-nodered/status", "closeQos": "1", "closeRetain": "true",
     "closePayload": "{\"state\":\"offline\"}", "closeMsg": {},
     "willTopic": "things/passerelle-nodered/status", "willQos": "1", "willRetain": "true",
     "willPayload": "{\"state\":\"offline\"}", "willMsg": {},
     "userProps": "", "sessionExpiry": ""},
    {"id": "tls", "type": "tls-config", "name": "mTLS passerelle-nodered",
     "cert": "/certs/client.crt", "key": "/certs/client.key", "ca": "/certs/ca.crt",
     "certname": "", "keyname": "", "caname": "", "servername": "", "verifyservercert": True, "alpnprotocol": ""},

    comment("c-intro", "Règles en périphérie (lire l'aide de l'onglet)",
            "1. Occupation locale à partir des capteurs de place\n2. Parking complet\n3. Barrière bloquée ouverte\n"
            "4. Messages hors contrat\n\nStatut de la passerelle : message de naissance « online » et Last Will "
            "« offline » sur things/passerelle-nodered/status.", 210, 40),

    # --- démarrage : capacité et occupation lues sur l'API publique ---
    {"id": "start", "type": "inject", "z": TAB, "name": "au démarrage, puis toutes les 10 min",
     "props": [], "repeat": "600", "crontab": "", "once": True, "onceDelay": "5", "topic": "",
     "x": 200, "y": 100, "wires": [["api-url"]]},
    # Node-RED ne remplace ${VAR} que si la propriété entière est une variable : l'URL est composée ici.
    function("api-url", "adresse de l'API", 'msg.url = `${env.get("MAWQIF_API_URL")}/parkings`;\nreturn msg;',
             250, 140, [["get-parkings"]]),
    {"id": "get-parkings", "type": "http request", "z": TAB, "name": "GET /parkings", "method": "GET",
     "ret": "obj", "paytoqs": "ignore", "url": "", "tls": "", "persist": False,
     "proxy": "", "insecureHTTPParser": False, "authType": "", "senderr": False, "headers": [],
     "x": 450, "y": 100, "wires": [["init-slots"]]},
    function("init-slots", "capacités", INIT_SLOTS, 630, 100, [["get-slots"]]),
    {"id": "get-slots", "type": "http request", "z": TAB, "name": "GET /parkings/{id}/slots", "method": "GET",
     "ret": "obj", "paytoqs": "ignore", "url": "", "tls": "", "persist": False, "proxy": "",
     "insecureHTTPParser": False, "authType": "", "senderr": False, "headers": [],
     "x": 830, "y": 100, "wires": [["seed"]]},
    function("seed", "occupation initiale", SEED_OCCUPANCY, 1040, 100, [[]]),

    # --- flux temps réel ---
    {"id": "datum-in", "type": "mqtt in", "z": TAB, "name": "things/+/datum", "topic": "things/+/datum",
     "qos": "1", "datatype": "json", "broker": "broker", "nl": False, "rap": True, "rh": 0, "inputs": 0,
     "x": 160, "y": 220, "wires": [["occupancy", "parking-full", "barrier", "contract"]]},
    function("occupancy", "1. occupation locale", OCCUPANCY, 420, 180, [[]]),
    function("parking-full", "2. parking complet", PARKING_FULL, 420, 220, [["alerts-out", "journal"]]),
    function("barrier", "3. barrière bloquée", BARRIER_WATCHDOG, 420, 260, [["alerts-out", "journal"]]),
    function("contract", "4. messages hors contrat", CONTRACT, 430, 300, [["journal"]]),
    {"id": "alerts-out", "type": "mqtt out", "z": TAB, "name": "alerts/<parking>/<type>", "topic": "",
     "qos": "1", "retain": "false", "respTopic": "", "contentType": "application/json", "userProps": "",
     "correl": "", "expiry": "", "broker": "broker", "x": 720, "y": 220, "wires": []},
    {"id": "journal", "type": "debug", "z": TAB, "name": "journal de la passerelle", "active": True,
     "tosidebar": True, "console": True, "tostatus": False, "complete": "true", "targetType": "full",
     "statusVal": "", "statusType": "auto", "x": 730, "y": 280, "wires": []},
]

out = Path(__file__).with_name("flows") / "flows.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(nodes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
# Identifiants MQTT : jamais dans le dépôt ; settings.js les écrit au démarrage du conteneur depuis l'environnement.
print(f"{out} : {len(nodes)} nœuds")
