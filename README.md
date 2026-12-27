# Mawqif

Plateforme de stationnement intelligent pour le projet Cloud of Things (option AIM, SUP'COM, 2026/2027).
Encadrant : Dr. Ing. Mohamed-Bécha Kaâniche.
Équipe 1 : Amir Abbes, Anas Aouini, Mohamed Kanoun.

---

## Présentation

### Pourquoi ce projet

En Tunisie il y a de plus en plus de voitures et pas assez de places. Beaucoup de parkings gèrent l'entrée à la main et n'ont aucune donnée fiable sur leur occupation. Mawqif essaie de régler ça : lecture de plaque à l'entrée, barrière commandée automatiquement, suivi des places en temps réel, détection des voitures mal garées, et un assistant pour les automobilistes.

Une règle qu'on s'est fixée dès le départ : l'IA n'ouvre jamais la barrière. Elle explique et conseille, mais la décision et la commande passent uniquement par le backend.

Le cahier des charges est dans `docs/`.

### Ce que vise la plateforme (cahier des charges)

Côté exploitant (back-office) :
- plan d'occupation et flux vidéo annoté
- état de la barrière, compteur, ouverture manuelle
- KPI (occupation, durée moyenne, rotation, incidents, recettes) et prédiction à quelques heures
- alertes : parking complet, plaque refusée, mauvaise place, objet hors ligne, tentative d'accès non autorisée

Côté automobiliste (front-office) :
- parkings proches avec les places libres, itinéraire
- réservation et entrée sans ticket
- assistant qui répond à partir du règlement et des tarifs
- notification en cas d'incident sur son véhicule (mauvais stationnement avec photo, entrée refusée), expliquée par l'IA

Agent IA : il répond aux questions, explique les incidents, notifie les automobilistes et rédige les rapports de
l'administrateur, suivi avec Langfuse (LLMOps). Il ne prend aucune décision.

Les deux interfaces sont des PWA, installables et consultables hors connexion.

L'état réel de chaque point est donné dans [Avancement](#avancement-par-rapport-au-cahier-des-charges).

### Déroulement pour un véhicule

1. À l'entrée, la caméra détecte la voiture et la passerelle lit la plaque.
2. Le backend décide : places restantes, réservation, liste noire.
3. Si c'est accepté, il envoie une commande signée à la barrière. Sinon, il lève une alerte.
4. À l'intérieur, la caméra suit chaque véhicule et vérifie qu'il est bien dans sa place.
5. En cas de mauvais stationnement, une photo horodatée est enregistrée avec son empreinte SHA-256 ; l'exploitant est
   alerté, l'automobiliste qui a réservé avec cette plaque est notifié, et l'agent IA explique l'incident à chacun.
6. À la sortie, la plaque est relue et la durée calculée.

```mermaid
sequenceDiagram
    participant C as Caméra
    participant G as Passerelle (RPi)
    participant B as Backend
    participant BA as Barrière
    C->>G: image
    G->>G: détection + plaque
    G->>B: plaque détectée (MQTT)
    B->>B: règles d'accès
    alt autorisé
        B->>BA: ouverture (signée)
    else refusé
        B->>B: alerte plaque refusée
    end
```

---

## Avancement par rapport au cahier des charges

✅ fait · 🟡 partiel · ⏳ prévu · 🔄 remplacé par un autre choix (justifié ci-dessous)

### Fonctions

| Exigence | Statut | Réalisation |
|---|:---:|---|
| Plan d'occupation en temps réel | ✅ | `ParkingLot.tsx`, diffusion WebSocket |
| État de la barrière, compteur | ✅ | plan animé, compteur de places libres |
| Commande manuelle de la barrière | ✅ | REST → commande signée HMAC-SHA256 → MQTT → accusé ; rôle OPERATOR |
| Alertes : parking complet, plaque refusée, mauvaise place, objet hors ligne | ✅ | `AlertManager` ; « objet hors ligne » levée automatiquement (Last Will MQTT) |
| Alerte « tentative d'accès non autorisée » | ✅ | `unauthorized_access` : plaque sur liste noire ou déjà à l'intérieur (plaque clonée) |
| Décision d'accès automatique (capacité, réservation, liste noire) | ✅ | `AccessManager` + `AccessRules` (testées avec JUnit) : ouverture signée ou refus avec alerte ; onglet « Passages » (journal des passages, liste noire) |
| Sortie : relecture de plaque, calcul de la durée | ✅ | durée et montant (heure commencée, 15 min gratuites), ouverture de la barrière |
| Réservation | ✅ | création, consultation, annulation (automobiliste et exploitant) |
| Parkings avec places libres, itinéraire | ✅ | carte OpenStreetMap (Leaflet) avec places libres en direct, « Ma position » et tri par distance, lien d'itinéraire |
| Entrée sans ticket | ✅ | plaque reconnue → réservation consommée (dès 15 min avant le début) → ouverture |
| KPI : taux d'occupation | ✅ | courbe en direct `OccupancyChart.tsx`, historique horaire sur 24 h (`/parkings/{id}/forecast`) |
| KPI : durée moyenne, rotation, incidents, recettes | ✅ | `Kpis` (testé avec JUnit), `GET /parkings/{id}/stats` sur 24 h, 7 ou 30 jours, panneau « Indicateurs » |
| Prédiction de l'occupation | ✅ | `OccupancyForecast` : même heure les semaines ou jours précédents, mêlée à l'occupation actuelle, 4 h à l'avance |
| Flux vidéo annoté | ✅ | `vision/` : plaques encadrées, lecture en cours et dernier passage, en MJPEG ; panneau « Caméra d'entrée » de l'onglet Passages (`CameraFeed.tsx`). Testé avec une vidéo de démonstration, pas encore avec une vraie caméra |
| Preuve horodatée d'un mauvais stationnement | ✅ | photo PNG/JPEG jointe au message MQTT (signature et taille vérifiées), conservée avec son empreinte SHA-256 et l'heure de prise de vue ; visible par l'exploitant (onglet Alertes) et par l'automobiliste concerné |
| Alerte à l'automobiliste | ✅ | notification créée quand une alerte porte la plaque d'une de ses réservations, signalée en direct (cloche de la PWA), photo jointe ; `NotificationManager` |
| Journal d'audit | ✅ | commandes de barrière tracées, journal des événements, journal des passages (`/visits`) |
| 2 PWA installables, consultables hors connexion | ✅ | `vite-plugin-pwa`, bandeau hors connexion |

### Technologies et sécurité

| Exigence | Statut | Réalisation |
|---|:---:|---|
| Jakarta EE 11 sur WildFly, API REST, temps réel | ✅ | `middleware/` : `api-1.0.war`, `iam-1.0.war`, WebSocket |
| MongoDB | ✅ | |
| MQTT (Mosquitto) en TLS 1.3 | ✅ | `infra/mosquitto/` |
| Cloud IaaS | ✅ | AWS EC2, décrit en Terraform (`deploy/aws/`) |
| CI/CD GitHub Actions | ✅ | `.github/workflows/ci.yml` |
| HTTPS TLS 1.3 | ✅ | certificats Let's Encrypt |
| OAuth 2.0, jetons d'accès | ✅ | service IAM : JWT, refresh token, rôles et scopes |
| Keycloak / OIDC | 🔄 | remplacé par notre service IAM (voir ci-dessous) ; OIDC non implémenté |
| Nginx | 🔄 | remplacé par Caddy (voir ci-dessous) |
| Node-RED | ✅ | passerelle (`docker compose --profile gateway up -d`) : flux versionnés `infra/nodered/flows` ; règles en périphérie (occupation locale, parking complet, barrière bloquée, messages hors contrat), statut en ligne / hors ligne par Last Will ; n'envoie jamais de commande |
| Web of Things : Thing Descriptions W3C | ✅ | une TD 1.1 (JSON-LD) par objet : `GET /things/{id}/td` et annuaire `GET /things/descriptions` ; propriétés, événements (formulaires MQTT, vocabulaire `mqv`) et action « ouvrir » de la barrière (formulaire HTTP vers le backend, seul à commander) ; `ThingDescriptions` (testé avec JUnit), bouton « Thing Description » de l'onglet Objets. Indépendant du matériel : objet simulé et objet réel ont la même description |
| CoAP / DTLS 1.2 | ✅ | `coap-gateway/` : serveur CoAPS de la passerelle (Python, aiocoap, `docker compose --profile gateway`) ; places et capteur de distance en CoAP sur DTLS 1.2, une clé par capteur ; l'identité DTLS doit correspondre à l'URI ; messages contrôlés puis republiés sur MQTT ; objet muet déclaré hors ligne (remplace le Last Will) ; Observe et `/.well-known/core` ; formulaire CoAP dans les Thing Descriptions. Testé de bout en bout avec des capteurs simulés (voir [`coap-gateway/README.md`](coap-gateway/README.md)) |
| mTLS avec certificats X.509 | ✅ | un certificat client par objet et par service (`infra/setup-dev.sh`) sur les ports TLS des deux brokers ; le nom du certificat est l'identité, avec des droits par identité (ACL) : une caméra ne peut ni commander la barrière ni parler pour un autre objet. Testé en local, y compris les refus (voir [`infra/mosquitto/README.md`](infra/mosquitto/README.md)) |
| File d'attente hors ligne | ✅ | broker sur la passerelle (`infra/mosquitto-passerelle/`), relié au cloud par un pont MQTT : si la liaison est coupée, les messages sont gardés puis envoyés au retour, et une alerte signale la coupure (voir [`infra/mosquitto-passerelle/README.md`](infra/mosquitto-passerelle/README.md)) |
| Vision, lecture de plaque | ✅ | `vision/` : détection YOLOv9, lecture par un modèle réentraîné sur des plaques tunisiennes, vote sur plusieurs images, publication MQTT comme `camera-entree`. 93,5 % de plaques lues exactement (124 plaques jamais vues à l'entraînement), contre environ 50 % avec les modèles existants. Format standard « 123 TUN 4567 » seulement (voir [`vision/README.md`](vision/README.md)) |
| Raspberry Pi, caméras, capteurs, barrière (matériel) | 🟡 | code de la Raspberry Pi prêt : caméra d'entrée, lecture de plaque, servo de la barrière sur GPIO18, connexion aux brokers (voir [`gateway/README.md`](gateway/README.md)). Testé sur la vraie Raspberry Pi avec une vidéo de plaque (réservation acceptée, sinon refus) ; pas encore avec une plaque devant la vraie caméra ; places, capteur de distance et caméra intérieure sont encore simulés (`simulator/`) |
| Assistant IA (RAG, LangGraph) | ✅ | `assistant/` : règlement indexé (BM25), graphe LangGraph, modèle local gratuit (Ollama, `llama3.2:3b`) ou Claude, repli sans modèle ; lecture seule, compte connecté obligatoire. Répond aux questions (panneau « Assistant »), explique les incidents (bouton « Expliquer » des notifications et des alertes), rédige le rapport de l'administrateur (« Rapport IA » du panneau Indicateurs) ; chiffres et actions calculés par le code, texte du modèle contrôlé. **Testé en local** (voir « Agent IA : testé en local » ci-dessous) |
| LLMOps Langfuse | ✅ | Langfuse auto-hébergé (`docker compose --profile llmops up -d`) : une trace par question, explication ou rapport ; prompts versionnés (`assistant/prompts`, publiés par `scripts/publier_prompts.py`) ; scores des contrôles automatiques et de l'évaluation (`eval/evaluer.py`, 41/41) |

### Choix différents du cahier des charges

- **Service IAM maison au lieu de Keycloak** : un WAR léger (`iam-1.0.war`) déployé sur le même WildFly, qui émet des JWT
  vérifiés par l'API. Il consomme beaucoup moins de mémoire que Keycloak sur un petit serveur.
- **Caddy au lieu de Nginx** : Caddy obtient et renouvelle seul les certificats Let's Encrypt, sans script supplémentaire.
- **Modèle de langage local par défaut au lieu d'un « fournisseur LLM, API externe »** (diagramme de déploiement,
  figure 4.1). L'agent IA utilise par défaut `llama3.2:3b` servi par Ollama sur la machine, et Claude (API
  Anthropic) reste disponible en changeant une seule variable (`ASSISTANT_PROVIDER=anthropic` et une clé d'API
  dans `.env`). Raisons :
  - **coût** : le cahier des charges demande des réponses « peu coûteuses » ; une API externe est facturée à
    l'usage, alors que le modèle local est gratuit, sans limite de développement, de tests ni de démonstrations ;
  - **confidentialité** : les questions, les plaques et les incidents ne quittent pas la machine ;
  - **fiabilité indépendante du modèle** : les prix, les causes de refus, les chiffres des rapports et les
    actions à suivre sont calculés par le code ; le modèle ne fait que rédiger, et tout texte contenant un
    chiffre absent des faits est remplacé (score suivi dans Langfuse). Un petit modèle suffit donc
    (évaluation : 41/41) ; un modèle plus grand ou Claude rédige seulement mieux ;
  - **disponibilité** : sans modèle (serveur sans GPU, Ollama arrêté), l'assistant répond quand même avec les
    passages du règlement et les textes calculés.

  L'architecture reste celle du cahier des charges : le service IA appelle un fournisseur de LLM par une
  interface unique (`make_llm` dans `assistant/mawqif_assistant/graph.py`) ; passer à une API externe est un
  réglage, pas un changement de code.

  **Agent IA : testé en local.** Toutes les fonctions de l'agent IA (questions, explications, rapports, Langfuse)
  ont été développées et testées sur une machine locale, avec Ollama. Elles ne sont pas encore disponibles sur le
  serveur AWS : l'instance gratuite (`t3.small`, 2 Go de RAM) ne peut pas faire tourner un modèle de langage, et
  l'assistant n'y est pas encore exposé en HTTPS. Une instance assez grande ou une API payante dépasserait le budget
  du projet. Nous cherchons une solution de LLM gratuite compatible avec le déploiement, par exemple l'offre gratuite
  d'une API de modèles ouverts (conditions, limites d'usage et confidentialité à évaluer). Comme le fournisseur se
  choisit par une seule variable, l'ajouter ne demandera pas de modifier le graphe ni les PWA. En attendant, une
  fois exposé, l'assistant pourrait tourner en ligne sans modèle (`ASSISTANT_PROVIDER=extractive`) : prix, causes de
  refus, explications et rapports calculés par le code, passages du règlement pour le reste.
