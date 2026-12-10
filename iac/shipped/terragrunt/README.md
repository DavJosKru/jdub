# terragrunt

The Terragrunt units: each reads the merged configuration of a cluster and runs one module with it.

| File | What it does |
| --- | --- |
| `root.hcl` | Where the state is kept: a file in the cluster's own folder of the state folder, for every unit |
| `config.hcl` | Reads the layers (the settings file, the shipped defaults, your files) and merges them in the order of [Cluster configuration](../../../docs/CONFIG.md). Every unit reads this one file and nothing else of the configuration |
| `units/nodes/terragrunt.hcl` | Gives `modules/nodes-container` its values: the number of nodes, the image, the port, the network |

`src/jdub/config.py` merges the same layers in the same order, and `tests/test_iac.py` runs both on the same files and compares them, so a cluster means the same thing to both.

The units take their folders from the environment: `JDUB_SHIPPED` (this folder's parent), `JDUB_ROOT` (the JDUB folder), `JDUB_CONFIG_DIR` (yours), `JDUB_CLUSTER` and `JDUB_STATE_DIR`. The state holds the cluster's keys, so it stays in the state folder and never in the repository.

Not built yet: the unit that installs programs with Helm, the ops host, and the switch that makes `./jdub up` run these units in place of its own Python.
