output "urls" {
  description = "Adresses du site une fois le déploiement terminé (compter 10 à 15 minutes après apply)."
  value = {
    automobiliste = "https://www.${local.domain}"
    exploitant    = "https://admin.${local.domain}"
    api           = "https://api.${local.domain}/v1/health"
    iam           = "https://iam.${local.domain}/v1/health"
  }
}

output "elastic_ip" {
  description = "Adresse IP publique fixe du serveur (ClouDNS la reçoit automatiquement via Dynamic DNS)."
  value       = aws_eip.this.public_ip
}

output "instance_id" {
  value = aws_instance.this.id
}

output "status_command" {
  description = "Suivre l'avancement du déploiement (aucun accès SSH nécessaire)."
  value       = "aws ssm get-parameter --region ${var.region} --name ${local.prefix}/status --query Parameter.Value --output text"
}

output "update_command" {
  description = "Redéployer la dernière version de la branche (après un git push)."
  value       = "aws ssm send-command --region ${var.region} --document-name ${aws_ssm_document.update.name} --instance-ids ${aws_instance.this.id}"
}

output "shell_command" {
  description = "Ouvrir un terminal sur le serveur (nécessite le plugin Session Manager de l'AWS CLI)."
  value       = "aws ssm start-session --region ${var.region} --target ${aws_instance.this.id}"
}

output "admin_password" {
  description = "Mot de passe du compte « admin » : terraform output -raw admin_password"
  value       = random_password.seed["admin"].result
  sensitive   = true
}

output "operator_password" {
  description = "Mot de passe du compte « operator »."
  value       = random_password.seed["operator"].result
  sensitive   = true
}

output "driver_password" {
  description = "Mot de passe du compte « driver »."
  value       = random_password.seed["driver"].result
  sensitive   = true
}

output "gateway_mqtt_url" {
  description = "Adresse du broker pour la Raspberry Pi (MQTT sur WebSocket sécurisé)."
  value       = "wss://${local.domain}/mqtt"
}

output "gateway_mqtt_password" {
  description = "Mot de passe du compte MQTT « gateway » : terraform output -raw gateway_mqtt_password"
  value       = random_password.mqtt_gateway.result
  sensitive   = true
}
