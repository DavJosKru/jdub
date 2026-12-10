output "nodes" {
  description = "The names of the nodes, in the order they start."
  value       = local.names
}

output "network" {
  description = "The name of the cluster's network."
  value       = docker_network.cluster.name
}

output "kubeconfig" {
  description = "The cluster's kubeconfig, with the cluster's name for its cluster, user and context."
  value       = local.kubeconfig
  sensitive   = true
}

output "kubeconfig_path" {
  description = "Where the kubeconfig file is, or empty when the network has no way out and so no file is made."
  value       = var.isolated ? "" : one(local_file.kubeconfig[*].filename)
}

output "api" {
  description = "The address the API answers on, on this computer."
  value       = var.isolated ? "" : local.server
}
