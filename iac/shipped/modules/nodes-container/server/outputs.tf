output "name" {
  description = "The node's container name."
  value       = docker_container.node.name
}

output "config_volume" {
  description = "The volume that holds /etc/rancher/k3s, where k3s writes its kubeconfig."
  value       = docker_volume.config.name
}
