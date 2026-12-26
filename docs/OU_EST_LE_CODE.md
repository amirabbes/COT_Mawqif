# Où est le code de chaque fonctionnalité ?

Raccourcis utilisés dans ce document :

- `api/` = `middleware/api/src/main/java/tn/supcom/cot/api/`
- `iam/` = `middleware/iam/src/main/java/tn/supcom/cot/iam/`
- `core/` = `middleware/core/src/main/java/tn/supcom/cot/core/`
- `driver/` = `frontend/driver-app/src/`, `admin/` = `frontend/admin-app/src/`

Dans le backend, une fonctionnalité suit toujours le même chemin :
`boundaries/XResource` (route REST) → `controllers/managers/XManager` (règles) → `controllers/repositories/XRepository` (MongoDB) → `entities/X`.

## Entrée d'une voiture, étape par étape

| Étape | Code |
|---|---|
| 1. Image de la caméra | `gateway/camera.py`, `ouvrir()` et `surveiller()` |
| 2. Détection et lecture de la plaque | `vision/mawqif_vision/moteur.py` (modèle : `vision/models/plaques-tn.onnx`) |
| 3. Vote sur plusieurs images | `vision/mawqif_vision/suivi.py` |
| 4. Envoi MQTT `vehicle_entered` | `gateway/lien.py`, `publier()` |
| 5. Réception par le backend | `api/controllers/managers/MqttManager.java`, puis `ThingManager.java` |
| 6. Recherche de la réservation et décision | `api/controllers/managers/AccessManager.java` (données) et `AccessRules.java` (règles) |
| 7. Commande d'ouverture signée | `api/controllers/managers/CommandManager.java`, `CommandSigner.java` |
| 8. Vérification de la commande, servo GPIO18 | `gateway/barriere.py` |
| 9. Affichage en direct | `api/controllers/managers/WebSocketManager.java`, `admin/components/LiveFeed.tsx` |

## Raspberry Pi et objets

