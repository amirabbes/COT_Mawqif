# Assistant IA Mawqif

Service Python qui répond aux automobilistes en langage naturel : tarifs, entrée sans ticket, refus d'entrée,
réservations, places libres en direct. Il **ne fait aucune action** : il n'ouvre pas la barrière et ne modifie ni
réservation ni compte. La barrière reste commandée uniquement par le backend (commandes signées).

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
- **LLMOps** (facultatif) : chaque question est tracée dans Langfuse si `LANGFUSE_PUBLIC_KEY` et
  `LANGFUSE_SECRET_KEY` sont définies.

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

Erreurs : `401` sans jeton valide, `429` trop de questions (20 réponses rédigées par le modèle par compte et par
10 minutes ; les réponses calculées ne comptent pas, les comptes ADMIN ne sont pas limités), `503` modèle Claude non
configuré ou indisponible.

## Lancer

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

À relancer après chaque changement du règlement, du graphe ou du modèle. Résultats avec `llama3.2:3b` :

| Étape | Score |
|---|---|
| Modèle seul, règlement brut (essais à la main) | prix faux (« 2 000 TND »), « complet » alors qu'il restait des places, causes inventées |
| + calculs par le code, contrôles des réponses (33 questions) | 30/33 (91 %) |
| + FAQ courte (41 questions, dont 8 nouvelles) | 41/41 (100 %), 0,7 s par question en moyenne |

Le score dépend des places libres au moment du test et reste un contrôle par mots-clés : il détecte les régressions,
il ne garantit pas qu'aucune réponse n'est maladroite.

## Tests

`python -m pytest -q` (dans `assistant/`) : index BM25, vérification des jetons, graphe avec un faux modèle (Ollama
et repli), API. Aucun modèle n'est appelé pendant les tests (exécutés aussi dans la CI).
