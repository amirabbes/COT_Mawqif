#!/usr/bin/env python3
"""
Passerelle Mawqif (Raspberry Pi) : caméra d'entrée + barrière (servo), reliées au backend local et au backend AWS.

  caméra -> plaque lue (camera.py) -> MQTT vehicle_entered -> le backend cherche la réservation
  servo  <- signature vérifiée (barriere.py) <- MQTT commande signée <- le backend accepte

La Pi se connecte elle-même aux brokers : son adresse IP n'a aucune importance.
Réglages : variables d'environnement (voir gateway.env.example).
"""
import logging
import os
import signal
import sys
import threading

from barriere import Barriere, Servo
from camera import surveiller
from lien import Lien

log = logging.getLogger("mawqif-gateway")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    env = os.environ.get
    parking = env("PARKING_ID") or "parking-1"
    brokers = [(nom, env(f"{nom}_URL"), env(f"{nom}_PASSWORD")) for nom in ("LOCAL", "CLOUD")]
    brokers = [b for b in brokers if b[1] and b[2]]
    if not brokers:
        sys.exit("Aucun broker configuré : voir /etc/mawqif-gateway.env")

    def liens(objet: str) -> list[Lien]:
        """Une connexion par objet et par broker : chaque objet a ainsi son propre statut en ligne / hors ligne."""
        return [Lien(nom, url, env("MQTT_USER") or "gateway", mdp, objet, parking) for nom, url, mdp in brokers]

    passerelle, camera, barriere = liens("passerelle"), liens("camera-entree"), liens("barriere")
    cles = {nom: env(f"{nom}_COMMAND_KEY") for nom, _, _ in brokers}
    porte = Barriere(Servo(), barriere, cles, parking, float(env("BARRIER_OPEN_S") or 5))

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    for lien in passerelle + barriere:
        lien.demarrer()
    fil_camera = threading.Thread(target=surveiller, args=(camera, parking, stop), daemon=True)
    fil_camera.start()

    while not stop.wait(60):  # battement : met à jour « vu pour la dernière fois »
        for lien in passerelle + barriere + camera:
            lien.annoncer()

    fil_camera.join(5)
    porte.fermer()
    for lien in passerelle + barriere + camera:
        lien.arreter()


if __name__ == "__main__":
    main()
