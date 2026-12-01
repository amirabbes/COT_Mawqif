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
| Installation et exécution locale avec Docker | Claude (Claude Code) | Mise en place de Docker Desktop, génération des secrets `.env` et des certificats locaux, démarrage de la pile en mode virtual hosts (`*.mawqif.local`) et tests de bout en bout. |
| Explications du déploiement et préparation de la démo | Claude (Claude Code) | Explication de la chaîne Terraform → provision → Docker/WildFly/Caddy, du pipeline CI/CD et de SSM ; schéma du déploiement ; scénario de démonstration. |



---

## 📚 3. Emprunts, Squelettes de Cours & Plagiat

*Précisez si vous avez utilisé une base de code préexistante.*

*   **Code de départ enseignant / squelette du cours :**
    *   [ ] Oui (indiquer quels modules : .....)
    *   [x] Non
*   **Réutilisation d'anciens projets (Années précédentes / GitHub externes) :**
    *   [ ] Oui (Lien du dépôt d'origine : `https://github.com...`)
    *   [x] Non
    *   *Si Oui, listez les fichiers ou concepts importés directement :* .........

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


---

## ✍️ 5. Engagement sur l'Honneur

En validant ce fichier sur notre dépôt GitHub, nous certifions sur l'honneur que les déclarations ci-dessus sont exactes, sincères et reflètent fidèlement notre processus de développement. Nous sommes conscients que la falsification de ce document ou la non-maîtrise technique du code déclaré comme "écrit par l'équipe" lors des soutenances entraînera une pénalité immédiate et sévère sur la note globale.

*   [x] **Lu et approuvé par l'ensemble des membres de l'équipe.**
*   **Date de dernière mise à jour :** 30 / 11 / 2026

---

### Signatures / validation
* Amir Abbes 
* Anas Aouini 
* Mohamed Kanoun 
