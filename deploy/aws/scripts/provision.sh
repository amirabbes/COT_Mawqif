#!/usr/bin/env bash
# Provisionnement idempotent du serveur. Lancé au premier démarrage (par bootstrap.sh) puis à chaque mise à jour
# (par update.sh). Lit la configuration dans SSM Parameter Store, écrit .env, met ClouDNS à jour, génère les
# certificats de test du broker MQTT, puis démarre toute la pile Docker Compose.
set -Eeuo pipefail

main() {
  # shellcheck disable=SC1091
  source /etc/mawqif/aws.conf
  export AWS_DEFAULT_REGION="$REGION" HOME=/root
  local app=/opt/mawqif
  mkdir -p /var/log/mawqif
  exec > >(tee -a /var/log/mawqif/provision.log) 2>&1
  cd "$app"

  status() { aws ssm put-parameter --name "$PREFIX/status" --type String --overwrite --value "$1" >/dev/null 2>&1 || true; }
  trap 'status "ECHEC du deploiement (ligne $LINENO). Voir /var/log/mawqif/provision.log (aws ssm start-session)"' ERR

  echo ">>> $(date -Is) provisionnement Mawqif"
  status "Lecture de la configuration"

  declare -A p
  while IFS=$'\t' read -r name value; do
    p["${name#"$PREFIX"/}"]="$value"
  done < <(aws ssm get-parameters-by-path --path "$PREFIX" --recursive --with-decryption \
             --query 'Parameters[].[Name,Value]' --output text)
  local key
  for key in domain acme_email public_ip mongo_password mqtt_password truststore_password jwt_secret \
             command_signing_key seed_admin_password seed_operator_password seed_driver_password cloudns_dynamic_url; do
    [ -n "${p[$key]:-}" ] || { echo "Parametre SSM manquant : $PREFIX/$key"; exit 1; }
  done
  local domain="${p[domain]}"

  # --- .env : lu par docker compose et par infra/setup-dev.sh (fichier ignoré par Git, droits 600) ---
  (
    umask 077
    cat > "$app/.env" <<ENV
COMPOSE_PROJECT_NAME=mawqif
MONGO_USER=mawqif
MONGO_PASSWORD=${p[mongo_password]}
MQTT_USER=mawqif
MQTT_PASSWORD=${p[mqtt_password]}
MQTT_GATEWAY_PASSWORD=${p[mqtt_gateway_password]:-}
TRUSTSTORE_PASSWORD=${p[truststore_password]}
IAM_JWT_SECRET=${p[jwt_secret]}
COMMAND_SIGNING_KEY=${p[command_signing_key]}
IAM_SEED_ADMIN_PASSWORD=${p[seed_admin_password]}
IAM_SEED_OPERATOR_PASSWORD=${p[seed_operator_password]}
IAM_SEED_DRIVER_PASSWORD=${p[seed_driver_password]}
WF_ENV=aws
CORS_ENABLED=false
DOMAIN=${domain}
ACME_EMAIL=${p[acme_email]}
HOSTS_API_URL=https://api.${domain}
HOSTS_IAM_URL=https://iam.${domain}
ENV
  )

  # --- ClouDNS : mise à jour immédiate puis toutes les 5 minutes (minuteur systemd) ---
  status "Mise a jour de ClouDNS"
  if ! bash "$app/deploy/aws/scripts/cloudns-update.sh"; then
    # L'IP du serveur est fixe (Elastic IP) : si l'enregistrement pointe déjà ici, une URL Dynamic DNS refusée ne doit pas bloquer le déploiement.
    if [ "$(getent ahostsv4 "$domain" 2>/dev/null | awk '{print $1; exit}')" = "${p[public_ip]}" ]; then
      echo "ATTENTION : mise a jour ClouDNS refusee (verifier cloudns_dynamic_url), mais $domain pointe deja vers ${p[public_ip]} : on continue."
    else
      status "ECHEC : ClouDNS refuse l'URL Dynamic DNS et $domain ne pointe pas vers ${p[public_ip]}. Corriger cloudns_dynamic_url (terraform apply)."
      exit 1
    fi
  fi
  install_units

  # Let's Encrypt échoue (et limite les nouvelles tentatives) si le domaine racine ou un sous-domaine ne pointe pas encore ici.
  status "Attente de la propagation DNS de $domain"
  local ok=0 sub ip
  for _ in $(seq 1 60); do
    ok=1
    for sub in "" www. admin. api. iam.; do
      ip="$(getent ahostsv4 "${sub}${domain}" 2>/dev/null | awk '{print $1; exit}' || true)"
      [ "$ip" = "${p[public_ip]}" ] || ok=0
    done
    [ "$ok" = 1 ] && break
    sleep 10
  done
  [ "$ok" = 1 ] || echo "ATTENTION : $domain (ou un de ses sous-domaines www/admin/api/iam) ne pointe pas encore vers ${p[public_ip]} ; Caddy reessaiera tout seul."

  # --- Certificats X.509 du broker MQTT (CA, serveurs, clients mTLS, truststore et keystore du backend) ---
  # setup-dev.sh ne crée que ce qui manque et ne régénère jamais la CA : relancé à chaque mise à jour, il ajoute
  # les nouveaux certificats (ex. clients mTLS) sans invalider ceux déjà distribués aux passerelles.
  status "Certificats MQTT (ajout de ceux qui manquent)"
  docker run --rm -v "$app:/work" -w /work maven:3.9-eclipse-temurin-25 \
    sh -c 'command -v openssl >/dev/null || { apt-get update -qq && apt-get install -y -qq openssl; }; bash infra/setup-dev.sh'

  # --- Propriétés des scripts .cli de l'enseignant pour l'environnement « aws » ---
  local wf="$app/infra/wildfly"
  printf 'default.path=/var/opt/wildfly/www/root\ndefault.aliases=www.%s\ndefault.domains=%s\n' "$domain" "$domain" > "$wf/default-host-aws.properties"
  printf 'host.path=/var/opt/wildfly/www/admin\nhost.aliases=admin.%s\nhost.key=admin\nhost.domains=%s\n' "$domain" "$domain" > "$wf/admin-host-aws.properties"
  printf 'api.name=api\napi.version=1.0\napi.aliases=api.%s\napi.context=app-context\napi.domains=%s\n' "$domain" "$domain" > "$wf/api-aws.properties"
  printf 'api.name=iam\napi.version=1.0\napi.aliases=iam.%s\napi.context=app-context\napi.domains=%s\n' "$domain" "$domain" > "$wf/iam-aws.properties"

  # WildFly mémorise le domaine (alias des hôtes virtuels, règles CORS) dans standalone.xml, conservé dans le volume
  # wildfly_conf et appliqué une seule fois. Si le domaine a changé, on supprime ce volume : les scripts .cli de
  # l'enseignant sont alors rejoués avec les nouveaux noms (les données MongoDB ne sont pas touchées).
  if docker volume inspect mawqif_wildfly_conf >/dev/null 2>&1 &&
    ! docker run --rm -v mawqif_wildfly_conf:/conf:ro alpine:3 grep -q "alias=\"www\.${domain}\"" /conf/standalone.xml; then
    status "Changement de domaine : reconfiguration de WildFly"
    echo ">>> Le domaine a change : WildFly est reconfigure pour $domain"
    docker compose -f docker-compose.yml -f docker-compose.hosts.yml -f docker-compose.aws.yml rm -sf wildfly wildfly-config
    docker volume rm mawqif_wildfly_conf
  fi

  install_buildx

  # --- Pile complète : compilation des WAR et des frontends, scripts .cli, WildFly, MongoDB, Mosquitto, Caddy ---
  status "Compilation et demarrage (5 a 10 minutes la premiere fois)"
  docker compose -f docker-compose.yml -f docker-compose.hosts.yml -f docker-compose.aws.yml up -d --remove-orphans

  # Caddyfile et mosquitto.conf sont des fichiers montés : « up » ne recrée pas le conteneur quand seul leur contenu
  # change après un git pull. Le redémarrage les relit (le backend se reconnecte tout seul au broker).
  docker compose -f docker-compose.yml -f docker-compose.hosts.yml -f docker-compose.aws.yml restart mosquitto caddy

  # --- Vérification de bout en bout : HTTPS valide sur les quatre sites ---
  status "Attente des sites en HTTPS (certificats Let's Encrypt)"
  local code all_ok=0 host
  for _ in $(seq 1 90); do
    all_ok=1
    for host in www admin api iam; do
      local path=/
      case "$host" in api | iam) path=/v1/health ;; esac
      code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "https://$host.$domain$path" || true)"
      [ "$code" = 200 ] || all_ok=0
    done
    [ "$all_ok" = 1 ] && break
    sleep 10
  done

  trap - ERR
  if [ "$all_ok" = 1 ]; then
    status "OK $(date -Is) : https://www.$domain https://admin.$domain"
    echo ">>> Deploiement termine : https://www.$domain"
  else
    status "ATTENTION $(date -Is) : un des sites ne repond pas encore en HTTPS. Voir /var/log/mawqif/provision.log et 'docker compose logs caddy wildfly'"
    echo ">>> Un des sites ne repond pas encore en HTTPS."
    exit 1
  fi
}

