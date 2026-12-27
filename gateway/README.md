# Passerelle Raspberry Pi : caméra, barrière, MQTT

```
caméra ──> lecture de la plaque ──> MQTT vehicle_entered ──> backend : réservation à cette heure ?
servo  <── signature vérifiée   <── MQTT commande signée  <──────────── oui
```

La Pi ne décide jamais : elle envoie la plaque, et n'ouvre que sur une commande signée du backend.

| Fichier | Rôle |
|---|---|
| `mawqif_gateway.py` | programme principal : relie la caméra, la barrière et les brokers |
| `camera.py` | images de la caméra, lecture des plaques (modèles de [`vision/`](../vision/README.md)), envoi de la plaque |
| `barriere.py` | vérification de la commande (signature, expiration, rejeu) et mouvement du servo |
| `lien.py` | connexion MQTT permanente : statut en ligne / hors ligne, reconnexion |
| `install.sh`, `mawqif-gateway.service`, `gateway.env.example`, `requirements.txt` | installation, service, réglages, dépendances |
| `tests/` | tests de la barrière sans matériel |

Dans la console exploitant (onglet **Objets**) la Pi apparaît comme trois objets : `passerelle`, `camera-entree`, `barriere`.
Si on coupe le courant ou le réseau, le broker les passe hors ligne (*Last Will*, moins de 10 s). L'adresse IP de la Pi
n'a aucune importance : c'est elle qui se connecte.

## Branchement

| Servo | Raspberry Pi |
|---|---|
| signal (orange ou jaune) | broche 12 (GPIO18) |
| + (rouge) | 5 V, de préférence une alimentation séparée : un servo bloqué peut faire redémarrer la Pi |
| − (marron ou noir) | GND, commun avec la Pi (broche 14) |

Caméra : module Raspberry Pi (nappe CSI) ou webcam USB, détectée automatiquement.

## Installer

Sur la Pi, avec Internet, depuis le dépôt (ou les dossiers `gateway/` et `vision/` copiés côte à côte) :

```bash
sudo bash gateway/install.sh
sudo nano /etc/mawqif-gateway.env
sudo systemctl restart mawqif-gateway
```

Le fichier de réglages n'est jamais remplacé : après une mise à jour, y ajouter les nouvelles lignes de `gateway.env.example`.

| Réglage | PC local | AWS |
|---|---|---|
| `*_URL` | `mqtt://<nom-du-PC>.local:1883` | `wss://<domaine>/mqtt` |
| `*_PASSWORD` | `MQTT_GATEWAY_PASSWORD` du `.env` | `terraform output -raw gateway_mqtt_password` |
| `*_COMMAND_KEY` | `dev-only-change-me` | `aws ssm get-parameter --region eu-west-3 --name /mawqif/command_signing_key --with-decryption --query Parameter.Value --output text` |

Sans `*_COMMAND_KEY`, la barrière refuse toutes les commandes de ce backend.

- Internet est nécessaire pour AWS (Wi-Fi : `sudo nmcli --ask device wifi connect "<nom du réseau>"`) ; la Pi se met
  alors à l'heure seule. L'heure doit être juste : les commandes expirent après 10 s.
- Pour le PC local, un câble direct suffit ; le pare-feu Windows doit autoriser le port 1883.

## Vérifier

```bash
journalctl -u mawqif-gateway -f      # « connecté », « caméra : prête », « plaque lue », « ouverture »
```

- Régler la caméra : définir `VISION_STREAM_TOKEN`, puis ouvrir `http://<pi>:8091/stream.mjpg?token=<valeur>`.
- `camera-entree` passe hors ligne (avec une alerte) si la caméra est absente, ne donne plus d'image pendant 5 s, ou
  ne voit que du noir. La nappe se branche Pi éteinte : après l'avoir remise, redémarrer la Pi.
- Un servo n'a pas de retour : `barriere` en ligne veut dire que la Pi peut le commander, pas qu'il a bougé.
- Tester le servo seul : bouton « Ouvrir la barrière » de la console exploitant.
- Régler les positions : `SERVO_CLOSED_DEG`, `SERVO_OPEN_DEG` ; durée d'ouverture : `BARRIER_OPEN_S`.
- La même voiture est refusée tant qu'elle est « à l'intérieur ». Une réservation ne sert qu'une fois.
- Tests sans matériel : `python -m pytest -q` dans `gateway/`.
