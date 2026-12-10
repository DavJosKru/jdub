# modules

OpenTofu modules: the machines of a cluster and what runs on them first. A module does one job, takes its values as variables, and knows nothing of the configuration folder: a Terragrunt unit in [../terragrunt](../terragrunt/README.md) reads the configuration and gives the module its values.

| Module | What it makes | State |
| --- | --- | --- |
| `nodes-container` | One private network, a volume for each node's data and 1, 3 or 5 k3s servers made of containers, started one at a time, each Ready before the next; the kubeconfig of the cluster. Every object carries the labels `io.jdub.managed`, `io.jdub.cluster` and `io.jdub.role` | Passes its seven tests (`tofu test`, with mock providers). It has not made a real cluster: whether the container provider starts k3s as `jdub up` does on a real Docker is for a laptop to show |
| `nodes-ssh`, `nodes-aws`, `cluster-rke2`, `bootstrap-flux` | Machines you supply, machines in a cloud account, the distribution on them, and the hand-over to Flux | Milestone M7 |

Until the switch to these modules, `./jdub up` makes the same nodes from Python (`src/jdub/nodes`) behind the same contract. The module's tests are in `nodes-container/tests`, and `tests/test_iac.py` runs them wherever OpenTofu is installed.
