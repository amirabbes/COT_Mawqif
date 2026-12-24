# Passerelle CoAPS (capteurs → MQTT)

C'est le « Serveur CoAPS » de la passerelle IoT prévu par le cahier des charges : **CoAP pour les capteurs, MQTT pour
les commandes et les événements**. Les places (`place-NN`) et le capteur de distance envoient leurs mesures en CoAP sur
**DTLS 1.2**. La passerelle vérifie qui parle et ce qui est envoyé, puis republie les messages sur MQTT selon le
contrat (`docs/contracts/mqtt-contract.md`), sur le broker de la passerelle (file d'attente hors ligne, voir
`infra/mosquitto-passerelle/`). Node-RED et le backend lisent MQTT, comme avant.

```
place-NN, capteur-distance ──CoAPS (UDP 5684, DTLS 1.2 PSK)──> coap-gateway ──MQTT──> Mosquitto ──> Node-RED, backend
caméras, barrière ───────────────────────── MQTT (inchangé : photos de preuve, commandes signées) ──┘
```

## Lancer

```bash
# .env : COAP_PSK_SECRET=<secret>   (python -c "import secrets; print(secrets.token_hex(24))")
docker compose --profile gateway up -d                       # Node-RED + passerelle CoAPS
docker compose --profile gateway run --rm simulator --capteurs coaps --passerelle nodered
```

Le simulateur tourne dans Docker parce que le module DTLS (`DTLSSocket`, tinydtls) se compile sous Linux, pas sous
Windows. Sans DTLS (développement seulement) : `COAP_ALLOW_PLAIN=true` dans `.env`, puis
`python simulator/simulator.py --capteurs coap` depuis Windows (`pip install aiocoap`).

## Ressources CoAP

| Méthode | Ressource | Rôle | Republié sur MQTT |
|---|---|---|---|
| `POST` | `/things/<objet>/datum` | mesure (`slot_state` pour une place, `distance_reading` pour le capteur) | `things/<objet>/datum` |
| `GET` (Observe) | `/things/<objet>/datum` | dernière mesure ; abonnement CoAP Observe | — |
| `PUT` | `/things/<objet>/status` | `{"state":"online"\|"offline"}` | `things/<objet>/status` (retenu) |
| `GET` | `/.well-known/core` | découverte des ressources (CoRE Link Format, `rt="mawqif.datum"`) | — |

Réponses : `2.04 Changed` (publié), `4.00` (message hors contrat), `4.01` (CoAP sans DTLS refusé), `4.03` (un capteur
écrit pour un autre), `5.03` (broker MQTT injoignable).

## Sécurité

- **DTLS 1.2 avec une clé par capteur** : `clé = HMAC-SHA256(COAP_PSK_SECRET, identité)[:16 octets]`. Une clé volée
  sur une place ne donne pas les autres ; le simulateur et la Raspberry Pi calculent la même clé.
  16 octets, pas plus : au-delà de 18 octets, la poignée de main tinydtls échoue (DTLSSocket 0.2.3, vérifié).
- **L'identité DTLS doit être celle de l'URI** : `place-03` ne peut pas écrire pour `place-05` (`4.03`).
- **Contrôle du contenu** : champs obligatoires du contrat, `place-03` ne décrit que la place 3.
- **Aucune commande** ne passe par CoAP : la barrière reste commandée par le backend seul (MQTT, commandes signées).

## Objet hors ligne

CoAP n'a pas de *Last Will* comme MQTT. La passerelle le remplace : un capteur qui ne s'est pas manifesté depuis
`COAP_OFFLINE_AFTER_S` secondes (60 par défaut) est publié `offline` (retenu), et le backend lève l'alerte
`thing_offline`. Quand le capteur reparle, il est republié `online`.

## Web of Things

La Thing Description des capteurs (`GET /api/v1/things/place-03/td`) contient, en plus du formulaire MQTT, un
formulaire CoAP Observe vers cette passerelle (`coaps://…:5684/things/place-03/datum`, sécurité `psk`, identité
`place-03`). Adresse annoncée : `wot.coap.href` (variable `WOT_COAP_HREF`).

## Variables

| Variable | Défaut | Rôle |
|---|---|---|
| `COAP_PSK_SECRET` | — (obligatoire) | secret dont sont dérivées les clés DTLS |
| `COAP_SLOTS` | `10` | nombre de places (`place-01` … `place-NN`) |
| `COAP_ALLOW_PLAIN` | `false` | accepter CoAP sans DTLS (port 5683, publié sur 127.0.0.1 seulement) |
| `COAP_OFFLINE_AFTER_S` | `60` | silence au-delà duquel un capteur est déclaré hors ligne |
| `COAP_BIND` | adresse de la machine | le transport DTLS refuse « toutes les interfaces » |
| `MQTT_HOST`, `MQTT_PORT` | `mosquitto-passerelle`, `8883` | broker de la passerelle |
| `MQTT_CA`, `MQTT_CERT`, `MQTT_KEY` | certificat `coap-gateway` | TLS 1.3 mutuel ; sans `MQTT_CERT` : `MQTT_USER` / `MQTT_PASSWORD` |

## Tests

```bash
cd coap-gateway
pip install -r requirements-dev.txt
python -m pytest -q
```

Les tests couvrent les clés, le contrôle de l'émetteur et des messages (comparés au schéma JSON du contrat MQTT),
et la détection des capteurs muets. Testé de bout en bout avec Docker : mesures publiées et reçues par le backend ;
usurpation (`4.03`), mauvaise clé et identité inconnue (pas de session DTLS), message hors contrat (`4.00`),
découverte `/.well-known/core`, capteurs déclarés hors ligne 60 s après l'arrêt du simulateur.
