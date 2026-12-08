# Assistant IA Mawqif

Agent IA de Mawqif (cahier des charges, 3.4). Il :

1. **répond aux questions** des automobilistes : tarifs, entrée sans ticket, refus d'entrée, réservations, places
   libres en direct (`POST /v1/ask`) ;
2. **explique les incidents** : à l'automobiliste, la notification qu'il a reçue (mauvais stationnement avec photo,
   entrée refusée…) ; à l'exploitant, une alerte (`POST /v1/explain`) ;
3. **notifie les automobilistes** : le backend crée la notification au moment de l'alerte (plaque d'une réservation
   du compte) et la signale en direct ; l'agent l'explique à la demande, avec les actions à suivre ;
4. **rédige les rapports** destinés à l'administrateur (`POST /v1/report`).

Il **ne fait aucune action** : il n'ouvre pas la barrière et ne modifie ni réservation ni compte. Il lit l'API avec
le jeton de la personne connectée (GET seulement), donc ne voit que ce qu'elle a le droit de voir. La barrière reste
commandée uniquement par le backend (commandes signées).

## Fonctionnement

```
question ─► recherche (RAG) ─► places en direct ? ─► réponse (LLM) ─► { answer, sources, usedLiveData, mode }
            BM25 sur knowledge/   GET /parkings          citations [n]
```

- **RAG** : `knowledge/reglement.md` (règlement) et `knowledge/faq.md` (réponses courtes aux questions fréquentes,
  plus faciles à exploiter pour un petit modèle) sont découpés en sections (`## …`) et indexé en BM25 (`knowledge.py`), avec une
  racine grossière des mots (« gratuitement » = « gratuites ») et une ligne `<!-- mots-clés : … -->` par section
  (indexée, jamais montrée). Les sections les plus proches sont fournies au modèle, qui les cite par leur numéro.
- **LangGraph** (`graph.py`) : nœuds `recherche` → `disponibilites` (seulement si la question parle de places
  libres, complet, occupation…) → `reponse`.
- **Modèle**, choisi par `ASSISTANT_PROVIDER` :

  | Valeur | Modèle | Coût |
  |---|---|---|
  | `ollama` (défaut) | modèle local servi par [Ollama](https://ollama.com), par défaut `llama3.2:3b` | gratuit, rien ne sort de la machine |
  | `anthropic` | Claude (`claude-opus-5-5`), clé `ANTHROPIC_API_KEY` | payant à l'usage |
  | `extractive` | aucun : les passages du règlement sont renvoyés tels quels | gratuit, pour un serveur sans GPU (AWS) |

  Si Ollama ne répond pas, l'assistant passe seul en mode `extractive` (`mode: "extract"` dans la réponse, affiché
  « extrait du règlement » dans la PWA).
- **Sécurité** : jeton d'accès de l'IAM obligatoire (même vérification HS256 que l'API : signature, émetteur,
  type `access`, expiration), 20 questions par compte toutes les 10 minutes, historique limité à 8 échanges.
  Le règlement et les disponibilités sont passés au modèle comme documentation, pas comme instructions.
- **LLMOps** : traces, prompts versionnés et scores dans Langfuse (voir « LLMOps avec Langfuse » ci-dessous).

### Explications d'incidents et rapports

| | Automobiliste (notification) | Exploitant (alerte) | Rapport (exploitant, administrateur) |
|---|---|---|---|
| Faits lus dans l'API | `GET /notifications` (les siennes) | `GET /alerts/{id}` | `GET /parkings/{id}`, `/stats`, `/forecast`, `/alerts?status=open` |
| Rédigé par le modèle | explication (prompt `explain-driver`) | explication (prompt `explain-operator`) | synthèse (prompt `report`) |
| Écrit par le code | actions à suivre | actions à suivre | chiffres clés, points d'attention |
| Contrôle | tout nombre absent des faits → texte calculé | idem | idem |

Le modèle ne fait que rédiger : les chiffres, heures et actions viennent du code. Si sa réponse contient un nombre
absent des faits fournis (une heure, un montant, un pourcentage inventés), elle est remplacée par le texte calculé
(`mode: "computed"`). Heures affichées en heure de Tunis (UTC+1).

