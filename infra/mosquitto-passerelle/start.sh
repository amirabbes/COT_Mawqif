#!/bin/sh
# Démarrage du broker de la passerelle : fichier de mots de passe et pont vers le cloud, écrits dans le conteneur
# (jamais dans le dépôt). Variables : MQTT_USER, MQTT_PASSWORD, CLOUD_MQTT_HOST, CLOUD_MQTT_PORT, PASSERELLE_PARKING.
# Le pont s'authentifie auprès du cloud par son certificat client (mTLS) : /mosquitto/certs/pont.crt et pont.key.
set -eu

rm -f /mosquitto/config/passwd
mosquitto_passwd -b -c /mosquitto/config/passwd "$MQTT_USER" "$MQTT_PASSWORD"
cp /mosquitto/acl.src /mosquitto/config/acl
chown mosquitto:mosquitto /mosquitto/config/passwd /mosquitto/config/acl
chmod 600 /mosquitto/config/passwd /mosquitto/config/acl

PARKING="${PASSERELLE_PARKING:-parking-1}"
mkdir -p /mosquitto/config/conf.d
cat > /mosquitto/config/conf.d/pont.conf <<CONF
connection cloud
address ${CLOUD_MQTT_HOST:-mosquitto}:${CLOUD_MQTT_PORT:-1882}
remote_clientid passerelle-${PARKING}
local_clientid pont-${PARKING}
bridge_protocol_version mqttv311
try_private true

# TLS 1.3 mutuel vers le cloud : certificat du broker vérifié (nom compris), et certificat client de la passerelle
# (CN=passerelle-<parking>, son identité pour l'ACL du cloud)
bridge_cafile /mosquitto/certs/ca.crt
bridge_certfile /mosquitto/certs/pont.crt
bridge_keyfile /mosquitto/certs/pont.key
bridge_tls_version tlsv1.3
bridge_insecure false

# File d'attente hors ligne : session gardée des deux côtés, messages QoS 1 conservés pendant la coupure
cleansession false
local_cleansession false
keepalive_interval 15
restart_timeout 2 30

# État de la liaison pour le backend : "1" à la connexion, "0" par Last Will si la liaison tombe
notifications true
notifications_local_only false
notification_topic bridges/${PARKING}/state

# Vers le cloud : observations des objets et alertes de la passerelle
topic things/+/status out 1
topic things/+/datum out 1
topic things/+/ack out 1
topic alerts/+/+ out 1
# Vers la passerelle : commandes de barrière (signées ; périmées après 10 s, donc refusées si elles arrivent en retard)
topic things/+/cmd in 1
CONF
chown -R mosquitto:mosquitto /mosquitto/config/conf.d
chmod 600 /mosquitto/config/conf.d/pont.conf

exec /docker-entrypoint.sh mosquitto -c /mosquitto/config/mosquitto.conf
