#!/usr/bin/env bash
# Après un redémarrage de la machine, Docker relance tous les conteneurs en même temps : WildFly peut démarrer avant
# MongoDB. On attend donc que MongoDB soit prêt puis on redémarre WildFly (il redéploie les WAR de middleware/deployments).
set -uo pipefail

for _ in $(seq 1 60); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' mawqif-mongodb 2>/dev/null)" = healthy ] && break
  sleep 5
done
docker restart mawqif-wildfly
