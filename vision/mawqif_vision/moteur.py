"""Détection des plaques (YOLOv9, ONNX) puis lecture (OCR entraîné pour les plaques tunisiennes, ONNX).

Tout tourne sur CPU avec ONNX Runtime : même code sur un PC et sur la Raspberry Pi.
"""
from __future__ import annotations

import os
from pathlib import Path

import cv2
import numpy as np
from fast_plate_ocr import LicensePlateRecognizer
from open_image_models import LicensePlateDetector

from . import plaques
from .suivi import Lecture

MODELES = Path(os.environ.get("VISION_MODELES", Path(__file__).resolve().parent.parent / "models"))
DETECTEUR = os.environ.get("VISION_DETECTEUR", "yolo-v9-t-384-license-plate-end2end")


class Moteur:
    def __init__(self, seuil_detection: float = 0.4, marge: float = 0.04):
        cpu = ["CPUExecutionProvider"]
        self.detecteur = LicensePlateDetector(detection_model=DETECTEUR, conf_thresh=seuil_detection, providers=cpu)
        self.ocr = LicensePlateRecognizer(
            onnx_model_path=MODELES / "plaques-tn.onnx",
            plate_config_path=MODELES / "plaques-tn_plate_config.yaml",
            providers=cpu,
        )
        self.marge = marge

    def lire(self, image_bgr: np.ndarray) -> list[Lecture]:
        """Toutes les plaques de l'image, lues (ou None si illisible / pas au format tunisien)."""
        h, w = image_bgr.shape[:2]
        boites, morceaux = [], []
        for d in self.detecteur.predict(image_bgr):
            b = d.bounding_box
            mx, my = int((b.x2 - b.x1) * self.marge), int((b.y2 - b.y1) * self.marge)
            x1, y1 = max(0, b.x1 - mx), max(0, b.y1 - my)
            x2, y2 = min(w, b.x2 + mx), min(h, b.y2 + my)
            if x2 - x1 < 8 or y2 - y1 < 4:
                continue
            boites.append((int(x1), int(y1), int(x2), int(y2)))
            morceaux.append(cv2.cvtColor(image_bgr[y1:y2, x1:x2], cv2.COLOR_BGR2RGB))
        if not morceaux:
            return []
        lectures = []
        for boite, p in zip(boites, self.ocr.run(morceaux, return_confidence=True)):
            texte = p.plate
            probs = np.asarray(p.char_probs).reshape(-1)[: len(texte)] if p.char_probs is not None else None
            confiance = float(probs.min()) if probs is not None and len(probs) else 0.0
            lectures.append(Lecture(boite, plaques.depuis_ocr(texte), confiance))
        return lectures
