# Cluster configuration

Everything you may want to change about a cluster is in one folder, `iac/config`: how many nodes it has, its domain and its port, which programs run on it, which program does each job, and how each program is set. You change a file there and nothing else. The rest of JDUB is in `iac/shipped`; it is JDUB's, an update replaces it, and you never edit it.

## What you will have at the end

You know where your files are and which file wins when two of them disagree. You can switch a program on or off, choose which program does a job, change one program's settings for one cluster, make a profile of your own, and check a change before you make a cluster.

## Your folder and JDUB's folder

```
iac/
  config/                    YOURS. The only folder you edit; an update never touches it.
    all.yaml                 every cluster on this computer
    profiles/NAME.yaml       every cluster of the profile NAME (a file here is also a profile of your own)
    clusters/NAME/
      cluster.yaml           the cluster NAME
      apps/PROGRAM.yaml      one program, in the cluster NAME only
    overlays/                changes that nothing above offers (milestone M5)
  shipped/                   JDUB'S. An update replaces it; read it, do not edit it.
    defaults/                what every cluster, and each profile, starts from
    catalogue/               every program JDUB knows, and what each gives and needs
    modules/                 OpenTofu modules: the machines of a cluster
    terragrunt/              Terragrunt units: read your files and run the modules
    charts/                  Helm charts: the programs that run in a cluster
    workspaces/              the workspaces of milestone M6
```

Every file in `iac/config` is optional. With none, you get the cluster JDUB has always made.

A cluster is called by its name: `./jdub up --name lab` reads `iac/config/clusters/lab`. The cluster that `./jdub up` makes when you give no name is called `jdub-local`, so its files are in `iac/config/clusters/jdub-local`.

### Keeping your files outside the JDUB folder

If JDUB runs from a container, from a read-only folder, or from a folder that you replace on every update, keep your files somewhere that stays, and tell JDUB where with the setting `JDUB_CONFIG_DIR` ([Settings](SETTINGS.md)). A name that is not absolute starts in the JDUB folder.

```
JDUB_CONFIG_DIR=/home/me/jdub-config ./jdub up
./jdub config path
```

The second command prints the folder that JDUB reads. To make the setting last, put it in `jdub.env` when you can change that file. When JDUB's own folder is read-only, or is replaced on every update, `jdub.env` goes with it: set `JDUB_CONFIG_DIR` in the environment that starts JDUB instead. For a container, that is an environment variable of the container, with your folder mounted at the path it names. The `config` commands write only in your folder: `config init`, `config show` and `config check` were run against a copy of JDUB that was made read-only, and nothing was written in it.

## Which file wins

A cluster's configuration is these files laid over each other, lowest first. A later one wins, line by line.

| # | Where it comes from | What it says |
| --- | --- | --- |
| 1 | `jdub.env`, the settings file | The settings JDUB has always had. The bottom of the stack, for the lines that have one: the API port, the k3s parts that stay off, the network, how long to wait |
| 2 | `iac/shipped/defaults/base.yaml` | What every cluster gets |
| 3 | `iac/shipped/defaults/profiles/PROFILE.yaml` | What the profile adds: `standard` is one node, `local-dev` is three |
| 4 | `iac/config/all.yaml` | Every cluster on this computer |
| 5 | `iac/config/profiles/PROFILE.yaml` | Every cluster of that profile |
| 6 | `iac/config/clusters/NAME/cluster.yaml` | This cluster |
| 7 | `iac/config/clusters/NAME/apps/PROGRAM.yaml` | This program, in this cluster |
| 8 | An environment variable | One run: `JDUB_UP_WAIT=600 ./jdub up` |
| 9 | A flag | One command: `--profile local-dev` |

Lines merge like this:

- A block (`cluster`, `network`, `settings`) merges line by line. A later file changes only the lines it writes.
- A list replaces the whole list. `disable: [servicelb]` does not add to an earlier `disable`; it is the list.
- A program is on or off as the last file that says so leaves it.
- A program's `settings` merge the way Helm merges values: a mapping merges, anything else replaces, and `null` removes a key. Each file's settings are also kept apart and given to Helm in this order.

**`./jdub config show NAME` prints the result and, next to every value, the file it came from.** Use it before you change anything and after.

## Your first change

```
./jdub config init lab --profile local-dev
```

This writes `iac/config/clusters/lab/cluster.yaml` with every line commented out, so nothing changes yet. It never overwrites a file of yours. Open it, take the `#` off the lines you want, and write your values:

```yaml
schemaVersion: 1
kind: config
cluster:
  profile: local-dev
  domain: lab.localhost
  apiPort: 6500
```