### Prompts versionnés

Les prompts sont des fichiers de `prompts/` (`assistant-qa`, `explain-driver`, `explain-operator`, `report`), avec
leur version et leur empreinte SHA-256 dans `prompts/versions.json`. Un test (`tests/test_prompts.py`) échoue si un
prompt est modifié sans incrémenter sa version. Chaque réponse indique la version utilisée (`promptVersion`), et
chaque génération tracée dans Langfuse est rattachée au prompt et à sa version. Si Langfuse est configuré, le prompt
d'étiquette `production` y est lu (mise à jour sans redéploiement), sinon le fichier local est utilisé. Langfuse
numérote ses propres versions : `promptVersion` est alors celle de Langfuse, et le message de chaque version publiée
rappelle la version et l'empreinte locales.

### LLMOps avec Langfuse

Langfuse est auto-hébergé avec le projet (gratuit, aucune donnée ne quitte la machine) :

```bash
# 1. Dans .env : LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_ADMIN_PASSWORD et les secrets (voir .env.example)
docker compose --profile llmops up -d            # ~2,7 Go de RAM ; interface http://localhost:3000
docker compose up -d assistant                   # relit les clés : /v1/health indique "tracing": true
python scripts/publier_prompts.py                # depuis assistant/ : publie les prompts (étiquette production)
python eval/evaluer.py                           # évaluation + score « eval_mots_cles » sur chaque trace
```

Connexion à l'interface avec `LANGFUSE_ADMIN_EMAIL` / `LANGFUSE_ADMIN_PASSWORD` (projet « Assistant Mawqif », créé
au premier démarrage). Ce qu'on y trouve :

| Élément | Contenu |
|---|---|
| Traces | une par requête : `question`, `explication` ou `rapport`, avec les étapes du graphe (recherche, tarif, disponibilités), l'appel au modèle (texte envoyé et reçu, jetons, durée) ; rattachée au compte par son identifiant opaque de l'IAM, jamais par son nom |
| Prompts | `assistant-qa`, `explain-driver`, `explain-operator`, `report`, versionnés ; chaque génération indique la version utilisée |
| Scores | `reponse_controlee`, `explication_controlee`, `synthese_controlee` : 1 si le texte du modèle est gardé, 0 si un contrôle l'a corrigé ou remplacé (avec le motif) ; `eval_mots_cles` : résultat de l'évaluation |

Sans clés, rien n'est envoyé et l'assistant fonctionne de la même façon. Langfuse Cloud (offre gratuite) marche
aussi : clés du projet et `LANGFUSE_HOST=https://cloud.langfuse.com`.

**Le règlement doit suivre le code** : toute modification d'une règle dans `AccessRules`, `AccessManager` ou
`ReservationManager` doit être reportée dans `knowledge/reglement.md`.

### Ce que le code calcule lui-même (sans le modèle)

Un modèle de 3 milliards de paramètres se trompe dans les calculs, même quand on lui donne le résultat. Le graphe
répond donc directement (`mode: "computed"`) quand la réponse est connue exactement :

- **prix** (`tarif.py`) : durée lue dans la question (« 2 heures », « 1h30 », « 45 min », « et pour 3 heures ? »),
  même règle que le backend (15 minutes gratuites, puis 2 dinars par heure commencée) ;
- **« pourquoi la barrière ne s'ouvre pas ? »** : causes possibles du règlement, en écartant « complet » si des
  places sont libres en ce moment ;
- **salutation, remerciement, question hors sujet** : réponse fixe.

Le modèle rédige le reste, sous contrôle : réponse coupée (boucle) → passages du règlement ; chiffres des places
oubliés → ajoutés en tête.

### Réglages pour un petit modèle (llama3.2:3b)

- Température 0 : même question, même réponse.
- Les montants sont écrits « 2 dinars » et non « 2,000 TND » : le modèle transformait 2,000 en « 2 000 ».
- Les disponibilités sont placées juste avant la question, en phrases (« il reste 3 places libres sur 10 ») et sans
  l'état de la barrière : sinon le modèle répondait « complet » alors qu'il restait des places.
- Les lignes « [1] Tarifs » que le modèle ajoute en tête sont retirées (les sources sont déjà affichées).

