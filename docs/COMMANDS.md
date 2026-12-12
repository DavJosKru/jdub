# Commands

Every command is `./jdub COMMAND` (`jdub.cmd COMMAND` on Windows). A command that works exits with 0. A command that cannot do what it was asked prints one line on the error output, `jdub: COMMAND failed: WHY`, and exits with 1. A word that is not a command exits with 2, and Ctrl-C ends with 130. The two commands of later milestones (see the end of this page) print the same line and exit with 69, so that a program that calls JDUB can tell "this JDUB does not have that yet" from a failure. SAM's helm button depends on exactly this, so it does not change without SAM changing with it.

Options before the command: `--version` prints `jdub X`, and `--runtime auto|docker|podman|fake` picks the container runtime for one run (`fake` is a stand-in that shows the flow on a computer with no runtime and proves nothing about Docker).

## Making and removing a cluster

| Command | What it does |
| --- | --- |
| `up [--profile standard\|local-dev\|NAME] [--name NAME] [--isolated]` | Makes the cluster, or starts it again, and waits until it is ready. A new cluster of three starts one node at a time. Never downloads. `--isolated` puts it on a network with no way out. A cluster that exists as one shape is not turned into another: the command says to run `destroy --purge` first. |
| `down [--profile P] [--name NAME]` | Stops the machines and keeps their data. Stopping what is not there is not an error. |
| `destroy [--purge] [--yes]` | Removes the machines and the network. Keeps the data volumes and the keys, so `up` brings the same cluster back. `--purge` removes those too, after asking (a script must say `--yes`). |
| `status [--json]` | Says how the cluster is. Exit code 0 only when it is running. |
| `clusters [--json]` | Lists the clusters on this computer, one line each: the name, the profile it was made as, the nodes running out of the nodes it should have, and the state (`running`, `partly running`, `stopped`, or `removed, data kept` for a cluster whose containers are gone and whose data is not). A `*` marks the cluster that a command works on when it is given no `--name`. It asks the container runtime and no cluster, so it is quick and works while a cluster is down; `status --name NAME` asks one cluster how it is. `--json` prints `{"clusters": [...]}` with `name`, `profile`, `nodes`, `expected`, `state` and `current` for each. |
| `kubectl WORDS...` | Runs kubectl inside the first running server and passes everything after `kubectl` to it, options included. With no words it runs `get nodes`. `--name NAME` may follow `kubectl`. |
| `measure [--settle] [--json]` | Shows the memory each machine uses, the total and the budget. Exit code 1 when over the budget. `--settle` waits `JDUB_SETTLE_SECONDS` first. |

`--profile` and `--name` are optional on every command that works on a cluster. When a cluster exists, the commands use the shape it was made as, so you do not repeat `--profile local-dev`. `--name` gives a second cluster of your own; two clusters that run at once need different `JDUB_API_PORT` and `JDUB_REGISTRY_PORT` settings.

A command that is given no `--name` works on the cluster the profile makes, which is called `jdub-local`. When that cluster is not there, `status`, `kubectl`, `down` and `measure` work on the only cluster on this computer, if there is exactly one, and say which on the error output, so that what a program reads from the standard output stays clean. When there are several they stop and list them. `up` always makes the profile's own cluster, and `destroy` stops and lists the clusters instead of removing one you did not name, so that neither takes another cluster's place. `clusters` lists what is here at any time.

## What `status` says

The state is one of: `absent` (nothing made), `stopped`, `running` (the API answers, every node is Ready and the helper containers run), `degraded` (something is down) or `unknown` (the container runtime does not answer). `status --json` has these keys: `cluster`, `profile`, `shape`, `logical`, `substrate`, `runtime`, `state`, `ready`, `serving`, `nodes`, `services`, `kubeconfig`, `seed`, `version`, `milestone`, `problem` and `others` (the names of the other clusters on this computer, filled in only when this one is `absent`). `logical` is true when the nodes are containers on one computer.

## Changing a cluster: its configuration

Everything about a cluster that you may change is in the folder `iac/config`, apart from JDUB itself, and [CONFIG.md](CONFIG.md) says how.

| Command | What it does |
| --- | --- |
| `config show [NAME] [--profile P] [--json]` | Lists every value of the cluster NAME (the one a profile makes when there is no name) and the file each value comes from: JDUB's defaults, your files, an environment variable. Changes nothing. |
| `config init [NAME] [--profile P]` | Writes `iac/config/clusters/NAME/cluster.yaml` with every line commented out, ready to edit. It never writes over a file that is there. |
| `config check` | Checks every file of your configuration folder against its schema, and the names in it against the programs and the settings that exist. Exit code 1 when a file has a problem. |
| `config path` | Prints the folder of your configuration, so that a script can go there. |

## Getting what a cluster is made from