Then look at what you made, check it, and make the cluster:

```
./jdub config show lab
./jdub config check
./jdub up --profile local-dev --name lab
```

`config show` lists the files it looked for and whether each was there, then every value with its file. The lines you wrote say `clusters/lab/cluster.yaml`:

```
the configuration of the cluster lab: profile local-dev (chosen by clusters/lab/cluster.yaml)
...
values:
  cluster.apiPort                6500                                  clusters/lab/cluster.yaml
  cluster.domain                 lab.localhost                         clusters/lab/cluster.yaml
  cluster.label                  three nodes (logical)                 shipped profile local-dev
  cluster.nodes                  3                                     shipped profile local-dev
  programs.ops-garage.enabled    true                                  shipped base
```

`config check` reads every file in your folder, whether or not a cluster uses it, and lists every problem, not only the first. It exits with 1 when there is one. `./jdub config show lab --json` gives the same facts for a program to read.

## Every line you can write

Every line is optional, and a file that has only comments is the same as no file. A block with nothing under it is an empty block. The first two lines of a file are always `schemaVersion: 1` and `kind: config`, except in `apps/PROGRAM.yaml`, which holds one program's lines and nothing else.

### `cluster`

| Line | Allowed | Default | What it does |
| --- | --- | --- | --- |
| `profile` | `standard`, `local-dev`, or the name of a file in `profiles/` | `standard` | Which profile this cluster is. Write it in `all.yaml` or in the cluster's own file |
| `label` | text | the profile's | The words `jdub status` uses for the shape |
| `nodes` | 1, 3 or 5 | 1 for `standard`, 3 for `local-dev` | How many nodes. Each is a control-plane node that also runs workloads. One and three have run on a real Docker; five has been tried only on the stand-in runtime |
| `domain` | a domain name | `jdub.localhost` | The cluster's own domain. JDUB's DNS container answers every name under it |
| `distribution` | `k3s` | `k3s` | What turns the nodes into a cluster. RKE2 arrives with milestone M7 |
| `substrate` | `container` | `container` | What a node is made of. Machines and cloud accounts arrive with milestone M7 |
| `apiPort` | 1 to 65535 | 6443 | The port on this computer where the first node's API answers (127.0.0.1 only). The next nodes use the next ports |
| `disable` | a list of k3s parts | `[traefik, servicelb, metrics-server]` | The parts of k3s that stay off, because JDUB brings its own |
| `extraArgs` | a list of words | `[]` | More words for `k3s server` |
| `nodeMemoryMb` | 0 or more | 0 | A memory limit for each node in MB; 0 means none (k3s needs about 500 MB) |
| `cgroupns` | `host`, `private` or empty | empty | The cgroup namespace of the node containers; empty lets the container runtime choose |
| `upWaitSeconds` | 1 to 86400 | 300 | How long `jdub up` waits for the nodes to be Ready |

### `network`

| Line | Allowed | Default | What it does |
| --- | --- | --- | --- |
| `isolated` | `true` or `false` | `false` | `true`: the cluster's network has no way out and nothing is published on this computer; `jdub kubectl` still works |
| `subnet` | an address range such as `172.28.0.0/24` | empty | The cluster's network; empty lets the container runtime choose |

### `programs`

```yaml
programs:
  ops-garage: {enabled: false}
  istio:
    enabled: true
    settings: {mesh: ambient, replicas: 2}
```

`enabled` switches a program on or off. `settings` are the program's values, merged as above and handed to its Helm chart when it is installed. The names are the programs of the catalogue: `./jdub config show` lists the ones that no file of yours mentions, and the [apps page](APPS.md) says what each one is for. The same lines can sit in `clusters/NAME/apps/PROGRAM.yaml` without the `programs:` and the name, one file for each program:

```yaml
# iac/config/clusters/lab/apps/istio.yaml
enabled: true
settings:
  mesh: sidecar
  resources: {limits: {memory: 512Mi}}
```

A file in `apps/` is the last layer, so it wins over `cluster.yaml`. The file is named after the program.

### `capabilities`

```yaml
capabilities:
  object-store: garage
```

A capability is a job, such as `object-store` or `registry`. This line says which program does it: that program is switched on, and every other program of the catalogue that gives the same capability is switched off. The same file may still switch any of them with a line under `programs`, and that line wins. Today the catalogue holds one program for each job, so there is nothing to choose between yet; the line is checked now and starts to matter when a second program gives a job. Your own program, in place of a program of JDUB's, arrives with the overlays of milestone M5.

### `settings`

