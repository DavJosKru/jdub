variable "common" {
  description = "What every node of the cluster shares."
  type = object({
    cluster       = string
    image_id      = string
    token         = string
    network       = string
    memory_mb     = number
    cgroupns      = string
    airgap_images = string
    airgap_path   = string
    extra_files   = list(object({ file = string, content = string }))
    ready_seconds = number
  })
  sensitive = true
}

variable "name" {
  description = "The node's name: its container, its host name and its k3s node name."
  type        = string
}

variable "command" {
  description = "The words after the image: 'server' and its flags."
  type        = list(string)
}

variable "api_port" {
  description = "The port on this computer (127.0.0.1) that leads to this node's API; 0 publishes nothing."
  type        = number
}

variable "ready_nodes" {
  description = "How many nodes the cluster must show as Ready for this node to count as healthy."
  type        = number
}

variable "check_dns" {
  description = "True also waits for the cluster's DNS to be up: the last node's wait is the whole cluster's."
  type        = bool
}
