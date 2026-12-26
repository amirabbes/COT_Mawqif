# Contrat MQTT — Mawqif

Version 1.0 · Broker Mosquitto du cloud `mqtts://mosquitto:1882` (TLS 1.3 mutuel : backend, passerelles) ; broker de la passerelle `mqtts://mosquitto-passerelle:8883` (TLS 1.3 mutuel : objets, Node-RED, serveur CoAPS) ; `mqtt://localhost:1883` et `:1884` avec mot de passe pour les tests en local.
Authentification par certificat client X.509 (le CN est l'identité) et droits par identité : voir [`infra/mosquitto/README.md`](../../infra/mosquitto/README.md).
Les schémas JSON de chaque message sont dans [`mqtt-messages.schema.json`](mqtt-messages.schema.json).
Vérification automatique : `python simulator/check_contract.py`.

## Principes

- Même convention de topics que le backend du prof : `things/<objet>/status`, `things/<objet>/datum`, `alerts/<parking>/<type>`.
- Charge utile : JSON UTF-8. Horodatage `ts` en ISO-8601 UTC (`2026-11-10T08:30:00Z`).
- Les noms d'objets (`<thingId>`) sont stables : `camera-entree`, `camera-interieure`, `capteur-distance`, `barriere`, `passerelle` (Raspberry Pi), `passerelle-nodered` (Node-RED), `passerelle-simulateur` (simulateur sans Node-RED), `place-01` … `place-NN`. Un nom = un seul émetteur, sinon les statuts se contredisent.
- **Le backend est le seul à décider** (ouvrir la barrière, refuser une plaque). La passerelle et l'IA ne font que publier des observations.

## Topics

| Topic | Sens | Qui publie | QoS | Retain | Schéma |
|---|---|---|---|---|---|
| `things/<thingId>/status` | objet → backend | l'objet (et son *Last Will*) | 1 | oui | `status` |
| `things/<thingId>/datum` | objet → backend | caméra, capteur, place, barrière | 1 | non | `datum` |
| `alerts/<parkingId>/<type>` | passerelle/backend → tous | passerelle (règles en périphérie) ou backend | 1 | non | `alert_<type>` |
| `things/<thingId>/cmd` | backend → objet | backend uniquement | 1 | non | `cmd` |
| `things/<thingId>/ack` | objet → backend | la barrière | 1 | non | `ack` |

Types d'alerte : `parking_full`, `wrong_parking`, `plate_refused`, `thing_offline`.
Le backend lève aussi `unauthorized_access` (liste noire, plaque déjà à l'intérieur) : elle est enregistrée et diffusée
par WebSocket, mais jamais publiée sur MQTT (le backend recevrait sa propre alerte).

Abonnements du backend : `things/+/status`, `things/+/datum`, `things/+/ack`, `alerts/+/+`, `bridges/+/state`.
Abonnements de la barrière : `things/barriere/cmd`.

## Messages `datum`

Le champ `event` choisit la variante.

| `event` | Publié par | Champs obligatoires | Sens métier |
|---|---|---|---|
| `vehicle_entered` | `camera-entree` | `parking`, `plate`, `ts` | plaque lue à l'entrée : le backend décide (réservation à cette heure, sauf `RESERVATION_REQUIRED=false`) |
| `vehicle_exited` | `camera-entree` | `parking`, `plate`, `ts` | plaque lue à la sortie : durée calculée |
| `slot_state` | `place-NN` | `parking`, `slot`, `state` (`free`/`occupied`), `ts` | état d'une place |
| `distance_reading` | `capteur-distance` | `parking`, `distance_cm`, `ts` | mesure brute (optionnel) |
| `barrier_state` | `barriere` | `parking`, `state` (`open`/`closed`), `ts` | position réelle de la barrière |

`camera-entree` est la caméra de la Raspberry Pi (`gateway/`, avec la lecture de plaques de `vision/`), le service vision seul ou le simulateur.
La vision ajoute `confidence` (0 à 1, confiance moyenne des lectures retenues) et ne publie une plaque qu'après
plusieurs lectures identiques ; une plaque qui n'est pas au format `123 TUN 4567` n'est jamais publiée.

Exemples :

```json
{"event":"vehicle_entered","parking":"parking-1","plate":"123 TUN 4567","ts":"2026-11-10T08:30:00Z"}
{"event":"slot_state","parking":"parking-1","slot":7,"state":"occupied","plate":"123 TUN 4567","ts":"2026-11-10T08:30:12Z"}
```

## Preuve d'un mauvais stationnement

`alerts/<parkingId>/wrong_parking` peut porter une photo de la caméra intérieure :

```json
{"slot": 4, "plate": "123 TUN 4567", "reason": "deux places occupées", "ts": "2026-12-08T15:40:00Z",
 "evidence": {"contentType": "image/png", "capturedAt": "2026-12-08T15:40:00Z", "data": "<base64>"}}
```

- JPEG ou PNG seulement (pas de SVG, qui peut contenir du script), 512 Kio au plus une fois décodée.
- Le backend vérifie la signature du fichier, calcule l'empreinte SHA-256 et la recopie dans l'alerte : on peut
  ensuite vérifier que la photo n'a pas été modifiée. Une photo refusée est ignorée, l'alerte est quand même levée.
- L'exploitant la voit par `GET /alerts/{id}/evidence` ; l'automobiliste concerné (réservation de cette plaque)
  reçoit une notification et la voit par `GET /notifications/{id}/evidence`.
- Tant que le Raspberry Pi n'est pas branché, le simulateur envoie une vue de dessus générée (marquée « SIMULATION »).

## Statut et Last Will

Le statut peut porter `"parking":"parking-1"` (facultatif) : l'objet est alors rattaché à ce parking, et sa
coupure lève l'alerte dans ce parking.

Chaque objet publie `{"state":"online"}` (retenu) à la connexion et déclare un *Last Will* `{"state":"offline"}` sur son propre topic `status`. Le backend passe alors l'objet à `offline` et lève une alerte `thing_offline`.

## Capteurs en CoAP (passerelle CoAPS)

Les places et le capteur de distance peuvent aussi passer par le serveur CoAPS de la passerelle (`coap-gateway/`) :
`POST coaps://<passerelle>:5684/things/<thingId>/datum` et `PUT …/status`, sur DTLS 1.2 avec une clé par capteur.
La passerelle vérifie l'émetteur (identité DTLS = `<thingId>`) et les champs ci-dessus, puis republie **le même
message** sur `things/<thingId>/datum` ou `things/<thingId>/status` (retenu). Rien ne change pour les abonnés MQTT.
CoAP n'ayant pas de Last Will, la passerelle publie `{"state":"offline"}` pour un capteur muet depuis 60 s.

## Passerelle : file d'attente hors ligne et état de la liaison

Sur le parking, les objets publient sur le broker de la passerelle, relié au cloud par un pont Mosquitto
(`infra/mosquitto-passerelle/`) : mêmes topics, mêmes messages. Si la liaison tombe, les messages QoS 1 sont gardés
sur la passerelle (sur disque) puis envoyés dans l'ordre au retour. Les commandes arrivées après `expiresAt` sont
refusées par la barrière.

Le backend a une session MQTT persistante (24 h) : le broker du cloud garde aussi les messages QoS 1 pendant son
redémarrage. Une entrée ou une sortie reçue plus de 2 minutes après son `ts` est enregistrée, mais n'ouvre pas la
barrière : la voiture n'est plus devant. Les horloges des caméras doivent donc être à l'heure (NTP).

| Topic | Sens | Qui publie | Retain | Charge utile |
|---|---|---|---|---|
| `bridges/<parkingId>/state` | passerelle → backend | le pont Mosquitto (et son *Last Will*) | oui | `1` (liaison active) ou `0` (coupée) — texte, pas du JSON |

Le backend en fait l'objet `passerelle-<parkingId>` (type `gateway`) et lève `thing_offline` quand la liaison tombe.

## Commande de barrière (backend → objet)

```json
{
  "cmdId": "019a6c3e-7b1a-7c2e-8f10-2d4b9c1e5a77",
  "command": "open_barrier",
  "parking": "parking-1",
  "reason": "ouverture manuelle opérateur",
  "issuedAt": "2026-11-10T08:30:00Z",
  "expiresAt": "2026-11-10T08:30:10Z",
  "sig": "<base64url(HMAC-SHA256)>"
}
```

Règles de l'objet qui reçoit la commande :

1. Recalculer `sig = base64url(HMAC-SHA256(clé, "cmdId|command|parking|issuedAt|expiresAt"))` et comparer. Différent → ignorer et répondre `rejected`.
2. `expiresAt` dépassé → `rejected` (protection contre le rejeu).
3. `cmdId` déjà exécuté → ne pas rouvrir (idempotence).
4. Sinon ouvrir, publier `ack` puis un `datum` `barrier_state`.

```json
{"cmdId":"019a6c3e-7b1a-7c2e-8f10-2d4b9c1e5a77","result":"executed","ts":"2026-11-10T08:30:01Z"}
```

La clé de signature est partagée entre le backend et la barrière : `command.signing.key` en développement, générée par Terraform sur AWS (`*_COMMAND_KEY` sur la Raspberry Pi). En plus, seul le backend (certificat `cot-middleware`) a le droit de publier sur `things/+/cmd` (ACL des brokers). Prévu plus tard : signature asymétrique.

## Règles en périphérie (passerelle Node-RED)

La passerelle (Node-RED, `infra/nodered`) écoute `things/+/datum` et applique des règles au plus près des capteurs.
Elle **observe et signale** : elle ne publie jamais sur `things/<id>/cmd`.

| Règle | Déclencheur | Publication |
|---|---|---|
| Occupation locale | `slot_state` (et `GET /parkings/{id}/slots` au démarrage) | rien (état interne, utilisé par les règles suivantes) |
| Parking complet | `vehicle_entered` alors que toutes les places sont occupées | `alerts/<parking>/parking_full` `{plate, message, ts}` |
| Barrière bloquée | `barrier_state` `open` sans `closed` dans les 30 s (`BARRIER_MAX_OPEN_S`) | `alerts/<parking>/thing_offline` `{thing: "barriere", message, ts}` |
| Messages hors contrat | `datum` sans ses champs obligatoires ou d'événement inconnu | journal de la passerelle (onglet Debug), message non modifié |
| Statut | connexion / déconnexion de Node-RED | `things/passerelle-nodered/status` retenu : `online` (naissance), `offline` (fermeture et Last Will) |

Sans Node-RED, le simulateur joue la passerelle (`--passerelle simulateur`, par défaut) ; avec Node-RED, lancer
`python simulator/simulator.py --passerelle nodered` pour ne pas doubler les alertes.

## Évolution du contrat

- Ajouter un champ optionnel : compatible, pas de changement de version.
- Renommer ou supprimer un champ, changer un type : nouvelle version (`things/...` reste, on ajoute `"v": 2` dans le message) et revue d'équipe.
- Toute modification passe par une PR qui met à jour ce fichier **et** le schéma JSON ; `check_contract.py` doit rester vert.