```yaml
settings:
  JDUB_STOP_SECONDS: 60
```

Any line of the settings file `jdub.env`, for this cluster only; [Settings](SETTINGS.md) lists them all. Eight settings are read before any cluster is known and so cannot be changed here: `JDUB_PROFILE` (use `cluster: profile:`), `JDUB_CONFIG_DIR`, `JDUB_RUNTIME`, `JDUB_ARCH`, `JDUB_STATE_DIR`, `JDUB_SEED_DIR`, `JDUB_FAKE_STATE` and `JDUB_DEBUG`. A file that names one is an error, and the message says so. The common lines also have a line of their own: `apiPort` is `JDUB_API_PORT`, `disable` is `JDUB_K3S_DISABLE`, `extraArgs` is `JDUB_K3S_ARGS`, `cgroupns` is `JDUB_NODE_CGROUPNS`, `upWaitSeconds` is `JDUB_UP_WAIT`, `isolated` is `JDUB_NETWORK_INTERNAL` and `subnet` is `JDUB_NETWORK_SUBNET`.

## Things people do

**Switch a program off.** In `all.yaml` for every cluster, or in `cluster.yaml` for one: `programs: {ops-garage: {enabled: false}}`. The object store of the ops host is then not made.

**Give one cluster three nodes.** `cluster: {nodes: 3}` in its `cluster.yaml`, or `profile: local-dev`. A cluster that exists keeps its shape: `./jdub destroy --purge --name lab` first, then `./jdub up --name lab`.

**Run two clusters at once.** They need different ports. In each cluster's file: `cluster: {apiPort: 6500}` and `settings: {JDUB_REGISTRY_PORT: 5002}`.

**A slow computer.** `cluster: {upWaitSeconds: 900}`.

**A cluster with no way out.** `network: {isolated: true}`.

**A profile of your own.** Write `iac/config/profiles/lab.yaml` with the lines every cluster of that profile shares, then `./jdub up --profile lab`. It sits on the shipped base, like `standard` and `local-dev`, and a cluster's own file still wins over it.

## What is checked

Before anything is made, every file is read and checked:

- The file is YAML, and it has the lines the schema allows: a mistyped line (`nodez`) or a number that is not allowed (`nodes: 4`) is an error that names the file, the line and, where it can, the line you meant.
- Every program, capability and setting you name exists, and the program a capability names does give it.
- A file that cannot be read stops the command. It is never skipped.

Not checked: the values inside a program's `settings`. They are Helm values, and the chart that uses them is the one that knows.

## What works today

- The profiles `standard` and `local-dev`, every line of `cluster` and `network`, the `settings` block, and the three programs that run beside the cluster (`ops-registry`, `ops-garage`, `ops-dns`) are real: the files change what `./jdub up` makes. This has been tested with the stand-in runtime; one and three nodes have run on a real Docker, and the version that reads these files has not yet been tried there.
- Every other program you switch on is written down and listed when the cluster is made, with the words "nothing installs them yet". The apps arrive with milestones M2 to M5, and this configuration does not change when they do.
- The folder `iac/shipped` also holds the OpenTofu modules and Terragrunt units that read exactly these files and describe the same nodes. A test makes sure that they and `jdub` read a cluster alike, and the module passes its own tests against mock providers. They have not made a real cluster yet, so `./jdub up` does not run them; that switch comes once they have.

## When it does not work

| What you see | What it means | What to do |
| --- | --- | --- |
| `there is no profile 'x'` followed by the profiles that exist | The profile has no file | Use one of those, or write `iac/config/profiles/x.yaml` |
| `programs.istoi is not a program of the catalogue; did you mean 'istio'?` | A name is mistyped | Use the name it suggests |
| `the key 'nodez' is not known (did you mean 'nodes'?)` | A line is mistyped | Use the name it suggests |
| `4 is not one of [1, 3, 5]` | The value is not allowed | Use one of the values listed |
| `settings.JDUB_STATE_DIR is read before any file of the configuration` | The setting is read first | Put it in `jdub.env`, or set it as an environment variable |
| `the cluster lab already has 1 node(s) and local-dev asks for 3` | The cluster was made with another shape | `./jdub destroy --purge --name lab`, then `./jdub up --name lab` |
| `is already there` after `config init` | The file exists, and it is yours | Edit it |
| A value is not what you wrote | A later file, an environment variable or a flag wins | `./jdub config show NAME` says which one |

More: [Troubleshooting](TROUBLESHOOTING.md), [Deployment profiles](PROFILES.md), [Settings](SETTINGS.md) and [Commands](COMMANDS.md).
