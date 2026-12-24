# Passerelle Node-RED (règles en périphérie)

Node-RED joue le rôle du Raspberry Pi passerelle : il écoute les capteurs sur le broker MQTT de la passerelle
(`infra/mosquitto-passerelle/`, relié au cloud par un pont avec file d'attente hors ligne) et applique des règles
locales, même si le backend ou Internet est momentanément injoignable. Il **observe et signale** seulement : la barrière n'est commandée
que par le backend (commandes signées).

```bash
docker compose --profile gateway up -d                       # éditeur : http://localhost:1880 (machine locale)
python simulator/simulator.py --port 1884 --passerelle nodered   # via le broker de la passerelle ; règles laissées à Node-RED
```

| Fichier | Rôle |
|---|---|
| `flows/flows.json` | les flux (versionnés) ; l'éditeur enregistre directement ici |
| `generer_flux.py` | génère `flows.json` avec le code des nœuds lisible : modifier ici puis `python infra/nodered/generer_flux.py` |
| `settings.js` | réglages : fichier de flux, identifiants MQTT écrits au démarrage depuis `.env` (dans le volume Docker, jamais dans le dépôt), éditeur protégé si `NODERED_ADMIN_HASH` est défini |

Règles (détail dans `docs/contracts/mqtt-contract.md`, section « Règles en périphérie ») :

1. **Occupation locale** : places occupées par parking, à partir des messages `slot_state` (et de l'API au démarrage).
2. **Parking complet** : une plaque se présente alors que tout est occupé → `alerts/<parking>/parking_full`.
3. **Barrière bloquée** : ouverte plus de 30 s → `alerts/<parking>/thing_offline` pour `barriere`.
4. **Messages hors contrat** : signalés dans le journal de la passerelle.
5. **Statut** : `things/passerelle-nodered/status` `online` à la connexion, `offline` à l'arrêt ou en cas de coupure (Last Will) :
   le backend lève alors une alerte « objet hors ligne ».

Test réalisé : 3 places libres occupées puis une entrée → alerte `parking_full` de la passerelle ; barrière ouverte
sans fermeture → alerte après 30 s ; message `slot_state` incomplet → signalé ; les alertes arrivent dans l'onglet
Alertes de l'exploitant.
