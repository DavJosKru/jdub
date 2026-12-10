# Reads the layers of the configuration and merges them, in the order docs/CONFIG.md gives. Every unit reads this file, so the units need nothing from each other.
# src/jdub/config.py merges the same layers the same way, and tests/test_iac.py compares the two, so a cluster has one meaning whichever one reads it.
locals {
  shipped    = get_env("JDUB_SHIPPED")
  root       = get_env("JDUB_ROOT")
  config_dir = get_env("JDUB_CONFIG_DIR")
  cluster    = get_env("JDUB_CLUSTER")
  asked      = get_env("JDUB_PROFILE", "")

  # The lines of vars/jdub.env are the bottom of the stack, and an environment variable of the same name (not empty) is above every layer.
  env_names = ["JDUB_PROFILE", "JDUB_API_PORT", "JDUB_K3S_DISABLE", "JDUB_K3S_ARGS", "JDUB_NODE_CGROUPNS", "JDUB_UP_WAIT", "JDUB_NETWORK_INTERNAL", "JDUB_NETWORK_SUBNET"]
  env_text  = file("${local.root}/vars/jdub.env")
  env_file  = { for n in local.env_names : n => trimspace(try(regex("(?m)^${n}=([^#\\n]*)", local.env_text)[0], "")) }
  env_set   = { for n in local.env_names : n => get_env(n, "") }

  base_path    = "${local.shipped}/defaults/base.yaml"
  all_path     = "${local.config_dir}/all.yaml"
  cluster_path = "${local.config_dir}/clusters/${local.cluster}/cluster.yaml"

  # a file that is not there, or holds nothing but comments, is no layer; a file that has lines and is not valid YAML is an error, never a silent skip
  has_lines    = "(?m)^\\s*[^#\\s]"
  base_docs    = [for p in [local.base_path] : yamldecode(file(p))]
  all_docs     = [for p in [local.all_path] : yamldecode(file(p)) if try(length(regexall(local.has_lines, file(p))) > 0, false)]
  cluster_docs = [for p in [local.cluster_path] : yamldecode(file(p)) if try(length(regexall(local.has_lines, file(p))) > 0, false)]

  # which profile: the command line (JDUB_PROFILE), the cluster's file, all.yaml, then the line of vars/jdub.env
  profile = coalesce(local.asked, try(local.cluster_docs[0].cluster.profile, ""), try(local.all_docs[0].cluster.profile, ""), local.env_file["JDUB_PROFILE"])

  shipped_profile_path = "${local.shipped}/defaults/profiles/${local.profile}.yaml"
  user_profile_path    = "${local.config_dir}/profiles/${local.profile}.yaml"
  shipped_profile_docs = [for p in [local.shipped_profile_path] : yamldecode(file(p)) if try(length(regexall(local.has_lines, file(p))) > 0, false)]
  user_profile_docs    = [for p in [local.user_profile_path] : yamldecode(file(p)) if try(length(regexall(local.has_lines, file(p))) > 0, false)]

  # a file in apps/ holds one program's entry and is named after the program: it is the last layer for that program
  apps_dir   = "${local.config_dir}/clusters/${local.cluster}/apps"
  app_files  = { for f in fileset(local.apps_dir, "*.yaml") : trimsuffix(f, ".yaml") => yamldecode(file("${local.apps_dir}/${f}")) if try(length(regexall(local.has_lines, file("${local.apps_dir}/${f}"))) > 0, false) }
  app_layers = [for name, doc in local.app_files : { programs = { (name) = doc } }]

  # the layers, lowest first; a file with nothing but comments is empty (null) and so is a block with nothing under it, and neither changes anything
  blocks     = ["cluster", "network", "capabilities", "programs", "settings"]
  layers_raw = concat(local.base_docs, local.shipped_profile_docs, local.all_docs, local.user_profile_docs, local.cluster_docs, local.app_layers)
  layers     = [for l in local.layers_raw : { for b in local.blocks : b => merge(try(l[b], null), {}) }]

  # A layer's capabilities act just below that layer's own programs: 'object-store: garage' turns garage on and the other programs that give an object store off.
  provides = { for name, m in yamldecode(file("${local.shipped}/catalogue/catalogue.yaml")).modules : name => try(m.provides, []) }
  implied  = [for l in local.layers : { programs = merge([for cap, chosen in try(l.capabilities, {}) : { for name, p in local.provides : name => { enabled = name == chosen } if contains(p, cap) }]...) }]
  stack    = flatten([for i, l in local.layers : [local.implied[i], l]])

  names = distinct(flatten([for l in local.stack : keys(try(l.programs, {}))]))
  programs = { for name in local.names : name => {
    enabled         = try(reverse([for l in local.stack : l.programs[name].enabled if try(l.programs[name].enabled, null) != null])[0], false)
    settings_layers = [for l in local.layers : l.programs[name].settings if try(length(l.programs[name].settings), 0) > 0]
  } }

  # the lines of vars/jdub.env that have a line of their own in the layers (cluster.apiPort is JDUB_API_PORT), as the layers' values would be
  defaults = {
    cluster = {
      apiPort       = tonumber(local.env_file["JDUB_API_PORT"])
      disable       = compact(split(" ", local.env_file["JDUB_K3S_DISABLE"]))
      extraArgs     = compact(split(" ", local.env_file["JDUB_K3S_ARGS"]))
      cgroupns      = local.env_file["JDUB_NODE_CGROUPNS"]
      upWaitSeconds = tonumber(local.env_file["JDUB_UP_WAIT"])
    }
    network = {
      isolated = contains(["1", "true", "yes", "on"], lower(local.env_file["JDUB_NETWORK_INTERNAL"]))
      subnet   = local.env_file["JDUB_NETWORK_SUBNET"]
    }
  }
  explicit = {
    cluster = merge(
      local.env_set["JDUB_API_PORT"] != "" ? { apiPort = tonumber(local.env_set["JDUB_API_PORT"]) } : {},
      local.env_set["JDUB_K3S_DISABLE"] != "" ? { disable = compact(split(" ", local.env_set["JDUB_K3S_DISABLE"])) } : {},
      local.env_set["JDUB_K3S_ARGS"] != "" ? { extraArgs = compact(split(" ", local.env_set["JDUB_K3S_ARGS"])) } : {},
      local.env_set["JDUB_NODE_CGROUPNS"] != "" ? { cgroupns = local.env_set["JDUB_NODE_CGROUPNS"] } : {},
      local.env_set["JDUB_UP_WAIT"] != "" ? { upWaitSeconds = tonumber(local.env_set["JDUB_UP_WAIT"]) } : {},
    )
    network = merge(
      local.env_set["JDUB_NETWORK_INTERNAL"] != "" ? { isolated = contains(["1", "true", "yes", "on"], lower(local.env_set["JDUB_NETWORK_INTERNAL"])) } : {},
      local.env_set["JDUB_NETWORK_SUBNET"] != "" ? { subnet = local.env_set["JDUB_NETWORK_SUBNET"] } : {},
    )
  }

  merged = {
    cluster      = merge(local.defaults.cluster, merge([for l in local.layers : try(l.cluster, {})]...), local.explicit.cluster, { profile = local.profile })
    network      = merge(local.defaults.network, merge([for l in local.layers : try(l.network, {})]...), local.explicit.network)
    capabilities = merge([for l in local.layers : try(l.capabilities, {})]...)
    settings     = merge([for l in local.layers : try(l.settings, {})]...)
    programs     = local.programs
    name         = local.cluster
  }
}
