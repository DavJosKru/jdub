# Commands

Every command is `./jdub COMMAND` (`jdub.cmd COMMAND` on Windows). A command that works exits with 0. A command that cannot do what it was asked prints one line on the error output, `jdub: COMMAND failed: WHY`, and exits with 1. A word that is not a command exits with 2, and Ctrl-C ends with 130. SAM's helm button depends on exactly this, so it does not change.

Options before the command: `--version` prints `jdub X`, and `--runtime auto|docker|podman|fake` picks the container runtime for one run (`fake` is a stand-in that shows the flow on a computer with no runtime and proves nothing about Docker).

## Making and removing a cluster

| Command | What it does |
| --- | --- |
| `up [--profile A\|A1\|A3] [--name NAME] [--isolated]` | Makes the cluster, or starts it again, and waits until it is ready. Never downloads. `--isolated` puts it on a network with no way out. A cluster that exists as one shape is not turned into another: the command says to run `destroy --purge` first. |
| `down [--profile P] [--name NAME]` | Stops the machines and keeps their data. Stopping what is not there is not an error. |
| `destroy [--purge] [--yes]` | Removes the machines and the network. Keeps the data volumes and the keys, so `up` brings the same cluster back. `--purge` removes those too, after asking (a script must say `--yes`). |
| `status [--json]` | Says how the cluster is. Exit code 0 only when it is running. |
| `kubectl WORDS...` | Runs kubectl inside the first running server and passes everything after `kubectl` to it, options included. With no words it runs `get nodes`. `--name NAME` may follow `kubectl`. |
| `measure [--settle] [--json]` | Shows the memory each machine uses, the total and the budget. Exit code 1 when over the budget. `--settle` waits `JDUB_SETTLE_SECONDS` first. |

`--profile` and `--name` are optional on every command that works on a cluster. When a cluster exists, the commands use the shape it was made as, so you do not repeat `--profile A3`. `--name` gives a second cluster of your own; two clusters that run at once need different `JDUB_API_PORT` and `JDUB_REGISTRY_PORT` settings.

## What `status` says

The state is one of: `absent` (nothing made), `stopped`, `running` (the API answers, every node is Ready and the helper containers run), `degraded` (something is down) or `unknown` (the container runtime does not answer). `status --json` has these keys: `cluster`, `profile`, `variant`, `shape`, `logical`, `substrate`, `runtime`, `state`, `ready`, `serving`, `nodes`, `services`, `kubeconfig`, `seed`, `version`, `milestone` and `problem`. `logical` is true when the nodes are containers on one computer.

## Getting what a cluster is made from

| Command | What it does |
| --- | --- |
| `seed build` | On a computer with internet: pulls the images, pins their digests, downloads the k3s system images, checks every file's hash and writes the seed. The only command that uses the network. |
| `seed load FOLDER` | On a computer without internet: checks every file of a seed built elsewhere against its hash, then loads it. Nothing is loaded when one file is damaged. |
| `seed status` | Lists which images and system images are on this computer. Exit code 1 when something is missing. |

## Checking JDUB

| Command | What it does |
| --- | --- |
| `accept [--keep]` | The acceptance run of this milestone. Makes its own cluster (named by `JDUB_ACCEPT_CLUSTER`, never yours) on a network with no way out, checks each promise, and writes `ci-out/accept-M1-TIME.txt` and `.json` with PASS, FAIL or SKIP for each check. SKIP means a tool was missing from an image: it is not a pass. `--keep` leaves the cluster of three running. |
| `lint [NAMES]` | Checks JDUB's own files: no provider names above the adapters, no network use outside `seed build`, no banned names, links and indexes of the guides, schemas, and the pinned pipeline. |
| `docs [--path]` | Prints the folder of these guides on the first line (SAM reads that), and without `--path` the guides in it. |

## Commands that belong to later milestones

`open pipeline --print` (the address of the deployment pipeline, milestone M2) and `test run --project PATH --json` (testing an app on the cluster, milestone M9, which needs the app bundle of M5 and the development environment of M6) exist so that SAM's buttons get an honest line instead of "unknown command". Today they exit with 1 and say which milestone brings them.
