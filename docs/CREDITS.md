# Credits and licences

JDUB is built on other people's open-source work, and only on open-source work. This page names what milestone M1 uses and the licence each project says it has. It was written by hand from what the projects state about themselves and has **not** been generated or checked by a tool yet: milestone M8 generates it from the bundles, so it cannot drift.

## What JDUB's own licence is

Not chosen yet. The files in this folder carry no licence until it is.

## What a cluster is made from

These are the projects' own images, taken as shipped and pinned by digest. JDUB has not scanned or hardened them yet (milestone M8).

| Project | What JDUB uses it for | Licence |
| --- | --- | --- |
| k3s (with the etcd and containerd it carries) | The Kubernetes node software, one container per node | Apache-2.0 |
| CNCF Distribution (the `registry` image) | The one image registry of the helper containers | Apache-2.0 |
| Garage | The object store of the helper containers; it will take the backups | AGPL-3.0. JDUB runs the unmodified image as a separate container and does not change or link it |
| CoreDNS | The DNS server of the helper containers | Apache-2.0 |

## What you bring

| Project | Why | Licence |
| --- | --- | --- |
| Docker Engine, Podman | Run the containers | Apache-2.0 |
| Docker Desktop | The usual way to get Docker on Windows and macOS | Not open source. Its terms ask larger companies for a paid plan; read them before you rely on it. Podman is the open-source way |
| Python | JDUB is plain Python and uses only its standard library | The Python Software Foundation licence |

## The pages on apps and standards

The [apps by level](APPS.md) and [standards and FedRAMP](STANDARDS.md) pages name every program JDUB will bring, with its licence and its documentation, and every standard they relate to, with the day its page was opened. They were written by hand from the design record and from those pages, and a check looks at their form (a control that exists, a link that was opened) and not at whether a statement is true. A wrong licence or a wrong mapping there is a bug too.

## Why only open source

JDUB asks for nothing first: no licence key, no account, no seat count, and no connection. A component that needs any of those cannot be part of it. The design record explains the rule and what it costs.

## If you find a mistake

Tell the maintainers: a wrong licence here is a bug.
