# Settings

Every setting JDUB reads is one line of the file `jdub.env` in the folder called `vars`. Nothing is written into the program itself: a port, a name, a time or a limit that you might want to change is a line there, and asking for a line the file does not have is an error, so a forgotten one is found at once.

## What you will have at the end

You know where each setting lives, how to change one for a single run, and what each one does.

## How to change a setting

- For good: edit the line in `jdub.env`. A `#` starts a comment.
- For one cluster: write the same name under `settings:` in that cluster's own file, `iac/config/clusters/NAME/cluster.yaml` ([CONFIG.md](CONFIG.md)); the common ones also have a line of their own there (`apiPort`, `upWaitSeconds`, `isolated`).
- For one run: set an environment variable with the same name. In a terminal on macOS or Linux: `JDUB_UP_WAIT=600 ./jdub up`. On Windows: `set JDUB_UP_WAIT=600` and then `jdub.cmd up`.
- An environment variable wins over a cluster's file, and a flag of a command wins over both.
- Only names that the file holds can be changed this way, so a misspelt name does nothing. A test fails when the file and this page disagree.
- `JDUB_ROOT` is the one setting that is not in the file. It names the JDUB folder and is read before the file; the `jdub` command sets it for you.

Three settings are not about JDUB's cluster: `JDUB_RUNTIME=fake` and `JDUB_FAKE_STATE` select a stand-in for Docker that is used for testing and for showing the flow, and `JDUB_DEBUG=1` shows a traceback instead of one line when something unexpected goes wrong.

## Choosing the runtime, the cluster and where things are kept

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_PROFILE` | `standard` | the profile 'jdub up' makes when no file of yours says otherwise: standard is one node on this computer, local-dev is three |
| `JDUB_CONFIG_DIR` | empty | the folder of your configuration (all.yaml, profiles, clusters); empty: iac/config in the JDUB folder; a name that is not absolute starts there |
| `JDUB_RUNTIME` | `auto` | auto: Docker if it is installed, else Podman / docker / podman / fake (a stand-in that shows the flow with no runtime) |
| `JDUB_ARCH` | empty | amd64 or arm64; empty: this computer's own |
| `JDUB_STATE_DIR` | empty | where JDUB keeps the cluster's keys, its kubeconfig and the seed; empty: the folder .jdub in your home folder |
| `JDUB_SEED_DIR` | empty | where the seed (the images and the k3s system images) is kept; empty: the folder seed in the state folder |
| `JDUB_FAKE_STATE` | empty | the stand-in runtime's state file; empty: fake-runtime.json in the state folder |
| `JDUB_DEBUG` | `0` | 1: a bug shows its traceback in place of one line |

## The cluster and how long to wait for it

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_API_PORT` | `6443` | the port the first node's API answers on, on this computer (127.0.0.1 only); the next nodes use the next ports |
| `JDUB_K3S_DISABLE` | `traefik servicelb metrics-server` | k3s parts that stay off: the platform brings its own gateway, load balancer and metrics |
| `JDUB_K3S_ARGS` | empty | more words for 'k3s server', for example --kube-apiserver-arg=... |
| `JDUB_NODE_CGROUPNS` | empty | host or private for the node containers; empty: the container runtime's own choice |
| `JDUB_CGROUP_V1` | `allow` | on a runtime that uses cgroup v1: allow lets the nodes start anyway (Kubernetes 1.35 and later refuse it unless told); refuse stops and says how to move to cgroup v2 |
| `JDUB_NETWORK_INTERNAL` | `0` | 1: the cluster's network has no way out (nothing published on this computer; 'jdub kubectl' still works) |
| `JDUB_NETWORK_SUBNET` | empty | an address range such as 172.28.0.0/24 for the cluster's network; empty: the runtime chooses |
| `JDUB_STOP_SECONDS` | `30` | seconds a node gets to stop by itself before it is stopped hard |
| `JDUB_UP_WAIT` | `300` | seconds 'jdub up' waits for the nodes to be Ready and the cluster's DNS to answer |
| `JDUB_POLL_SECONDS` | `3` | seconds between two looks while waiting |
| `JDUB_KUBECTL_TIMEOUT` | `300` | seconds one 'jdub kubectl' command may take |

## The helper containers

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_REGISTRY_PORT` | `5001` | the port of the image registry, on this computer (127.0.0.1 only) |
| `JDUB_DNS_ANSWER` | `127.0.0.1` | the address every name under the cluster's domain answers with (the Gateway of milestone M3 makes it real) |
| `JDUB_OPS_MEMORY_MB` | `256` | the most memory each ops container may use |

## Memory

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_MIN_MEMORY_MB` | `4096` | a container runtime with less than this gets a warning |
| `JDUB_MEMORY_TARGET_MB` | `6144` | the memory the whole platform may use when idle (what is left after the nodes is for milestones M2 to M5) |
| `JDUB_SETTLE_SECONDS` | `60` | 'jdub measure --settle' waits this long first, so that the figures are idle use and not the start-up peak |

## The acceptance run

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_ACCEPT_CLUSTER` | `jdub-accept` | the name of the cluster it makes and removes; your own cluster is never touched |
| `JDUB_FAILOVER_WAIT` | `180` | seconds the cluster of three gets, after its first node stops, to answer through another |
| `JDUB_PROBE_URL` | `http://1.1.1.1/` | an address on the internet that a node must NOT be able to reach on the isolated network |

## The fleet files

| Setting | Default | What it does |
| --- | --- | --- |
| `JDUB_FLEET_DIR` | `examples` | the folder that holds fleet.yaml and segments.yaml for 'jdub fleet check' when no folder is given; a name that is not absolute starts in the JDUB folder |
| `JDUB_FLEET_OUT` | `ci-out/fleet` | the folder 'jdub fleet render' writes into when --out is not given; it is made if it is missing, and it must be empty or hold an earlier render; a name that is not absolute starts in the JDUB folder |

## What is checked

A whole number must be a whole number and inside its limits (`JDUB_UP_WAIT` of at least 10 seconds, ports between 1 and 65535, and so on). A yes-or-no setting takes `1`, `true`, `yes` or `on` for yes and `0`, `false`, `no`, `off` or nothing for no; anything else is an error that names the setting and the value.

The profile and the other files that describe what JDUB makes are checked against schemas by `./jdub lint`, before anything is made.
