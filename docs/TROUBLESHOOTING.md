# Troubleshooting

What to check first, and what the common failures mean. JDUB passed its acceptance run on a real Docker on 2026-11-15 (inside WSL 2 on Windows, cgroup v1), after its first real starts failed as the rows about a node that "stopped by itself", about cgroup v1 and about a default route describe. The rest of this list comes from how the program is built and not from real failures, so it says "may" where it is a guess. Every real failure that gets reported belongs here.

## Check first

1. `./jdub --version` prints `jdub 0.1.0`. If it does not, the problem is Python or the file itself ([Installation](INSTALLATION.md)).
2. `./jdub status` asks the container runtime about itself. `state: unknown` and a reason mean Docker is not installed or not running.
3. `./jdub seed status` lists what is on this computer. `./jdub up` needs all of it.
4. `./jdub accept` is the full check. It writes a report in the folder `ci-out`; with that file a failure can be understood without a conversation.

## What it says, and what to do

| Message or sign | What it means | What to do |
| --- | --- | --- |
| On Windows, a window opens and closes at once when `jdub.cmd` is run | Most likely a double-click, which gives `jdub.cmd` no command. Windows closes the window when the file ends, so what it printed is gone before it can be read. This copy of `jdub.cmd` lists the commands and waits for a key; an older copy closes at once | Open Command Prompt or PowerShell, go to the JDUB folder and type `jdub.cmd --version`, then `jdub.cmd status`. If the answer is `jdub: Python 3.10 or newer is needed and was not found`, install it from python.org with the `py` launcher ticked and open a new terminal. An older copy of `jdub.cmd` says `Python was not found; run without arguments to install from the Microsoft Store` instead: that is Windows' own shortcut for a Python that is not there |
| `docker is not installed (or not on the PATH)` | The runtime program was not found | Install Docker Desktop (or Podman), or open a new terminal so that the PATH is current |
| `docker does not answer (...)` | It is installed but not running | Start Docker Desktop (or the Podman service) and wait until it says it is running |
| `neither docker nor podman is installed` | `JDUB_RUNTIME=auto` found neither | Install one, or name one with `--runtime` |
| `this machine does not have what a cluster is made from: ...` | The seed is missing or incomplete | `./jdub seed build` with internet, or `./jdub seed load FOLDER` without |
| `warning: the runtime offers N GB ...` | Containers have less memory than `JDUB_MIN_MEMORY_MB` | Give Docker more ([Installation](INSTALLATION.md)); the cluster may still start |
| `copying FILE into CONTAINER failed: ...` or `... did not finish in N seconds and was stopped` | The runtime refused a file that goes into a container before it starts (its configuration, or the k3s system images), or took too long. The words after the colon are the runtime's own | Run `./jdub up` again: a container that an earlier run left without its files is filled on the next run, and nothing has to be removed first. If it fails the same way, read the runtime's words (a full disk is the usual reason) |
| `jdub-local-node-1 stopped by itself, so the cluster cannot become ready (...)` | A node's program ended a few seconds after it started, so waiting longer cannot help and JDUB says so at once. Under `What it said:` are the lines of its log that name a reason, and under `The last lines of jdub-local-node-1:` are the final ones | Read the reason first. If it says `kubelet is configured to not run on a host using cgroup v1`, the node was made without the permission that JDUB gives on cgroup v1 (by an earlier version of JDUB, or while `JDUB_CGROUP_V1` was `refuse`), and a node keeps the settings it was made with: run `./jdub destroy` and then `./jdub up`. `destroy` keeps the cluster's data; only `--purge` removes it. Or move the runtime to cgroup v2 ([below](#moving-the-runtime-to-cgroup-v2)) |
| `jdub-local-node-1 stopped by itself ...` with `waiting for ReadIndex response took too long`, `Failed to renew lease` or `leaderelection lost` under `What it said:` | etcd, which holds the cluster's state, answered too slowly, so Kubernetes' controllers lost their leader lease, and k3s stops itself when that happens. It was seen on 4 December 2026 when the three nodes of a cluster were started together on one laptop (Docker in WSL 2, cgroup v1, 11.7 GB, 8 processors): a node that joins unpacks its system images, and the disk and the processors of one computer can be too busy for the first node's etcd. JDUB now starts the three nodes one at a time and shows the last lines of the others too, and on 11 December 2026 that laptop started three nodes this way in 72 seconds, which is one run and does not show that the failure cannot come back | `./jdub destroy --purge`, then `./jdub up --profile local-dev` starts again from nothing. If it happens again, close what else is running, and send the lines under `The last lines of` for each node |
| `the cluster was not ready after N seconds (...)` with `What it said:` and the node's last lines | The node is running and did not become Ready in time | Read the lines. A slow computer may only need `JDUB_UP_WAIT` raised, since the first start unpacks images. `./jdub status` shows how far it got, and the cluster is left standing |
| `the cluster was not ready after N seconds (waiting for the cluster: the API does not answer yet)` with `What kubectl said inside jdub-local-node-1:` | The node runs, but the check JDUB makes (`kubectl` inside the node) got no answer. The words under that line are what the command printed, or that it did not finish in time | Run the same check by hand and read what it prints: `./jdub kubectl get nodes`, and `docker exec jdub-local-node-1 kubectl get --raw /readyz`. The node's own log (`docker logs jdub-local-node-1`) shows whether k3s itself is up. Send both when you report it |
| `error: unknown command "kubectl" for "kubectl"` under `What kubectl said inside ...` | An earlier version of JDUB ran `k3s kubectl` inside the node. The k3s image does not accept that form (k3s discussion 8715); JDUB runs the `kubectl` program that the image links to instead. Seeing it again means the JDUB files on this computer are from before the change | Copy the current JDUB files over the old ones and run `./jdub up` again. The cluster that is standing is adopted, so nothing has to be removed first |
| `the cluster jdub-local already has 1 node(s) and local-dev asks for 3: 'jdub destroy --purge' removes it with its data, then 'jdub up --profile local-dev' makes the new one` | A cluster keeps its shape, and the data of a one-node cluster is not the data of a three-node one | `./jdub destroy --purge`, then `./jdub up --profile local-dev` |
| `no cluster named jdub-local is here: using test, the only cluster on this computer` | Not a fault. The command was given no `--name`, the cluster `jdub-local` is not there, and exactly one other is, so a command that only reads or stops works on it | Add `--name NAME` to use another. `./jdub clusters` lists what is here |
| `no server of jdub-local is running: start it with 'jdub up'; clusters here: dev, test (add --name NAME to pick one)` | The cluster `jdub-local` is not there and two or more others are, so JDUB does not guess. `destroy` answers the same way (`nothing to remove; clusters here: ...`) even when only one other is there, because it never removes a cluster that was not named | Name the cluster: `./jdub kubectl --name test get nodes`, or `./jdub destroy --purge --name test` |
| `a container named ... already exists and does not belong to the cluster ...` | Something that JDUB did not make has that name | Rename or remove it; JDUB never takes over a container it did not label |
| An error about a port that is already allocated or in use | Another program, or a second cluster, has `JDUB_API_PORT` (6443) or `JDUB_REGISTRY_PORT` (5001) | Change the setting ([Settings](SETTINGS.md)) |
| `no kubeconfig was written: the cluster's network has no way out ...` | The cluster is on an isolated network, so no port is published | Use `./jdub kubectl get nodes`; that works without a kubeconfig |
| `warning: the runtime uses cgroup v1, which Kubernetes 1.35 and later refuse unless told otherwise` | Your container runtime uses the older cgroup version. The kubelet in k3s stops on it unless its configuration says `failCgroupV1: false`, so JDUB writes that setting into each node before it starts (`JDUB_CGROUP_V1=allow`, the default). The Kubernetes project calls this override not recommended and plans to remove cgroup v1 code, no earlier than 1.38. Whether the cluster then runs on your computer is not known until it has done so | Let the start go on. The lasting answer is cgroup v2 ([below](#moving-the-runtime-to-cgroup-v2)). To refuse cgroup v1 altogether, set `JDUB_CGROUP_V1=refuse` ([Settings](SETTINGS.md)): `up` then stops before it makes anything |
| `the runtime uses cgroup v1 and JDUB_CGROUP_V1 is refuse, so no cluster is made` | The setting says not to start on cgroup v1 | Move the runtime to cgroup v2 ([below](#moving-the-runtime-to-cgroup-v2)), or set `JDUB_CGROUP_V1=allow` |
| `warning: jdub-local-dns stopped right after it started (...)` | A helper container did not stay up | The cluster does not need it yet, and `./jdub status` shows it as degraded. The last log line says why |
| `jdub-accept-node-1 stopped by itself ...` with `no default routes found in "/proc/net/route"` or `Node address auto-detection requires default route` in the log | k3s needs a default route inside the node to find its own address, and a network with no way out gives it none. It waits 60 seconds for one and then ends. JDUB adds one (`ip route add default dev eth0`) each time it starts a node on such a network, so this log means the node was started some other way (`docker start`) or by a JDUB older than that fix | `./jdub up` starts the node again with its route. `docker exec NODE ip route` shows what the node has |
| `jdub-local-node-1 is on a network with no way out, and k3s needs a default route in its node ...` | JDUB's own error. It tried `ip route add default dev eth0` in the node, then `busybox ip route add default dev eth0`, and the node did not take either. The words after `did not work:` are what the node said; `executable file not found` or `applet not found` means the image has neither program | Run `docker exec NODE sh -c 'command -v ip busybox; ip route'` and send what it prints. Without `--isolated` the network has a way out and none of this is needed |
| Podman: privileged containers, or cgroups, fail | Podman has not been tried, and rootless Podman may not allow what a node needs | Try rootful Podman, and send what you find |

## Moving the runtime to cgroup v2

Docker says which version it uses: `docker info` prints `Cgroup Version: 1` or `Cgroup Version: 2`, and so does the line `container runtime: ...` that `./jdub up` shows first.

**Linux.** Recent distributions use cgroup v2 already. On an older one, add `systemd.unified_cgroup_hierarchy=1` to the kernel's command line (for GRUB, to `GRUB_CMDLINE_LINUX` in `/etc/default/grub`, then update GRUB as your distribution says) and restart.

**Windows, Docker inside WSL.** Docker Desktop is a separate case and is not covered here. When Docker runs inside a WSL distribution, the version of cgroup comes from WSL's kernel:

1. In PowerShell, type `wsl --version`. WSL 2.5.1 and later removed cgroup v1 (its release notes say "Remove cgroupv1 support"), so on those you are on v2 already.
2. On an older WSL, `wsl --update` brings it up to date. It needs the internet once.
3. If the update is not wanted or does not help, put this in the file `.wslconfig` in your Windows user folder (`C:\Users\YOU\.wslconfig`), inside the `[wsl2]` section if there is one already:

   ```
   [wsl2]
   kernelCommandLine = cgroup_no_v1=all systemd.unified_cgroup_hierarchy=1
   ```

4. Type `wsl --shutdown`. That stops everything that runs in WSL, containers included (SAM's, for one), so close what you are doing first. Open the distribution again, start Docker if it does not start by itself, and check with `docker info | grep -i cgroup` that it says `Cgroup Version: 2`.

These steps come from the WSL project's release notes and from other people's reports; the people who wrote JDUB have not run them. After the move, `./jdub up` starts a cluster that was made on cgroup v1 again. If it does not start, `./jdub destroy --purge --yes` and then `./jdub up` begin from nothing.

## See what JDUB made

Everything JDUB makes is labelled, so you can always see it and remove it by hand:

```
docker ps -a --filter label=io.jdub.managed=true
docker volume ls --filter label=io.jdub.managed=true
docker network ls --filter label=io.jdub.managed=true
```

The cluster is called `jdub-local`: its containers are `jdub-local-node-1` (and `-node-2`, `-node-3`), `jdub-local-registry`, `jdub-local-garage` and `jdub-local-dns`, its network is `jdub-local-net`, and each container has volumes named after it. A cluster made by the first version is called `jdub-a` and has the same parts under that name: a command that names no cluster works on it while it exists and `jdub-local` does not ([Deployment profiles](PROFILES.md)). To read a node's log: `docker logs jdub-local-node-1`. The keys, the kubeconfig and the seed are in the folder `.jdub` in your home folder.

## Starting again from nothing

`./jdub destroy --purge --yes` removes the cluster and its data. If that command itself cannot run, remove the labelled containers, volumes and network above with `docker rm -f`, `docker volume rm` and `docker network rm`, and delete `.jdub/jdub-local` in your home folder.

## Sending a report

`./jdub accept` writes `accept-M1-TIME.txt` and `.json` in `ci-out`. Each line says PASS, FAIL or SKIP and why, with the last lines of the node when a start failed. That file is the report to send.
