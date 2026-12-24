"""Service vision de la passerelle : lit la vidéo de la caméra d'entrée, reconnaît les plaques tunisiennes,
publie les passages en MQTT et diffuse le flux annoté.

  python -m mawqif_vision --source video.mp4 --boucle            # fichier (vidéo filmée au téléphone)
  python -m mawqif_vision --source 0                             # webcam
  python -m mawqif_vision --source rtsp://192.168.1.20/flux      # caméra IP
  python -m mawqif_vision --source video.mp4 --sans-mqtt --sortie-video annotee.mp4

Variables : VISION_SOURCE, PARKING_ID, VISION_CAMERA, VISION_SENS, VISION_STREAM_TOKEN, MQTT_HOST, MQTT_PORT,
MQTT_CA, MQTT_CERT, MQTT_KEY (mTLS), MQTT_USER, MQTT_PASSWORD.
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import time

import cv2

from .flux import Compteur, Diffusion, annoter, servir
from .moteur import Moteur
from .suivi import Suivi

LOG = logging.getLogger("vision")


def arguments() -> argparse.Namespace:
    env = os.environ.get
    a = argparse.ArgumentParser(prog="mawqif_vision", description=__doc__.split("\n\n")[0])
    a.add_argument("--source", default=env("VISION_SOURCE", "0"), help="fichier vidéo, numéro de webcam ou URL rtsp/http")
    a.add_argument("--boucle", action="store_true", default=env("VISION_BOUCLE") == "true", help="rejouer le fichier")
    a.add_argument("--parking", default=env("PARKING_ID", "parking-1"))
    a.add_argument("--camera", default=env("VISION_CAMERA", "camera-entree"), help="thingId publié")
    a.add_argument("--sens", default=env("VISION_SENS", "entree"), choices=["entree", "sortie", "auto"])
    a.add_argument("--axe", default=env("VISION_AXE", "y+"), choices=["x+", "x-", "y+", "y-"],
                   help="sens=auto : direction d'une voiture qui entre, dans l'image")
    a.add_argument("--votes", type=int, default=int(env("VISION_VOTES", "3")), help="lectures identiques exigées")
    a.add_argument("--max-ips", type=float, default=float(env("VISION_MAX_IPS", "10")),
                   help="images analysées par seconde au plus (source en direct)")
    a.add_argument("--largeur-max", type=int, default=1280, help="les images plus larges sont réduites")
    a.add_argument("--port", type=int, default=int(env("VISION_PORT", "8091")), help="flux annoté (0 : aucun)")
    a.add_argument("--sans-mqtt", action="store_true", help="afficher les passages sans les publier")
    a.add_argument("--sortie-video", help="enregistrer la vidéo annotée (mp4)")
    a.add_argument("--rapide", action="store_true", help="fichier : analyser aussi vite que possible (pas en temps réel)")
    return a.parse_args()


def ouvrir(source: str) -> tuple[cv2.VideoCapture, bool]:
    """Renvoie la capture et True si c'est un fichier (temps = temps de la vidéo, pas l'horloge)."""
    if source.isdigit():
        return cv2.VideoCapture(int(source)), False
    fichier = "://" not in source
    if fichier and not os.path.exists(source):
        raise SystemExit(f"source introuvable : {source}")
    return cv2.VideoCapture(source), fichier


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s : %(message)s")
    args = arguments()
    moteur = Moteur()
    suivi = Suivi(votes_min=args.votes, sens=args.sens, axe=args.axe)
    diffusion = Diffusion()
    diffusion.etat.update(source=args.source if "://" not in args.source else args.source.split("://")[0] + "://…",
                          camera=args.camera, parking=args.parking)
    if args.port:
        servir(diffusion, args.port, os.environ.get("VISION_STREAM_TOKEN") or None)
        LOG.info("flux annoté : http://<passerelle>:%d/stream.mjpg", args.port)
    publication = None
    if not args.sans_mqtt:
        from .publication import Publication
        publication = Publication(args.camera, args.parking)

    arret = []
    signal.signal(signal.SIGTERM, lambda *_: arret.append(1))
    cap, fichier = ouvrir(args.source)
    ecrivain, compteur, debut, decalage, t = None, Compteur(), time.monotonic(), 0.0, 0.0
    decalage_horloge = 0.0  # retard pris sur la vidéo quand l'analyse est plus lente qu'elle
    try:
        while not arret:
            ok, image = cap.read()
            if not ok:
                if fichier and args.boucle:
                    decalage = t + 1.0  # le temps continue d'avancer d'une boucle à l'autre
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                if fichier:
                    break
                LOG.warning("caméra muette, nouvel essai dans 2 s")
                time.sleep(2)
                cap.release()
                cap, _ = ouvrir(args.source)
                continue
            if fichier:
                t = decalage + cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
                if not args.rapide:
                    # Pas plus vite que la vidéo (flux annoté lisible). Si la machine est plus lente, on analyse quand
                    # même chaque image, en prenant du retard : sauter des images ferait perdre des lectures, alors
                    # qu'un fichier n'a pas de « direct » à suivre. Le temps du suivi est celui de la vidéo.
                    avance = (t - decalage_horloge) - (time.monotonic() - debut)
                    if avance > 0:
                        time.sleep(avance)
                    else:
                        decalage_horloge += avance  # retard accepté (avance < 0) : on repart de là, sans rattrapage
            else:
                t = time.monotonic() - debut
                if compteur.ips and compteur.ips > args.max_ips:
                    time.sleep(max(0.0, 1 / args.max_ips - 1 / compteur.ips))
            h, w = image.shape[:2]
            if w > args.largeur_max:
                image = cv2.resize(image, (args.largeur_max, int(h * args.largeur_max / w)))

            for e in suivi.maj(moteur.lire(image), t):
                msg = publication.publier(e) if publication else {
                    "event": e.type, "parking": args.parking, "plate": e.plaque,
                    "confidence": round(e.confiance, 3), "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                diffusion.etat["dernier"] = msg
                LOG.info("passage : %s %s (%d lectures, confiance %.2f)", e.type, e.plaque, e.votes, e.confiance)

            diffusion.etat["ips"] = round(compteur.tic(), 1)
            annotee = annoter(image, suivi, diffusion.etat["dernier"], compteur.ips)
            diffusion.publier(annotee)
            if args.sortie_video:
                if ecrivain is None:
                    ips = cap.get(cv2.CAP_PROP_FPS) or 25
                    ecrivain = cv2.VideoWriter(args.sortie_video, cv2.VideoWriter_fourcc(*"mp4v"), ips,
                                               (annotee.shape[1], annotee.shape[0]))
                ecrivain.write(annotee)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        if ecrivain is not None:
            ecrivain.release()
        if publication:
            publication.fermer()


if __name__ == "__main__":
    main()
