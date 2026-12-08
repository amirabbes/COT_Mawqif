# Déploiement sur AWS (Terraform)

Un seul serveur EC2 exécute toute la pile : WildFly sert les deux PWA, l'API (`api-1.0.war`) et l'IAM (`iam-1.0.war`) sur leurs
hôtes virtuels (scripts `.cli` de l'enseignant), avec MongoDB et Mosquitto. **Caddy** termine le HTTPS (certificats Let's Encrypt
automatiques) et transmet à WildFly. Le nom de domaine vient de DuckDNS.

```
Internet ──443──> Caddy ──> WildFly ──┬─ www.<nom>.duckdns.org    PWA automobiliste
                   (TLS)   (hôtes     ├─ admin.<nom>.duckdns.org  PWA exploitant
                            virtuels) ├─ api.<nom>.duckdns.org    api-1.0.war  (REST, WebSocket)
                                      └─ iam.<nom>.duckdns.org    iam-1.0.war  (connexion, comptes)
                           MongoDB, Mosquitto : réseau Docker interne, aucun port public
```

Tout est décrit en code : réseau, pare-feu, serveur, disque, IP fixe, secrets, sauvegardes. **Aucun secret n'est saisi à la main** :
Terraform génère les mots de passe et les clés, les range dans SSM Parameter Store (chiffré), et le serveur les lit au démarrage.

## EC2 ou ECS ?

**EC2** (choix retenu). La pile est un Compose de six conteneurs avec une base de données qui a besoin d'un disque, et le calcul de
capacité des réservations suppose une seule instance du backend. ECS imposerait un répartiteur de charge (≈ 18 $/mois), une base
MongoDB gérée à part (DocumentDB ou Atlas), un registre d'images, de la découverte de services et beaucoup plus d'IAM, sans rien
apporter à cette échelle. Ici : un serveur, ≈ 25 $/mois (gratuit avec les crédits de l'offre gratuite), reprise automatique en cas de panne matérielle, sauvegardes quotidiennes.
ECS devient pertinent si vous visez plusieurs instances du backend ou de la haute disponibilité (il faudrait alors d'abord sortir
MongoDB du serveur et rendre le verrou de réservation distribué).

## À faire une seule fois

1. **AWS** : un compte, et un utilisateur IAM avec les droits d'administration (`AdministratorAccess` suffit pour un projet de cours).
   Créer une clé d'accès puis `aws configure` (région : `eu-west-3`).
2. **Terraform** : `winget install Hashicorp.Terraform`, puis rouvrir le terminal. Pour ouvrir un terminal sur le serveur (facultatif),
   installer aussi le [plugin Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html).
3. **DuckDNS** : sur <https://www.duckdns.org>, créer un nom (par exemple `mawqif`) et noter le **token** affiché en haut de la page.
   Il n'y a rien d'autre à configurer : tous les sous-domaines (`www`, `admin`, `api`, `iam`) pointent automatiquement vers la même IP.
4. **Git** : le serveur clone le dépôt. Faire un `git push` de tout (dont `deploy/`, `docker-compose.aws.yml` et
   `deploy/aws/terraform/.terraform.lock.hcl`). Si le dépôt est privé, créer un jeton GitHub en lecture seule (Contents : Read) et le donner dans `git_token`.

## Déployer

```powershell
cd deploy\aws\terraform
copy terraform.tfvars.example terraform.tfvars    # puis remplir duckdns_subdomain, duckdns_token, acme_email
terraform init
terraform apply                                    # répondre yes
```

`apply` crée l'infrastructure en une minute ; le serveur termine ensuite seul (compilation, certificats) en **10 à 15 minutes**.
Suivre l'avancement sans SSH (la commande exacte est affichée par `terraform output status_command`) :

```powershell
aws ssm get-parameter --region eu-west-3 --name /mawqif/status --query Parameter.Value --output text
```

Message final attendu : `OK ... : https://www.<nom>.duckdns.org ...`. Puis récupérer les mots de passe et ouvrir le site :

```powershell
terraform output urls
terraform output -raw admin_password       # idem : operator_password, driver_password
```

Les comptes `admin`, `operator` et `driver` existent avec ces mots de passe **aléatoires** (pas `admin12345`).
Ils ne sont créés qu'au premier démarrage : modifier la variable plus tard ne change pas un compte existant (le faire depuis l'onglet « Comptes »).

## Mettre à jour l'application

Après un `git push` sur la branche déployée :

```powershell
aws ssm send-command --region eu-west-3 --document-name mawqif-update --instance-ids <id>   # = terraform output update_command
```

Le serveur fait `git pull`, recompile les deux WAR et les frontends, applique la configuration et redémarre ce qui a changé. Les données
sont conservées. Pas besoin de recréer le serveur : `terraform apply` ne sert que pour changer l'infrastructure (taille d'instance, variables).

## Opérations courantes

| Besoin | Commande |
|---|---|
| Terminal sur le serveur | `terraform output shell_command` (pas de port SSH ouvert) |
| Journaux du déploiement | sur le serveur : `/var/log/mawqif/provision.log`, `/var/log/mawqif/bootstrap.log` |
| Journaux d'un service | sur le serveur : `cd /opt/mawqif && docker compose logs caddy wildfly --tail 100` |
| Ouvrir le port MQTT TLS (Raspberry Pi) | variable `mqtt_allowed_cidrs = ["<IP publique>/32"]` puis `terraform apply` |
| Changer la taille de l'instance | variable `instance_type` puis `terraform apply` (le disque de données est conservé) |
| Changer de nom DuckDNS | `terraform destroy` puis nouveau `apply` (la configuration WildFly mémorise le domaine) |
| Tout supprimer | `terraform destroy` (**supprime aussi les données**) |

