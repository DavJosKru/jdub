# iac

Everything that says how a cluster is made and configured, apart from the program that reads it. There are two folders, and only one of them is yours:

| Folder | Whose | What it holds |
| --- | --- | --- |
| [config](config/README.md) | You | Your files: what every cluster, each profile, each cluster and each program in a cluster should be. The only folder you edit. An update of JDUB never touches it |
| [shipped](shipped/README.md) | JDUB | The defaults, the catalogue of programs, the OpenTofu modules, the Terragrunt units and the Helm charts. An update replaces it, so a change you make there is lost; change a file in `config` instead |

A change to a cluster is a change to one file in `config`. The guide [Cluster configuration](../docs/CONFIG.md) says which file and which lines, and `./jdub config show NAME` prints every value of a cluster with the file it comes from. The reasoning is decision 31 of the [design record](../docs/dev/EVALUATION.md).

## How the layers meet

```
iac/shipped/defaults/base.yaml                       every cluster
iac/shipped/defaults/profiles/PROFILE.yaml           each profile
iac/config/all.yaml                                  your files, lowest first
iac/config/profiles/PROFILE.yaml
iac/config/clusters/NAME/cluster.yaml
iac/config/clusters/NAME/apps/PROGRAM.yaml           a later file wins
```

Two readers merge these the same way: `src/jdub/config.py`, which `./jdub up` uses today, and `shipped/terragrunt/config.hcl`, which the Terragrunt units use. `tests/test_iac.py` runs both on the same files and fails when they differ, so a cluster has one meaning whichever reads it.

## What is built

| Part | State |
| --- | --- |
| The layers, their merge, the checks and `./jdub config` | Built and tested; `./jdub up` makes the cluster from them |
| `shipped/modules/nodes-container`, the nodes of a cluster as OpenTofu | Built; passes its seven tests against mock providers. It has not made a real cluster, so `./jdub up` does not run it yet |
| `shipped/terragrunt`, the unit that reads the layers and runs that module | Built; renders the same configuration as `config.py`. Not run against a real container runtime yet |
| The ops host (registry, object store, DNS), the Helm unit that installs programs, the other modules | Not built: milestones M2 to M7 |
