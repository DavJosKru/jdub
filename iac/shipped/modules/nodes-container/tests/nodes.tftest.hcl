# Tests of the nodes module that need no container runtime: the provider is a stand-in that answers with made-up values, so these show what the
# module asks for and in what shape, not what a real runtime does with it (that is for a run on a computer that has one).

mock_provider "docker" {
  mock_data "docker_image" {
    defaults = { id = "sha256:0000000000000000000000000000000000000000000000000000000000000001" }
  }
}
mock_provider "local" {}
mock_provider "random" {}

variables {
  name          = "lab"
  nodes         = 3
  image         = "docker.io/rancher/k3s:v1.37.2-k3s1"
  airgap_images = "/seed/k3s-airgap-images-amd64.tar.zst"
  state_dir     = "/tmp/jdub-test-state"
}

override_resource {
  target = docker_container.kubeconfig_reader
  values = {
    container_logs = <<-YAML
      apiVersion: v1
      clusters:
      - cluster:
          certificate-authority-data: Q0E=
          server: https://127.0.0.1:6443
        name: default
      contexts:
      - context:
          cluster: default
          user: default
        name: default
      current-context: default
      kind: Config
      users:
      - name: default
        user:
          client-certificate-data: Q1JU
          client-key-data: S0VZ
    YAML
  }
}

run "three_nodes_make_three_servers" {
  command = apply

  assert {
    condition     = output.nodes == ["lab-node-1", "lab-node-2", "lab-node-3"]
    error_message = "the nodes are named <cluster>-node-<n>, as the Python start names them"
  }
  assert {
    condition     = output.network == "lab-net"
    error_message = "the network is <cluster>-net"
  }
  assert {
    condition     = length(module.node_2) == 1 && length(module.node_3) == 1 && length(module.node_4) == 0 && length(module.node_5) == 0
    error_message = "three nodes make nodes 1 to 3 and no more"
  }
  assert {
    condition     = module.node_1.name == "lab-node-1" && module.node_3[0].name == "lab-node-3"
    error_message = "each node is made under its own name"
  }
}

run "the_kubeconfig_names_the_cluster_and_points_at_this_computer" {
  command = apply

  assert {
    condition     = yamldecode(output.kubeconfig)["current-context"] == "lab"
    error_message = "the context is the cluster's name, not k3s's default"
  }
  assert {
    condition     = yamldecode(output.kubeconfig).clusters[0].cluster.server == "https://127.0.0.1:6443"
    error_message = "the server is the first node's published port on this computer"
  }
  assert {
    condition     = output.kubeconfig_path == "/tmp/jdub-test-state/lab/kubeconfig"
    error_message = "the file goes where 'jdub kubectl' looks for it"
  }
}

run "one_node_is_one_server_with_no_cluster_init" {
  command = apply
  variables {
    nodes = 1
  }

  assert {
    condition     = length(module.node_2) == 0 && length(module.node_3) == 0
    error_message = "one node makes one server"
  }
  assert {
    condition     = !contains(local.command[0], "--cluster-init")
    error_message = "a single node keeps its state in a file and starts no etcd"
  }
}

run "five_nodes_make_five_servers_and_the_others_join_the_first" {
  command = apply
  variables {
    nodes = 5
  }

  assert {
    condition     = length(module.node_5) == 1 && contains(local.command[4], "--server=https://lab-node-1:6443") && contains(local.command[0], "--cluster-init")
    error_message = "the first node starts etcd and the other four join it"
  }
}

run "an_isolated_network_publishes_nothing_and_writes_no_file" {
  command = apply
  variables {
    isolated = true
  }

  assert {
    condition     = output.kubeconfig_path == "" && output.api == ""
    error_message = "a network with no way out has no address on this computer"
  }
  assert {
    condition     = docker_network.cluster.internal
    error_message = "the network is made internal"
  }
}

run "two_nodes_are_refused" {
  command = plan
  variables {
    nodes = 2
  }
  expect_failures = [var.nodes]
}

run "a_bad_name_is_refused" {
  command = plan
  variables {
    name = "Lab_1"
  }
  expect_failures = [var.name]
}
