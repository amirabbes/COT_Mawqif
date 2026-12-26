"""Barrière : un servomoteur sur GPIO18 (broche 12), ouvert seulement par une commande signée du backend."""
import base64
import hashlib
import hmac
import json
import logging
import os
import threading
import time
from datetime import datetime, timezone

log = logging.getLogger("mawqif-gateway")


class Servo:
    """Servo standard 0-180° (SG90, MG90S...). Le signal est coupé une fois en place : pas de tremblement."""

    def __init__(self):
        from gpiozero import AngularServo  # ici : les tests tournent sans GPIO
        env = os.environ.get
        self.ferme, self.ouvert = float(env("SERVO_CLOSED_DEG") or 0), float(env("SERVO_OPEN_DEG") or 90)
        self._servo = AngularServo(int(env("SERVO_GPIO") or 18), initial_angle=None, min_angle=0, max_angle=180,
                                   min_pulse_width=0.0005, max_pulse_width=0.0025)
        self.tourner(False)

    def tourner(self, ouvrir: bool) -> None:
        self._servo.angle = self.ouvert if ouvrir else self.ferme
        time.sleep(0.6)
        self._servo.detach()


def refus(cmd: dict, cle: str) -> str | None:
    """Raison du refus d'une commande, ou None si elle est valable (règles du contrat MQTT)."""
    donnees = "|".join(cmd[c] for c in ("cmdId", "command", "parking", "issuedAt", "expiresAt"))
    sig = base64.urlsafe_b64encode(hmac.new(cle.encode(), donnees.encode(), hashlib.sha256).digest()).rstrip(b"=")
    if not hmac.compare_digest(sig, str(cmd.get("sig", "")).encode()):
        return "signature invalide"
    if datetime.fromisoformat(cmd["expiresAt"].replace("Z", "+00:00")) < datetime.now(timezone.utc):
        return "commande expirée"
    if cmd["command"] != "open_barrier":
        return "commande inconnue"
    return None


class Barriere:
    def __init__(self, servo, liens: list, cles: dict, parking: str, duree_s: float):
        self.servo, self.liens, self.cles, self.parking, self.duree_s = servo, liens, cles, parking, duree_s
        self._verrou = threading.Lock()
        self._ouverte = False
        self._minuteur = None
        self._vues = set()  # cmdId déjà exécutés : une commande rejouée n'ouvre pas une seconde fois
        for lien in liens:
            lien.sur_commande = self.commande

    def commande(self, lien, payload: bytes) -> None:
        try:
            cmd = json.loads(payload)
            raison = refus(cmd, self.cles.get(lien.nom) or "")
        except (ValueError, KeyError, TypeError, AttributeError):
            log.warning("commande illisible ignorée")
            return
        if not self.cles.get(lien.nom):
            raison = f"{lien.nom}_COMMAND_KEY non configurée"
        if raison:
            log.warning("%s : ouverture refusée (%s)", lien.nom, raison)
            lien.publier("ack", {"cmdId": cmd["cmdId"], "result": "rejected", "reason": raison})
        elif cmd["cmdId"] not in self._vues:
            self._vues.add(cmd["cmdId"])
            log.info("%s : ouverture (%s)", lien.nom, cmd.get("reason", ""))
            lien.publier("ack", {"cmdId": cmd["cmdId"], "result": "executed"})
            # Dans un fil à part : le mouvement du servo ne doit pas bloquer la réception MQTT.
            threading.Thread(target=self.ouvrir, daemon=True).start()

    def ouvrir(self) -> None:
        """Ouvre puis referme après duree_s ; une nouvelle ouverture entre-temps prolonge le délai."""
        with self._verrou:
            if self._minuteur:
                self._minuteur.cancel()
            self._bouger(True)
            self._minuteur = threading.Timer(self.duree_s, self.fermer)
            self._minuteur.daemon = True
            self._minuteur.start()

    def fermer(self) -> None:
        with self._verrou:
            self._bouger(False)

    def _bouger(self, ouvrir: bool) -> None:
        if ouvrir == self._ouverte:
            return
        self.servo.tourner(ouvrir)
        self._ouverte = ouvrir
        for lien in self.liens:
            lien.publier("datum", {"event": "barrier_state", "parking": self.parking,
                                   "state": "open" if ouvrir else "closed"})
