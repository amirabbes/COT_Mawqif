"""Caméra d'entrée : lit les plaques et publie vehicle_entered. La reconnaissance est celle de vision/mawqif_vision."""
import logging
import os
import sys
import threading
import time
from pathlib import Path

# Dépôt : ../vision ; sur la Pi, install.sh copie mawqif_vision à côté de ce fichier.
sys.path.append(str(Path(__file__).resolve().parent.parent / "vision"))
log = logging.getLogger("mawqif-gateway")


def ouvrir(source: str):
    """Renvoie une fonction qui donne la prochaine image (BGR), et une fonction de fermeture.

    source : csi (module caméra Raspberry Pi), un numéro (caméra USB) ou un fichier vidéo ; vide = détection.
    """
    if source in ("", "csi"):
        try:
            from picamera2 import Picamera2
            if Picamera2.global_camera_info():
                cam = Picamera2()
                cam.configure(cam.create_video_configuration({"size": (1640, 1232), "format": "RGB888"}))  # champ complet
                cam.start()
                return cam.capture_array, cam.close  # « RGB888 » de libcamera est du BGR en mémoire, comme OpenCV
        except ImportError:
            pass
        if source == "csi":
            raise RuntimeError("caméra CSI introuvable")
    import cv2
    cap = cv2.VideoCapture(int(source or 0) if source.isdigit() or not source else source)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # toujours l'image la plus récente
    if not cap.isOpened():
        raise RuntimeError("aucune caméra trouvée")

    def lire():
        ok, image = cap.read()
        if not ok:
            raise RuntimeError("la caméra ne répond plus")
        return image
    return lire, cap.release


def surveiller(liens: list, parking: str, stop: threading.Event) -> None:
    """Boucle sans fin ; caméra débranchée : l'objet camera-entree passe hors ligne et on réessaie."""
    from mawqif_vision.flux import Compteur, Diffusion, annoter, servir
    from mawqif_vision.moteur import Moteur
    from mawqif_vision.suivi import Suivi

    moteur, diffusion = Moteur(), Diffusion()
    jeton = os.environ.get("VISION_STREAM_TOKEN")
    if jeton:  # flux annoté pour régler la caméra : http://<pi>:8091/stream.mjpg?token=<jeton>
        servir(diffusion, 8091, jeton)
    while not stop.is_set():
        fermer = None
        try:
            lire, fermer = ouvrir(os.environ.get("CAMERA") or "")
            log.info("caméra : prête")
            for lien in liens:
                lien.demarrer()
            # Environ 2 images par seconde (voir la pause plus bas) : une plaque reste suivie 3 s entre deux lectures.
            suivi, compteur, debut = Suivi(perdue_apres_s=3.0), Compteur(), time.monotonic()
            while not stop.is_set():
                image = lire()
                for e in suivi.maj(moteur.lire(image), time.monotonic() - debut):
                    log.info("plaque lue : %s (confiance %.2f)", e.plaque, e.confiance)
                    message = {"event": e.type, "parking": parking, "plate": e.plaque, "confidence": round(e.confiance, 3)}
                    for lien in liens:
                        lien.publier("datum", message)
                    diffusion.etat["dernier"] = {**message, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                diffusion.etat["ips"] = round(compteur.tic(), 1)
                if jeton:
                    diffusion.publier(annoter(image, suivi, diffusion.etat["dernier"], compteur.ips))
                stop.wait(0.3)  # sans pause, la Pi occupe ses 4 coeurs et chauffe (77 °C mesurés)
        except Exception as e:  # noqa: BLE001 : une panne de caméra ne doit jamais arrêter la barrière
            log.warning("caméra : %s, nouvel essai dans 10 s", e)
            for lien in liens:
                lien.arreter()
            stop.wait(10)
        finally:
            if fermer:
                fermer()