| Command | What it does |
| --- | --- |
| `seed build` | On a computer with internet: pulls the images, pins their digests, downloads the k3s system images, checks every file's hash and writes the seed. The only command of a release that uses the network (`ci tools` and `ci pin` fetch programs too, and `release publish` talks to GitHub; a release carries none of them). |
| `seed load FOLDER` | On a computer without internet: checks every file of a seed built elsewhere against its hash, then loads it. Nothing is loaded when one file is damaged. |
| `seed status` | Lists which images and system images are on this computer. Exit code 1 when something is missing. |

## Checking JDUB

| Command | What it does |
| --- | --- |
| `accept [--keep]` | The acceptance run of this milestone. Makes its own cluster (named by `JDUB_ACCEPT_CLUSTER`, never yours) on a network with no way out, checks each promise, and writes `ci-out/accept-M1-TIME.txt` and `.json` with PASS, FAIL or SKIP for each check. SKIP means a tool was missing from an image: it is not a pass. `--keep` leaves the cluster of three running. |
| `lint [NAMES]` | Checks JDUB's own files: no provider names above the adapters, no network use outside `seed build` and the installer of the pipeline's tools, no banned names, links and indexes of the guides, schemas, and the pinned pipeline. |
| `ci ACTION [NAMES] [--all] [--check] [--image]` | Runs JDUB's own pipeline, the checks that run on a forge, on this computer. `scan IMAGE...` scans images that Docker has with NeuVector's scanner, through a registry that lives for the scan only (SAM's pipeline calls it for the image it builds; the findings are listed, not judged); `list` shows the jobs (`--all` adds the ones JDUB does not run, and why); `--image` adds the jobs that build and scan images, which need Docker and a network, and which `job`, `pipeline`, `list` and `status` take: JDUB's own image is built by `build-image` and scanned by `image-secrets`, `grype`, `sbom`, `neuvector-scan`, `image-hardening` and `image-unauthorized` (the jobs of SAM's pipeline, under the same names), and each image of the seed is scanned by NeuVector's scanner in a job of its own (a run without it leaves them all out; `job neuvector --image` scans all the images of the seed in one run); `tools [NAMES]` puts the programs the jobs need in your cache folder, each checked against its hash; `pin [NAMES]` looks up the newest release of each tool (with internet) and rewrites the two lock files that name them; `job NAME` runs one job; `pipeline [NAMES]` runs them in the order of the stages and judges them; `gate` judges what the jobs left; `status` shows the last run; `export [github\|gitea\|gitlab\|all]` writes the files the forges read, and with `--check` writes nothing and says whether they are up to date; `check` checks the definition. Exit code 0 when it went well, 1 when a job that gates failed, 2 when only a job that reports found problems, 127 when the tools could not be put here. The results are in `ci-out`. For the people who build JDUB: [the pipeline](dev/PIPELINES.md). |
| `tools ACTION [NAMES] [--from RELEASE_FOLDER] [--json]` | The programs that scan, check and sign: the ones JDUB's own pipeline runs, by the same hashes. `list` shows each tool, its version and whether it is on this computer (`--json` prints JSON); `install [NAMES]` puts them in your cache folder, each checked against its hash, and `--from RELEASE_FOLDER` takes them from a release (the scanners are in its tools file), which is the only way on a computer with no internet (the program of a release never downloads, and a release built without its tools says so and is refused); `path` prints the folder of the programs, to put in front of your PATH. A failure is one line that says why, and exit code 1. For the people who build JDUB: [the tools](dev/TOOLS.md). |
| `release ACTION [FOLDER] [--seed DIR] [--tools DIR] [--out DIR] [--expect-version VERSION] [--commit ID] [--fingerprint HEX] [--require-signature] [--tag TAG] [--repo OWNER/NAME]` | Makes and checks the release: the folder of files that a person downloads and sets JDUB up from on a computer with no internet. It is for the people who build JDUB (a release does not carry it): [the release](dev/RELEASE.md). `build` makes the folder from the seeds that `seed build` made (`--seed DIR`, once for each processor family, none for a program with no seed; `--tools DIR` puts the scanners in the release, from the folder that `tools` made; `--out DIR` names the folder; `--expect-version` stops unless this copy of JDUB is that version; `--commit` names the commit the release is made from). `tools [FOLDER]` gathers the scanners on a computer with the internet: the programs of JDUB's lock file, and the wheels of the Python tools for each Python that the release settings name. `sign` signs the list of hashes with the key that the environment holds. `check [FOLDER]` reads a folder the way the installer does (`--fingerprint HEX` compares its key with the one published apart from the release, and `--require-signature` makes a release that is not signed a problem). `fingerprint FILE` names a public key. `publish [FOLDER]` puts a folder that checks out and is signed on GitHub as a draft, checks that every file arrived whole, and only then makes it public (`--tag` names the tag, `--repo` the repository). `keygen [FOLDER]` makes the key pair that signs releases. Exit code 0 when it went well and 1 when it did not. To install a release, run the `jdub-setup.sh` that comes with it ([Installation](INSTALLATION.md)). |
| `docs [--path]` | Prints the folder of these guides on the first line (SAM reads that), and without `--path` the guides in it. |

## Checking and rendering the files of a fleet

| Command | What it does |
| --- | --- |
| `fleet check [FOLDER]` | Reads `fleet.yaml` and `segments.yaml` from FOLDER, or from the folder `JDUB_FLEET_DIR` names when there is none (by default the two samples), checks each against its schema and then against the other, and says what it found. It writes nothing and touches no cluster, so it is safe to run at any time. Exit code 0 when there is no error and 1 when there is one; a note does not change it. |
| `fleet render [FOLDER] [--out DIR] [--check]` | Checks the two files as `fleet check` does and, when there is no error, writes everything the clusters and their machines are given into DIR, or into the folder `JDUB_FLEET_OUT` names when there is none: for each cluster the variables of its node groups, the rules of its host firewalls, its DNS zones, its front door, its network policy and one file for each program it runs, and for each pair of clusters that an opening joins, one file for the tunnel. The files are the same every time. Writing again changes only the files that differ, and removes those of what you took out. DIR must be empty or hold an earlier render (it holds a file named `MANIFEST.sha256`): any other folder, a manifest that JDUB did not write and a link in the way are refused, and nothing is written. `--check` writes nothing and says which files would change: exit code 0 when DIR is up to date, 1 when it is not or when the check finds an error. |

## What `fleet check` says

The first line says how long each file is (a file may have 500 lines), and the second how many errors and notes there are. Each error is one line that starts with `ERROR` and the file, says what is wrong and, where it can, what to write instead. A note starts with `note` and says something that is true of the fleet and that you may not want: a control plane of one, a program that has not been shown to run with no internet, a program that is paused, and a setting for post-quantum protection that cannot be kept in full (see [Post-quantum protection](POST_QUANTUM.md)). When there is no error, the rest is the fleet as the two files define it: the network, what each cluster runs, the pages each one serves, who may talk to whom, and the tunnels between clusters.

A file that is missing, or that is not YAML that JDUB reads, is not a finding: the command prints one line on the error output, as every command does, and exits with 1.

## What `fleet render` writes

The first line says how many files were written, for how many clusters, into which folder, and how many were new, changed, removed or already as they should be. A note follows for each thing that is true of the fleet and that you may not want, and for each thing the files ask for that is not made yet (an overlay is listed but not applied, and a cluster whose Kyverno is off gets no rule that isolates a new namespace). With `--check` the files that differ are listed, a few of each kind, and the last line says whether the folder is up to date.

| File (below DIR) | What it holds |
| --- | --- |
| `clusters/NAME/cluster.yaml` | What the cluster is, where it runs, its zone and the machines that answer for it, its front door, how long things live in it, and the words that its post-quantum setting gives to each tool |
| `clusters/NAME/nodes.tfvars.json` | The variables of its node groups |
| `clusters/NAME/firewall/ROLE.nft` | The firewall of each kind of machine in it |
| `clusters/NAME/dns/` | The CoreDNS file that each of its name servers runs (the ops host and the control-plane nodes, as `dns.answer-on` says) and the zone of each cluster it serves |
| `clusters/NAME/front-door/` | Its Gateway, what each name leads to and who may reach it, the certificates of the names that end TLS there, and a pool of floating addresses when the edge is `metallb` |
| `clusters/NAME/policies/` | The rule that gives a new namespace a default-deny network policy |
| `clusters/NAME/programs/PROGRAM.yaml` | One file for each program that is enabled or paused in the cluster, with its settings |
| `tunnels/A-B.yaml` | One file for each pair of clusters that an opening joins, with what may cross and the second key exchange that the post-quantum setting asks for |
| `MANIFEST.sha256` | The hash of every other file, in the form `sha256sum -c` reads |

The command writes files and nothing else: it makes no machine, starts no program and changes no cluster. The ops hosts and name servers that would read the firewall rules, the zones and the tunnel files are not built yet, and no packet has gone through a rule it wrote, so today the files show what each machine would be given, to read, review and keep in Git.

## Commands that belong to later milestones

`open pipeline --print` (the address of the deployment pipeline, milestone M2) and `test run --project PATH --json` (testing an app on the cluster, milestone M9, which needs the app bundle of M5 and the development environment of M6) exist so that SAM's buttons get an honest line instead of "unknown command". Today they exit with 69 (the code that `sysexits.h` calls `EX_UNAVAILABLE`, not 1, because nothing failed: this JDUB does not have them yet) and say which milestone brings them.
