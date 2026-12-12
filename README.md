# JDUB

JDUB is short for "Just Works Kubernetes Deployments". It makes a Kubernetes cluster on your own computer from files you already have, and it needs no internet to run. It is the companion of [SAM](https://github.com/DavJosKru/samaratin) and, like SAM, it works air-gapped only. Its face is a shrug: `¯\_(ツ)_/¯`. Meh, it just works.

## Where it stands

JDUB is built in fifteen milestones, M0 to M9 with M1b, M1c and M1d between M1 and M2, M3b after M3 and M5b after M5 (see the [Roadmap](docs/ROADMAP.md)). Milestone M1 is built and accepted: one command makes a cluster of one node or of three on a laptop, with an image registry, an object store and a DNS server beside it, and another says how it is. Its acceptance run, `./jdub accept`, passed on a real Docker on 2026-11-15 and again on 2026-12-11 (Windows with WSL 2, cgroup v1): 13 checks passed both times, none failed or was skipped, and one idle node with the helpers used 554 MiB the first time and 677 MiB the second. The second run also started three nodes one at a time and had them ready after 72 seconds, which a start of all three together had not managed on that laptop on 2026-12-04. That is one computer, so the same command is how you find out about yours, and every failure that gets reported goes into the [troubleshooting page](docs/TROUBLESHOOTING.md). The images in the seed are the upstream projects' own, pinned by digest and **not yet scanned or hardened**: that is the release gate of milestone M8, and the tool says so each time. A release can already be made and installed: `./jdub release build` turns a seed into one folder (the program, the seed in parts, a list of hashes, an installer and, once the maintainer has made a signing key, a signature), and the installer in it checks every file and sets JDUB up on a computer with no internet. A workflow for GitHub does those steps on a tag. It has not run on a real forge, no release has been published, and the installer sets up JDUB only: Python and a container runtime must already be there (the [installation guide](docs/INSTALLATION.md) has the steps, and the maintainers' [release page](docs/dev/RELEASE.md) says what was tried and what was not). The next step, M1b, is a kit that brings its own container runtime and Python so that nothing has to be installed first and, on a Windows with no WSL 2, Microsoft's own offline installer for it, which an administrator approves once; it is designed (decision 18 of the [design record](docs/dev/EVALUATION.md)) and not built, and until it is built you install a container runtime and Python 3.10 or newer yourself. Decision 29 goes one step further: one release makes one offline installer for SAM and JDUB together, which uses a Docker or Podman that already works and brings one only where there is none. It too is designed and not built. After it comes M1c, looking at a cluster (decision 19, amended on 16 Nov): `jdub clusters` and `jdub open k9s`, so that JDUB alone can look at a cluster, while the console itself is SAM's JDUB view, which reads the same list. `jdub clusters` is built; `jdub open k9s` is accepted as a design and not started. Then comes M1d, the management cluster (decisions 27 and 32): a small cluster that `jdub init` makes (and `jdub up` makes first when there is none), light or HA, with the sign-in (Keycloak) and the maintainers' Git (Gitea) in it, later the secrets store and the one place where every cluster's metrics, logs and traces arrive, and nothing that runs a customer's code. It is designed and not started, and a second cluster on a laptop has not been measured. Everything after M1d is not started. M5b, the management cluster's own watching (decision 28), is a service mesh and a SIEM that collects the security events of every cluster in one place; it is designed and not started, it is part of JDUB and not of SAM, and a laptop leaves both off unless it asks.

## Three commands

On a computer with internet, once:

```
./jdub seed build
```

Then, with or without internet:

```
./jdub up
./jdub status
```

On Windows, open Command Prompt or PowerShell in the JDUB folder and type `jdub.cmd` where this page says `./jdub`; a double-click gives it no command, so it only lists the commands. You need Python 3.10 or newer and Docker Desktop (or Docker Engine, or Podman, which is untried), with about 4 GB of memory for containers. [Start here](docs/GETTING_STARTED.md) explains each step and what you should see.

With no internet at any point, take a release folder instead: `bash jdub-setup.sh` inside it checks every file, sets JDUB up and loads the seed, and then `jdub up` and `jdub status` work as above. No release has been published yet; [Installation](docs/INSTALLATION.md) has the steps.

## The guides

The [guides](docs/README.md) say what you will have at the end of each page, what you need first, the steps with their output, and what to do when it does not work: [installation](docs/INSTALLATION.md), [commands](docs/COMMANDS.md), [profiles](docs/PROFILES.md), [cluster configuration](docs/CONFIG.md), [air-gapped operation](docs/AIRGAP.md), [settings](docs/SETTINGS.md), [memory](docs/MEMORY.md), [working with SAM](docs/WITH_SAM.md) and [troubleshooting](docs/TROUBLESHOOTING.md).

Two more pages say which programs JDUB will bring at each level and why, and how it stands to FedRAMP: [apps by level](docs/APPS.md) and [standards and FedRAMP](docs/STANDARDS.md). Both are a design, written from data files, and nobody has assessed any of it.

## For whoever works on it

The rules are SAM's: a file holds at most 500 lines of code, every function has a documented summary, inputs, outputs and calls, nothing is built into the code that a settings file could hold, and the guides are updated with the code. Python 3.10, standard library only.

```
python3 tests/run_all.py          every test, and which ones were skipped
./jdub lint                       the checks on JDUB's own files
python3 scripts/codecheck.py      size and documentation rules
```

The maintainers' notes are in [docs/dev](docs/dev/README.md): the design record, what each folder is for, the `nodes` contract every machine adapter keeps, what M1 built and did not, and the checks. The contract tests with SAM need SAM's repository next to this one (or `SAM_REPO` set to its folder) and are skipped, and reported as skipped, without it.

JDUB's own licence has not been chosen yet. [Credits and licences](docs/CREDITS.md) lists what a cluster is made from and under which licences.
