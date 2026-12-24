#!/usr/bin/env bash
# Certificats X.509 de Mawqif (TLS 1.3 et mTLS). À lancer depuis la racine du dépôt :  bash infra/setup-dev.sh
#
# Crée seulement ce qui MANQUE (relançable sans risque ; provision.sh le relance à chaque mise à jour AWS) :
#   - une autorité de certification de test (CA) : jamais régénérée si elle existe (sinon tous les certificats
#     déjà distribués, par exemple sur une Raspberry Pi, deviendraient invalides) ;
#   - le certificat serveur du broker du cloud (mosquitto) et celui du broker de la passerelle (mosquitto-passerelle) ;
#   - un certificat CLIENT par composant (mTLS) : son nom (CN) est son identité pour le broker, qui applique les
#     droits de infra/mosquitto/acl et infra/mosquitto-passerelle/acl ;
#   - truststore.jks (CA) et clients/cot-middleware.p12 (certificat client) pour le backend Java.
# Pour tout régénérer : supprimer infra/certs/ puis relancer.
# Outils nécessaires : openssl, keytool (livré avec Java).

set -euo pipefail

# Windows (Git Bash) : empêche la transformation automatique des chemins
# (sinon "/CN=..." et "/work" sont modifiés et openssl / docker échouent).
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "Erreur : le fichier .env n'existe pas. Faites d'abord :  cp .env.example .env" >&2
  exit 1
fi
set -a; source .env; set +a

CERTS=infra/certs
CLIENTS="$CERTS/clients"
mkdir -p "$CLIENTS"
DAYS=825

# Composants qui se connectent aux brokers (un certificat client chacun) :
#   cot-middleware        backend (broker du cloud)
#   passerelle-parking-1  pont de la passerelle vers le cloud (un par parking : passerelle-<parking>)
#   passerelle-nodered    Node-RED (broker de la passerelle)
#   coap-gateway          serveur CoAPS (broker de la passerelle)
#   simulateur            simulateur : joue tous les objets à la fois
#   camera-entree, camera-interieure, barriere : vrais objets (Raspberry Pi), un certificat par objet
CLIENT_NAMES="cot-middleware passerelle-${PASSERELLE_PARKING:-parking-1} passerelle-nodered coap-gateway simulateur camera-entree camera-interieure barriere"

new_key() { openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$1" 2>/dev/null; }

# sign <fichier sans extension> <CN> <extensions openssl>
sign() {
  new_key "$1.key"
  openssl req -new -key "$1.key" -subj "/CN=$2" -out "$1.csr"
  printf "%b\n" "$3" > "$1.ext"
  openssl x509 -req -in "$1.csr" -CA "$CERTS/ca.crt" -CAkey "$CERTS/ca.key" -CAcreateserial \
    -out "$1.crt" -days "$DAYS" -sha256 -extfile "$1.ext" 2>/dev/null
  rm -f "$1.csr" "$1.ext"
}

created=0
if [ ! -f "$CERTS/ca.crt" ] || [ ! -f "$CERTS/ca.key" ]; then
  echo "- Autorité de certification (CA) de test"
  new_key "$CERTS/ca.key"
  openssl req -x509 -new -key "$CERTS/ca.key" -sha256 -days "$DAYS" -subj "/CN=Mawqif Dev CA" -out "$CERTS/ca.crt"
  created=1
fi

SERVER_EXT="basicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=serverAuth"
if [ ! -f "$CERTS/server.crt" ]; then
  echo "- Certificat du broker du cloud (mosquitto, localhost)"
  sign "$CERTS/server" mosquitto "$SERVER_EXT\nsubjectAltName=DNS:mosquitto,DNS:localhost,IP:127.0.0.1"
  created=1
fi
if [ ! -f "$CERTS/passerelle-server.crt" ]; then
  echo "- Certificat du broker de la passerelle (mosquitto-passerelle, localhost)"
  sign "$CERTS/passerelle-server" mosquitto-passerelle \
    "$SERVER_EXT\nsubjectAltName=DNS:mosquitto-passerelle,DNS:localhost,IP:127.0.0.1"
  created=1
fi

CLIENT_EXT="basicConstraints=CA:FALSE\nkeyUsage=digitalSignature\nextendedKeyUsage=clientAuth"
for name in $CLIENT_NAMES; do
  if [ ! -f "$CLIENTS/$name.crt" ]; then
    echo "- Certificat client : $name"
    sign "$CLIENTS/$name" "$name" "$CLIENT_EXT"
    created=1
  fi
done

if [ ! -f "$CERTS/truststore.jks" ]; then
  echo "- Truststore Java (truststore.jks)"
  keytool -importcert -noprompt -alias mawqif-ca -file "$CERTS/ca.crt" \
    -keystore "$CERTS/truststore.jks" -storetype JKS -storepass "$TRUSTSTORE_PASSWORD" >/dev/null
  created=1
fi
if [ ! -f "$CLIENTS/cot-middleware.p12" ]; then
  echo "- Keystore Java du backend (clients/cot-middleware.p12)"
  openssl pkcs12 -export -name cot-middleware -inkey "$CLIENTS/cot-middleware.key" -in "$CLIENTS/cot-middleware.crt" \
    -certfile "$CERTS/ca.crt" -out "$CLIENTS/cot-middleware.p12" -passout "pass:$TRUSTSTORE_PASSWORD"
  created=1
fi

# Les conteneurs lisent ces fichiers avec un autre utilisateur : on autorise la lecture (développement et serveur
# de démonstration). La clé de la CA reste privée : elle ne sert qu'ici.
chmod 644 "$CERTS"/*.crt "$CERTS"/server.key "$CERTS"/passerelle-server.key "$CERTS"/truststore.jks "$CLIENTS"/*
chmod 600 "$CERTS/ca.key"

echo
if [ "$created" = 1 ]; then echo "Certificats prêts dans $CERTS (voir infra/certs/clients/ pour les certificats clients)."
else echo "Rien à faire : tous les certificats existent déjà dans $CERTS."; fi
