#!/usr/bin/env bash
# Met à jour l'enregistrement A racine sur ClouDNS (ex. mawqif.abrdns.com) vers l'IP fixe (Elastic IP) du serveur.
# Les sous-domaines (www, admin, api, iam) sont des CNAME pointant vers le domaine racine : ils suivent automatiquement.
# L'URL Dynamic DNS est lue dans AWS SSM Parameter Store à chaque appel : elle n'est jamais écrite sur le disque.
set -Eeuo pipefail

# shellcheck disable=SC1091
source /etc/mawqif/aws.conf
export AWS_DEFAULT_REGION="$REGION"

get() { aws ssm get-parameter --name "$PREFIX/$1" --with-decryption --query Parameter.Value --output text; }
domain="$(get domain)"
dynamic_url="$(get cloudns_dynamic_url)"
ip="$(get public_ip)"

case "$dynamic_url" in
  *"ip="*) target="$dynamic_url" ;;
  *"?"*)   target="${dynamic_url}&ip=${ip}" ;;
  *)       target="${dynamic_url}?ip=${ip}" ;;
esac

answer="$(curl -fsS --max-time 20 "$target" | tr -d '\r\n ')"
if [ "$answer" != "OK" ]; then
  echo "ClouDNS a repondu : $answer (verifier cloudns_dynamic_url dans SSM)" >&2
  exit 1
fi
echo "ClouDNS a jour : $domain -> $ip"
