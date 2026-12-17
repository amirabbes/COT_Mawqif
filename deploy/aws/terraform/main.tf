data "aws_caller_identity" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

# Dernière Amazon Linux 2023 (x86_64). L'AMI est ignorée ensuite (ignore_changes) : pas de remplacement surprise.
data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

locals {
  domain = var.domain
  prefix = "/${var.project}"

  compose_url = var.compose_version == "latest" ? (
    "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64"
    ) : (
    "https://github.com/docker/compose/releases/download/${var.compose_version}/docker-compose-linux-x86_64"
  )

  git_token_set = nonsensitive(var.git_token != "")

  # Paramètres lus par le serveur au démarrage (SSM Parameter Store) : rien de sensible dans user_data.
  plain_params = {
    domain      = local.domain
    acme_email  = var.acme_email
    repo_url    = var.repo_url
    repo_branch = var.repo_branch
    public_ip   = aws_eip.this.public_ip
  }

  secret_params = merge(
    {
      mongo_password         = random_password.mongo.result
      mqtt_password          = random_password.mqtt.result
      mqtt_gateway_password  = random_password.mqtt_gateway.result
      truststore_password    = random_password.truststore.result
      jwt_secret             = random_password.jwt.result
      command_signing_key    = random_password.command_signing.result
      seed_admin_password    = random_password.seed["admin"].result
      seed_operator_password = random_password.seed["operator"].result
      seed_driver_password   = random_password.seed["driver"].result
      cloudns_dynamic_url    = var.cloudns_dynamic_url
    },
    local.git_token_set ? { git_token = var.git_token } : {}
  )
}

# ---------------------------------------------------------------- Secrets générés (jamais saisis à la main)

resource "random_password" "mongo" {
  length  = 32
  special = false # le mot de passe est intégré à l'URI MongoDB : pas de caractères spéciaux
}

# Compte MQTT des objets distants (Raspberry Pi), aux droits limités (infra/mosquitto/acl_public).
resource "random_password" "mqtt_gateway" {
  length  = 32
  special = false
}

resource "random_password" "mqtt" {
  length  = 32
  special = false
}

resource "random_password" "truststore" {
  length  = 24
  special = false
}

resource "random_password" "jwt" {
  length  = 64
  special = false
}

resource "random_password" "command_signing" {
  length  = 64
  special = false
}

# Comptes de test de l'application (admin, operator, driver) : mots de passe aléatoires, pas admin12345 sur Internet.
resource "random_password" "seed" {
  for_each = toset(["admin", "operator", "driver"])
  length   = 20
  special  = false
}

resource "aws_ssm_parameter" "plain" {
  for_each = local.plain_params

  name  = "${local.prefix}/${each.key}"
  type  = "String"
  value = each.value
}

resource "aws_ssm_parameter" "secret" {
  for_each = nonsensitive(toset(keys(local.secret_params)))

  name  = "${local.prefix}/${each.key}"
  type  = "SecureString"
  value = local.secret_params[each.key]
}

# État du déploiement, écrit par le serveur : aws ssm get-parameter --name /mawqif/status
resource "aws_ssm_parameter" "status" {
  name  = "${local.prefix}/status"
  type  = "String"
  value = "En attente du démarrage du serveur"

  lifecycle {
    ignore_changes = [value]
  }
}

# ---------------------------------------------------------------- Réseau (un VPC dédié, un sous-réseau public)

resource "aws_vpc" "this" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = var.project }
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id

  tags = { Name = var.project }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.this.id
  cidr_block              = "10.20.1.0/24"
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true

  tags = { Name = "${var.project}-public" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }

  tags = { Name = "${var.project}-public" }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# Pare-feu : seuls 80 (redirection + validation Let's Encrypt) et 443 sont ouverts. Pas de SSH : accès par SSM.
resource "aws_security_group" "web" {
  name_prefix = "${var.project}-"
  description = "Mawqif : HTTP et HTTPS"
  vpc_id      = aws_vpc.this.id

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id = aws_security_group.web.id
  description       = "HTTP (redirige vers HTTPS, validation Lets Encrypt)"
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_ingress_rule" "https" {
  security_group_id = aws_security_group.web.id
  description       = "HTTPS"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_ingress_rule" "mqtt" {
  for_each = toset(var.mqtt_allowed_cidrs)

  security_group_id = aws_security_group.web.id
  description       = "MQTT TLS depuis ${each.value}"
  ip_protocol       = "tcp"
  from_port         = 1882
  to_port           = 1882
  cidr_ipv4         = each.value
}

resource "aws_vpc_security_group_egress_rule" "all" {
  security_group_id = aws_security_group.web.id
  description       = "Sortie libre (Docker Hub, GitHub, Lets Encrypt, ClouDNS, AWS)"
  ip_protocol       = "-1"
  cidr_ipv4         = "0.0.0.0/0"
}

# ---------------------------------------------------------------- Droits de l'instance (SSM uniquement)

data "aws_iam_policy_document" "ec2_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "instance" {
  name               = "${var.project}-instance"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

