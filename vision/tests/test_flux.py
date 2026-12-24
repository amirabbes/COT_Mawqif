"""Serveur du flux annoté : jeton, état, image, flux MJPEG ; annotation des pistes."""
import json
import urllib.error
import urllib.request

import numpy as np
import pytest

from mawqif_vision.flux import Diffusion, annoter, servir
from mawqif_vision.suivi import Lecture, Suivi


@pytest.fixture
def serveur():
    d = Diffusion()
    s = servir(d, 0, "secret", hote="127.0.0.1")  # port 0 : choisi par le système
    yield d, f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def get(url, n=None):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.headers.get("Content-Type"), (r.read(n) if n else r.read())


def test_jeton_obligatoire(serveur):
    _, base = serveur
    for chemin in ("/health", "/snapshot.jpg", "/stream.mjpg", "/health?token=faux"):
        with pytest.raises(urllib.error.HTTPError) as e:
            get(base + chemin)
        assert e.value.code == 401


def test_etat_et_image(serveur):
    d, base = serveur
    d.etat["dernier"] = {"plate": "123 TUN 4567"}
    code, type_, corps = get(base + "/health?token=secret")
    assert (code, type_) == (200, "application/json")
    assert json.loads(corps)["dernier"]["plate"] == "123 TUN 4567"
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/snapshot.jpg?token=secret")
    assert e.value.code == 503  # pas encore d'image
    d.publier(np.zeros((40, 60, 3), np.uint8))
    code, type_, corps = get(base + "/snapshot.jpg?token=secret")
    assert (code, type_) == (200, "image/jpeg") and corps[:2] == b"\xff\xd8"


def test_flux_mjpeg(serveur):
    d, base = serveur
    d.publier(np.zeros((40, 60, 3), np.uint8))
    code, type_, debut = get(base + "/stream.mjpg?token=secret", 200)
    assert code == 200 and type_.startswith("multipart/x-mixed-replace")
    assert debut.startswith(b"--image\r\nContent-Type: image/jpeg")


def test_chemin_inconnu(serveur):
    _, base = serveur
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/admin?token=secret")
    assert e.value.code == 404


def test_annoter_garde_la_taille():
    s = Suivi(votes_min=2)
    s.maj([Lecture((10, 10, 110, 40), "123 TUN 4567", 0.9)], 0.0)
    img = np.zeros((200, 300, 3), np.uint8)
    sortie = annoter(img, s, {"event": "vehicle_entered", "plate": "123 TUN 4567", "ts": "2026-12-12T10:00:00Z"}, 9.5)
    assert sortie.shape == img.shape and sortie.any() and not img.any()  # l'original n'est pas modifié
