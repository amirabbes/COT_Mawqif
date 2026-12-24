"""Mesure le modèle livré sur le jeu de test (plaques jamais vues à l'entraînement).

  python evaluer.py <dossier du jeu de données> <dossier préparé par preparer.py>

1. OCR seul : plaques découpées selon les cadres annotés -> lecture exacte (série ET numéro) ?
2. Chaîne complète : image entière -> détection YOLOv9 -> OCR -> la bonne plaque est-elle parmi les lectures ?
"""
import csv
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mawqif_vision import plaques  # noqa: E402
from mawqif_vision.moteur import Moteur  # noqa: E402

donnees, prepare = Path(sys.argv[1]), Path(sys.argv[2])
test = list(csv.DictReader(open(prepare / "test.csv", encoding="utf-8")))
moteur = Moteur()

justes, erreurs = 0, []
for r in test:
    lu = moteur.ocr.run_one(cv2.cvtColor(cv2.imread(str(prepare / r["image_path"])), cv2.COLOR_BGR2RGB)).plate
    attendu = plaques.depuis_ocr(r["plate_text"])
    if plaques.depuis_ocr(lu) == attendu:
        justes += 1
    else:
        erreurs.append(f"{r['image_path']} : {attendu} lu {lu}")
print(f"OCR seul : {justes}/{len(test)} = {100 * justes / len(test):.1f} %")
print("\n".join("  " + e for e in erreurs))

justes = autres = 0
debut = time.perf_counter()
for r in test:
    image = donnees / "test" / "img" / (Path(r["image_path"]).stem.split("-", 1)[1] + ".jpg")
    lues = [x.plaque for x in moteur.lire(cv2.imread(str(image))) if x.plaque]
    attendu = plaques.depuis_ocr(r["plate_text"])
    justes += attendu in lues
    autres += sum(1 for x in lues if x != attendu)
duree = 1000 * (time.perf_counter() - debut) / len(test)
print(f"chaîne complète : {justes}/{len(test)} = {100 * justes / len(test):.1f} % ; "
      f"autres lectures : {autres} ; {duree:.0f} ms par image (CPU, image d'origine)")
