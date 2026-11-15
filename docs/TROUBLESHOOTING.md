# Troubleshooting

What to check first, and what the common failures mean. JDUB has not yet been run on a real Docker by the people who wrote it, so this list comes from how the program is built and not from many real failures, and it says "may" where it is a guess. Every real failure that gets reported belongs here.

## Check first

1. `./jdub --version` prints `jdub 0.1.0`. If it does not, the problem is Python or the file itself ([Installation](INSTALLATION.md)).
2. `./jdub status` asks the container runtime about itself. `state: unknown` and a reason mean Docker is not installed or not running.
3. `./jdub seed status` lists what is on this computer. `./jdub up` needs all of it.
4. `./jdub accept` is the full check. It writes a report in the folder `ci-out`; with that file a failure can be understood without a conversation.

## What it says, and what to do

| Message or sign | What it means | What to do |
| --- | --- | --- |
| `docker is not installed (or not on the PATH)` | The runtime program was not found | Install Docker Desktop (or Podman), or open a new terminal so that the PATH is current |
| `docker does not answer (...)` | It is installed but not running | Start Docker Desktop (or the Podman service) and wait until it says it is running |
| `neither docker nor podman is installed` | `JDUB_RUNTIME=auto` found neither | Install one, or name one with `--runtime` |
| `this machine does not have what a cluster is made from: ...` | The seed is missing or incomplete | `./jdub seed build` with internet, or `./jdub seed load FOLDER` without |
| `warning: the runtime offers N GB ...` | Containers have less memory than `JDUB_MIN_MEMORY_MB` | Give Docker more ([Installation](INSTALLATION.md)); the cluster may still start |
| `copying FILE into CONTAINER failed: ...` or `... did not finish in N seconds and was stopped` | The runtime refused a file that goes into a container before it starts (its configuration, or the k3s system images), or took too long. The words after the colon are the runtime's own | Run `./jdub up` again: a container that an earlier run left without its files is filled on the next run, and nothing has to be removed first. If it fails the same way, read the runtime's words (a full disk is the usual reason) |
| `the cluster was not ready after N seconds (...)` with the node's last lines | The node did not become Ready in time, or failed | Read the lines. A slow computer may only need `JDUB_UP_WAIT` raised, since the first start unpacks images. `./jdub status` shows how far it got, and the cluster is left standing |
| `the cluster jdub-a was made as A1 and keeps its data: run 'jdub destroy --purge' first to make it A3` | A cluster keeps its shape | `./jdub destroy --purge`, then `./jdub up --profile A3` |
| `a container named ... already exists and does not belong to the cluster ...` | Something that JDUB did not make has that name | Rename or remove it; JDUB never takes over a container it did not label |
| An error about a port that is already allocated or in use | Another program, or a second cluster, has `JDUB_API_PORT` (6443) or `JDUB_REGISTRY_PORT` (5001) | Change the setting ([Configuration](SETTINGS.md)) |
| `no kubeconfig was written: the cluster's network has no way out ...` | The cluster is on an isolated network, so no port is published | Use `./jdub kubectl get nodes`; that works without a kubeconfig |
| `warning: the runtime uses cgroup v1` | k3s is tested on cgroup v2 | It may work; if it does not, use a runtime on cgroup v2 |
| `warning: jdub-a-dns stopped right after it started (...)` | A helper container did not stay up | The cluster does not need it yet, and `./jdub status` shows it as degraded. The last log line says why |
| `./jdub up --isolated` fails but `./jdub up` works | k3s may need a default route that an isolated network does not have | This is a thing the acceptance run exists to find out; send the report |
| Podman: privileged containers, or cgroups, fail | Podman has not been tried, and rootless Podman may not allow what a node needs | Try rootful Podman, and send what you find |

## See what JDUB made

Everything JDUB makes is labelled, so you can always see it and remove it by hand:

```
docker ps -a --filter label=io.jdub.managed=true
docker volume ls --filter label=io.jdub.managed=true
docker network ls --filter label=io.jdub.managed=true
```

The cluster is called `jdub-a`: its containers are `jdub-a-node-1` (and `-node-2`, `-node-3`), `jdub-a-registry`, `jdub-a-garage` and `jdub-a-dns`, its network is `jdub-a-net`, and each container has volumes named after it. To read a node's log: `docker logs jdub-a-node-1`. The keys, the kubeconfig and the seed are in the folder `.jdub` in your home folder.

## Starting again from nothing

`./jdub destroy --purge --yes` removes the cluster and its data. If that command itself cannot run, remove the labelled containers, volumes and network above with `docker rm -f`, `docker volume rm` and `docker network rm`, and delete `.jdub/jdub-a` in your home folder.

## Sending a report

`./jdub accept` writes `accept-M1-TIME.txt` and `.json` in `ci-out`. Each line says PASS, FAIL or SKIP and why, with the last lines of the node when a start failed. That file is the report to send.
