# Assistant IA Mawqif

Service Python qui répond aux automobilistes en langage naturel : tarifs, entrée sans ticket, refus d'entrée,
réservations, places libres en direct. Il **ne fait aucune action** : il n'ouvre pas la barrière et ne modifie ni
réservation ni compte. La barrière reste commandée uniquement par le backend (commandes signées).

## Fonctionnement

```
question ─► recherche (RAG) ─► places en direct ? ─► réponse (Claude) ─► { answer, sources, usedLiveData }
            BM25 sur knowledge/   GET /parkings          citations [n]
```

- **RAG** : `knowledge/reglement.md` est découpé en sections (`## …`) et indexé en BM25 (`knowledge.py`).
  Les sections les plus proches de la question sont fournies au modèle, qui les cite par leur numéro.
- **LangGraph** (`graph.py`) : nœuds `recherche` → `disponibilites` (seulement si la question parle de places
  libres, complet, occupation…) → `reponse`.
- **Modèle** : Claude (`claude-opus-5-5`, effort `low`), avec repli automatique côté serveur.
- **Sécurité** : jeton d'accès de l'IAM obligatoire (même vérification HS256 que l'API : signature, émetteur,
  type `access`, expiration), 20 questions par compte toutes les 10 minutes, historique limité à 8 échanges.
  Le règlement et les disponibilités sont passés au modèle comme documentation, pas comme instructions.
- **LLMOps** (facultatif) : chaque question est tracée dans Langfuse si `LANGFUSE_PUBLIC_KEY` et
  `LANGFUSE_SECRET_KEY` sont définies.

**Le règlement doit suivre le code** : toute modification d'une règle dans `AccessRules`, `AccessManager` ou
`ReservationManager` doit être reportée dans `knowledge/reglement.md`.

## API

| Route | Réponse |
|---|---|
| `GET /v1/health` | `{"status":"UP","sections":10,"tracing":false}` |
| `POST /v1/ask` | corps `{"question": "...", "history": [{"role":"user","content":"..."}, ...]}` (2 à 1000 caractères, 8 échanges au plus) → `{"answer","sources":[{"n","title"}],"usedLiveData"}` |

Erreurs : `401` sans jeton valide, `429` trop de questions, `503` clé d'API absente ou modèle indisponible.

## Lancer

Avec la pile Docker (port 8090) : ajouter la clé dans `.env` (`ANTHROPIC_API_KEY=...`) puis
`docker compose up -d --build assistant`. Sans clé, le service démarre et répond `503` aux questions.

En local :

```bash
cd assistant
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS : source .venv/bin/activate
pip install -r requirements-dev.txt
ant auth login        # ou définir ANTHROPIC_API_KEY
IAM_JWT_SECRET=dev-only-change-me-iam-secret-0123456789 uvicorn mawqif_assistant.app:app --port 8090
```

## Tests

`python -m pytest -q` (dans `assistant/`) : index BM25, vérification des jetons, graphe avec un faux modèle, API.
Aucun appel au modèle n'est fait pendant les tests (exécutés aussi dans la CI).
