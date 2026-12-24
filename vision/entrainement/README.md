# Entraînement du modèle OCR `plaques-tn`

Les modèles OCR existants lisent bien les chiffres, mais pas le mot arabe تونس : ils le prennent pour une ou deux
lettres latines (`169J3212`, `133J96565`…), qui se mélangent aux chiffres. Sur nos plaques de test, ils ne lisent
correctement que **48 % à 52 %** des plaques. On a donc **réentraîné** (fine-tuning) le modèle `cct-s-v1-global` de
fast-plate-ocr sur des plaques tunisiennes, en apprenant le mot تونس comme un seul caractère `T`.

## Données

- Images : « Tunisian Licensed Plates », [Kaggle](https://www.kaggle.com/datasets/achrafkhazri/labeled-licence-plates-dataset)
  (copie Dataset Ninja, format Supervisely), licence [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  709 photos (567 train, 142 test) avec le **cadre** de la plaque, mais **pas son texte**. Elles ne sont pas dans ce dépôt.
- Étiquettes : `etiquettes.csv`, texte **lu sur les photos par l'IA (Claude Code)**, plaque par plaque (mosaïques de plaques découpées), pas
  encore relu par l'équipe.
  689 plaques lisibles, 20 illisibles (floues, à l'envers : plaque vide dans le fichier). Une relecture était
  nécessaire : même quand deux modèles existants étaient d'accord, ils se trompaient parfois (`144 TUN 3577` pour
  `3572`, `104 TUN 7111` pour `7210`).
- Découpage (`preparer.py`) :
  - entraînement 472 plaques ;
  - validation 80 plaques (28 voitures tirées au hasard, jamais vues à l'entraînement) ;
  - test 124 plaques. Les 13 images de test dont la voiture est aussi dans train sont **exclues** : le jeu montre
    souvent la même voiture sur plusieurs photos, et le test ne mesure que des plaques jamais vues.

## Refaire l'entraînement

```bash
pip install "fast-plate-ocr[train]==1.1.0" torch          # torch avec CUDA conseillé
python preparer.py <dossier du jeu> donnees-ocr
sh entrainer.sh donnees-ocr                               # ~15 min sur une RTX 3050 (arrêt anticipé)
KERAS_BACKEND=tensorflow python exporter.py entrainements/<date>/best.keras entrainements/<date>/plate_config.yaml ../models/plaques-tn.onnx
python evaluer.py <dossier du jeu> donnees-ocr
```

Paramètres :
- poids de départ `cct_s_v1_global.keras` ;
- même alphabet que l'original ;
- taux d'apprentissage 3·10⁻⁴, lots de 32 ;
- augmentations par défaut de fast-plate-ocr ;
- arrêt après 40 époques sans progrès.

Le meilleur modèle (époque 15) lit **96,9 %** des plaques de validation. `exporter.py` contourne deux problèmes de
l'export (GELU de TensorFlow en `Erfc`, absent d'ONNX ; fichiers temporaires sous Windows) et vérifie que la sortie
ONNX est identique à celle de Keras.

## Résultats sur le test (`evaluer.py`)

| | Lecture exacte |
|---|---|
| `cct-xs-v2-global` (existant) | 64/124 = 51,6 % |
| `cct-s-v1-global` (existant, modèle de départ) | 59/124 = 47,6 % |
| **`plaques-tn`** (OCR seul) | **116/124 = 93,5 %** |
| **`plaques-tn`** + détecteur, image entière | **113/124 = 91,1 %** |

Erreurs restantes (8) :
- 3 numéros courts mal lus (`109 TUN 87` lu `109T387`, `98 TUN 347` lu `98T447`) : il y en a peu dans les données ;
- 2 chiffres en trop ou en moins sur des numéros de 4 chiffres (`95 TUN 8216` lu `95T82166`) ;
- 3 chiffres mal lus sur des plaques floues ou abîmées (`158 TUN 7260` lu `118T7260`).

En vidéo, le vote sur plusieurs images (`mawqif_vision/suivi.py`) corrige ces erreurs isolées.

**Pistes pour aller plus loin** :
- ajouter les vidéos filmées par l'équipe (plaques de Tunis, nuit, pluie) ;
- générer des plaques synthétiques avec des numéros courts.

## Vidéo de démonstration

`video_demo.py` fabrique `../videos/demo.mp4` à partir de 8 photos du test : chaque voiture « approche » (zoom, mouvement,
flou de bougé). Elle sert en attendant les vidéos filmées.

## Licence des données

`etiquettes.csv` ajoute le texte des plaques au jeu « Tunisian Licensed Plates » : c'est une **base de données
dérivée**, diffusée sous **ODbL 1.0** comme l'original. Le modèle `../models/plaques-tn.onnx` est une **production**
issue de cette base (au sens de l'ODbL). Cette notice indique la base utilisée :
« Tunisian Licensed Plates », [Kaggle](https://www.kaggle.com/datasets/achrafkhazri/labeled-licence-plates-dataset),
sous licence [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