# Session Manager (shell sans SSH) et Run Command (mise à jour).
resource "aws_iam_role_policy_attachment" "ssm_core" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "params" {
  statement {
    sid     = "ReadConfig"
    actions = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath"]
    resources = [
      "arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter${local.prefix}",
      "arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter${local.prefix}/*",
    ]
  }

  statement {
    sid       = "WriteStatus"
    actions   = ["ssm:PutParameter"]
    resources = ["arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter${local.prefix}/status"]
  }
}

resource "aws_iam_role_policy" "params" {
  name   = "config-and-status"
  role   = aws_iam_role.instance.id
  policy = data.aws_iam_policy_document.params.json
}

resource "aws_iam_instance_profile" "instance" {
  name = "${var.project}-instance"
  role = aws_iam_role.instance.name
}

# ---------------------------------------------------------------- Serveur

resource "aws_eip" "this" {
  domain     = "vpc"
  depends_on = [aws_internet_gateway.this]

  tags = { Name = var.project }
}

# Disque de données séparé : images Docker, MongoDB et certificats survivent à un remplacement de l'instance.
resource "aws_ebs_volume" "data" {
  availability_zone = aws_subnet.public.availability_zone
  size              = var.data_volume_gb
  type              = "gp3"
  encrypted         = true

  tags = {
    Name   = "${var.project}-data"
    Backup = var.project
  }
}

resource "aws_instance" "this" {
  ami                         = data.aws_ssm_parameter.al2023.insecure_value
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.instance.name
  associate_public_ip_address = true

  # IMDSv2 obligatoire ; un saut seulement : les conteneurs n'accèdent pas aux identifiants de l'instance.
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_size = 30
    volume_type = "gp3"
    encrypted   = true
  }

  user_data = join("\n", [
    templatefile("${path.module}/user_data_header.sh.tftpl", {
      region         = var.region
      ssm_prefix     = local.prefix
      data_volume_id = aws_ebs_volume.data.id
      compose_url    = local.compose_url
    }),
    file("${path.module}/../scripts/bootstrap.sh"),
  ])
  user_data_replace_on_change = false

  tags = { Name = var.project }

  # Mises à jour de l'application : via Git + SSM (voir README), jamais en recréant le serveur.
  lifecycle {
    ignore_changes = [ami, user_data]
  }

  depends_on = [
    aws_ssm_parameter.plain,
    aws_ssm_parameter.secret,
    aws_ssm_parameter.status,
    aws_iam_role_policy.params,
    aws_route_table_association.public,
  ]
}

resource "aws_volume_attachment" "data" {
  device_name                    = "/dev/sdf"
  volume_id                      = aws_ebs_volume.data.id
  instance_id                    = aws_instance.this.id
  stop_instance_before_detaching = true
}

resource "aws_eip_association" "this" {
  instance_id   = aws_instance.this.id
  allocation_id = aws_eip.this.id
}

# ---------------------------------------------------------------- Mise à jour en une commande

resource "aws_ssm_document" "update" {
  name            = "${var.project}-update"
  document_type   = "Command"
  document_format = "JSON"

  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Mawqif : git pull puis redéploiement (compilation des WAR et des frontends, redémarrage)."
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "update"
      inputs = {
        runCommand     = ["bash /opt/mawqif/deploy/aws/scripts/update.sh"]
        timeoutSeconds = "1800"
      }
    }]
  })
}

# ---------------------------------------------------------------- Sauvegardes et reprise automatique

data "aws_iam_policy_document" "dlm_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["dlm.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "dlm" {
  name               = "${var.project}-snapshots"
  assume_role_policy = data.aws_iam_policy_document.dlm_assume.json
}

resource "aws_iam_role_policy_attachment" "dlm" {
  role       = aws_iam_role.dlm.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSDataLifecycleManagerServiceRole"
}

# Un instantané du disque de données chaque nuit, 7 conservés.
resource "aws_dlm_lifecycle_policy" "data" {
  description        = "${var.project} daily snapshots of the data volume" # ASCII seulement : AWS refuse ":" et les accents ici
  execution_role_arn = aws_iam_role.dlm.arn
  state              = "ENABLED"

  policy_details {
    resource_types = ["VOLUME"]

    target_tags = {
      Backup = var.project
    }

    schedule {
      name = "quotidien"

      create_rule {
        interval      = 24
        interval_unit = "HOURS"
        times         = ["03:00"]
      }

      retain_rule {
        count = 7
      }

      copy_tags = true
    }
  }
}

# Si le matériel sous-jacent tombe en panne, AWS redémarre l'instance ailleurs (même disque, même IP).
resource "aws_cloudwatch_metric_alarm" "recover" {
  alarm_name          = "${var.project}-auto-recovery"
  alarm_description   = "Récupération automatique de l'instance en cas d'échec du contrôle système"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed_System"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  alarm_actions       = ["arn:aws:automate:${var.region}:ec2:recover"]

  dimensions = {
    InstanceId = aws_instance.this.id
  }
}
