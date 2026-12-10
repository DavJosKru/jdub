# One k3s server, in a container. It is healthy when the cluster shows `ready_nodes` nodes Ready (and its DNS, for the last one), and the module
# that calls this one starts the next server only after this one is healthy: `wait` makes the apply stop here until the health check passes.

locals {
  common = nonsensitive(var.common)
  role   = "server"
  data   = "/var/lib/rancher/k3s"
  # `kubectl` is the link to k3s in the image. ' Ready ' with spaces does not match 'NotReady'.
  nodes_ready = "[ \"$(kubectl get nodes --no-headers 2>/dev/null | grep -c ' Ready ')\" -ge ${var.ready_nodes} ]"
  dns_ready   = "kubectl -n kube-system get deploy coredns -o jsonpath='{.status.readyReplicas}' 2>/dev/null | grep -q '[1-9]'"
}

resource "docker_volume" "data" {
  name = "${var.name}-data"
  labels {
    label = "io.jdub.managed"
    value = "true"
  }
  labels {
    label = "io.jdub.cluster"
    value = local.common.cluster
  }
  labels {
    label = "io.jdub.role"
    value = local.role
  }
}

# k3s writes its kubeconfig to /etc/rancher/k3s; a volume there lets a short-lived reader container take it out (see ../kubeconfig.tf)
resource "docker_volume" "config" {
  name = "${var.name}-config"
  labels {
    label = "io.jdub.managed"
    value = "true"
  }
  labels {
    label = "io.jdub.cluster"
    value = local.common.cluster
  }
  labels {
    label = "io.jdub.role"
    value = local.role
  }
}

resource "docker_container" "node" {
  name          = var.name
  hostname      = var.name
  image         = local.common.image_id
  command       = var.command
  env           = ["K3S_TOKEN=${local.common.token}"]
  privileged    = true
  restart       = "no"
  must_run      = true
  memory        = local.common.memory_mb > 0 ? local.common.memory_mb : null
  cgroupns_mode = local.common.cgroupns != "" ? local.common.cgroupns : null
  tmpfs         = { "/run" = "", "/var/run" = "" }

  ulimit {
    name = "nofile"
    soft = 65535
    hard = 65535
  }
  ulimit {
    name = "nproc"
    soft = 65535
    hard = 65535
  }

  networks_advanced {
    name = local.common.network
  }

  volumes {
    volume_name    = docker_volume.data.name
    container_path = local.data
  }
  volumes {
    volume_name    = docker_volume.config.name
    container_path = "/etc/rancher/k3s"
  }

  dynamic "ports" {
    for_each = var.api_port > 0 ? [var.api_port] : []
    content {
      internal = 6443
      external = ports.value
      ip       = "127.0.0.1"
    }
  }

  # the k3s system images, so that the node never pulls them (a file too large to keep in the state: it is read from the disk)
  upload {
    file   = local.common.airgap_path
    source = local.common.airgap_images
  }
  dynamic "upload" {
    for_each = local.common.extra_files
    content {
      file    = upload.value.file
      content = upload.value.content
    }
  }

  healthcheck {
    test         = ["CMD-SHELL", var.check_dns ? "${local.nodes_ready} && ${local.dns_ready}" : local.nodes_ready]
    interval     = "5s"
    timeout      = "10s"
    start_period = "${local.common.ready_seconds}s"
    retries      = 5
  }
  wait         = true
  wait_timeout = local.common.ready_seconds

  labels {
    label = "io.jdub.managed"
    value = "true"
  }
  labels {
    label = "io.jdub.cluster"
    value = local.common.cluster
  }
  labels {
    label = "io.jdub.role"
    value = local.role
  }
}
