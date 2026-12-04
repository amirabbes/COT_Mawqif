variable "region" {
  type        = string
  default     = "eu-west-3"
  description = "Région AWS (Paris par défaut : aucune activation préalable nécessaire)."
}

variable "project" {
  type        = string
  default     = "mawqif"
  description = "Préfixe des noms de ressources et des paramètres SSM (/<project>/...)."

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.project))
    error_message = "project : lettres minuscules, chiffres et tirets (2 à 21 caractères), commence par une lettre."
  }
}

variable "domain" {
  type        = string
  default     = "mawqif.abrdns.com"
  description = "Nom de domaine complet configuré sur ClouDNS (ex. mawqif.abrdns.com), avec CNAME www/admin/api/iam et enregistrement CAA."

  validation {
    condition     = can(regex("^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$", var.domain))
    error_message = "domain doit être un nom de domaine complet valide en minuscules (ex. mawqif.abrdns.com)."
  }
}

variable "cloudns_dynamic_url" {
  type        = string
  sensitive   = true
  description = "URL Dynamic DNS de l'enregistrement A racine sur ClouDNS (ex. https://ipv4.cloudns.net/api/dynamicURL/?q=...)."

  validation {
    condition     = can(regex("^https://ipv4\\.cloudns\\.net/api/dynamicURL/\\?q=.+$", var.cloudns_dynamic_url))
    error_message = "cloudns_dynamic_url doit être l'URL générée par ClouDNS (https://ipv4.cloudns.net/api/dynamicURL/?q=...)."
  }
}

variable "acme_email" {
  type        = string
  description = "E-mail pour Let's Encrypt (alertes d'expiration des certificats)."

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.acme_email))
    error_message = "acme_email doit être une adresse e-mail valide."
  }
}

variable "repo_url" {
  type        = string
  default     = "https://github.com/amirabbes/COT_Mawqif.git"
  description = "Dépôt Git cloné par le serveur (URL https)."
}

variable "repo_branch" {
  type        = string
  default     = "main"
  description = "Branche déployée."
}

variable "git_token" {
  type        = string
  sensitive   = true
  default     = ""
  description = "Jeton GitHub (lecture seule) si le dépôt est privé. Laisser vide pour un dépôt public."
}

variable "instance_type" {
  type        = string
  default     = "t3.small"
  description = "Type d'instance x86_64 de la famille Nitro. t3.small (2 Go) est éligible à l'offre gratuite ; si la mémoire manque, c7i-flex.large (4 Go, aussi éligible, pas dans toutes les régions) ou t3.medium (4 Go, hors offre gratuite)."
}

variable "data_volume_gb" {
  type        = number
  default     = 20
  description = "Taille du disque de données (images Docker, MongoDB, certificats), conservé si l'instance est recréée."
}

variable "compose_version" {
  type        = string
  default     = "latest"
  description = "Version du plugin Docker Compose (ex. v2.40.3) ou « latest »."
}

variable "mqtt_allowed_cidrs" {
  type        = list(string)
  default     = []
  description = "Adresses autorisées à joindre le broker MQTT TLS (port 1882), ex. l'IP publique de la Raspberry Pi : [\"41.226.1.2/32\"]. Vide = broker fermé."

  validation {
    condition     = alltrue([for c in var.mqtt_allowed_cidrs : can(cidrnetmask(c))])
    error_message = "mqtt_allowed_cidrs : chaque entrée doit être un CIDR IPv4 valide, ex. 41.226.1.2/32."
  }
}
