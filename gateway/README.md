# Passerelle Raspberry Pi

Au démarrage, la Pi se connecte elle-même aux brokers MQTT et apparaît dans la console exploitant (onglet **Objets**,
objet `passerelle`). Son adresse IP n'a aucune importance. Si on coupe le courant ou le réseau, le broker publie son
*Last Will* : l'objet passe hors ligne et une alerte « objet hors ligne » est levée (environ 45 s après la coupure).

| Backend | Adresse | Chiffrement |
|---|---|---|
| PC du même réseau (`docker compose up -d`) | `mqtt://<nom-du-PC>.local:1883` | non (réseau local, mot de passe) |
| AWS | `wss://<domaine>/mqtt` (port 443, Caddy puis Mosquitto) | TLS, certificat Let's Encrypt |

La Pi utilise le compte MQTT `gateway`, limité par `infra/mosquitto/acl_public` sur l'accès public : elle publie des
statuts, des mesures et des alertes, et ne peut jamais commander la barrière.

## Installer

1. Sur la Pi : copier ce dossier puis `sudo bash install.sh`.
2. Remplir `/etc/mawqif-gateway.env` (voir `gateway.env.example`) puis `sudo systemctl restart mawqif-gateway`.

Mot de passe du compte `gateway` :

- PC local : `MQTT_GATEWAY_PASSWORD` dans `.env`, puis `docker compose up -d` ;
- AWS : généré par Terraform. `terraform apply`, mise à jour du serveur, puis `terraform output -raw gateway_mqtt_password`.

## Réseau

- Pour le backend AWS, la Pi a besoin d'Internet (Wi-Fi : `sudo nmcli --ask device wifi connect "<nom du réseau>"`).
  Son horloge se règle alors seule ; tant qu'elle est fausse, le certificat HTTPS est refusé.
- Pour le backend local, un câble direct vers le PC suffit ; sur Windows le pare-feu doit autoriser le port 1883.

## Vérifier

```bash
systemctl status mawqif-gateway
journalctl -u mawqif-gateway -f      # « LOCAL : connecté », « CLOUD : connecté »
```
