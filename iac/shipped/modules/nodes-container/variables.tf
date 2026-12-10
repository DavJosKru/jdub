variable "name" {
  description = "The cluster's name. It begins the name of every container, network and volume this module makes."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{0,30}$", var.name))
    error_message = "name must start with a letter and use only lower-case letters, digits and hyphens (31 characters at most)."
  }
}

variable "nodes" {
  description = "How many k3s servers. One is a single node. Three or five make a control plane that survives the loss of one or two."
  type        = number
  validation {
    condition     = contains([1, 3, 5], var.nodes)
    error_message = "nodes must be 1, 3 or 5: etcd needs an odd number of members to keep a majority."
  }
}

variable "image" {
  description = "The k3s image, which must already be on the container runtime (the seed puts it there). It is never pulled."
  type        = string
}

variable "token" {
  description = "The key the servers join with. Empty makes one the first time and keeps it in the state."
  type        = string
  default     = ""
  sensitive   = true
}

variable "airgap_images" {
  description = "The file on this computer that holds the k3s system images, copied into every node so that it never pulls them."
  type        = string
}

variable "api_port" {
  description = "The port on this computer (127.0.0.1) where the first node's API answers. The next nodes use the next ports."
  type        = number
  default     = 6443
}

variable "disable" {
  description = "The parts of k3s that stay off."
  type        = list(string)
  default     = ["traefik", "servicelb", "metrics-server"]
}

variable "extra_args" {
  description = "More words for 'k3s server'."
  type        = list(string)
  default     = []
}

variable "node_memory_mb" {
  description = "A memory limit for each node in MB. 0 means none."
  type        = number
  default     = 0
}

variable "isolated" {
  description = "True makes a network with no way out: nothing is published on this computer."
  type        = bool
  default     = false
}

variable "subnet" {
  description = "An address range for the cluster's network, such as 172.28.0.0/24. Empty lets the container runtime choose."
  type        = string
  default     = ""
}

variable "cgroupns" {
  description = "host or private for the node containers. Empty lets the container runtime choose."
  type        = string
  default     = ""
  validation {
    condition     = contains(["", "host", "private"], var.cgroupns)
    error_message = "cgroupns must be empty, host or private."
  }
}

variable "cgroup_v1" {
  description = "True when the container runtime uses cgroup v1: the kubelet is then told to start on it (Kubernetes 1.35 and later refuse otherwise)."
  type        = bool
  default     = false
}

variable "ready_seconds" {
  description = "How long each node gets to become Ready before the apply stops."
  type        = number
  default     = 600
}

variable "state_dir" {
  description = "The folder where the cluster's kubeconfig is written, as <state_dir>/<name>/kubeconfig."
  type        = string
}
