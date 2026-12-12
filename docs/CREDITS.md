# Credits and licences

JDUB is built on other people's open-source work, and only on open-source work. This page names what milestone M1 uses, the programs the pipeline runs and a release carries, and the licence each project says it has. It was written by hand from what the projects state about themselves and has **not** been generated yet: milestone M8 generates it from the bundles, so it cannot drift. A test checks only that every program of the pipeline's list has one row in its table.

## What JDUB's own licence is

Not chosen yet. The files in this folder carry no licence until it is.

## What a cluster is made from

These are the projects' own images, taken as shipped and pinned by digest. JDUB has not hardened them yet (milestone M8), and nothing yet judges a scan of them: the pipeline has a job that scans them before a release and reports what it finds, which has not been run against the real scanner so far, and a finding stops nothing yet.

| Project | What JDUB uses it for | Licence |
| --- | --- | --- |
| k3s (with the etcd and containerd it carries) | The Kubernetes node software, one container per node | Apache-2.0 |
| CNCF Distribution (the `registry` image) | The one image registry of the helper containers | Apache-2.0 |
| Garage | The object store of the helper containers; it will take the backups | AGPL-3.0. JDUB runs the unmodified image as a separate container and does not change or link it |
| CoreDNS | The DNS server of the helper containers | Apache-2.0 |

## What the pipeline runs, and what a release carries

JDUB's own pipeline checks JDUB with these free programs, and a release carries the same ones, so that a computer with no internet scans with what JDUB scans with ([Installation](INSTALLATION.md) says how to put them in place). SAM uses them too and carries none of its own scanners. Each is the project's own release, pinned by its hash, and JDUB does not change it.

| Project | What JDUB uses it for | Licence |
| --- | --- | --- |
| `gitleaks` | Looks for secrets in the files and the history | MIT |
| `opengrep` | Looks for code patterns that are mistakes. JDUB runs it with three rules of its own: the rules of the Semgrep registry are under a licence that Semgrep says is not open source, so JDUB does not use them | LGPL-2.1 |
| `ruff` | Checks Python code, its security rules included | MIT |
| `grype` | Looks for known vulnerabilities in what a build contains | Apache-2.0 |
| `syft` | Lists what a build contains (the bill of materials) | Apache-2.0 |
| `nuclei` | Scans what a running cluster publishes on the computer | MIT |
| `nuclei-templates` | The checks that Nuclei runs, pinned by hash like a program | MIT |
| `cosign` | Signs a release and checks the signature | Apache-2.0 |
| `checkov` | Checks OpenTofu modules and workflow files | Apache-2.0 |
| `hadolint` | Checks Dockerfiles. It has no job yet, because JDUB has no Dockerfile | GPL-3.0 |
| `shellcheck` | Checks shell scripts | GPL-3.0 |
| `yamllint` | Checks YAML files | GPL-3.0-or-later |
| `kubeconform` | Checks Kubernetes manifests against the schemas of the Kubernetes API. It has no job yet, because JDUB has no manifest | Apache-2.0 |
| `conftest` | Checks files against policies written in Rego. It has no job yet | Apache-2.0 |
| `ssg-rhel9` | The STIG content (SCAP) for Red Hat 9 that OpenSCAP checks an image against. It has no job yet: the job that checks JDUB's own image against it is not written | BSD-3-Clause |
| `pyyaml` | Reads YAML, for Checkov | MIT |

One scanner is not in that list, because a release does not carry it. It is a container image, which the pipeline's scan of the images pulls when it runs, and it needs Docker:

| Project | What JDUB uses it for | Licence |
| --- | --- | --- |
| NeuVector's scanner (the image `neuvector/scanner`) | Looks for known vulnerabilities in the images that JDUB's seed ships, before a release. Its vulnerability database is inside the image, so the image is pulled again for each scan and is not pinned | Apache-2.0 |

The licence column was taken by hand from the projects' own pages, as SAM's licence notes recorded them on 6 Nov 2026. On 9 Dec 2026 it was checked against the licence file in the download, or in the installed package, of Gitleaks, Grype, Syft, Nuclei and its templates, ShellCheck, Ruff, yamllint, Checkov and PyYAML. The other six were not opened. NeuVector's licence was read from the project's page on GitHub, not from the image.

**Passing a release on.** The GPL and LGPL programs above (hadolint, ShellCheck, yamllint and Opengrep) ask whoever hands one to someone else to give them the licence text and the way to the source of that version, and the MIT, Apache-2.0 and BSD-3-Clause programs ask that their licence text stays with them. A release carries each program as its maker published it. The download of Gitleaks, Grype, Syft, Nuclei, its templates and ShellCheck holds the licence file, and Ruff, yamllint, Checkov and PyYAML carry theirs in their packages. Opengrep, Cosign and hadolint come as one bare program with no licence text, and a release names only the address each program was downloaded from, not an offer of its source. The downloads of Kubeconform, Conftest and the SCAP content, and the other packages that Checkov brings (about a hundred, with licences of their own), have not been read. So a release is for use inside your own organisation until the licence texts and the way to the source are added to it, which is an open question in the design record. This page is not legal advice: have someone qualified read the licences before a release goes to anyone else.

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
