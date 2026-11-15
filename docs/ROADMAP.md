# Roadmap

JDUB is built in ten milestones, M0 to M9, in this order. No dates are given: nothing has been timed, and after M1 the rest can be estimated from real time spent. A milestone is not done until its acceptance test has run, and until its pages exist and have been followed from scratch.

## Where it stands

| # | Milestone | Status |
| --- | --- | --- |
| M0 | Settle: the repository skeleton, schemas, checks, the guides' index and SAM's pipeline pinned | Built, except the toolbox image and its first run through the shared gate |
| M1 | Walking skeleton, Profile A: `up`, `status`, `down`, `destroy` on your laptop, with the helper containers and the first memory table | Built and tested against a stand-in for Docker. **Not accepted**: it has not been run on a real Docker, and the memory table is empty |
| M2 | Flux, Gitea and the three forges | Not started |
| M3 | Entry, DNS and certificates | Not started |
| M4 | Storage, backup and restore | Not started |
| M5 | Core apps and the update path | Not started |
| M6 | Workspaces and the development environment | Not started |
| M7 | Production level on real machines (four clusters, segments, DDIL) | Not started |
| M8 | Release gate, evidence and regression | Not started |
| M9 | SAM integration and handover | Not started |

## What each one will test

- **M1** From the seed, with the network disabled, `up` reaches `cluster ready`. In A3, stopping one node leaves the cluster serving. The memory table says whether the 6 GB target fits. The provider-neutral check fails on a planted provider name. `./jdub accept` runs all of that on your computer.
- **M2** A pipeline run on Gitea passes validate and smoke with no internet, and the seeded template scans and builds a sample app.
- **M3** A browser on the laptop opens the cluster's own address with no warning once the root is installed, and no served certificate is self-signed.
- **M4** Back up Gitea, delete its namespace, restore into a scratch namespace and clone it back; restore a database to a chosen time.
- **M5** Install one app, upgrade it, remove another, and nothing else changes; each app passes its restore test.
- **M6** Two users cannot reach each other's workspace, and files survive a restart.
- **M7** Timed drills on real machines: lose a node, upgrade, rebuild, move an environment to another provider.
- **M8** A seeded vulnerable image is mitigated or blocked, and a broken release rolls back by itself.
- **M9** SAM's helm button runs a cluster and a test end to end, and a person who has never seen the project deploys Profile A from the README alone.

M1 to M3 come first, in order. M4 and M5 can overlap, M6 needs M3 to M5, M7 needs real machines or a cloud account, and M9 comes last.

## What M1 left out on purpose

Scanning and hardening the seeded images (the images are pinned by digest and nothing more until the release gate of M8), comparing RKE2 with k3s inside a container (k3s is used), the monitoring and runtime-security comparisons, a time source container (containers share the computer's clock), trying Podman, and pointing the nodes at the registry (that is M2). The maintainers' record lists each of these with its reason.
