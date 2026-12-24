# MQTT : TLS mutuel (mTLS) et droits par certificat

Le cahier des charges demande « TLS mutuel (mTLS) avec certificats X.509 pour les objets, la passerelle et les
services ». Chaque composant qui se connecte à un broker présente **son propre certificat client**, signé par la CA
de Mawqif. Le broker vérifie le certificat, fait de son nom (CN) **l'identité** du client (`use_identity_as_username`)
et applique un fichier de **droits (ACL)** : chaque identité ne lit et n'écrit que ses propres topics.

| Broker | Port | Clients (CN du certificat) | Droits |
|---|---|---|---|
| Cloud (`mosquitto`) | 1882, mTLS | `cot-middleware` (backend), `passerelle-<parking>` (pont de chaque passerelle), `simulateur` | [`acl`](acl) |
| Passerelle (`mosquitto-passerelle`) | 8883, mTLS | objets (`camera-entree`, `camera-interieure`, `barriere`…), `passerelle-nodered`, `coap-gateway`, `simulateur` | [`../mosquitto-passerelle/acl`](../mosquitto-passerelle/acl) |
| Cloud | 1883, mot de passe | tests en local (`scripts/demo-mqtt-pipeline.sh`) ; non publié sur AWS | — |
| Passerelle | 1884 → 1883, mot de passe | tests depuis cette machine (127.0.0.1 seulement) | — |

Les capteurs CoAP (places, capteur de distance) ne parlent pas MQTT : ils s'authentifient en DTLS 1.2 auprès du
serveur CoAPS (une clé par capteur, voir `coap-gateway/`), qui republie avec son propre certificat (`coap-gateway`).

## Ce que l'ACL interdit

- **Sur la passerelle**, `pattern write things/%u/...` : un objet ne publie que sous son propre nom. Une caméra
  compromise ne peut ni se faire passer pour la barrière, ni lire ses commandes.
- **Personne ne publie de commande**, sauf le backend (cloud, `things/+/cmd`). Les commandes arrivent sur la
  passerelle par le pont ; Node-RED, le serveur CoAPS et les objets ne peuvent pas en publier.
- Un abonnement interdit est accepté par Mosquitto mais **aucun message n'est livré** (contrôle à la livraison).

## Certificats

`bash infra/setup-dev.sh` crée **ce qui manque** dans `infra/certs/` (jamais commité) : la CA, les certificats
serveur des deux brokers, un certificat client par composant (`infra/certs/clients/<CN>.crt` et `.key`, usage
`clientAuth`) et, pour le backend Java, `truststore.jks` et `clients/cot-middleware.p12`. Il ne régénère jamais la CA :
`provision.sh` le relance à chaque mise à jour AWS pour ajouter les nouveaux certificats sans invalider ceux déjà
copiés sur une Raspberry Pi.

Ajouter un objet ou une passerelle : ajouter son nom à `CLIENT_NAMES` dans `infra/setup-dev.sh`, relancer le
script, copier `ca.crt`, `<CN>.crt` et `<CN>.key` sur l'appareil ; pour une passerelle d'un autre parking, copier
le bloc `user passerelle-parking-1` de [`acl`](acl).

## Tests réalisés

| Scénario | Résultat |
|---|---|
| Backend, pont, Node-RED, serveur CoAPS, simulateur | connectés, identité = CN (`u'cot-middleware'`, `u'passerelle-parking-1'`…) |
| Simulateur (mTLS) + capteurs CoAPS → backend | mesures en base |
| Commande d'ouverture : backend → cloud → pont → passerelle → barrière | exécutée, accusé reçu |
| 1882 ou 8883 sans certificat client (ancien mot de passe) | refusé à la poignée de main TLS |
| Certificat signé par une autre CA (CN=barriere) | refusé à la poignée de main TLS |
| `camera-entree` publie pour `barriere` ou publie une commande | `Not authorized` |
| `passerelle-nodered` ou `simulateur` publie une commande | `Not authorized` |
| `camera-entree` s'abonne aux commandes de la barrière | 0 message reçu (`barriere` : 1) |
