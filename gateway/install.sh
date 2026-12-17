#!/usr/bin/env bash
# Installe la passerelle Mawqif sur la Raspberry Pi. Relançable sans risque (ne touche pas aux réglages existants).
#   sudo bash install.sh        (depuis le dossier qui contient ces fichiers)
set -euo pipefail

[ "$(id -u)" = 0 ] || { echo "A lancer avec sudo." >&2; exit 1; }
src="$(cd "$(dirname "$0")" && pwd)"
app=/opt/mawqif-gateway

install -d "$app"
install -m 644 "$src/mawqif_gateway.py" "$app/"
[ -d "$src/vendor" ] && cp -r "$src/vendor" "$app/"
# Le service tourne avec un utilisateur restreint : il doit pouvoir lire les fichiers copiés (ex. depuis Windows).
chmod -R a+rX "$app"

if ! python3 -c "import sys; sys.path.append('$app/vendor'); import paho.mqtt.client" 2>/dev/null; then
  apt-get update && apt-get install -y python3-paho-mqtt
fi

if [ ! -f /etc/mawqif-gateway.env ]; then
  install -m 600 "$src/gateway.env.example" /etc/mawqif-gateway.env
  echo ">>> Renseigner /etc/mawqif-gateway.env puis : systemctl restart mawqif-gateway"
fi

# Câble direct PC <-> Pi sans routeur : donner aussi une adresse IPv4 « link-local » aux connexions filaires.
nmcli -t -f UUID,TYPE connection show | grep ':802-3-ethernet$' | cut -d: -f1 | while read -r uuid; do
  # dhcp-timeout infinity : sans serveur DHCP, NetworkManager ne doit pas couper la liaison en boucle.
  nmcli connection modify "$uuid" ipv4.link-local enabled ipv4.dhcp-timeout infinity
done
for dev in $(nmcli -t -f DEVICE,TYPE device status | awk -F: '$2 == "ethernet" {print $1}'); do
  nmcli device reapply "$dev" || true
done

install -m 644 "$src/mawqif-gateway.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable mawqif-gateway
systemctl restart mawqif-gateway
echo ">>> Passerelle installee et lancee a chaque demarrage. Journal : journalctl -u mawqif-gateway -f"
