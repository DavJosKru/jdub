# Deployment profiles

A profile is a values file, not different code: JDUB's design is one set of layers from a laptop to a hardened, highly available environment, and a profile only changes the inputs. Two profiles are built today, and both run on your own computer. The profiles for real machines arrive with milestone M7. The two are the files `standard.yaml` and `local-dev.yaml` in `iac/shipped/defaults/profiles`, and you can change what either one makes, or write a profile of your own, without touching them: [Cluster configuration](CONFIG.md) says how.

## What you will have at the end

You know which profile to ask for, what each one is for, and what each one proves and does not.

## The two profiles on this computer

Nodes are containers on your computer (this is called CaiN, containers as an infrastructure node), running k3s.

| Profile | Command | Nodes | What it is for |
| --- | --- | --- | --- |
| `standard`, the default | `./jdub up` | one | A quick cluster, for a test that takes minutes: the one an AI agent starts, or you do, to try something and throw it away. The cluster, its DNS and the storage it comes with, and nothing else unless you switch it on. |
| `local-dev` | `./jdub up --profile local-dev` | three, each a control-plane node that also runs workloads | A logical high-availability cluster: the shape that Development, Staging and Production have, with only what an app test needs. Test an app, its logs and the loss of a node here before the app goes anywhere real. |

The names `A`, `A1` and `A3` of the first version still work: `A` and `A1` mean `standard`, and `A3` means `local-dev`. SAM's helm button asks for `standard`; an older SAM asks for `A`, and that still works.

"Logical" matters here: three containers on one computer share one kernel, one disk and one power cable. `local-dev` shows that the cluster keeps answering when one node stops (the acceptance run stops the first node and checks it). It does **not** show that your data survives the loss of the computer.

`local-dev` keeps its state in an etcd cluster spread over the three nodes. Two of three must run for the API to answer, so stopping one node leaves the cluster serving and stopping two does not. Starting the stopped node again brings the cluster back to three.

### How `local-dev` starts

A new cluster of three starts one node at a time: the first node makes the cluster, and `up` waits until it is ready before it starts the second, and then the third. etcd's own guide says to add one member at a time and to check it before the next. A start of all three together failed on one laptop on 4 December 2026: the first node's etcd timed out and the node stopped. Starting in turn is the change made for that, and on 11 December 2026 the acceptance run on that laptop started three nodes this way and had them ready after 72 seconds. A cluster that already exists is started all at once, because a three-member etcd needs two of its members to answer.

If a node does stop, `up` says so at once, shows the last lines of the node that stopped and of the others, leaves everything as it is, and names the command that clears it: `./jdub destroy --purge`. [Troubleshooting](TROUBLESHOOTING.md) has the row for it.

### What `local-dev` carries

Only the essentials that matter when you test an app and what surrounds it, each light enough for one laptop. The [apps page](APPS.md) lists every program with a mark for each profile, and this is the short form:

- **Names.** The cluster's own DNS, and JDUB's DNS container, which answers every name under the cluster's domain with one address and forwards nothing.
- **Storage.** The storage the cluster comes with; Longhorn on one disk is optional.
- **The way in.** Istio's gateway is the only way in. No other ingress controller is used anywhere in JDUB.
- **Certificates.** cert-manager, a certificate authority of its own (step-ca) and trust-manager.
- **Security.** Kyverno for policy; Falco for detection at run time is optional.
- **Logs and metrics.** VictoriaMetrics, VictoriaLogs and Fluent Bit, so that you can test your own logging setup.
- **Off unless you switch them on.** A database (CloudNativePG), a cache (Valkey), backups (Velero and Kopia), and delivery from Git (Flux, Gitea, SOPS and age).

`standard` carries the cluster, its DNS and its storage, and lets you switch the rest on.

**What exists today.** Milestone M1 is the cluster and the helper containers beside it (a registry, an object store and a DNS), in both profiles. Each program above arrives with the milestone that [the roadmap](ROADMAP.md) gives it, and the apps page marks it `designed` until it has run.

## Changing the shape

A cluster that exists keeps its shape. Asking for the other one stops with the reason and what to do:

```
./jdub destroy --purge
./jdub up --profile local-dev
```

`--purge` is needed because the data of a one-node cluster is not the data of a three-node one. Without `--profile`, every command uses the shape the cluster was made as.

Clusters you name yourself live beside the first: `./jdub up --profile local-dev --name test` makes `test`, and `./jdub clusters` lists everything that is on this computer. A command that is given no `--name` works on `jdub-local`; when that is not there, `status`, `kubectl`, `down` and `measure` use the only cluster there is and say so, and `destroy` never does, so removing a cluster needs its name. Two clusters that run at once need different `JDUB_API_PORT` and `JDUB_REGISTRY_PORT` settings.

A cluster made by the first version is called `jdub-a`, and a new one is called `jdub-local`. A command that names no cluster works on `jdub-a` as long as it exists and `jdub-local` does not, and says so. `./jdub destroy --purge` removes it, and the next `./jdub up` makes `jdub-local`.

## Profiles that do not exist yet

`development`, `staging`, `production` and `dsop` are the profiles of real clusters: RKE2 with the full set of programs, on machines you own or in a cloud account. Development, Staging and Production are the levels an app moves through, and `dsop` is the cluster that holds the pipelines and the workspaces. They arrive with milestone M7. JDUB's own testing on a full cluster is meant for `development`, in a cloud account such as AWS or GCP or on your own machines.

Asking for one of them prints a message saying so and listing the profiles that are built. A profile of your own is a file in `iac/config/profiles`, and it is listed there too.
