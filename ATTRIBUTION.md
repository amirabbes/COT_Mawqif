# 📜 Déclaration d'Attribution et d'Intégrité Académique

### Module : Cloud of Things (COT) · Année 2026/2027 · SUP'COM

Ce document est un livrable obligatoire devant être complété et mis à jour à chaque sprint par l'équipe. Il vise à cartographier de manière transparente l'origine du code, des architectures et l'usage des outils d'assistance (IA, bibliothèques tiers, codes d'archive).

---

## 👥 1. Identification de l'Équipe

* **Projet (Nom) :** Mawqif
* **Équipe (Numéro) :** 1
* **Membres :**
    * Membre 1 (Prénom, Nom) : Amir Abbes
    * Membre 2 (Prénom, Nom) : Anas Aouini
    * Membre 3 (Prénom, Nom) : Mohamed Kanoun

---

## 🧠 2. Usage des Assistants de Génération (IA)

*Cochez l'option qui correspond à votre réalité et détaillez le périmètre.*

* [] **Option A :** Aucun outil de génération de code par IA n'a été utilisé.
* [] **Option B :** Utilisation modérée (Aide au débogage, génération de fonctions isolées, documentation, génération de snippets, aide à la structure du projet).
* [x] **Option C :** Utilisation intensive (Génération de structures de dossiers, squelettes d'API complets, scripts de déploiement).

### 📝 Journal des invites (Prompts) notables et composants générés par IA :

| Composant / Module | Outil utilisé (ChatGPT/Claude/Copilot...) | Description du prompt ou du rôle confié à l'IA |
| :--- | :--- | :--- |
| Documentation et cadrage du projet | GitHub Copilot / IA assistante | Aide à la structuration du README, clarifie les composants du système, reformulation des objectifs du projet et préparation des livrables. |
| Analyse de la structure du dépôt et de l'architecture | GitHub Copilot / IA assistante | Aide à l'organisation du dépôt, identification des modules backend/frontend/infrastructure, et aide à la documentation technique. |
| Débogage et validation des scripts / config | GitHub Copilot / IA assistante | Assistance sur les erreurs de configuration, scripts Docker, scripts de test, aide à la correction de petits bugs. |
| Diagnostic TLS / HSTS / DNS CAA | Claude (Claude Code) | Analyse des résultats SSL Labs des domaines `www` et `admin` : vérification de l'en-tête HSTS envoyé par Caddy, explication de l'absence de CAA (non supporté par DuckDNS). |
| Refonte de l'interface des deux PWA (automobiliste et exploitant) | Claude (Claude Code) | Génération du système de styles (`index.css`), des icônes, de la mise en forme des dates et de la refonte des écrans (tableau de bord, alertes, objets, réservations, journal, connexion, comptes). |
| Plan du parking en temps réel (`ParkingLot.tsx`) | Claude (Claude Code) | Plan vu du dessus : places, voitures animées, places réservées, barrière animée selon son état ; affichage des plaques côté exploitant uniquement. |
| Notifications, fil d'activité et courbe d'occupation | Claude (Claude Code) | `toast.ts` / `Toasts.tsx` (notifications), `LiveFeed.tsx` (traduction des messages WebSocket en phrases), `OccupancyChart.tsx` (courbe SVG du taux d'occupation), `useSlots.ts`, bandeau hors ligne et lien d'itinéraire. |
| Simulateur : réponse aux commandes de barrière | Claude (Claude Code) | Ajout dans `simulator.py` de la vérification de la signature HMAC-SHA256 et de l'expiration des commandes, puis envoi de l'accusé (`ack`) et des états ouverte/fermée de la barrière. |
| Décision d'accès automatique et sortie | Claude (Claude Code) | `AccessRules`, `AccessManager`, `BlacklistManager`, entités `Visit` et `BlacklistEntry`, routes `/visits` et `/blacklist`, tests JUnit `AccessRulesTest`, calcul de la durée et du montant à la sortie, mise à jour du contrat OpenAPI et du fil d'activité de la PWA exploitant. |
| KPI et prévision d'occupation | Claude (Claude Code) | `Kpis`, `OccupancyForecast`, `StatsManager`, routes `/parkings/{id}/stats` et `/parkings/{id}/forecast`, tests JUnit `KpisTest` et `OccupancyForecastTest`, panneau « Indicateurs » et graphique `ForecastChart.tsx` de la PWA exploitant. |
| Onglet Passages et carte des parkings | Claude (Claude Code) | `Access.tsx` (journal des passages, liste noire) dans la PWA exploitant ; `ParkingMap.tsx` (carte Leaflet / OpenStreetMap), `geo.ts` (distance, tri par proximité) dans la PWA automobiliste ; position de `parking-1` dans `DevSeed`. |
| Assistant IA (RAG, LangGraph, Ollama/Claude) | Claude (Claude Code) | Service `assistant/` : règlement `knowledge/reglement.md` rédigé à partir des règles du backend (avec mots-clés de recherche), index BM25, choix du modèle (Ollama local gratuit, Claude, ou sans modèle) avec repli automatique, réglages pour `llama3.2:3b`, graphe LangGraph (recherche, places en direct, réponse), vérification des JWT de l'IAM, limite de débit, traces Langfuse facultatives, tests pytest, Dockerfile, service Docker Compose, job CI ; panneau `Assistant.tsx` de la PWA automobiliste. |
| Fiabilité de l'assistant et évaluation | Claude (Claude Code) | `tarif.py` (prix calculés par le code), diagnostic « barrière fermée », réponses fixes (salutations), contrôles des réponses du modèle (`guards.py`), FAQ `knowledge/faq.md` vérifiée sur le code du backend, jeu d'évaluation `eval/cas.json` (41 questions) et script `eval/evaluer.py`. |
| Agent IA : explication des incidents et rapports | Claude (Claude Code) | `explain.py` (explication d'une notification ou d'une alerte, actions à suivre écrites par le code), `report.py` (rapport d'exploitation : chiffres du backend, synthèse rédigée par le modèle et contrôlée), `mawqif_api.py` (lecture de l'API avec le jeton de l'utilisateur), routes `/v1/explain` et `/v1/report`, prompts versionnés `assistant/prompts/` avec test d'empreinte ; boutons « Expliquer » et « Rapport IA » dans les PWA. |
| LLMOps avec Langfuse | Claude (Claude Code) | Profil Docker Compose `llmops` (Langfuse auto-hébergé, adapté du fichier officiel : voir section 3), une trace par requête, rattachement des générations à la version du prompt, scores des contrôles et de l'évaluation, script `scripts/publier_prompts.py`. |
| Preuve de mauvais stationnement et notifications | Claude (Claude Code) | Backend : entités `Evidence` et `Notification`, `EvidenceRules` (vérification PNG/JPEG, taille, SHA-256) et test JUnit, `NotificationManager`, routes `/alerts/{id}/evidence` et `/notifications` ; simulateur : image PNG générée (`snapshot.py`) jointe à l'alerte ; contrat MQTT et OpenAPI ; cloche et panneau `Notifications.tsx` (PWA automobiliste), photo et empreinte dans l'onglet Alertes (PWA exploitant). |
| Passerelle Node-RED (règles en périphérie) | Claude (Claude Code) | `infra/nodered/` : flux générés par `generer_flux.py` (occupation locale, parking complet, barrière bloquée, messages hors contrat, statut par Last Will), `settings.js` (identifiants MQTT lus dans l'environnement), service Docker Compose, option `--passerelle nodered` du simulateur. |
| Thing Descriptions W3C | Claude (Claude Code) | `ThingDescriptions` (une Thing Description TD 1.1 en JSON-LD par objet : propriétés, événements avec formulaires MQTT, action « ouvrir » de la barrière vers le backend), routes `GET /things/{id}/td` et `GET /things/descriptions`, configuration `wot.mqtt.href` / `wot.api.base`, tests JUnit `ThingDescriptionsTest`, bouton « Thing Description » de l'onglet Objets (PWA exploitant), contrat OpenAPI ; validation des 15 TD avec le schéma JSON officiel W3C TD 1.1. |
| Diagnostic du déploiement et procédures | Claude (Claude Code) | Analyse d'un site en ligne « injoignable » (certificat intercepté par un pare-feu Fortinet, catégorie « Dynamic DNS »), du refus de connexion en production (mots de passe aléatoires générés par Terraform), du push refusé (droit `workflow` du jeton GitHub) ; procédure de mise à jour sans Terraform (console AWS, `aws login`) ajoutée aux README. |
| Passerelle CoAPS (CoAP / DTLS 1.2) | Claude (Claude Code) | `coap-gateway/` : serveur CoAP sur DTLS 1.2 (une clé par capteur dérivée d'un secret, contrôle de l'identité et des messages, republication sur MQTT, détection des capteurs muets), tests pytest, image Docker, job CI ; capteurs CoAP du simulateur ; formulaires CoAP des Thing Descriptions. |
| File d'attente hors ligne | Claude (Claude Code) | `infra/mosquitto-passerelle/` : broker de la passerelle, pont MQTT persistant vers le cloud, état de la liaison (`bridges/<parking>/state`) et alerte de coupure côté backend ; tests de coupure et de redémarrage. |
| mTLS X.509 et droits par identité | Claude (Claude Code) | `infra/setup-dev.sh` (certificats client par objet et par service), écouteurs TLS avec certificat obligatoire et ACL des deux brokers, certificat client du backend (`MqttManager`), de Node-RED, du simulateur et de la passerelle CoAPS ; tests de refus. |
| Vision : lecture des plaques tunisiennes et flux annoté | Claude (Claude Code) | `vision/` : détection, lecture, suivi et vote sur plusieurs images, publication MQTT, flux MJPEG, tests pytest, image Docker, job CI ; panneau `CameraFeed.tsx` (PWA exploitant). Réentraînement du modèle OCR et scripts (`vision/entrainement/`). **Le texte des plaques (`etiquettes.csv`, 709 images) a été lu et saisi par l'IA à partir des photos**, pas par l'équipe. |
| Correctif d'affichage de la PWA exploitant | Claude (Claude Code) | Page Passages et fil d'activité qui plantaient quand l'API n'envoie pas un champ vide (montant d'une voiture encore à l'intérieur). |
| Documentation de l'avancement | Claude (Claude Code) | Mise à jour du README (tableau d'avancement, écarts justifiés au cahier des charges : modèle local au lieu d'une API LLM externe, Langfuse auto-hébergé), des README de l'assistant et de Node-RED, et de ce fichier. |
| Installation et exécution locale avec Docker | Claude (Claude Code) | Mise en place de Docker Desktop, génération des secrets `.env` et des certificats locaux, démarrage de la pile en mode virtual hosts (`*.mawqif.local`) et tests de bout en bout. |
| Explications du déploiement et préparation de la démo | Claude (Claude Code) | Explication de la chaîne Terraform → provision → Docker/WildFly/Caddy, du pipeline CI/CD et de SSM ; schéma du déploiement ; scénario de démonstration. |
| Migration DNS DuckDNS → ClouDNS  | Claude | Remplacement de `duckdns-update.sh` par `cloudns-update.sh` (URL Dynamic DNS lue dans SSM), variables Terraform `domain` et `cloudns_dynamic_url` avec validation, minuteur systemd `mawqif-cloudns`, vérification DNS du domaine racine et des sous-domaines `www`/`admin`/`api`/`iam`. |
| Renommage `backend/` → `middleware/` | Claude | Déplacement des modules Maven `core`, `iam` et `api`, mise à jour des chemins dans la CI, `.gitignore`, Docker Compose, scripts AWS, README et ARCHITECTURE ; port MongoDB publié sur 27018. |
| Tests du pipeline backend  | Claude | `tests/pipeline.http` (REST Client : santé, connexion JWT des trois rôles, parkings/ETag, réservations, objets, commande signée de barrière et refus RBAC, alertes), `tests/mongodb-playground.mongodb.js` (état des collections), `scripts/demo-mqtt-pipeline.sh` (publication MQTT de bout en bout via le conteneur Mosquitto). |
| Correctif changement de domaine sur AWS | Claude | Dans `provision.sh` : échec ClouDNS non bloquant si le domaine pointe déjà vers l'Elastic IP, et reconfiguration automatique de WildFly (suppression du volume `wildfly_conf`, scripts `.cli` rejoués) quand le domaine change ; correction de la détection du swap dans `bootstrap.sh`. |
| Audit sécurité, interface et optimisation du code | Opencode DeepSeek V4.1 Flash 1214 | Revue du backend (limitation des tentatives de connexion dans l'IAM, corps JSON invalides renvoyés en 400, notifications cohérentes quand l'IAM est désactivée), de l'assistant (purge mémoire de la limitation de débit) et des deux PWA (styles, tailles, responsive, carte en mode sombre) ; simplification des dépôts MongoDB (conversions date/heure mutualisées), sans changement de fonctionnalités. |




---

## 📚 3. Emprunts, Squelettes de Cours & Plagiat

*Précisez si vous avez utilisé une base de code préexistante.*

*   **Code de départ enseignant / squelette du cours :**
    *   [x] Oui (indiquer quels modules : scripts WildFly `infra/wildfly/cli/*.cli` (`default-host.cli`, `add-host.cli`, `add-api.cli`), fournis par l'enseignant et utilisés sans modification pour le mode « WildFly sert tout »)
    *   [ ] Non
*   **Réutilisation d'anciens projets (Années précédentes / GitHub externes) :**
    *   [ ] Oui (Lien du dépôt d'origine : `https://github.com...`)
    *   [x] Non
    *   *Si Oui, listez les fichiers ou concepts importés directement :* .........
*   **Configurations de logiciels tiers :**
    *   Services Langfuse du `docker-compose.yml` (profil `llmops`) : adaptés du fichier `docker-compose.yml` officiel du dépôt `https://github.com/langfuse/langfuse` (licence MIT), réduit (sans passerelle IA, services internes non exposés) et renommé pour Mawqif.
*   **Modèles et données tiers (vision) :**
    *   Détecteur de plaques YOLOv9 : modèle pré-entraîné de `open-image-models` (`https://github.com/ankandrew/open-image-models`, licence MIT), utilisé sans modification.
    *   Lecture des plaques : modèle pré-entraîné `cct-s-v1-global` de `fast-plate-ocr` (`https://github.com/ankandrew/fast-plate-ocr`, licence MIT), **réentraîné** pour les plaques tunisiennes (`vision/models/plaques-tn.onnx`).
    *   Photos d'entraînement et de test : jeu « Tunisian Licensed Plates » (`https://www.kaggle.com/datasets/achrafkhazri/labeled-licence-plates-dataset`), licence ODbL 1.0 (`https://opendatacommons.org/licenses/odbl/1-0/`). Les photos ne sont pas dans le dépôt. `vision/entrainement/etiquettes.csv` est une base dérivée, diffusée sous ODbL 1.0 ; le modèle `plaques-tn.onnx` est produit à partir de cette base.
*   **Bibliothèques CoAP / DTLS (installées, non copiées dans le dépôt) :**
    *   `aiocoap` (licences MIT et BSD-3-Clause), `DTLSSocket` / tinydtls (EPL-1.0).

---

## 🛠️ 4. Répartition Réelle de l'Écriture du Code

*Indiquez la provenance réelle (en %) des lignes de code actuellement sur votre branche principale.*

| Module / Composant | % Écrit à la main par l'équipe | % Généré par IA | % Emprunté / Réutilisé |
| :--- | ---: | ---: | ---: |
| **Passerelle IoT / Node-RED / Edge** | 15 % | 85 % | 0 % |
| **Backend / API REST / Middleware** | 15 % | 85 % | 0 % |
| **Sécurité (IAM / Keycloak / mTLS)** | 15 % | 85 % | 0 % |
| **Frontend / PWA** | 10 % | 90 % | 0 % |
| **Scripts d'Infra / Déploiement** | 15 % | 85 % | 0 % |
| **Simulateur / Données / Scénarios** | 10 % | 90 % | 0 % |
| **Agent IA / LLMOps** | 10 % | 90 % | 0 % |
| **Vision / lecture de plaques** | 20 % | 80 % | 0 % |


---

## ✍️ 5. Engagement sur l'Honneur

En validant ce fichier sur notre dépôt GitHub, nous certifions sur l'honneur que les déclarations ci-dessus sont exactes, sincères et reflètent fidèlement notre processus de développement. Nous sommes conscients que la falsification de ce document ou la non-maîtrise technique du code déclaré comme "écrit par l'équipe" lors des soutenances entraînera une pénalité immédiate et sévère sur la note globale.

*   [x] **Lu et approuvé par l'ensemble des membres de l'équipe.**
*   **Date de dernière mise à jour :** 25 / 12 / 2026 

---

### Signatures / validation
* Amir Abbes 
* Anas Aouini 
* Mohamed Kanoun 