Un modèle de 3 milliards de paramètres reste limité : il peut inventer une cause ou une citation. Un modèle plus
grand (`ASSISTANT_MODEL=llama3.1:8b` après `ollama pull llama3.1:8b`, ~8 Go de RAM) ou Claude répond mieux.

## API

| Route | Réponse |
|---|---|
| `GET /v1/health` | `{"status":"UP","provider":"ollama","model":"llama3.2:3b","sections":16,"tracing":false}` |
| `POST /v1/ask` | corps `{"question": "...", "history": [{"role":"user","content":"..."}, ...]}` (2 à 1000 caractères, 8 échanges au plus) → `{"answer","sources":[{"n","title"}],"usedLiveData","mode"}` |
| `POST /v1/explain` | corps `{"notificationId": "..."}` (automobiliste) ou `{"alertId": "..."}` (exploitant) → `{"explanation","actions":[...],"sources":[...],"mode","promptVersion"}` |
| `POST /v1/report` | corps `{"parkingId": "...", "hours": 24}` (1 à 720), rôle OPERATOR ou ADMIN → `{"title","period","generatedAt","figures":[{"label","value"}],"synthesis","attention":[...],"mode","promptVersion","text"}` |

Erreurs : `401` sans jeton valide, `403` rapport demandé par un automobiliste, `404` notification ou alerte
introuvable (ou d'un autre compte), `429` trop de questions (20 réponses rédigées par le modèle par compte et par
10 minutes ; les réponses calculées ne comptent pas, les comptes ADMIN ne sont pas limités), `503` modèle Claude non
configuré ou indisponible.

## Lancer

> **Testé en local seulement.** Le modèle (Ollama, `llama3.2:3b`) tourne sur la machine de développement. Le serveur
> AWS gratuit (2 Go de RAM) ne peut pas l'héberger : l'agent IA n'est pas encore déployé, en attendant une solution de
> LLM gratuite compatible avec le déploiement (voir le README principal, « Agent IA : testé en local »).

1. Installer Ollama, puis `ollama pull llama3.2:3b` (une fois). Ollama doit tourner (icône dans la barre des tâches,
   ou `ollama serve`).
2. `docker compose up -d --build assistant` (port 8090). Le conteneur joint Ollama de la machine par
   `host.docker.internal:11434`.

En local, sans Docker :

```bash
cd assistant
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS : source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn mawqif_assistant.app:app --port 8090        # ASSISTANT_PROVIDER=ollama par défaut
```

Pour Claude : `ASSISTANT_PROVIDER=anthropic` et `ant auth login` (ou `ANTHROPIC_API_KEY`).

## Évaluation de la qualité (LLMOps)

`eval/cas.json` contient 41 questions, chacune avec les mots que la réponse doit contenir ou ne pas contenir (dont 8
reformulations jamais utilisées pendant les réglages). `eval/evaluer.py` interroge le service réel, modèle compris,
et donne un score :

```bash
python eval/evaluer.py            # compte admin (non limité), service http://localhost:8090
```

À relancer après chaque changement du règlement, du graphe, d'un prompt ou du modèle. Avec Langfuse, chaque
réponse reçoit le score `eval_mots_cles` : on compare les versions de prompt et les modèles dans l'interface.
Résultats avec `llama3.2:3b` :

| Étape | Score |
|---|---|
| Modèle seul, règlement brut (essais à la main) | prix faux (« 2 000 TND »), « complet » alors qu'il restait des places, causes inventées |
| + calculs par le code, contrôles des réponses (33 questions) | 30/33 (91 %) |
| + FAQ courte (41 questions, dont 8 nouvelles) | 41/41 (100 %), 0,7 s par question en moyenne |

Le score dépend des places libres au moment du test et reste un contrôle par mots-clés : il détecte les régressions,
il ne garantit pas qu'aucune réponse n'est maladroite.

## Tests

`python -m pytest -q` (dans `assistant/`) : index BM25, vérification des jetons, graphe avec un faux modèle (Ollama
et repli), explications et rapports (texte du modèle gardé ou remplacé), versions des prompts, API. Aucun modèle n'est appelé pendant les tests (exécutés aussi dans la CI).
