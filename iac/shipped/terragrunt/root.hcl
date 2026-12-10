# What every unit shares: where its state is kept. The state is a file in the cluster's own folder of the state folder.
locals {
  state_dir = get_env("JDUB_STATE_DIR")
  cluster   = get_env("JDUB_CLUSTER")
}

remote_state {
  backend = "local"
  config = {
    path = "${local.state_dir}/${local.cluster}/tofu/${path_relative_to_include()}/terraform.tfstate"
  }
  generate = {
    path      = "backend.tf"
    if_exists = "overwrite_terragrunt"
  }
}