| Fonctionnalité | Code |
|---|---|
| Programme de la Pi (caméra, servo, connexions) | `gateway/` (`mawqif_gateway.py` est le point d'entrée) |
| Installation et réglages de la Pi | `gateway/install.sh`, `gateway/gateway.env.example`, `gateway/mawqif-gateway.service` |
| Objets en ligne / hors ligne | `gateway/lien.py` (Last Will) ; `api/controllers/managers/ThingManager.java` ; `admin/components/Things.tsx` |
| Thing Descriptions (Web of Things) | `api/controllers/managers/ThingDescriptions.java` |
| Simulateur d'objets | `simulator/simulator.py` ; photo de preuve : `simulator/snapshot.py` |
| Capteurs CoAP / DTLS | `coap-gateway/coap_gateway/server.py`, `rules.py` |
| Règles Node-RED | `infra/nodered/generer_flux.py`, qui génère `infra/nodered/flows/flows.json` |
| File d'attente hors ligne (pont MQTT) | `infra/mosquitto-passerelle/` |
| Vision sur une vidéo, sans Pi | `vision/mawqif_vision/__main__.py`, `publication.py` |
| Flux vidéo annoté | `vision/mawqif_vision/flux.py` ; `admin/components/CameraFeed.tsx` |
| Entraînement du modèle de plaques | `vision/entrainement/` |

## Backend

| Fonctionnalité | Code |
|---|---|
| Parkings, places, compteurs | `api/boundaries/ParkingResource.java`, `api/controllers/managers/ParkingManager.java` |
| Réservations | `api/boundaries/ReservationResource.java`, `api/controllers/managers/ReservationManager.java` |
| Réservation obligatoire ou non | réglage `mawqif.access.reservation-required` (`RESERVATION_REQUIRED` dans `.env`), lu par `AccessManager.java` |
| Passages, durée, montant | `api/boundaries/VisitResource.java`, `AccessManager.java` ; tarif : `AccessRules.fee()` |
| Ouverture manuelle de la barrière | `ParkingResource.java`, `CommandManager.java` |
| Liste noire | `BlacklistResource.java`, `BlacklistManager.java` |
| Alertes et photos de preuve | `AlertResource.java`, `AlertManager.java`, `EvidenceRules.java` |
| Notifications de l'automobiliste | `NotificationResource.java`, `NotificationManager.java` |
| Indicateurs et prévision | `StatsManager.java`, `Kpis.java`, `OccupancyForecast.java` |
| Temps réel (WebSocket) | `api/boundaries/LiveEndpoint.java`, `WebSocketManager.java` |
| Topics MQTT | `api/mqtt/Topics.java` |
| Formats JSON de l'API | `api/boundaries/Dtos.java` |
| Données de départ | `api/controllers/managers/DevSeed.java` |
| Réglages | `middleware/api/src/main/resources/META-INF/microprofile-config.properties` |

## Comptes et sécurité

| Fonctionnalité | Code |
|---|---|
| Connexion, inscription, jetons | `iam/boundaries/AuthResource.java`, `iam/controllers/managers/IamManager.java` |
| Gestion des comptes | `iam/boundaries/IdentityResource.java` ; `admin/components/Accounts.tsx` |
| Comptes de test | `iam/controllers/managers/IamSeed.java` |
| Protection des routes, JWT, rôles, mots de passe | `core/security/` (commun aux deux WAR) |
| CORS et format des erreurs | `core/boundaries/` (commun aux deux WAR) |
| Accès MongoDB commun | `core/controllers/repositories/AbstractMongoRepository.java` |
| Certificats mTLS et droits MQTT | `infra/setup-dev.sh`, `infra/mosquitto/` (`acl`, `acl_public`) |

Les classes `Address*`, `AbstractItemManager`, `AbstractCollectionManager` et `UUIDPKEntity` de `core/` viennent du modèle
de l'enseignant (`cot.zip`) : gardées pour rester compatibles, non utilisées par Mawqif.

## Application automobiliste (`frontend/driver-app`)

| Fonctionnalité | Code |
|---|---|
| Carte et liste des parkings | `driver/components/ParkingMap.tsx`, `ParkingCard.tsx`, `ParkingLot.tsx` ; `driver/hooks/useParkings.ts`, `useSlots.ts` |
| Réserver, annuler | `driver/components/ReservationForm.tsx` |
| Connexion, inscription | `driver/components/AuthPanel.tsx`, `driver/hooks/useSession.ts` |
| Notifications | `driver/components/Notifications.tsx` |
| Assistant | `driver/components/Assistant.tsx` |
| Appels REST et WebSocket | `driver/api/client.ts`, `driver/api/live.ts` |

## Console exploitant (`frontend/admin-app`)

| Fonctionnalité | Code |
|---|---|
| Tableau de bord, barrière | `admin/components/Dashboard.tsx`, `OccupancyChart.tsx` |
| Indicateurs, prévision, rapport IA | `admin/components/Insights.tsx`, `ForecastChart.tsx` |
| Passages, liste noire | `admin/components/Access.tsx` |
| Alertes | `admin/components/Alerts.tsx` |
| Réservations | `admin/components/Reservations.tsx` |
| Objets, journal | `admin/components/Things.tsx`, `EventLog.tsx` |
| Connexion | `admin/components/Login.tsx` |
| Données et temps réel | `admin/hooks/useAdminData.ts`, `admin/api/` |

## Assistant IA (`assistant/mawqif_assistant`)

| Fonctionnalité | Code |
|---|---|
| API de l'assistant | `app.py` |
| Réponse aux questions (LangGraph) | `graph.py` ; recherche dans le règlement : `knowledge.py` ; textes : `assistant/knowledge/` |
| Places en direct, tarif | `live.py`, `tarif.py` |
| Explication d'incident, rapport | `explain.py`, `report.py` |
| Prompts versionnés, traces Langfuse | `prompts.py`, `assistant/prompts/`, `tracing.py` |
| Évaluation | `assistant/eval/` |

## Lancement, déploiement, contrats, tests

| Sujet | Emplacement |
|---|---|
| Démarrage local | `docker-compose.yml` |
| WildFly sert les sites (scripts de l'enseignant) | `docker-compose.hosts.yml`, `infra/wildfly/` |
| Serveur AWS | `deploy/aws/` (`terraform/`, `scripts/`), `docker-compose.aws.yml` |
| Intégration continue | `.github/workflows/ci.yml` |
| Contrats REST, MQTT, WebSocket | `docs/contracts/` |
| Tests automatiques | `middleware/api/src/test/`, `gateway/tests/`, `vision/tests/`, `coap-gateway/tests/`, `assistant/tests/`, `simulator/check_contract.py` |
| Tests manuels | `tests/pipeline.http`, `tests/mongodb-playground.mongodb.js`, `scripts/demo-mqtt-pipeline.sh` |