# Docker d'Amazon Linux fournit un buildx trop ancien pour « compose build » : on installe la version officielle.
install_buildx() {
  local min=0.17.0 version=v0.19.3 have arch dir=/usr/local/lib/docker/cli-plugins tmp file
  have="$(docker buildx version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)"
  if [ -n "$have" ] && [ "$(printf '%s\n%s\n' "$min" "$have" | sort -V | head -1)" = "$min" ]; then
    return 0
  fi
  case "$(uname -m)" in x86_64) arch=amd64 ;; aarch64) arch=arm64 ;; *) echo "Architecture non geree"; return 1 ;; esac
  file="buildx-$version.linux-$arch"
  tmp="$(mktemp -d)"
  echo ">>> Installation de buildx $version (version presente : ${have:-aucune})"
  curl -fsSL -o "$tmp/$file" "https://github.com/docker/buildx/releases/download/$version/$file"
  curl -fsSL -o "$tmp/checksums.txt" "https://github.com/docker/buildx/releases/download/$version/checksums.txt"
  (cd "$tmp" && grep -E "[ *]$file\$" checksums.txt | sha256sum -c -)
  install -D -m 755 "$tmp/$file" "$dir/docker-buildx"
  rm -rf "$tmp"
  docker buildx version
}

# Minuteur ClouDNS et redémarrage de WildFly après un reboot de la machine.
install_units() {
  # Nettoyage des anciennes unités DuckDNS si migration depuis une instance existante
  systemctl disable --now mawqif-duckdns.timer 2>/dev/null || true
  rm -f /etc/systemd/system/mawqif-duckdns.service /etc/systemd/system/mawqif-duckdns.timer

  cat > /etc/systemd/system/mawqif-cloudns.service <<'UNIT'
[Unit]
Description=Mawqif : met a jour ClouDNS
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/bin/bash /opt/mawqif/deploy/aws/scripts/cloudns-update.sh
UNIT
  cat > /etc/systemd/system/mawqif-cloudns.timer <<'UNIT'
[Unit]
Description=Mawqif : ClouDNS toutes les 5 minutes

[Timer]
OnBootSec=1min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT
  cat > /etc/systemd/system/mawqif-boot.service <<'UNIT'
[Unit]
Description=Mawqif : redemarre WildFly quand MongoDB est pret (apres un reboot)
After=docker.service network-online.target
Requires=docker.service

[Service]
Type=oneshot
ExecStart=/usr/bin/bash /opt/mawqif/deploy/aws/scripts/boot.sh

[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable --now mawqif-cloudns.timer
  systemctl enable mawqif-boot.service
}

main "$@"
