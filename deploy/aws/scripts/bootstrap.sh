# shellcheck shell=bash
# Corps du script user_data (Terraform y ajoute en tête REGION, SSM_PREFIX, DATA_VOLUME_ID, COMPOSE_URL).
# Il ne fait que préparer la machine (disque, Docker, clone du dépôt) puis passe la main à
# deploy/aws/scripts/provision.sh, qui vit dans le dépôt : toute la logique évolue donc avec un simple git push.
set -Eeuo pipefail

mkdir -p /var/log/mawqif /etc/mawqif
exec > >(tee -a /var/log/mawqif/bootstrap.log) 2>&1
export AWS_DEFAULT_REGION="$REGION" HOME=/root

status() { aws ssm put-parameter --name "$SSM_PREFIX/status" --type String --overwrite --value "$1" >/dev/null 2>&1 || true; }
trap 'status "ECHEC du demarrage (ligne $LINENO). Voir /var/log/mawqif/bootstrap.log (aws ssm start-session)"' ERR

echo ">>> $(date -Is) bootstrap Mawqif"
status "Installation de Docker et de Git en cours"

dnf install -y docker git

# --- Disque de données : formaté une seule fois, réutilisé si l'instance est recréée ---
device="/dev/disk/by-id/nvme-Amazon_Elastic_Block_Store_$(echo "$DATA_VOLUME_ID" | tr -d '-')"
for _ in $(seq 1 90); do
  [ -e "$device" ] && break
  sleep 5
done
[ -e "$device" ] || { echo "Disque de donnees introuvable : $device"; exit 1; }
blkid "$device" >/dev/null 2>&1 || mkfs.xfs -L mawqif-data "$device"
mkdir -p /data
grep -q ' /data ' /etc/fstab || echo 'LABEL=mawqif-data /data xfs defaults,nofail 0 2' >> /etc/fstab
mount -a

# --- Docker : tout (images, volumes MongoDB, certificats) sur le disque de données ---
mkdir -p /data/docker /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "data-root": "/data/docker",
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
JSON
systemctl enable --now docker

mkdir -p /usr/local/lib/docker/cli-plugins
curl -fsSL "$COMPOSE_URL" -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version

# --- Swap de 4 Go (instance de 2 Go) : les compilations Maven et npm sont gourmandes en mémoire ---
if ! swapon --show | grep -q '^/swapfile'; then
  dd if=/dev/zero of=/swapfile bs=1M count=4096 status=none
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
fi

# --- Dépôt ---
printf 'REGION=%s\nPREFIX=%s\n' "$REGION" "$SSM_PREFIX" > /etc/mawqif/aws.conf

param() { aws ssm get-parameter --name "$SSM_PREFIX/$1" --with-decryption --query Parameter.Value --output text; }
repo_url="$(param repo_url)"
branch="$(param repo_branch)"
token="$(param git_token 2>/dev/null || true)"

git config --global --add safe.directory /opt/mawqif
git_auth=()
if [ -n "$token" ]; then
  git_auth=(-c "http.extraHeader=Authorization: Basic $(printf 'x-access-token:%s' "$token" | base64 -w0)")
fi

status "Clonage du depot Git"
if [ ! -d /opt/mawqif/.git ]; then
  git "${git_auth[@]}" clone --depth 1 --branch "$branch" "$repo_url" /opt/mawqif
fi

trap - ERR
exec bash /opt/mawqif/deploy/aws/scripts/provision.sh
