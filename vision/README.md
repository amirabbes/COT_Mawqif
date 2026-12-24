# Vision de la passerelle (caméra d'entrée → plaque → MQTT)

C'est la partie « vision » de la passerelle : elle lit la vidéo de la caméra d'entrée, **détecte et lit les plaques
tunisiennes** (`123 TUN 4567`), publie chaque passage en MQTT comme la caméra d'entrée (`camera-entree`) et diffuse
un **flux vidéo annoté**. Elle ne décide rien : le backend reçoit `vehicle_entered` / `vehicle_exited` et décide
(ouvrir la barrière, refuser la plaque), comme pour le simulateur.

```
caméra (fichier, webcam, rtsp://) ─> détection YOLOv9 ─> OCR plaques-tn ─> suivi + vote ─> MQTT mTLS ─> broker passerelle ─> backend
                                                                                      └──> flux annoté http://…:8091/stream.mjpg
```

## Lancer

```bash
# vidéo de test dans vision/videos/ (voir vision/videos/README.md)
docker compose --profile gateway --profile vision up -d vision
docker logs -f mawqif-vision           # passage : vehicle_entered 123 TUN 8071 (3 lectures, confiance 0.94)
# flux annoté : http://localhost:8091/stream.mjpg   (état : /health, dernière image : /snapshot.jpg)
```

Sans Docker (Python 3.11+) :

```bash
cd vision && pip install -r requirements.txt
python -m mawqif_vision --source videos/demo.mp4 --sans-mqtt                 # affiche les passages, sans MQTT
python -m mawqif_vision --source videos/ma-video.mp4 --sans-mqtt --rapide --sortie-video annotee.mp4
python -m mawqif_vision --source 0                                           # webcam
```

| Variable / option | Défaut | Rôle |
|---|---|---|
| `VISION_SOURCE` / `--source` | `/videos/demo.mp4` (Docker) | fichier vidéo, numéro de webcam, ou `rtsp://…` d'une caméra IP |
| `VISION_BOUCLE` / `--boucle` | `true` (Docker) | rejouer le fichier en boucle |
| `VISION_SENS` / `--sens` | `entree` | `entree`, `sortie` (une caméra par voie) ou `auto` (le déplacement donne le sens, `--axe`) |
| `VISION_VOTES` / `--votes` | 3 | lectures identiques exigées avant de publier |
| `VISION_STREAM_TOKEN` | vide | si défini, le flux exige `?token=<valeur>` |
| `VISION_STREAM_BIND` | `127.0.0.1` | adresse d'écoute du flux sur l'hôte (Docker) |
| `--rapide` | non | fichier : analyser aussi vite que possible au lieu du temps réel |
| `MQTT_CA/CERT/KEY` | certificat `camera-entree` | mTLS vers le broker de la passerelle |

## Comment une plaque est lue

1. **Détection** : YOLOv9-t 384 (`open-image-models`, MIT), entraîné sur des plaques du monde entier. Sur les 142 images
   de test du jeu tunisien, il trouve **138 plaques (97 %)** en 44 ms par image (CPU). Les modèles plus gros ne trouvent
   que 2 plaques de plus pour 2 à 4 fois plus de temps.
2. **Lecture** : modèle OCR `plaques-tn` (`models/`), **entraîné pour Mawqif** (voir `entrainement/`). Le mot arabe
   تونس est appris comme un seul caractère `T` : le modèle lit `123T4567`, que `plaques.py` transforme en `123 TUN 4567`.
   Toute autre lecture (plaque étrangère, RS, lecture incomplète) est traitée comme **illisible**.
3. **Suivi et vote** (`suivi.py`) : chaque plaque est suivie d'une image à l'autre. On ne publie qu'une fois la même
   lecture obtenue 3 fois (et au moins 60 % des lectures de la voiture) : une erreur sur une image floue ne passe pas.
   Une voiture ne publie qu'un passage ; la même plaque n'est pas republiée pendant 60 s (voiture arrêtée devant la
   barrière, cachée puis revue).

### Résultats (plaques jamais vues à l'entraînement)

| Mesure | Modèles OCR existants | `plaques-tn` |
|---|---|---|
| Lecture exacte d'une plaque découpée (124 plaques) | 48 % à 52 % (mot تونس lu comme des lettres) | **93,5 %** |
| Image entière : détection + lecture (124 images) | — | **91,1 %**, 5 autres lectures (autres voitures) |
| Vidéo de démonstration (8 voitures, vote sur 3 lectures) | — | **8/8**, aucune fausse plaque |

Les 8 erreurs restantes sont des chiffres mal lus, en trop ou en moins (dont 3 numéros courts, rares dans les données
d'entraînement). Le vote sur plusieurs images corrige ces erreurs isolées en vidéo. Vitesse : ~170 ms par image 1280 px sur le CPU d'un portable (~6 images/s,
analyse limitée à 10 images/s).

## Messages publiés (contrat `docs/contracts/mqtt-contract.md`)

```json
things/camera-entree/datum   {"event":"vehicle_entered","parking":"parking-1","plate":"123 TUN 8071","confidence":0.94,"ts":"2026-12-12T22:23:22Z"}
things/camera-entree/status  {"state":"online","fw":"mawqif-vision 1.0 (…)","ts":"…"}   retenu, Last Will {"state":"offline"}
```

`confidence` : moyenne des confiances des lectures retenues (la plus faible probabilité des caractères de chaque lecture).

## Sécurité et vie privée

- **mTLS** vers le broker de la passerelle avec le certificat `camera-entree` : l'ACL ne lui permet d'écrire que sur ses
  propres topics. La vision ne peut ni commander la barrière, ni parler pour un autre objet.
- **Pas d'image envoyée au cloud** : seules les plaques lues partent en MQTT. Le flux annoté reste sur la passerelle,
  écoute sur `127.0.0.1` par défaut, et peut exiger un jeton (`VISION_STREAM_TOKEN`).
- Aucune image ni vidéo n'est enregistrée, sauf `--sortie-video` demandé explicitement. Les vidéos de test (vraies
  plaques) ne vont jamais dans git (`vision/videos/` est ignoré).
- Conteneur sans root (uid 10001), modèles téléchargés à la construction : pas besoin d'Internet sur le parking.

## Tests

```bash
cd vision && pip install -r requirements-dev.txt && python -m pytest -q
```

41 tests (aussi lancés par la CI) : format des plaques, suivi et vote (deux voitures, voiture suivante au même endroit,
sens automatique, lecture fausse isolée), conformité des messages au schéma MQTT, serveur du flux (jeton, MJPEG).
La précision du modèle se mesure avec `entrainement/evaluer.py`.

## Licences

- Détecteur YOLOv9 : `open-image-models` (MIT). Modèle OCR de départ et outils d'entraînement : `fast-plate-ocr` (MIT).
- Données : jeu « Tunisian Licensed Plates » (Kaggle `achrafkhazri/labeled-licence-plates-dataset`, copie Dataset
  Ninja), licence **ODbL 1.0**. Nos étiquettes
  (`entrainement/etiquettes.csv`) sont une base dérivée, sous ODbL ; le modèle `plaques-tn` est une production
  issue de cette base. Détails dans `entrainement/README.md`.
