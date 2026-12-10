# The kubeconfig: k3s writes it inside the first node, in a volume. A container that lives for one second prints it, the provider keeps what it
# printed, and this file is made from that with the cluster's own name in place of k3s's "default" and the port this computer reaches the API by.
# This needs no copy out of a container and no script. The file is kept in the state of this module, so a second apply does not read it again.

resource "docker_container" "kubeconfig_reader" {
  name       = "${var.name}-kubeconfig-reader"
  image      = data.docker_image.k3s.id
  command    = ["cat", "/k3s/k3s.yaml"]
  attach     = true
  logs       = true
  must_run   = false
  restart    = "no"
  depends_on = [module.node_1, module.node_2, module.node_3, module.node_4, module.node_5]

  volumes {
    volume_name    = module.node_1.config_volume
    container_path = "/k3s"
    read_only      = true
  }
  labels {
    label = "io.jdub.managed"
    value = "true"
  }
  labels {
    label = "io.jdub.cluster"
    value = var.name
  }
  labels {
    label = "io.jdub.role"
    value = "tool"
  }
}

locals {
  read   = yamldecode(docker_container.kubeconfig_reader.container_logs)
  server = "https://127.0.0.1:${var.api_port}"
  kubeconfig = yamlencode({
    apiVersion = "v1"
    kind       = "Config"
    clusters = [{
      name    = var.name
      cluster = { server = local.server, "certificate-authority-data" = local.read.clusters[0].cluster["certificate-authority-data"] }
    }]
    users = [{
      name = var.name
      user = {
        "client-certificate-data" = local.read.users[0].user["client-certificate-data"]
        "client-key-data"         = local.read.users[0].user["client-key-data"]
      }
    }]
    contexts          = [{ name = var.name, context = { cluster = var.name, user = var.name } }]
    "current-context" = var.name
  })
}

# A network with no way out publishes no port, so there is no address for a file to hold: 'jdub kubectl' works through the node instead.
resource "local_file" "kubeconfig" {
  count                = var.isolated ? 0 : 1
  content              = local.kubeconfig
  filename             = "${var.state_dir}/${var.name}/kubeconfig"
  file_permission      = "0600"
  directory_permission = "0700"
}
