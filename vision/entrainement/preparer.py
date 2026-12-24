"""Prépare les données d'entraînement de l'OCR à partir du jeu « Tunisian Licensed Plates » et de nos étiquettes.

  python preparer.py <dossier du jeu de données> <dossier de sortie>

Le jeu (format Supervisely : train/img, train/ann, test/img, test/ann) donne le cadre de chaque plaque, pas son
texte : le texte vient de etiquettes.csv (lu sur les photos, plaque par plaque). Pour chaque image étiquetée, la plaque
est découpée selon son cadre et enregistrée avec son étiquette au format du modèle (« 123T4567 », T = تونس).

- validation : 28 plaques distinctes du jeu train, tirées au hasard (graine fixe), jamais vues à l'entraînement ;
- test : les images du jeu test, SAUF celles dont la plaque apparaît aussi dans train (même voiture filmée
  plusieurs fois) : le test ne mesure que des plaques jamais vues.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

import cv2

ICI = Path(__file__).resolve().parent


def vers_ocr(plaque: str) -> str:
    serie, _, numero = plaque.split()
    return f"{serie}T{numero}"


def decouper(donnees: Path, image: str):
    ann = json.loads((donnees / image.replace("/img/", "/ann/")).with_name(Path(image).name + ".json")
                     .read_text(encoding="utf-8"))
    (x1, y1), (x2, y2) = ann["objects"][0]["points"]["exterior"]
    x1, x2 = sorted((x1, x2))
    y1, y2 = sorted((y1, y2))
    img = cv2.imread(str(donnees / image))
    return img[max(0, y1 - 2):y2 + 2, max(0, x1 - 2):x2 + 2]


def main() -> None:
    donnees, sortie = Path(sys.argv[1]), Path(sys.argv[2])
    lignes = [r for r in csv.DictReader(open(ICI / "etiquettes.csv", encoding="utf-8")) if r["plaque"]]
    plaques_train = {r["plaque"] for r in lignes if r["jeu"] == "train"}
    tirage = sorted(vers_ocr(p) for p in plaques_train)  # ordre de l'entraînement du modèle livré
    random.Random(7).shuffle(tirage)
    val = set(tirage[:28])

    jeux: dict[str, list[tuple[str, str]]] = {"train": [], "val": [], "test": []}
    for r in lignes:
        if r["jeu"] == "train":
            jeu = "val" if vers_ocr(r["plaque"]) in val else "train"
        elif r["plaque"] in plaques_train:
            continue  # plaque déjà vue à l'entraînement : exclue du test
        else:
            jeu = "test"
        nom = f"{jeu}/{r['jeu']}-{Path(r['image']).stem}.png"
        (sortie / jeu).mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(sortie / nom), decouper(donnees, r["image"]))
        jeux[jeu].append((nom, vers_ocr(r["plaque"])))

    for jeu, rangs in jeux.items():
        with open(sortie / f"{jeu}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["image_path", "plate_text"])
            w.writerows(rangs)
        print(f"{jeu} : {len(rangs)} plaques")


if __name__ == "__main__":
    main()
