# Broker de la passerelle : file d'attente hors ligne

Sur le parking, la passerelle (Raspberry Pi) a son **propre broker MQTT**. Les objets, Node-RED et le serveur CoAPS
(`coap-gateway/`) publient dessus en TLS 1.3 mutuel (port 8883, un certificat par composant, droits par identité :
voir [`../mosquitto/README.md`](../mosquitto/README.md)) ; un **pont Mosquitto** (*bridge*) transmet au broker du
cloud en TLS 1.3 mutuel, avec le certificat de la passerelle (`passerelle-<parking>`).
Si le cloud est injoignable (coupure Internet, panne AWS), la passerelle continue de fonctionner : les messages
sont **gardés sur disque** puis envoyés **dans l'ordre** au retour de la liaison.

```
objets, Node-RED, coap-gateway ──> Mosquitto passerelle (persistant) ══pont TLS 1.3══> Mosquitto cloud ──> backend
                                     coupure : messages gardés,             <══ things/+/cmd (commandes signées)
                                     envoyés au retour de la liaison
```

## Lancer

```bash
docker compose --profile gateway up -d                    # broker de la passerelle, Node-RED, serveur CoAPS
docker compose --profile gateway run --rm simulator --capteurs coaps --passerelle nodered
python simulator/simulator.py --port 1884 --passerelle nodered    # depuis Windows, via le broker de la passerelle
```

Dans Docker, le réseau `passerelle` joue le réseau local du parking ; seul le broker de la passerelle est aussi sur
le réseau du cloud. Pour simuler une coupure Internet :

```bash
docker network disconnect cot_mawqif_default mawqif-mosquitto-passerelle   # coupure
docker network connect    cot_mawqif_default mawqif-mosquitto-passerelle   # retour
```

## Ce que fait le pont (`start.sh` écrit `conf.d/pont.conf` au démarrage)

| Réglage | Rôle |
|---|---|
| `cleansession false`, `local_cleansession false` | la session est gardée des deux côtés : les messages QoS 1 attendent le retour de la liaison |
| `persistence true`, `autosave_interval 5` | la file est écrite sur disque toutes les 5 s : elle survit à un redémarrage de la passerelle |
| `max_queued_messages 20000`, `max_queued_bytes 200000000` | taille maximale de la file (photos de preuve comprises) |
| `bridge_cafile`, `bridge_certfile`, `bridge_keyfile`, `bridge_tls_version tlsv1.3` | TLS 1.3 mutuel vers le cloud : certificat et nom du broker vérifiés, certificat client de la passerelle (`passerelle-<parking>`) |
| `topic things/+/{status,datum,ack} out 1`, `topic alerts/+/+ out 1` | observations et alertes vers le cloud |
| `topic things/+/cmd in 1` | commandes de barrière vers la passerelle (signées, périmées après 10 s : une commande arrivée en retard est refusée par la barrière) |
| `notification_topic bridges/<parking>/state` | `1` à la connexion, `0` par *Last Will* quand la liaison tombe (détecté en ~20 s, `keepalive_interval 15`) |

Le backend s'abonne à `bridges/+/state` : l'objet `passerelle-<parking>` passe hors ligne et l'exploitant reçoit
l'alerte « Liaison passerelle -> cloud coupée : les messages sont gardés sur la passerelle jusqu'au retour ».

Le pont s'authentifie par son certificat (aucun mot de passe du cloud sur la passerelle). `MQTT_USER` et
`MQTT_PASSWORD` (`.env`) ne servent qu'au port de test 1883, écrits dans le conteneur au démarrage. Variables : `CLOUD_MQTT_HOST` (`mosquitto`), `CLOUD_MQTT_PORT` (`1882`),
`PASSERELLE_PARKING` (`parking-1`). Sur une vraie Raspberry Pi, `CLOUD_MQTT_HOST` est l'adresse du broker AWS, et on y copie `ca.crt`,
`passerelle-<parking>.crt` et `.key`, `passerelle-server.crt` et `.key`.

## Tests réalisés

1. **Coupure de 50 s** pendant que le simulateur envoie (capteurs en CoAPS, caméras et barrière en MQTT) :
   rien n'arrive en base pendant la coupure ; la passerelle passe `offline` après ~20 s, avec l'alerte ; au retour,
   les messages arrivent en quelques secondes : **144 mesures envoyées, 144 en base**, la passerelle repasse `online`.
2. **Redémarrage de la passerelle pendant la coupure** : la file est rechargée depuis le disque ;
   **23 mesures envoyées, 23 en base, aucun doublon**.
