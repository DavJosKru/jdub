# Deployment profiles

A profile is a values file, not different code: JDUB's design is one set of layers from a laptop to a hardened, highly available environment, and a profile only changes the inputs. One profile exists today.

## What you will have at the end

You know which variant to ask for, and what each one proves and does not.

## Profile A: this computer

Nodes are containers on your computer (this is called CaiN, containers as an infrastructure node), running k3s. Two variants:

| Variant | Command | Nodes | What it is for |
| --- | --- | --- | --- |
| A1, the default | `./jdub up` | one | The smallest cluster that works. Everything you build and test first. |
| A3 | `./jdub up --profile A3` | three, each a control-plane node that also runs workloads | Shows how the cluster behaves when a node fails. |

"Logical" matters here: three containers on one computer share one kernel, one disk and one power cable. A3 shows that the cluster keeps answering when one node stops (the acceptance run stops the first node and checks it). It does **not** show that your data survives the loss of the computer.

A3 keeps its state in an etcd cluster spread over the three nodes. Two of three must run for the API to answer, so stopping one node leaves the cluster serving and stopping two does not. Starting the stopped node again brings the cluster back to three.

## Changing the shape

A cluster that exists keeps its shape. Asking for the other one stops with the reason and what to do:

```
./jdub destroy --purge
./jdub up --profile A3
```

`--purge` is needed because the data of a one-node cluster is not the data of a three-node one. Without `--profile`, every command uses the shape the cluster was made as.

## Profiles that do not exist yet

Profiles B, C and D (real machines, by SSH or on a cloud account) and the DSOP cluster arrive with milestone M7. Asking for one prints a message saying so and listing the profiles that are built.
