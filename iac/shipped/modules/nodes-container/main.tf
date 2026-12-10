# The nodes of a cluster that runs on one computer: one private network, one volume for each node's data, and k3s servers made of containers.
# The servers start one at a time, each Ready before the next is made: etcd takes one new member at a time, and a node that joins is heavy for a
# while (its system images are copied in and unpacked), so two started together starve the first (JDUB's first real three-node start, 4 Dec 2026).
# Every object carries the labels io.jdub.managed, io.jdub.cluster and io.jdub.role, the ones 'jdub clusters', 'jdub status' and 'jdub kubectl' look for.

locals {
  names   = [for i in range(1, var.nodes + 1) : "${var.name}-node-${i}"]
  ha      = var.nodes >= 3
  data    = "/var/lib/rancher/k3s"
  network = "${var.name}-net"
  labels  = { "io.jdub.managed" = "true", "io.jdub.cluster" = var.name }

  token = var.token != "" ? var.token : random_password.token.result

  base = concat(
    ["server", "--write-kubeconfig-mode=644", "--tls-san=127.0.0.1", "--tls-san=localhost"],
    [for part in var.disable : "--disable=${part}"],
    var.extra_args,
  )
  # With one node k3s keeps its state in a file. With three or more, the first starts etcd and the others join it.
  command = [for i, node in local.names : concat(
    local.base,
    ["--node-name=${node}", "--tls-san=${node}"],
    local.ha ? (i == 0 ? ["--cluster-init"] : ["--server=https://${local.names[0]}:6443"]) : [],
  )]

  # Kubernetes 1.35 and later start the kubelet on cgroup v1 only when told to (k3s hands this folder to the kubelet)
  cgroup_v1_file = {
    file    = "${local.data}/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"
    content = "# Written by JDUB because the container runtime uses cgroup v1.\napiVersion: kubelet.config.k8s.io/v1beta1\nkind: KubeletConfiguration\nfailCgroupV1: false\n"
  }

  # what every node shares
  common = {
    cluster       = var.name
    image_id      = data.docker_image.k3s.id
    token         = local.token
    network       = docker_network.cluster.name
    memory_mb     = var.node_memory_mb
    cgroupns      = var.cgroupns
    airgap_images = var.airgap_images
    airgap_path   = "${local.data}/agent/images/${basename(var.airgap_images)}"
    extra_files   = var.cgroup_v1 ? [local.cgroup_v1_file] : []
    ready_seconds = var.ready_seconds
  }
  # a published API port for each node, or none on a network with no way out
  port = [for i in range(var.nodes) : var.isolated ? 0 : var.api_port + i]
}

# The key the servers join with: made once, kept in the state, and never printed
resource "random_password" "token" {
  length  = 48
  special = false
}

# The image must be there already: this reads it and never pulls, which is what a computer with no internet needs.
data "docker_image" "k3s" {
  name = var.image
}

resource "docker_network" "cluster" {
  name     = local.network
  internal = var.isolated
  dynamic "ipam_config" {
    for_each = var.subnet == "" ? [] : [var.subnet]
    content {
      subnet = ipam_config.value
    }
  }
  dynamic "labels" {
    for_each = local.labels
    content {
      label = labels.key
      value = labels.value
    }
  }
}

# The nodes, in a chain: each is the same module, and each waits for the one before it (its container is Ready when it is made).
module "node_1" {
  source = "./server"
  common = local.common

  name        = local.names[0]
  command     = local.command[0]
  api_port    = local.port[0]
  ready_nodes = 1
  check_dns   = var.nodes == 1
}

module "node_2" {
  source     = "./server"
  count      = var.nodes >= 2 ? 1 : 0
  depends_on = [module.node_1]
  common     = local.common

  name        = local.names[1]
  command     = local.command[1]
  api_port    = local.port[1]
  ready_nodes = 2
  check_dns   = false
}

module "node_3" {
  source     = "./server"
  count      = var.nodes >= 3 ? 1 : 0
  depends_on = [module.node_2]
  common     = local.common

  name        = local.names[2]
  command     = local.command[2]
  api_port    = local.port[2]
  ready_nodes = 3
  check_dns   = var.nodes == 3
}

module "node_4" {
  source     = "./server"
  count      = var.nodes >= 5 ? 1 : 0
  depends_on = [module.node_3]
  common     = local.common

  name        = local.names[3]
  command     = local.command[3]
  api_port    = local.port[3]
  ready_nodes = 4
  check_dns   = false
}

module "node_5" {
  source     = "./server"
  count      = var.nodes >= 5 ? 1 : 0
  depends_on = [module.node_4]
  common     = local.common

  name        = local.names[4]
  command     = local.command[4]
  api_port    = local.port[4]
  ready_nodes = 5
  check_dns   = true
}
