# JDUB

JDUB is short for "Just Works Kubernetes Deployments". It makes a Kubernetes cluster on your own computer from files you already have, and it needs no internet to run. It is the companion of [SAM](https://github.com/DavJosKru/samaratin) and, like SAM, it works air-gapped only. Its face is a shrug: `¯\_(ツ)_/¯`. Meh, it just works.

## Where it stands

JDUB is built in ten milestones, M0 to M9 (see the [Roadmap](docs/ROADMAP.md)). Milestone M1 is built: one command makes a cluster of one node or of three on a laptop, with an image registry, an object store and a DNS server beside it, and another says how it is. It has been tested against a stand-in for Docker, and it **has not yet been run on a real Docker**. The command `./jdub accept` is the run that proves it on your computer, and the memory figures stay "not measured yet" until it has run. The images in the seed are the upstream projects' own, pinned by digest and **not yet scanned or hardened**: that is the release gate of milestone M8, and the tool says so each time. Everything after M1 is not started.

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

On Windows, type `jdub.cmd` where this page says `./jdub`. You need Python 3.10 or newer and Docker Desktop (or Docker Engine, or Podman, which is untried), with about 4 GB of memory for containers. [Start here](docs/GETTING_STARTED.md) explains each step and what you should see.

## The guides

The [guides](docs/README.md) say what you will have at the end of each page, what you need first, the steps with their output, and what to do when it does not work: [installation](docs/INSTALLATION.md), [commands](docs/COMMANDS.md), [profiles](docs/PROFILES.md), [air-gapped operation](docs/AIRGAP.md), [configuration](docs/SETTINGS.md), [memory](docs/MEMORY.md), [working with SAM](docs/WITH_SAM.md) and [troubleshooting](docs/TROUBLESHOOTING.md).

## For whoever works on it

The rules are SAM's: a file holds at most 500 lines of code, every function has a documented summary, inputs, outputs and calls, nothing is built into the code that a settings file could hold, and the guides are updated with the code. Python 3.10, standard library only.

```
python3 tests/run_all.py          every test, and which ones were skipped
./jdub lint                       the checks on JDUB's own files
python3 scripts/codecheck.py      size and documentation rules
```

The maintainers' notes are in [docs/dev](docs/dev/README.md): the design record, what each folder is for, the `nodes` contract every machine adapter keeps, what M1 built and did not, and the checks. The contract tests with SAM need SAM's repository next to this one (or `SAM_REPO` set to its folder) and are skipped, and reported as skipped, without it.

JDUB's own licence has not been chosen yet. [Credits and licences](docs/CREDITS.md) lists what a cluster is made from and under which licences.
