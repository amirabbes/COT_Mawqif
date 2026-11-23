#!/usr/bin/env bash
# Associe <sous-domaine>.duckdns.org (et tous ses sous-domaines www, admin, api, iam) à l'IP fixe du serveur.
# Le jeton est lu dans SSM à chaque appel : il n'est jamais écrit sur le disque.
set -Eeuo pipefail

# shellcheck disable=SC1091
source /etc/mawqif/aws.conf
export AWS_DEFAULT_REGION="$REGION"

get() { aws ssm get-parameter --name "$PREFIX/$1" --with-decryption --query Parameter.Value --output text; }
domain="$(get domain)"
token="$(get duckdns_token)"
ip="$(get public_ip)"

answer="$(curl -fsS --max-time 20 "https://www.duckdns.org/update?domains=${domain%.duckdns.org}&token=$token&ip=$ip")"
if [ "$answer" != "OK" ]; then
  echo "DuckDNS a repondu : $answer (verifier duckdns_subdomain et duckdns_token)" >&2
  exit 1
fi
echo "DuckDNS a jour : $domain -> $ip"