- **Langfuse auto-hébergé** : même outil que prévu, lancé avec le projet (`--profile llmops`) plutôt que sur
  l'offre en ligne, pour la même raison de coût et de confidentialité. Langfuse Cloud reste possible (clés dans `.env`).

---

## Conception technique

### Architecture

Quatre couches : objets sur le terrain, passerelle IoT (Raspberry Pi), cloud IaaS, clients PWA.
Le détail de l'architecture est dans [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), et les contrats d'échange
(API REST, messages MQTT) dans [`docs/contracts/`](docs/contracts/).

### Sécurité

Objectif du cahier des charges : une architecture Zero Trust (DTLS 1.2 pour CoAP, TLS 1.3, mTLS X.509, OAuth 2.0 / OIDC,
commandes signées, journal d'audit).

Déjà en place :

- HTTPS TLS 1.3 ; MQTT en TLS 1.3 mutuel (mTLS) : certificat client X.509 obligatoire et droits par identité ;
- CoAP sur DTLS 1.2, avec une clé différente par capteur ;
- Raspberry Pi : MQTT sur WebSocket sécurisé (port 443) vers AWS, avec un compte à droits limités qui ne peut pas
  commander la barrière ;
- flux vidéo annoté accessible seulement depuis la machine par défaut, protégeable par un jeton ; la vision n'envoie
  que les plaques lues, jamais les images ;
- jetons JWT avec rôles (ADMIN, OPERATOR, DRIVER) et scopes, vérifiés aussi par le service IA ;
- commandes de barrière signées (HMAC-SHA256, expiration de 10 s), seul le backend en émet : ni la passerelle
  Node-RED ni l'agent IA ne peuvent commander la barrière ;
- traçabilité des commandes et des passages ;
- preuves de mauvais stationnement vérifiées (type et taille de l'image) et scellées par une empreinte SHA-256 ;
  photo et notification visibles seulement par l'exploitant et par l'automobiliste concerné ;
- agent IA en lecture seule, avec le jeton de l'utilisateur (il ne voit que ce que l'utilisateur a le droit de
  voir), limite de débit, traces Langfuse rattachées à un identifiant opaque (jamais au nom) ;
- secrets dans `.env` (développement) ou AWS SSM Parameter Store (production), jamais dans le dépôt.

Le port MQTT 1883 (mot de passe, sans TLS) sert aux tests en local et à une Raspberry Pi sur le même réseau : ne pas
l'exposer sur Internet.

Pas encore en place : OIDC (voir le tableau d'avancement).

### Technologies

| Partie | Choix |
|---|---|
| Passerelle | Raspberry Pi, Node-RED (règles en périphérie), Mosquitto (file d'attente hors ligne), serveur CoAPS (aiocoap, DTLS 1.2) ; capteurs simulés en Python |
| Vision | YOLOv9 (détection), OCR `fast-plate-ocr` réentraîné, ONNX Runtime, OpenCV |
| Messagerie | MQTT (Mosquitto, TLS 1.3 mutuel), CoAP |
| Middleware | Jakarta EE 11, WildFly : deux WAR, `api-1.0.war` (API REST + WebSocket) et `iam-1.0.war` (identités, JWT) |
| Base de données | MongoDB |
| Sécurité | service IAM (OAuth 2.0, JWT), Caddy (HTTPS TLS 1.3) |
| IA et LLMOps | RAG (BM25), LangGraph, Ollama (`llama3.2:3b`, local) ou Claude, Langfuse auto-hébergé |
| Frontend | 2 PWA (React, Vite) |
| Cloud et CI/CD | AWS EC2 (Terraform), GitHub Actions |

### Organisation du dépôt

```
middleware/      backend Java : core (commun), iam (comptes, JWT), api (REST, WebSocket, MQTT)
frontend/        admin-app (PWA exploitant), driver-app (PWA automobiliste)
simulator/       simulateur des objets IoT (Python)
gateway/         programme de la Raspberry Pi : caméra d'entrée, barrière (servo), connexion aux brokers MQTT
coap-gateway/    serveur CoAPS de la passerelle : capteurs en CoAP sur DTLS 1.2, republiés sur MQTT (Python)
vision/          caméra d'entrée : détection et lecture des plaques, flux annoté (Python) ; entrainement/ : étiquettes
                 et scripts pour refaire le modèle
assistant/       agent IA (Python : FastAPI, LangGraph, Ollama ou Claude) : questions, explications d'incidents,
                 rapports ; prompts versionnés (prompts/), évaluation (eval/)
infra/           configuration locale : Mosquitto (cloud et passerelle), Node-RED (nodered/), scripts WildFly de
                 l'enseignant, certificats de test
deploy/aws/      déploiement en production : Terraform, scripts du serveur, Caddy
tests/           tests de bout en bout (REST Client, MongoDB)
scripts/         démonstration du pipeline MQTT
docs/            cahier des charges, architecture, contrats API et MQTT, OU_EST_LE_CODE.md (code de chaque fonctionnalité)
```

---

## Prise en main

### Lancer le projet

Prérequis : Git, Docker Desktop (Compose), Python 3, Node.js 22 (seulement pour les frontends en mode développement),
`openssl` et `keytool` (livré avec le JDK) pour les certificats de test.

#### 1. Première fois seulement

```powershell
git clone https://github.com/amirabbes/COT_Mawqif.git
cd COT_Mawqif
cp .env.example .env            # puis changer les mots de passe
bash infra/setup-dev.sh         # certificats de test du broker MQTT (Git Bash ; keytool doit être dans le PATH)
```

#### 2. Démarrer le serveur

Le backend est composé de **deux services WildFly** (deux WAR) : l'API (`api-1.0.war`) et l'IAM (`iam-1.0.war`, connexion et comptes), compilés depuis `middleware/`.
Le service `api-builder` du Compose les compile dans un conteneur Maven et les dépose dans `middleware/deployments` ; WildFly les déploie tout seul.
Une seule instance WildFly (une JVM, mode standalone) héberge les deux WAR.
Il y a deux façons de lancer le projet (un seul à la fois) :

**Mode A — développement** (frontends lancés par Vite, tout accessible par l'adresse IP du serveur) :

```powershell
docker compose up -d
python simulator\simulator.py                          # faux capteurs (facultatif)
```

Puis, dans deux autres terminaux :

```powershell
cd frontend\driver-app; npm install; npm run dev       # PWA automobiliste  http://localhost:5173
```

```powershell
cd frontend\admin-app; npm install; npm run dev        # PWA exploitant     http://localhost:5174
```

API : `http://localhost:8081/api/v1` — IAM : `http://localhost:8081/iam/v1` — WebSocket : `ws://localhost:8081/api/ws/{driver|admin}`.
Assistant IA : `http://localhost:8090/v1`. Il utilise par défaut Ollama installé sur la machine (`ollama pull llama3.2:3b`, gratuit) ;
sans Ollama, il renvoie les passages du règlement. Voir [`assistant/README.md`](assistant/README.md).
MongoDB : `mongodb://<MONGO_USER>:<MONGO_PASSWORD>@localhost:27018/cot_db?authSource=admin` (port **27018** sur la machine).

**Options du mode A** (facultatives, chacune lancée à part) :

| Option | Commande | Accès |
|---|---|---|
| Modèle d'IA local | installer [Ollama](https://ollama.com), puis `ollama pull llama3.2:3b` | utilisé par l'assistant (port 8090) |
| LLMOps Langfuse | `docker compose --profile llmops up -d` (~2,7 Go de RAM), puis `cd assistant; python scripts/publier_prompts.py` | `http://localhost:3000` (compte `LANGFUSE_ADMIN_EMAIL` / `LANGFUSE_ADMIN_PASSWORD` de `.env`) |
| Passerelle (Node-RED, broker, CoAPS) | `docker compose --profile gateway up -d`, puis `python simulator\simulator.py --passerelle nodered` | `http://localhost:1880` |
| Capteurs en CoAP (DTLS 1.2) | `COAP_PSK_SECRET` dans `.env`, `docker compose --profile gateway up -d`, puis `docker compose --profile gateway --profile simulation run --rm simulator --capteurs coaps --passerelle nodered` | UDP 5684 ; voir [`coap-gateway/README.md`](coap-gateway/README.md) |
| Vision (caméra d'entrée) | déposer une vidéo `demo.mp4` dans `vision/videos/`, puis `docker compose --profile gateway --profile vision up -d vision` | `http://localhost:8091/stream.mjpg` ; voir [`vision/README.md`](vision/README.md) |

Après une mise à jour du dépôt, relancer `bash infra/setup-dev.sh` : il crée les certificats manquants (mTLS) sans
toucher à ceux qui existent.

**Réservation obligatoire** : par défaut, la barrière ne s'ouvre que pour une plaque qui a une réservation à cette heure.
Les voitures du simulateur n'en ont pas et sont donc refusées ; pour les accepter tant qu'il reste une place libre, mettre
`RESERVATION_REQUIRED=false` dans `.env`, puis `docker compose up -d`.

Pour la démonstration des notifications : réserver une place dans la PWA automobiliste, puis lancer le simulateur
avec la plaque réservée, `python simulator\simulator.py --plates "123 TUN 4567"` : ses incidents (mauvais
stationnement avec photo) arrivent dans la cloche de l'automobiliste.

**Mode B — « WildFly sert tout » (consigne de l'enseignant)** : WildFly sert lui-même les deux PWA, l'API et l'IAM, chacun sur son nom de
domaine (hôtes virtuels Undertow), grâce aux scripts `infra/wildfly/cli/*.cli` (`default-host.cli`, `add-host.cli`, `add-api.cli`, fournis
par l'enseignant et non modifiés) et aux fichiers `infra/wildfly/*-dev.properties` / `*-prod.properties`.

```powershell
docker compose -f docker-compose.yml -f docker-compose.hosts.yml up -d
```

Le Compose compile les frontends (`npm run build`), applique les scripts `.cli` à WildFly, puis le démarre. Les sites sont :

| Nom | Contenu |
|---|---|
| `http://www.mawqif.local:8081` | PWA automobiliste |
| `http://admin.mawqif.local:8081` | PWA exploitant |
| `http://api.mawqif.local:8081/v1` | API REST (WebSocket : `/ws/...`) |
| `http://iam.mawqif.local:8081/v1` | IAM (`/auth/token`, `/auth/register`, `/auth/me`, `/identities`) |

Ces noms doivent être associés à l'adresse du serveur dans le fichier `hosts` de **chaque ordinateur** qui ouvre les sites
(`C:\Windows\System32\drivers\etc\hosts`, éditeur lancé en administrateur ; `/etc/hosts` sous macOS et Linux) :

```
127.0.0.1   www.mawqif.local admin.mawqif.local api.mawqif.local iam.mawqif.local
```

(`127.0.0.1` sur le serveur lui-même, l'adresse du serveur sur les autres ordinateurs : voir ci-dessous.)

Pour passer d'un mode à l'autre : `docker compose -f docker-compose.yml -f docker-compose.hosts.yml down` puis relancer l'autre mode
(ou, du mode B vers le mode A : `docker compose up -d --remove-orphans`). Les données MongoDB sont conservées.

**Comptes de test en local** (créés au démarrage par le service IAM). Sur le serveur AWS, ces mots de passe ne
marchent pas : Terraform y génère des mots de passe aléatoires (voir « Déployer sur AWS ») :

| Compte | Mot de passe | Rôle |
|---|---|---|
| `admin` | `admin12345` | ADMIN : tout, y compris la gestion des comptes |
| `operator` | `operator12345` | OPERATOR : alertes, objets, barrière, toutes les réservations |
| `driver` | `driver12345` | DRIVER : consulter les parkings, ses propres réservations |

#### 3. Tester le pipeline de bout en bout

- `tests/pipeline.http` (extension VS Code « REST Client ») : santé des services, connexion des trois rôles, parkings, réservations,
  objets, commande signée de la barrière (et refus pour un DRIVER), alertes. Les requêtes s'envoient dans l'ordre ; les jetons sont réutilisés automatiquement.
- `scripts/demo-mqtt-pipeline.sh` (Git Bash) : publie des messages MQTT de test (objets en ligne, entrée d'un véhicule, place occupée, alerte)
  directement dans le conteneur Mosquitto.
- `tests/mongodb-playground.mongodb.js` (extension VS Code « MongoDB ») : affiche le contenu de chaque collection.
- Tests automatiques (aussi exécutés par la CI) : JUnit du backend (règles d'accès, KPI, prévision, preuves),
  `python -m pytest -q` dans `assistant/`, `coap-gateway/`, `gateway/` et `vision/`, `python simulator/check_contract.py` (contrat MQTT).
- Précision de la lecture de plaque : `vision/entrainement/evaluer.py` (voir
  [`vision/entrainement/README.md`](vision/entrainement/README.md)).
- Qualité de l'agent IA : `python assistant/eval/evaluer.py` (41 questions ; scores envoyés à Langfuse s'il tourne).
- Passerelle Node-RED : scénario de test décrit dans [`infra/nodered/README.md`](infra/nodered/README.md).

#### 4. Héberger sur le réseau local et s'y connecter depuis d'autres appareils

Sur le **serveur** (l'ordinateur qui exécute Docker) :

1. Trouver son adresse IP : `ipconfig`, ligne « Adresse IPv4 » de la carte Wi-Fi ou Ethernet (par exemple `192.168.1.14`).
2. Autoriser les connexions entrantes dans le pare-feu Windows (PowerShell **en administrateur**, une seule fois) :
   ```powershell
   New-NetFirewallRule -DisplayName "Mawqif" -Direction Inbound -Protocol TCP -LocalPort 8081,5173,5174,1883 -Action Allow -Profile Any
   ```
   (8081 : backend et mode B — 5173 et 5174 : frontends du mode A — 1883 : MQTT pour une Raspberry Pi.)
3. Démarrer le serveur (mode A ou mode B, voir plus haut).

Sur un **autre appareil du même réseau Wi-Fi** (mobile désactivé, même réseau que le serveur) :

- **Mode A** (le plus simple, marche aussi sur téléphone) : ouvrir `http://192.168.1.14:5173` (automobiliste) ou `http://192.168.1.14:5174`
  (exploitant). Test rapide du backend : `http://192.168.1.14:8081/api/v1/health` doit afficher `{"status":"UP"}`.
- **Mode B** (ordinateurs) : ajouter une fois dans le fichier `hosts` de l'appareil la ligne
  `192.168.1.14   www.mawqif.local admin.mawqif.local api.mawqif.local iam.mawqif.local`
  puis ouvrir `http://www.mawqif.local:8081` ou `http://admin.mawqif.local:8081`. Un téléphone ne permet pas de modifier le fichier `hosts` :
  utiliser le mode A.

Si un appareil n'arrive pas à se connecter : vérifier qu'il est sur le même réseau (son adresse commence par les mêmes chiffres, par exemple
`192.168.1.`), écrire `http://` (et non `https://`), et désactiver l'isolation des clients (« AP isolation ») dans le routeur. L'adresse du serveur
peut changer d'un réseau à l'autre : refaire `ipconfig` et utiliser la nouvelle (rien d'autre à reconfigurer ; en mode B, mettre à jour le fichier `hosts`).
Le serveur n'a pas de HTTPS : ne l'exposer que sur un réseau de confiance et changer les mots de passe de `.env`.

#### 5. Déployer sur AWS

Le déploiement complet sur AWS (serveur EC2, HTTPS Let's Encrypt par Caddy, domaine ClouDNS, secrets générés et stockés dans SSM, sauvegardes)
est décrit en Terraform : voir [`deploy/aws/README.md`](deploy/aws/README.md). Trois valeurs à renseigner, puis `terraform apply`.

Version en ligne :

| Site | Adresse |
|---|---|
| PWA automobiliste | `https://www.mawqif.abrdns.com` |
| PWA exploitant | `https://admin.mawqif.abrdns.com` |
| API REST | `https://api.mawqif.abrdns.com/v1` |
| IAM | `https://iam.mawqif.abrdns.com/v1` |

Pas encore déployés, à tester en local : l'agent IA et Langfuse (voir « Agent IA : testé en local »), la passerelle
(CoAP, file d'attente hors ligne) et la vision. Le mTLS n'a pas encore été vérifié sur le serveur AWS.

À savoir pour la version en ligne :

- **Mots de passe** : les comptes `admin`, `operator` et `driver` ont des mots de passe aléatoires, stockés chiffrés
  dans AWS SSM (`/mawqif/seed_admin_password`, `/mawqif/seed_operator_password`, `/mawqif/seed_driver_password`).
  On les lit avec `terraform output -raw driver_password` sur l'ordinateur qui a fait le déploiement, ou dans la
  console AWS (Systems Manager → Parameter Store → « Show decrypted value »). Un compte automobiliste peut aussi
  être créé par l'onglet « Inscription ».
- **Mise à jour après un `git push`** : console AWS → Systems Manager → Run Command → document `mawqif-update` sur
  l'instance `mawqif` (ou la commande `terraform output update_command`), puis suivre `/mawqif/status` dans Parameter
  Store. Les deux PWA sont recompilées ; dans le navigateur, Ctrl+F5 si l'ancienne version reste affichée.
- **Réseaux filtrés** : certains pare-feu d'entreprise ou d'école (FortiGuard / Fortinet, catégorie « Dynamic DNS »)
  bloquent les domaines de DNS dynamique comme `abrdns.com`. La PWA s'affiche depuis son cache mais indique
  « Serveur injoignable ». Tester depuis un autre réseau (partage de connexion 4G) ; solution durable : un vrai nom de
  domaine, à renseigner dans la variable Terraform `domain`.
- **Pousser des changements de `.github/workflows/`** : le jeton GitHub doit avoir le droit `workflow`, sinon le push
  est refusé.


## Prochaines étapes

0. Agent IA en ligne : trouver un LLM gratuit compatible avec le déploiement, exposer l'assistant derrière Caddy
   (HTTPS) et compiler les PWA avec son adresse.
1. Mettre à jour le serveur AWS et y vérifier le mTLS.
2. Session MQTT persistante du backend : aujourd'hui, les messages reçus pendant son redémarrage sont perdus.
3. OpenID Connect sur le service IAM.
4. Tests d'intégration.
5. Vision : tester avec des vidéos filmées et une vraie caméra ; détecter les voitures mal garées avec la caméra
   intérieure (simulé pour l'instant).
6. Matériel : faire tourner la passerelle et la vision sur la Raspberry Pi, brancher caméras, capteurs et barrière.

## Licence

Projet académique réalisé dans le cadre du module Cloud of Things, SUP'COM, année universitaire 2026/2027.
