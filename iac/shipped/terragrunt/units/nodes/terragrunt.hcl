# The nodes of the cluster: its network and its k3s servers, made of containers. Every value comes from the layers of the configuration (config.hcl), which
# have the lines of vars/jdub.env at the bottom: so a cluster that nobody has configured is the cluster JDUB has always made.
include "root" {
  path = "${get_env("JDUB_SHIPPED")}/terragrunt/root.hcl"
}

locals {
  config = read_terragrunt_config("${get_env("JDUB_SHIPPED")}/terragrunt/config.hcl").locals.merged
  lock   = jsondecode(file("${get_env("JDUB_ROOT")}/bundles/lock.json"))
}

terraform {
  # the module for the substrate the cluster is made of: container today; machines and a cloud account come with milestone M7
  source = "${get_env("JDUB_SHIPPED")}/modules/nodes-${local.config.cluster.substrate}"
  # the shipped folder is read-only (it is inside the toolbox image), so nothing is copied back into it
  copy_terraform_lock_file = false
}

inputs = {
  name           = local.config.name
  nodes          = local.config.cluster.nodes
  image          = "${local.lock.images.k3s.repo}:${local.lock.images.k3s.tag}"
  airgap_images  = get_env("JDUB_AIRGAP_IMAGES")
  state_dir      = coalesce(get_env("JDUB_STATE_DIR", ""), "${get_env("HOME", "/root")}/.jdub")
  api_port       = local.config.cluster.apiPort
  disable        = local.config.cluster.disable
  extra_args     = local.config.cluster.extraArgs
  node_memory_mb = try(local.config.cluster.nodeMemoryMb, 0)
  cgroupns       = local.config.cluster.cgroupns
  cgroup_v1      = get_env("JDUB_CGROUP_V1_NODES", "false") == "true"
  isolated       = local.config.network.isolated
  subnet         = local.config.network.subnet
  ready_seconds  = local.config.cluster.upWaitSeconds
}
