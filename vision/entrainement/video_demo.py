"""Vidéo de démonstration en attendant les vidéos filmées : des voitures du jeu de test « approchent » de la caméra.

  python video_demo.py <dossier du jeu de données> ../videos/demo.mp4 0,1,10,14,47,53,65,101

Pour chaque photo : zoom progressif vers la plaque (la voiture grossit) et descente dans l'image, 2,5 s à 15 i/s,
quelques images floues (flou de bougé), puis 1 s de rue vide. Les plaques choisies ne sont pas dans l'entraînement.
La vidéo montre de vraies plaques : elle reste hors de git (vision/videos est ignoré).
"""
import json
import os
import sys

import cv2
import numpy as np

LARGEUR, HAUTEUR, IPS = 1280, 720, 15

donnees, sortie, ids = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
video = cv2.VideoWriter(sortie, cv2.VideoWriter_fourcc(*"mp4v"), IPS, (LARGEUR, HAUTEUR))
hasard = np.random.default_rng(1)
for k in ids:
    img = cv2.imread(os.path.join(donnees, "test", "img", f"{k}.jpg"))
    ann = json.load(open(os.path.join(donnees, "test", "ann", f"{k}.jpg.json"), encoding="utf-8"))
    (x1, y1), (x2, y2) = ann["objects"][0]["points"]["exterior"]
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    h, w = img.shape[:2]
    n = int(2.5 * IPS)
    for i in range(n):
        a = i / (n - 1)
        z = 0.55 + 0.45 * a  # la voiture grossit en approchant
        ch = min(h, w * HAUTEUR / LARGEUR) / (1 + z)  # cadre 16:9, même échelle en x et en y
        cw = ch * LARGEUR / HAUTEUR
        ox = min(max(0, cx - cw / 2), w - cw)
        oy = min(max(0, cy - ch * (0.25 + 0.5 * a)), h - ch)  # la plaque descend dans l'image
        e = LARGEUR / cw
        image = cv2.warpAffine(img, np.float32([[e, 0, -ox * e], [0, e, -oy * e]]), (LARGEUR, HAUTEUR),
                               borderMode=cv2.BORDER_REPLICATE)
        if hasard.random() < 0.15:
            image = cv2.GaussianBlur(image, (9, 9), 0)
        video.write(image)
    for _ in range(IPS):
        video.write(np.full((HAUTEUR, LARGEUR, 3), 60, np.uint8))
video.release()
print("vidéo :", sortie)