## Sécurité mise en place

- Seuls les ports 80 et 443 sont ouverts (plus 1882 si vous le demandez). MongoDB, WildFly et la console d'administration ne sont pas publiés.
- Pas de SSH : accès par Session Manager, tracé par AWS. L'instance exige IMDSv2 et n'a des droits que sur ses propres paramètres SSM.
- Disques chiffrés ; instantané quotidien du disque de données (7 conservés) ; redémarrage automatique sur panne matérielle.
- Mots de passe, clés JWT et de signature des commandes de barrière : générés, uniques, jamais dans le dépôt ni dans `user_data`.
- HTTPS partout (HSTS) ; les en-têtes CORS viennent des scripts de l'enseignant, le filtre CORS de l'application est désactivé (`CORS_ENABLED=false`).

À savoir :
- **`terraform.tfstate` contient tous les secrets** (il est ignoré par Git). Le sauvegarder, ne jamais le partager. Pour travailler à
  plusieurs, il faudrait un état distant (bucket S3 chiffré) : je peux l'ajouter.
- Les jetons de rafraîchissement ne sont pas révocables (limite de l'IAM actuelle). Changer `IAM_JWT_SECRET` les invalide tous.
- Les certificats du broker MQTT sont ceux de test générés par `infra/setup-dev.sh` (CA privée) : suffisant pour le projet, à remplacer pour de la production réelle.

## Coût indicatif (eu-west-3)

| Poste | ≈ par mois |
|---|---|
| EC2 `t3.small` (2 Go) | 17 $ (couvert par l'offre gratuite) |
| Disques 30 + 20 Go gp3 | 4 $ |
| IPv4 publique | 4 $ |
| Instantanés | < 1 $ |
| **Total** | **≈ 25 $** |

Le défaut est `t3.small` (2 Go), éligible à l'offre gratuite : les compilations sont faites l'une après l'autre et 4 Go de swap sont ajoutés, mais la première mise en place est plus lente (15 à 20 minutes). Si la mémoire manque (`free -m`, conteneur tué), passer `instance_type` à `c7i-flex.large` (4 Go, éligible, absent de certaines régions : changer `region` au besoin) ou `t3.medium` (hors offre gratuite). Pour limiter la facture, arrêter l'instance
quand elle ne sert pas (le disque et l'IP restent facturés, quelques dollars).

## Dépannage

| Symptôme | Cause probable et action |
|---|---|
| Statut `ECHEC ...` | Lire le journal indiqué (`aws ssm start-session`, puis `tail -n 50 /var/log/mawqif/provision.log`). Une fois corrigé dans le dépôt : `git push` puis la commande de mise à jour. |
| `DuckDNS a repondu : KO` | `duckdns_subdomain` ou `duckdns_token` incorrect : corriger `terraform.tfvars`, `terraform apply`, puis relancer la mise à jour. |
| Navigateur : certificat invalide / site inaccessible | Le domaine ne pointait pas encore ici au moment de la demande, ou Let's Encrypt limite les essais. Attendre 5 à 10 minutes (Caddy réessaie seul), voir `docker compose logs caddy`. |
| Statut figé sur « Compilation et demarrage » | Normal 10 minutes la première fois. Au-delà, vérifier la mémoire (`free -m`) et le journal. |
| `terraform apply` : droits refusés | L'utilisateur AWS configuré n'a pas assez de droits (voir « À faire une seule fois », point 1). |
| `terraform init` modifie `.terraform.lock.hcl` | Normal sur un autre système : le commiter. |
| `terraform output` impossible (autre ordinateur, pas d'état Terraform) | Mots de passe : console AWS → Systems Manager → Parameter Store → `/mawqif/seed_*_password` → « Show decrypted value ». Mise à jour : Run Command → document `mawqif-update` → instance `mawqif`. En ligne de commande : AWS CLI v2 puis `aws login` (connexion par le navigateur, sans clé d'accès). |
| « Identifiants invalides » avec `driver12345` | Normal : en production les mots de passe sont aléatoires (voir ci-dessus). |
| Page affichée mais « Serveur injoignable », certificat Fortinet | Le réseau filtre les domaines de DNS dynamique. Tester en 4G ou depuis un autre réseau. |

## Fichiers

| Fichier | Rôle |
|---|---|
| `terraform/` | Infrastructure (VPC, pare-feu, EC2, disque, IP fixe, IAM, SSM, sauvegardes, alarme de reprise) |
| `scripts/bootstrap.sh` | Premier démarrage : disque, Docker, clone du dépôt (copié dans `user_data` par Terraform) |
| `scripts/provision.sh` | Idempotent : lit SSM, écrit `.env`, DuckDNS, certificats MQTT, démarre la pile, vérifie le HTTPS |
| `scripts/update.sh` | `git pull` puis `provision.sh` (appelé par la commande de mise à jour) |
| `scripts/duckdns-update.sh`, `scripts/boot.sh` | Minuteur DuckDNS ; redémarrage de WildFly après un reboot |
| `Caddyfile` | HTTPS et reverse proxy vers WildFly |
| `../../docker-compose.aws.yml` | Surcouche de production : Caddy, ports fermés, clé de signature |
