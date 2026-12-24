"""Flux vidéo annoté (MJPEG sur HTTP) : plaques encadrées, lecture en cours, dernier passage.

  GET /stream.mjpg   flux continu (balise <img> de l'application exploitant)
  GET /snapshot.jpg  dernière image annotée
  GET /health        état en JSON (images par seconde, dernier passage)

Si VISION_STREAM_TOKEN est défini, chaque requête doit porter ?token=<valeur> (le flux montre des plaques :
il ne doit pas être ouvert à tout le réseau).
"""
from __future__ import annotations

import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

from .suivi import ENTREE, Piste, Suivi

VERT, ORANGE, ROUGE, BLANC, NOIR = (60, 180, 75), (0, 150, 255), (40, 40, 220), (255, 255, 255), (0, 0, 0)


def annoter(image: np.ndarray, suivi: Suivi, dernier: dict | None, ips: float) -> np.ndarray:
    img = image.copy()
    for p in suivi.pistes:
        _piste(img, p, suivi.votes_min)
    h, w = img.shape[:2]
    cv2.rectangle(img, (0, h - 34), (w, h), NOIR, -1)
    texte = f"{ips:4.1f} img/s"
    if dernier:
        sens = "ENTREE" if dernier["event"] == ENTREE else "SORTIE"
        texte += f"   dernier passage : {sens} {dernier['plate']}  {dernier['ts'][11:19]} UTC"
    cv2.putText(img, texte, (10, h - 11), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BLANC, 1, cv2.LINE_AA)
    return img


def _piste(img: np.ndarray, p: Piste, votes_min: int) -> None:
    x1, y1, x2, y2 = p.boite
    plaque, n = p.meilleure()
    if p.publiee:
        couleur, texte = VERT, f"{plaque}  OK"
    elif plaque:
        couleur, texte = ORANGE, f"{plaque}  {min(n, votes_min)}/{votes_min}"
    else:
        couleur, texte = ROUGE, "illisible"
    cv2.rectangle(img, (x1, y1), (x2, y2), couleur, 2)
    (tw, th), _ = cv2.getTextSize(texte, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
    y = max(th + 8, y1)
    cv2.rectangle(img, (x1, y - th - 8), (x1 + tw + 8, y), couleur, -1)
    cv2.putText(img, texte, (x1 + 4, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BLANC, 2, cv2.LINE_AA)


class Diffusion:
    """Dernière image JPEG, partagée entre la boucle vidéo et les clients HTTP."""

    def __init__(self):
        self._cond = threading.Condition()
        self._jpeg: bytes | None = None
        self._n = 0
        self.etat: dict = {"ips": 0.0, "dernier": None, "source": None}

    def publier(self, image: np.ndarray, qualite: int = 75) -> None:
        ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, qualite])
        if ok:
            with self._cond:
                self._jpeg, self._n = buf.tobytes(), self._n + 1
                self._cond.notify_all()

    def attendre(self, vu: int, delai: float = 5.0) -> tuple[int, bytes | None]:
        with self._cond:
            self._cond.wait_for(lambda: self._n != vu, timeout=delai)
            return self._n, self._jpeg


def servir(diffusion: Diffusion, port: int, jeton: str | None, hote: str = "0.0.0.0") -> ThreadingHTTPServer:
    class Gestionnaire(BaseHTTPRequestHandler):
        server_version = "mawqif-vision"

        def log_message(self, *_):  # pas de journal par requête
            pass

        def _autorise(self) -> bool:
            if not jeton:
                return True
            donne = parse_qs(urlparse(self.path).query).get("token", [""])[0]
            return hmac.compare_digest(donne.encode(), jeton.encode())

        def _entetes(self, code: int, type_: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

        def do_GET(self):  # noqa: N802 (nom imposé par http.server)
            chemin = urlparse(self.path).path
            if not self._autorise():
                self._entetes(401, "text/plain; charset=utf-8")
                self.wfile.write(b"jeton manquant ou faux\n")
                return
            if chemin == "/health":
                self._entetes(200, "application/json")
                self.wfile.write(json.dumps(diffusion.etat).encode())
            elif chemin == "/snapshot.jpg":
                _, jpeg = diffusion.attendre(-1, 0)
                if jpeg is None:
                    self._entetes(503, "text/plain; charset=utf-8")
                    self.wfile.write(b"pas encore d'image\n")
                    return
                self._entetes(200, "image/jpeg")
                self.wfile.write(jpeg)
            elif chemin == "/stream.mjpg":
                self._entetes(200, "multipart/x-mixed-replace; boundary=image")
                vu = -1
                try:
                    while True:
                        vu, jpeg = diffusion.attendre(vu)
                        if jpeg is None:
                            continue
                        self.wfile.write(b"--image\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass  # client parti
            else:
                self._entetes(404, "text/plain; charset=utf-8")
                self.wfile.write(b"introuvable\n")

    serveur = ThreadingHTTPServer((hote, port), Gestionnaire)
    serveur.daemon_threads = True
    threading.Thread(target=serveur.serve_forever, daemon=True, name="flux-http").start()
    return serveur


class Compteur:
    """Images par seconde, moyenne glissante."""

    def __init__(self):
        self._t, self.ips = time.monotonic(), 0.0

    def tic(self) -> float:
        t = time.monotonic()
        dt, self._t = t - self._t, t
        if dt > 0:
            self.ips = 0.9 * self.ips + 0.1 * (1 / dt) if self.ips else 1 / dt
        return self.ips
