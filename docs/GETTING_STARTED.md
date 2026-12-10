# Start here

JDUB is short for "just works". It makes a Kubernetes cluster on your own computer from files you already have, and it needs no internet to run. It is the companion of SAM, and like SAM it works air-gapped only. Its face is a shrug, `¯\_(ツ)_/¯`: meh, it just works. A step that makes you look worried is not finished.

## Where JDUB stands today

JDUB is built in steps called milestones (see the [Roadmap](ROADMAP.md)). The first one, M1, is built: one command makes a cluster of one node or of three on your computer, and another checks that it works. That step passed its acceptance run on a real Docker on 2026-11-15 (inside WSL 2 on Windows). The command `./jdub accept` is the run that proves it on your computer. Until it has passed on yours, read every "you will see" below as "you should see".

## What you will have at the end

A Kubernetes cluster of one node (k3s, running in a container), with three small helper containers beside it: an image registry, an object store and a DNS server. Nothing uses the helpers yet; they are started and watched so that the next milestones can build on them. `./jdub status` says `state: running`, and `./jdub kubectl get nodes` shows the node as Ready.

## What you need first

- Docker Desktop (or another Docker, or Podman) installed and running, with at least 4 GB of memory for containers. [Installation](INSTALLATION.md) says how. Podman is supported by the code and has not been tried.
- Python 3.10 or newer. JDUB is plain Python and needs nothing else installed with it.
- The JDUB folder, with the file `jdub` in it (`jdub.cmd` on Windows).
- An internet connection for the first step only. For a computer that never has one, see [Air-gapped operation](AIRGAP.md), or set JDUB up from a release folder as [Installation](INSTALLATION.md) says.

## Steps

Open a terminal in the JDUB folder. On Windows, type `jdub.cmd` wherever this page says `./jdub`, in Command Prompt or PowerShell: a double-click gives `jdub.cmd` no command, so it only lists the commands, waits for a key and closes.

1. Fetch what a cluster is made from, once. This is the only step that uses the internet.

   ```
   ./jdub seed build
   ```

   You will see the images being pulled, then a line saying that the images are pinned by digest and nothing more, then `the seed is in ...` with the folder and its size. The first run also pins each image to the exact digest it received, so later runs notice if a tag was moved. The images are the projects' own, **not scanned or hardened yet** (that is milestone M8; [Air-gapped operation](AIRGAP.md) says what the seed does and does not promise). The download has not been measured yet; expect several hundred megabytes.

2. Make the cluster.

   ```
   ./jdub up
   ```

   You will see lines like these, ending with `cluster ready`:

   ```
   profile: standard: one node (logical), k3s in containers
   container runtime: docker VERSION, cgroup v2, N GB for containers, N processors
   note: the images are pinned by digest only, not scanned or hardened yet (milestone M8)
   starting the ops host: registry, object-store, dns
   starting jdub-local-node-1
   waiting for the cluster: 0 of 1 node(s) ready, cluster DNS not up yet
   waiting for the cluster: 1 of 1 node(s) ready
   kubeconfig: /home/you/.jdub/jdub-local/kubeconfig
   cluster ready
   ```

   The first start takes the longest, because the node unpacks its system images. It never downloads anything: when the seed is missing it stops and says which command to run.

3. Look at it.

   ```
   ./jdub status
   ./jdub kubectl get nodes
   ```

   `status` prints the state (`running`) and the exit code is 0 only when it is running. `kubectl` runs inside the node, so you need no kubectl and no kubeconfig on your computer.

4. Stop it and start it again. Stopping keeps everything the cluster wrote.

   ```
   ./jdub down
   ./jdub up
   ```

5. Remove it. `destroy` keeps the cluster's data volumes so that `up` brings the same cluster back; `--purge` removes everything JDUB made, after asking.

   ```
   ./jdub destroy
   ./jdub destroy --purge
   ```

For a cluster of three nodes that survives the loss of one, and that has the shape Development, Staging and Production have, use `./jdub up --profile local-dev`; it needs more memory. [Deployment profiles](PROFILES.md) explains the difference.

To change anything about a cluster (its nodes, its domain, its port, which programs run on it), you write one file in the folder `iac/config` and change nothing else. [Cluster configuration](CONFIG.md) says which file and which lines, and `./jdub config show` lists every value of a cluster with the file it comes from.

## If it does not work

Every failure is one line that starts with `jdub:` and names the command and the reason, and each reason says what to do next. [Troubleshooting](TROUBLESHOOTING.md) lists the common ones. To find out whether JDUB works on your computer at all, run `./jdub accept`: it makes its own cluster, checks each promise of this milestone, writes a report with PASS, FAIL or SKIP for each, and removes what it made.
