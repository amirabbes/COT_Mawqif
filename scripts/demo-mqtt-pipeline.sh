#!/usr/bin/env bash
# ============================================================================
# Mawqif — Simulateur rapide du pipeline MQTT -> WildFly -> MongoDB -> WebSocket
# ============================================================================
# Exécute mosquitto_pub directement DANS le conteneur mawqif-mosquitto :
# aucune installation locale de mosquitto-clients ou Python n'est nécessaire.
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -f "$ROOT_DIR/.env" ]; then
  # shellcheck disable=SC1091
  set -a
  source <(tr -d '\r' < "$ROOT_DIR/.env")
  set +a
fi

MQTT_USER="${MQTT_USER:-mawqif}"
MQTT_PASSWORD="${MQTT_PASSWORD:-changez_moi_aussi}"
PARKING_ID="${1:-parking-1}"
PLATE="${2:-123 TUN 4567}"
NOW="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

pub() {
  local topic="$1"
  local payload="$2"
  local retain_flag="${3:-}"
  echo "  -> [$topic] $payload"
  if [ "$retain_flag" = "-r" ]; then
    docker exec mawqif-mosquitto mosquitto_pub -h localhost -p 1883 \
      -u "$MQTT_USER" -P "$MQTT_PASSWORD" -q 1 -r -t "$topic" -m "$payload"
  else
    docker exec mawqif-mosquitto mosquitto_pub -h localhost -p 1883 \
      -u "$MQTT_USER" -P "$MQTT_PASSWORD" -q 1 -t "$topic" -m "$payload"
  fi
}

echo "=== 1/4 Mise en ligne des objets IoT (status, retained) ==="
pub "things/camera-entree/status" '{"state":"online"}' -r
pub "things/barriere/status" '{"state":"online"}' -r
pub "things/place-01/status" '{"state":"online"}' -r
sleep 1

echo ""
echo "=== 2/4 Entrée véhicule détectée par la caméra (datum: vehicle_entered) ==="
pub "things/camera-entree/datum" \
  "{\"event\":\"vehicle_entered\",\"parking\":\"${PARKING_ID}\",\"plate\":\"${PLATE}\",\"ts\":\"${NOW}\"}"
sleep 1

echo ""
echo "=== 3/4 Occupation de la place 1 + état barrière (datum: slot_state & barrier_state) ==="
pub "things/place-01/datum" \
  "{\"event\":\"slot_state\",\"parking\":\"${PARKING_ID}\",\"slot\":1,\"state\":\"occupied\",\"plate\":\"${PLATE}\",\"ts\":\"${NOW}\"}"
pub "things/barriere/datum" \
  "{\"event\":\"barrier_state\",\"parking\":\"${PARKING_ID}\",\"state\":\"open\",\"ts\":\"${NOW}\"}"
sleep 1

echo ""
echo "=== 4/4 Publication d'une alerte IoT (alerts/${PARKING_ID}/wrong_parking) ==="
pub "alerts/${PARKING_ID}/wrong_parking" \
  "{\"parking\":\"${PARKING_ID}\",\"slot\":1,\"plate\":\"${PLATE}\",\"message\":\"Test pipeline MQTT -> WildFly -> MongoDB\",\"ts\":\"${NOW}\"}"

echo ""
echo "Termine ! Verifiez maintenant :"
echo "  1. MongoDB Explorer dans VS Code (base cot_db : things, data, slots, alerts)"
echo "  2. tests/pipeline.http (etapes 5 et 7)"
