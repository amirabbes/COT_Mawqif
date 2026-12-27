"""Une caméra sans image utile doit être signalée, pas rester « en ligne »."""
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from camera import attendre_image  # noqa: E402

np = pytest.importorskip("numpy")
NOIR, CLAIR = np.zeros((4, 4, 3), np.uint8), np.full((4, 4, 3), 90, np.uint8)


def test_image_noire_refusee():
    with pytest.raises(RuntimeError, match="image noire"):
        attendre_image(lambda: NOIR, threading.Event(), duree_s=0.5)


def test_la_camera_a_le_temps_de_regler_sa_luminosite():
    images = iter([NOIR, NOIR, CLAIR])
    attendre_image(lambda: next(images), threading.Event())
