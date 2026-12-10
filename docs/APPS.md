# Apps by level

Every program JDUB brings in, at each level it runs at, with what it does, why it is there and which NIST SP 800-53 Rev 5, ISO/IEC 27002:2022 and DoD DevSecOps guidebook items it relates to. One source for the guide page and for the site.

**Designed, not tested.** Of the 58 programs below, 2 run in the first milestone and passed its acceptance run on one computer, 17 are defined in SAM's pipeline (a job may be switched off, and the tables say which), 4 are partly built and 35 are design only. The id of a control beside a program is a reading of what the program does for it. It never says the control is met, and nobody has assessed any of it. The same data makes the [Standards and FedRAMP](STANDARDS.md) page.

Every address below was opened on 16 Nov 2026, except Istio on GitHub and Istio: configure waypoint proxies, which were opened on 4 Dec 2026.

## How to read this page

Written by hand from the design record (its Core set, licence tables and profiles) and from each project's own documentation, opened on 16 Nov 2026, and Istio's on 4 Dec 2026. A control id is a mapping of what the tool does to what the control asks, which is a judgement. It is never a claim that a control is met, and none of it has been assessed by anyone.

### The levels

| Level | Where it is |
| --- | --- |
| `standard` | The standard profile: one node on your own computer, for quick tests, such as an AI agent's or yours. The cluster, its DNS and its own storage, with the three helper containers beside it. Nothing else runs unless it is switched on |
| `local-dev` | The local-dev profile: three logical nodes on your own computer, for testing an app the way Development, Staging and Production run it. Only the essentials: names, storage, Istio, certificates, policy and runtime security, and the logs and metrics that let you test your own logging setup. A database, a cache, backups and delivery from Git can be switched on |
| `DSOP` | The DSOP cluster: the factory, where the pipelines, SAM and the workspaces live. Keycloak and Gitea are listed here for now, though decision 27 puts them in the management cluster, which has no column yet |
| `development` | The Development cluster (RKE2, on your own machines or in a cloud account such as AWS or GCP): where developers push and try their apps, and where JDUB itself is tried on a full cluster |
| `staging` | The Staging cluster: the rehearsal before production |
| `production` | The Production cluster: production |
| `OPS` | The ops host: three helper containers beside the nodes on a laptop, and a small machine of its own for each cluster in production |
| `PIPE` | The release pipeline: the builder (the one place with internet), the release gate, and the runners that run pipeline jobs |

### The marks

| Mark | It means |
| --- | --- |
| `on` | Runs there by default. |
| `opt` | Available there, and off unless switched on (the note says when). |
| `job` | Runs there as a pipeline job: it starts, does its work and stops. |
| `prod` | Runs there at production level only, and not in the two profiles on your own computer. |

### The states

| State | Apps | It means |
| --- | --- | --- |
| `built` | 2 | M1 runs it today and its acceptance run passed on one computer. |
| `in-sam` | 17 | SAM's pipeline defines it today. The mode of each job (gate, report or off) is read from the pipeline file and shown with the row, and a job that is off does not run until someone switches it on. JDUB's own use of it (the gate of M8) is design. |
| `partly` | 4 | Part of it runs in M1; the rest is design. |
| `designed` | 35 | Design only: nothing of it is built or tried in JDUB. |

### How a standard is cited

Each row names controls of NIST SP 800-53 Rev 5, controls of ISO/IEC 27002:2022 and activities of the DoD DevSecOps guidebook. The word in the Fit column says how.

| Fit | It means |
| --- | --- |
| `mechanism` | It is how JDUB does that part of the control. |
| `helps` | It is one piece of several that the control needs. |
| `use` | The mapping describes how JDUB uses it, not a feature of the tool. |

## What runs at each level

This is where the design runs each program, not what runs today. Each count says how many of the programs in the list are built today; the state of every program is in the tables below.

### Level standard

The standard profile: one node on your own computer, for quick tests, such as an AI agent's or yours. The cluster, its DNS and its own storage, with the three helper containers beside it. Nothing else runs unless it is switched on

- **On by default (3; 2 built today):** k3s, CoreDNS, The jdub command
- **Off unless switched on (9; 0 built today):** Metrics Server, Istio, cert-manager, trust-manager, step-ca, Kyverno, VictoriaMetrics, VictoriaLogs, Fluent Bit
- **Pipeline jobs (15; 0 built today):** Grype, Syft, Opengrep, Ruff, Gitleaks, ClamAV, OpenSCAP with ComplianceAsCode content, hadolint, ShellCheck, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, Cosign, Nuclei

### Level local-dev

The local-dev profile: three logical nodes on your own computer, for testing an app the way Development, Staging and Production run it. Only the essentials: names, storage, Istio, certificates, policy and runtime security, and the logs and metrics that let you test your own logging setup. A database, a cache, backups and delivery from Git can be switched on

- **On by default (12; 2 built today):** k3s, Metrics Server, Istio, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, VictoriaMetrics, VictoriaLogs, Fluent Bit, The jdub command
- **Off unless switched on (13; 0 built today):** Longhorn, Flux, SOPS, age, Gitea, Gitea runner, Keycloak, Falco, CloudNativePG, Valkey, Velero, Kopia, The access file and its reconciler
- **Pipeline jobs (15; 0 built today):** Grype, Syft, Opengrep, Ruff, Gitleaks, ClamAV, OpenSCAP with ComplianceAsCode content, hadolint, ShellCheck, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, Cosign, Nuclei

### Level DSOP

The DSOP cluster: the factory, where the pipelines, SAM and the workspaces live. Keycloak and Gitea are listed here for now, though decision 27 puts them in the management cluster, which has no column yet

- **On by default (27; 0 built today):** RKE2, Longhorn, Metrics Server, Flux, SOPS, age, Gitea, Gitea runner, Istio, CoreDNS, cert-manager, trust-manager, step-ca, Keycloak, Kyverno, Falco, VictoriaMetrics, VictoriaLogs, Fluent Bit, Grafana, CloudNativePG, Valkey, Velero, Kopia, SAM, The access file and its reconciler, Workspaces and their gateway
- **Off unless switched on (3; 0 built today):** GitLab, CouchDB, DefectDojo
- **Pipeline jobs (15; 0 built today):** Grype, Syft, Opengrep, Ruff, Gitleaks, ClamAV, OpenSCAP with ComplianceAsCode content, hadolint, ShellCheck, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, Cosign, Nuclei

### Level development

The Development cluster (RKE2, on your own machines or in a cloud account such as AWS or GCP): where developers push and try their apps, and where JDUB itself is tried on a full cluster

- **On by default (21; 0 built today):** RKE2, Longhorn, Metrics Server, Flux, SOPS, age, Istio, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, Falco, VictoriaMetrics, VictoriaLogs, Fluent Bit, Grafana, CloudNativePG, Velero, Kopia, The access file and its reconciler
- **Off unless switched on (2; 0 built today):** Valkey, CouchDB

### Level staging

The Staging cluster: the rehearsal before production

- **On by default (21; 0 built today):** RKE2, Longhorn, Metrics Server, Flux, SOPS, age, Istio, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, Falco, VictoriaMetrics, VictoriaLogs, Fluent Bit, Grafana, CloudNativePG, Velero, Kopia, The access file and its reconciler
- **Off unless switched on (2; 0 built today):** Valkey, CouchDB

### Level production

The Production cluster: production

- **On by default (21; 0 built today):** RKE2, Longhorn, Metrics Server, Flux, SOPS, age, Istio, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, Falco, VictoriaMetrics, VictoriaLogs, Fluent Bit, Grafana, CloudNativePG, Velero, Kopia, The access file and its reconciler
- **Off unless switched on (2; 0 built today):** Valkey, CouchDB

### Level OPS

The ops host: three helper containers beside the nodes on a laptop, and a small machine of its own for each cluster in production

- **On by default (16; 1 built today):** OpenTofu, Terragrunt, SOPS, age, Gitea runner, CNCF Distribution, CoreDNS, Garage, Helm, kubectl, k9s, kubelogin, Cosign, The jdub command, Bundles, the intake and the update path, The regression suite and rollback
- **Production only (1; 0 built today):** CouchDB

### Level PIPE

The release pipeline: the builder (the one place with internet), the release gate, and the runners that run pipeline jobs

- **Off unless switched on (4; 0 built today):** Gitea, Gitea runner, GitLab, DefectDojo
- **Pipeline jobs (21; 1 built today):** Helm, SAM, Grype, Syft, Opengrep, Ruff, Gitleaks, ClamAV, OpenSCAP with ComplianceAsCode content, hadolint, ShellCheck, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, Cosign, Nuclei, The jdub command, The release gate and the body of evidence, Bundles, the intake and the update path, The regression suite and rollback

## The apps

### The cluster

The Kubernetes software and the storage under it.

| App | What it does | Why it is there |
| --- | --- | --- |
| **RKE2** | The Kubernetes distribution of the clusters at production level. | Its documentation describes a security and compliance focus for US federal use, and it has a CIS hardening guide; the choice against a plain kubeadm install is decision 1 of the record. |
| **k3s** | The Kubernetes node software of the profiles on your own computer: one binary that carries etcd and containerd, one container per node. | It runs inside a container, which RKE2 is not known to do; M1 uses it and nothing above the nodes layer changes if RKE2 replaces it. |
| **Longhorn** | Replicated block storage for the volumes of apps and databases. | It keeps copies of a volume on different nodes (two by default) and takes snapshots, so one lost disk or node does not lose data. |
| **Metrics Server** | Gives kubectl top and autoscaling the live CPU and memory figures of nodes and pods. | BB core ships it as an add-on and it is small. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **RKE2** | Apache-2.0 | `designed` |  |  | on | on | on | on |  |  |
| **k3s** | Apache-2.0 | `built` | on | on |  |  |  |  |  |  |
| **Longhorn** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |
| **Metrics Server** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **RKE2** | CM-6, CM-7, AC-6, AU-12 | A.8.9, A.8.2, A.8.15 | Deploy: Infrastructure provisioning automation | `helps` | [RKE2 documentation](https://docs.rke2.io/); [RKE2 CIS hardening guide](https://docs.rke2.io/security/hardening_guide) |
| **k3s** | CM-2 | A.8.9 | - | `use` | [k3s documentation](https://docs.k3s.io/) |
| **Longhorn** | CP-9, CP-10 | A.8.13, A.8.14 | - | `helps` | [Longhorn documentation](https://longhorn.io/docs/) |
| **Metrics Server** | SI-4 | A.8.6 | Operate: Capacity Management | `use` | [Metrics Server documentation](https://kubernetes-sigs.github.io/metrics-server/) |

- **RKE2.** The profiles on your own computer run k3s today, and RKE2 in a container was never tried. The CIS hardening guide says the default audit policy logs nothing, so a profile must set one; JDUB does not yet. The record's hardening target is the RKE2 STIG, which was not opened for this table.
- **k3s.** The profiles on your own computer are for building and trying on one computer. They are not a boundary an assessor would be shown.
- **Longhorn.** Replicas are not a backup: Velero, Kopia and Garage are. The standard profile uses local-path storage, and local-dev may use Longhorn on one disk.
- **Metrics Server.** It keeps no history. VictoriaMetrics does.

### Delivery from Git, infrastructure and secrets

What builds the machines, applies the files and keeps the secrets.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Flux** | Applies what is in Git (or in an OCI artifact) to the cluster and puts back anything that drifts. | It pulls the wanted state in, so nothing outside the cluster holds a key that can change it. |
| **OpenTofu** | Builds the machines, networks and disks (layers 0 to 3) from files and keeps what it built in a state file on the ops host. | The Linux Foundation's open fork of Terraform; Terraform moved to a source-available licence. |
| **Terragrunt** | Keeps the settings of each cluster in its own small file, so the clusters do not repeat one another. | One folder for each cluster (the management cluster, the DSOP, B, C and D), built by the same modules. |
| **SOPS** | Encrypts the values of a secrets file and leaves the names readable, so the file can sit in Git and be reviewed. | A secrets server is one more stateful app to run, back up and unseal; SOPS needs none and works with no network. |
| **age** | The small encryption tool whose keys SOPS uses: one short key per person or machine and no settings. | It needs no network and no server. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Flux** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |
| **OpenTofu** | MPL-2.0 | `designed` |  |  |  |  |  |  | on |  |
| **Terragrunt** | MIT | `designed` |  |  |  |  |  |  | on |  |
| **SOPS** | MPL-2.0 | `designed` |  | opt | on | on | on | on | on |  |
| **age** | BSD-3-Clause | `designed` |  | opt | on | on | on | on | on |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Flux** | CM-2, CM-3, CM-5, CM-6, SA-10 | A.8.9, A.8.32 | Deploy: Artifact deployment; Operate: Roll Forward/Roll Back | `mechanism` | [Flux documentation](https://fluxcd.io/flux/) |
| **OpenTofu** | CM-2, CM-3, CM-8, SA-10 | A.8.9, A.8.32 | Plan: IaC deployment; Develop: Infrastructure code development; Deploy: Infrastructure provisioning automation | `mechanism` | [OpenTofu documentation](https://opentofu.org/docs/) |
| **Terragrunt** | CM-2, CM-3 | A.8.9 | Plan: IaC deployment | `helps` | [Terragrunt documentation](https://docs.terragrunt.com/getting-started/quick-start/) |
| **SOPS** | IA-5, IA-5(7), SC-12, SC-28 | A.5.17, A.8.24 | - | `helps` | [SOPS documentation](https://getsops.io/docs/) |
| **age** | SC-12, SC-13, SC-28 | A.8.24 | - | `helps` | [age on GitHub](https://github.com/FiloSottile/age); [The age file format](https://github.com/C2SP/C2SP/blob/main/age.md); [NIST SP 800-140C (approved security functions)](https://csrc.nist.gov/projects/cryptographic-module-validation-program/sp-800-140-series-supplemental-information/sp800-140c) |

- **OpenTofu.** The record names 1.12.3 and its documentation showed 1.13.x on 16 Nov 2026, so the pin is to be settled when it is built.
- **SOPS.** Used with age it is not FIPS-validated cryptography (see the age row and the gaps).
- **age.** Not validated: age uses X25519 and ChaCha20-Poly1305, and NIST's list of approved security functions for module validation (SP 800-140C, updated 21 Aug 2026) shows neither. Where validated cryptography is required this is a gap.

### Forge, registry and runners

Where code lives, where images are kept and what runs the jobs.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Gitea** | The Git host for the maintainers of an environment: JDUB's own code (read-only for them), the configuration repository and the platform's pipelines, with a runner and a container registry. A customer has no account in it (decision 25). | The light forge the record chose as the default; it launches clusters and holds the platform's own repositories everywhere. |
| **Gitea runner** | Fetches pipeline jobs from Gitea, runs them and reports back. | There are two kinds: a platform runner on each ops host, which may apply changes, and low-trust tenant runners in the DSOP, which build customers' code and never hold the platform's keys. |
| **GitLab** | A second forge, for teams that want merge requests, shared runners and scanning pipelines at scale, and the one where a customer's account and group are made when their user is made (decision 25). | Gitea is the default; GitLab joins in the DSOP at production level, as a PaaS app, where many teams share pipelines. |
| **CNCF Distribution** | The image registry on the ops host; every node pulls from it and from nothing else. | The cluster never depends on an app inside it to start. M1 runs it (the registry image); pointing the nodes at it is M2. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Gitea** | MIT | `designed` |  | opt | on |  |  |  |  | opt |
| **Gitea runner** | MIT | `designed` |  | opt | on |  |  |  | on | opt |
| **GitLab** | MIT (Community Edition only) | `designed` |  |  | opt |  |  |  |  | opt |
| **CNCF Distribution** | Apache-2.0 | `partly` |  |  |  |  |  |  | on |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Gitea** | AC-3, CM-3, CM-5, SA-10 | A.5.15, A.8.4, A.8.25, A.8.32 | Develop: Code commit; Develop: Code Commit Logging; Develop: Code review | `mechanism` | [Gitea documentation](https://docs.gitea.com/) |
| **Gitea runner** | SA-11, SA-15, AC-6 | A.8.25, A.8.31 | Build: Build | `helps` | [Gitea runner documentation](https://docs.gitea.com/usage/actions/act-runner) |
| **GitLab** | AC-3, CM-3, CM-5, SA-10 | A.5.15, A.8.4, A.8.32 | Develop: Code commit; Develop: Code review | `mechanism` | [GitLab documentation](https://docs.gitlab.com/); [GitLab Community Edition licence](https://gitlab.com/gitlab-org/gitlab-foss/-/blob/master/LICENSE) |
| **CNCF Distribution** | CM-8, SR-3 | A.5.21, A.8.19 | Build: Store artifacts; Release: Artifacts replication; Deploy: Artifact download | `helps` | [CNCF Distribution documentation](https://distribution.github.io/distribution/) |

- **Gitea.** It runs in the management cluster (decision 27, not built), which this table has no column for yet. Its sign-in goes through Keycloak (decision 21, not built). A maintainer's account and Git token are made before their first sign-in (decision 25, design; tried on Gitea 1.27.3 in a throwaway).
- **GitLab.** Only the Community Edition is used; the Enterprise Edition is not open source and the licence gate would refuse it. Whether it is installed whenever the access file names a tenant is an open question of decision 25, because its weight is unmeasured.
- **CNCF Distribution.** It stores and serves images. Checking their signatures is the intake's and Kyverno's job.

### Entry, names and certificates

How a request finds an app and why it can be trusted.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Istio** | The one entry to each cluster: its gateway takes requests on the Gateway and sends them to the right app. Where a cluster's `mesh` setting turns the ambient mesh on, the same program puts mutual TLS and allow and deny rules on the connections between pods. | The way in and the rules between pods are one program to learn, patch and scan, not two. Every cluster runs its own control plane, so a cluster that loses sight of management keeps its entry. It replaces Traefik, which the record chose first (decision 4, amended on 4 Dec 2026). |
| **CoreDNS** | Answers names: the cluster's own DNS, and a wildcard zone for each cluster's domain on every worker and on the ops host. | There is no public DNS in an air gap, and a wildcard zone means a new app needs no DNS change (decision 6). |
| **cert-manager** | Asks the certificate authority for a certificate for each hostname and renews it before it ends. | BB core's own pick; it works with step-ca and needs no internet. |
| **trust-manager** | Gives every namespace the same trusted root certificates as a bundle. | A browser, a pod or a call between segments that trusts the root trusts every cluster. |
| **step-ca** | JDUB's own two-level certificate authority: one root kept offline, and an intermediate for each cluster. | Nothing air-gapped can reach a public authority, and no cluster holds a key that can issue for another. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Istio** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **CoreDNS** | Apache-2.0 | `partly` | on | on | on | on | on | on | on |  |
| **cert-manager** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **trust-manager** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **step-ca** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Istio** | SC-7, SC-8, SC-23 | A.8.20, A.8.21, A.8.24 | - | `helps` | [Istio on GitHub](https://github.com/istio/istio); [Istio: configure waypoint proxies](https://istio.io/latest/docs/ambient/usage/waypoint/) |
| **CoreDNS** | SC-22 | A.8.21 | - | `mechanism` | [CoreDNS manual](https://coredns.io/manual/toc/) |
| **cert-manager** | SC-12, SC-17, SC-8 | A.8.24 | - | `mechanism` | [cert-manager documentation](https://cert-manager.io/docs/) |
| **trust-manager** | SC-12, SC-17 | A.8.24 | - | `helps` | [trust-manager documentation](https://cert-manager.io/docs/trust/trust-manager/) |
| **step-ca** | SC-12, SC-17, IA-5(2) | A.8.24 | - | `mechanism` | [step-ca overview](https://smallstep.com/docs/step-ca/) |

- **Istio.** Its gateway is an Envoy proxy, and JDUB makes no claim that this TLS endpoint is FIPS-validated. Traffic that comes in through the gateway skips a service's waypoint unless the service is set to use it, so a rule that must hold for people coming in is also set on the gateway.
- **CoreDNS.** M1 runs it in the helper containers and checks the cluster's own copy; the zone and the Gateway are M3. DNSSEC is not claimed or tried.
- **step-ca.** The root is made once and kept offline on the DSOP's ops host. A chain to a DoD root needs your PKI office; the external-ca setting takes an intermediate you are given.

### Identity

Who a person is and what they may reach.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Keycloak** | The one place that knows who people are, which groups and roles they hold and which apps they may use; every app signs in through it. | One store that a maintainer edits through one file; each app speaks OIDC itself, so no service mesh is needed (decision 21). |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Keycloak** | Apache-2.0 | `designed` |  | opt | on |  |  |  |  |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Keycloak** | AC-2, AC-3, AC-6, AC-12, IA-2, IA-2(1), IA-2(2), IA-4, IA-5, IA-5(1) | A.5.15, A.5.16, A.5.17, A.5.18, A.8.2, A.8.5 | - | `mechanism` | [Keycloak documentation](https://www.keycloak.org/documentation); [Keycloak FIPS 140-2 support](https://www.keycloak.org/server/fips) |

- **Keycloak.** It runs in the management cluster (decision 27, which this table has no column for yet). Whether it is on by default on your own computer is an open question of that decision, and decision 21 had it off. The realm template that sets the password policy, a second factor and the session times is design. Its FIPS mode needs Bouncy Castle FIPS jars that the operator downloads and adds, which it does not ship; JDUB does not claim FIPS mode. The DSOP, B, C and D sign in through it.

### Policy and runtime security

What is refused before it runs, and what is watched while it runs.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Kyverno** | Admission policy: it refuses objects that break a rule (root containers, missing limits, unsigned images) and reports on what already exists. | One policy engine instead of two; the record also uses it to admit only images signed by the pipeline's key. |
| **Falco** | Watches what pods do on a node and raises an alert on odd behaviour. | The record expects it to be lighter than NeuVector, which BB core uses; that is unmeasured. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Kyverno** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **Falco** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Kyverno** | AC-6, CM-6, CM-7, CM-14, SI-7 | A.8.9, A.8.19 | Deploy: Compliance Tests; Monitor: Compliance Monitoring (resources & services) | `mechanism` | [Kyverno documentation](https://kyverno.io/docs/) |
| **Falco** | SI-4, AU-12, IR-5 | A.8.16 | Monitor: System Security monitoring | `helps` | [Falco documentation](https://falco.org/docs/) |

- **Kyverno.** Checking image signatures at admission is design and was not tried offline.
- **Falco.** It needs a kernel driver. A laptop kernel may not load it, and then the profiles on your own computer have no runtime detection and say so.

### Metrics and logs

What happened, and how it is looked at.

| App | What it does | Why it is there |
| --- | --- | --- |
| **VictoriaMetrics** | Stores metrics and runs the alert rules. | A lighter pick than Prometheus: its documentation says it reads Prometheus formats and uses less memory, which the record has not measured. |
| **VictoriaLogs** | Stores and searches the logs of every pod and node. | Its FAQ says it needs less RAM and disk than Loki; that is the project's claim and unmeasured here. |
| **Fluent Bit** | Collects the logs on each node and sends them to VictoriaLogs. | A light collector that runs on every node. |
| **Grafana** | Dashboards over the metrics and the logs. | The usual way to look at both stores; left out of the profiles on your own computer, where the stores' own pages answer one person's questions. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **VictoriaMetrics** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **VictoriaLogs** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **Fluent Bit** | Apache-2.0 | `designed` | opt | on | on | on | on | on |  |  |
| **Grafana** | AGPL-3.0 | `designed` |  |  | on | on | on | on |  |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **VictoriaMetrics** | CA-7, SI-4, AU-6 | A.8.16, A.8.6 | Monitor: System performance monitoring | `mechanism` | [VictoriaMetrics documentation](https://docs.victoriametrics.com/) |
| **VictoriaLogs** | AU-3, AU-4, AU-6, AU-7, AU-11 | A.8.15, A.8.16 | Monitor: Log Analysis & auditing; Monitor: Log auditing; Operate: Logging | `mechanism` | [VictoriaLogs documentation](https://docs.victoriametrics.com/victorialogs/) |
| **Fluent Bit** | AU-3, AU-12 | A.8.15 | Operate: Logging | `helps` | [Fluent Bit documentation](https://docs.fluentbit.io/manual) |
| **Grafana** | AU-6, CA-7 | A.8.16 | Monitor: System performance monitoring | `helps` | [Grafana documentation](https://grafana.com/docs/grafana/latest/) |

- **VictoriaMetrics.** The profiles on your own computer keep three days of data. M1 and M5 compare it with Prometheus; BB core's choice is the fallback.
- **VictoriaLogs.** Retention and who may read are settings. Keeping the logs safe from the people who write them (AU-9) is not something it does by itself.
- **Grafana.** AGPL-3.0: it runs unmodified as a separate program, and the notice duty is in the credits.

### Data and backup

Databases, caches, backups and the site ledger.

| App | What it does | Why it is there |
| --- | --- | --- |
| **CloudNativePG** | Runs PostgreSQL in the cluster: one small database cluster for each app, with replicas, failover and backups. | Every Core app brings its own database, so one upgrade or failure touches one app; the operator is shared and the databases are not. |
| **Valkey** | An in-memory cache that an app can ask for; the record's Gitea example uses one. | A permissively licensed cache, one for each app that wants it and never one shared. |
| **Velero** | Backs up and restores the objects and volumes of a namespace. | BB core's own pick; JDUB adds Kopia for the data and Garage as the store, and restores into a scratch namespace to prove each backup. |
| **Kopia** | The engine under Velero that copies volume data into the store. | It is the data mover Velero uses, and it needs no extra server. |
| **Garage** | A small object store (S3 interface) on the ops host that holds the backups. | MinIO's community edition is archived; Garage is light and runs on one machine. M1 runs the container; taking backups is M4. |
| **CouchDB** | The site ledger: a small replicated database of what each end of a poor link has and lacks; also an optional app bundle. | A site on a link that is denied, disrupted, intermittent or limited needs to know what to send first when a link appears (decision 17). |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **CloudNativePG** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |
| **Valkey** | BSD-3-Clause | `designed` |  | opt | on | opt | opt | opt |  |  |
| **Velero** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |
| **Kopia** | Apache-2.0 | `designed` |  | opt | on | on | on | on |  |  |
| **Garage** | AGPL-3.0 | `partly` |  |  |  |  |  |  | on |  |
| **CouchDB** | Apache-2.0 | `designed` |  |  | opt | opt | opt | opt | prod |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **CloudNativePG** | CP-9, CP-10 | A.8.13, A.8.14 | - | `helps` | [CloudNativePG documentation](https://cloudnative-pg.io/docs/1.30/) |
| **Valkey** | SC-4 | - | - | `use` | [Valkey documentation](https://valkey.io/topics/) |
| **Velero** | CP-4, CP-9, CP-10 | A.8.13 | Operate: Roll Forward/Roll Back | `mechanism` | [Velero documentation](https://velero.io/docs/) |
| **Kopia** | CP-9 | A.8.13 | - | `helps` | [Kopia documentation](https://kopia.io/docs/) |
| **Garage** | CP-6, CP-9 | A.8.13 | - | `mechanism` | [Garage documentation](https://garagehq.deuxfleurs.fr/documentation/quick-start/) |
| **CouchDB** | CM-8, CP-10 | A.8.14 | - | `use` | [CouchDB documentation](https://docs.couchdb.org/en/stable/) |

- **Valkey.** The mapping is about JDUB's one-cache-for-each-app rule, not about a feature of Valkey.
- **Garage.** AGPL-3.0: it runs unmodified as a separate container, and the notice duty is in the credits. A copy in another segment needs an opening of its own.
- **CouchDB.** One container on each production ops host and off on your own computer. It never holds configuration, secrets or app data.

### The tools people use

What a person types or opens to work with a cluster.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Helm** | Packages and renders the charts of every app; the wrapper charts and the library chart are Helm charts. | A CNCF graduated project and the standard way to package a Kubernetes app. |
| **kubectl** | The command line to the Kubernetes API; jdub kubectl runs it inside a node, so none is needed on your computer. | It is how an administrator looks at and changes a cluster by hand. |
| **k9s** | A terminal view of one or many clusters. `jdub open k9s` opens it on one of JDUB's clusters, read-only at staging and prod (M1c), and SAM's JDUB view is the console around it. | One place to look through clusters, for maintainers and customers alike. |
| **kubelogin** | The kubectl plugin that signs a person in to Keycloak in the browser and hands kubectl a short-lived token. | People reach a cluster as themselves, with a token that ends, and not with a shared kubeconfig. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Helm** | Apache-2.0 | `designed` |  |  |  |  |  |  | on | job |
| **kubectl** | Apache-2.0 | `partly` |  |  |  |  |  |  | on |  |
| **k9s** | Apache-2.0 | `designed` |  |  |  |  |  |  | on |  |
| **kubelogin** | Apache-2.0 | `designed` |  |  |  |  |  |  | on |  |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Helm** | CM-2, CM-3 | A.8.9 | Build: Release packaging; Deploy: Artifact deployment | `helps` | [Helm documentation](https://helm.sh/docs/) |
| **kubectl** | AC-17 | A.8.2 | - | `use` | [kubectl documentation](https://kubernetes.io/docs/reference/kubectl/); [Kubernetes documentation](https://kubernetes.io/docs/home/) |
| **k9s** | AU-6 | A.8.16 | - | `use` | [k9s documentation](https://k9scli.io/) |
| **kubelogin** | IA-2, AC-17 | A.8.5 | - | `helps` | [kubelogin on GitHub](https://github.com/int128/kubelogin) |

- **kubectl.** A client: access rules and audit are the API server's, not kubectl's. M1 uses the copy inside the node; the toolbox's own copy comes later.
- **k9s.** A viewer: what a person can see is decided by the API server's access rules (decision 21). Read-only or read-write follows the cluster's level in JDUB's instance record.

### SAM

The assistant and IDE, in the DSOP.

| App | What it does | Why it is there |
| --- | --- | --- |
| **SAM** | The assistant and IDE: one workspace for each person in the DSOP, a repair agent that works as code in Git, and the jobs that scan and fix. | Its editor and its pipeline run the same scanners as the gate, taken from the folder JDUB puts them in, offline, so a developer sees a finding before the push and no data leaves the site. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **SAM** | SAM's own licence | `designed` |  |  | on |  |  |  |  | job |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **SAM** | RA-5, SA-11, SI-2, CM-3, AC-6 | A.8.8, A.8.28, A.8.29 | Develop: Static code scan before commit; Develop: Code review; Build: Static application security test and scan | `helps` | [Working with SAM](WITH_SAM.md); [The design record](dev/EVALUATION.md) |

- **SAM.** SAM itself runs today; running it in the DSOP is design (M6 and M9). It changes JDUB only through the jdub command and the configuration repository, and its direct access to a cluster is read-only. On a laptop people use the SAM they already run, outside the cluster.

### The checks: the release gate and the pipeline

Free scanners that run as pipeline jobs, and the same ones in SAM's editor.

| App | What it does | Why it is there |
| --- | --- | --- |
| **Grype** | Finds known vulnerabilities in images and packages. | It reads a database folder that the builder carries, so it works offline; it is the gate for known vulnerabilities in SAM's pipeline. |
| **Syft** | Lists every package in an image or a source tree as a bill of materials (CycloneDX and SPDX). | The bill of materials is the inventory that the other checks and the evidence read. |
| **Opengrep** | Reads source code for flaws (static analysis), with the GitLab SAST rules. | Semgrep's registry rules are not under an open-source licence, so the record uses Opengrep, a fork of the engine, with rules that are. |
| **Ruff** | A fast linter for Python code, with security rules. | It catches syntax errors and undefined names before a test does, and its security rules (S) do the work that Bandit did, in the same run. |
| **Gitleaks** | Finds keys and passwords in code and in its history. | A key in Git is a key everyone with the repository has. It never asks a service whether a key is still alive, so it works with no network. |
| **ClamAV** | Scans the files of an image for known malware. | Iron Bank's pipeline does the same; the signatures arrive as a data pack from the builder. |
| **OpenSCAP with ComplianceAsCode content** | Checks an image's operating system against STIG-based content. | It is the open way to read DISA-style rules; the content comes from the community's ComplianceAsCode project, which began as the SCAP Security Guide. |
| **hadolint** | Lints Dockerfiles and the shell inside them. | A bad recipe makes a bad image. |
| **ShellCheck** | Lints shell scripts. | JDUB and SAM both carry shell scripts. |
| **yamllint** | Lints YAML files. | Every chart and every configuration file is YAML. |
| **kubeconform** | Checks that Kubernetes manifests follow the API's schema. | A manifest with a wrong field fails here and not on a cluster. |
| **Conftest with Open Policy Agent** | Tests configuration files against policies written in Rego. | It turns a rule such as default-deny network policy into a check that runs before a release. |
| **Checkov** | Checks OpenTofu files and manifests for unsafe settings. | The infrastructure code is checked as code, before it builds a machine. |
| **Cosign** | Signs images and attaches the evidence; on a target it verifies that a signature is the pipeline's. | A signed image can be told from one that skipped the gate. |
| **Nuclei** | Runs a library of known-issue templates against a running app. | A quick check for known misconfigurations and known flaws. |
| **DefectDojo** | Keeps findings over time, on your own server: what was found, what was accepted and what was fixed. | SAM's gate can hand every report to it when its address and token are set; nothing is sent otherwise. |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE | SAM's pipeline jobs (stage, mode) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Grype** | Apache-2.0 | `in-sam` | job | job | job |  |  |  |  | job | grype (scan-image, gate); grype-source (sca, report) |
| **Syft** | Apache-2.0 | `in-sam` | job | job | job |  |  |  |  | job | sbom (scan-image, gate); sbom-source (compliance-check, report) |
| **Opengrep** | LGPL-2.1 (the GitLab SAST rules: MIT) | `in-sam` | job | job | job |  |  |  |  | job | opengrep (sca, report) |
| **Ruff** | MIT | `in-sam` | job | job | job |  |  |  |  | job | ruff (unit-test, gate) |
| **Gitleaks** | MIT | `in-sam` | job | job | job |  |  |  |  | job | gitleaks (sca, gate) |
| **ClamAV** | GPL-2.0 | `in-sam` | job | job | job |  |  |  |  | job | clamav-scan (scan-image, report) |
| **OpenSCAP with ComplianceAsCode content** | LGPL-2.1+; BSD-3-Clause | `in-sam` | job | job | job |  |  |  |  | job | oscap (scan-image, report) |
| **hadolint** | GPL-3.0 | `in-sam` | job | job | job |  |  |  |  | job | hadolint (compliance-check, gate) |
| **ShellCheck** | GPL-3.0 | `in-sam` | job | job | job |  |  |  |  | job | shellcheck (unit-test, gate) |
| **yamllint** | GPL-3.0 | `in-sam` | job | job | job |  |  |  |  | job | yamllint (compliance-check, report) |
| **kubeconform** | Apache-2.0 | `in-sam` | job | job | job |  |  |  |  | job | kubeconform (compliance-check, report) |
| **Conftest with Open Policy Agent** | Apache-2.0 | `in-sam` | job | job | job |  |  |  |  | job | conftest (compliance-check, report) |
| **Checkov** | Apache-2.0 | `in-sam` | job | job | job |  |  |  |  | job | checkov (compliance-check, report) |
| **Cosign** | Apache-2.0 | `in-sam` | job | job | job |  |  |  | on | job | publish (release, gate); verify (release, gate) |
| **Nuclei** | MIT | `in-sam` | job | job | job |  |  |  |  | job | nuclei (e2e, report) |
| **DefectDojo** | BSD-3-Clause | `in-sam` |  |  | opt |  |  |  |  | opt | gate (gate, gate) |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **Grype** | RA-5, RA-5(2), SI-2 | A.8.8 | Build: Dependency vulnerability checking; Test: SBOM Software Composition Analysis | `mechanism` | [Anchore Open Source (Syft and Grype)](https://oss.anchore.com/docs/) |
| **Syft** | CM-8, SR-4 | A.5.9, A.5.21 | Monitor: Asset Inventory to include SBOMs; Test: SBOM Software Composition Analysis; Release: SBOM Software Composition Analysis | `mechanism` | [Anchore Open Source (Syft and Grype)](https://oss.anchore.com/docs/) |
| **Opengrep** | SA-11, SA-11(1) | A.8.28, A.8.29 | Build: Static application security test and scan; Test: Static application security test (SAST) and scan; Develop: Static analysis | `mechanism` | [Opengrep](https://opengrep.dev/) |
| **Ruff** | SA-11, SA-11(1), SA-15 | A.8.28 | Develop: Static analysis; Develop: Static code scan before commit | `mechanism` | [Ruff documentation](https://docs.astral.sh/ruff/) |
| **Gitleaks** | IA-5(7), SA-11 | A.5.17, A.8.28 | Develop: Code commit scan; Develop: Static code scan before commit | `mechanism` | [Gitleaks on GitHub](https://github.com/gitleaks/gitleaks) |
| **ClamAV** | SI-3 | A.8.7 | - | `mechanism` | [ClamAV documentation](https://docs.clamav.net/) |
| **OpenSCAP with ComplianceAsCode content** | CM-6, CM-7, RA-5 | A.8.9 | Test: Compliance scan | `mechanism` | [OpenSCAP portal](https://www.open-scap.org/); [ComplianceAsCode content documentation](https://complianceascode.readthedocs.io/en/latest/) |
| **hadolint** | CM-6, SA-15 | A.8.9, A.8.28 | Build: Build configuration control and audit | `helps` | [hadolint on GitHub](https://github.com/hadolint/hadolint) |
| **ShellCheck** | SA-11, SA-15 | A.8.28 | Develop: Static analysis | `helps` | [ShellCheck wiki](https://www.shellcheck.net/wiki/) |
| **yamllint** | CM-6, SA-15 | A.8.9 | Develop: Static analysis | `helps` | [yamllint documentation](https://yamllint.readthedocs.io/en/stable/) |
| **kubeconform** | CM-6, SA-11 | A.8.9 | Test: Compliance scan | `helps` | [kubeconform on GitHub](https://github.com/yannh/kubeconform) |
| **Conftest with Open Policy Agent** | CM-6, CM-7, SC-7 | A.8.9, A.8.20 | Test: Compliance scan | `mechanism` | [Conftest documentation](https://www.conftest.dev/); [Open Policy Agent documentation](https://www.openpolicyagent.org/docs) |
| **Checkov** | CM-6, SA-11 | A.8.9, A.8.25 | Test: Compliance scan | `helps` | [Checkov documentation](https://www.checkov.io/) |
| **Cosign** | SR-4, SI-7, CM-14 | A.5.21, A.8.24 | Deliver: Deliver released artifacts; Release: Artifacts replication | `mechanism` | [Cosign documentation](https://docs.sigstore.dev/cosign/) |
| **Nuclei** | SA-11, SA-11(8), RA-5 | A.8.29 | Test: Dynamic application security test (DAST) and scan | `helps` | [Nuclei documentation](https://docs.projectdiscovery.io/opensource/nuclei/overview) |
| **DefectDojo** | CA-5, CA-7, RA-5 | A.8.8 | - | `helps` | [DefectDojo documentation](https://docs.defectdojo.com/) |

- **Grype.** It is only as fresh as the database folder on the machine, and the FedRAMP page says what that does to remediation times.
- **Opengrep.** SAM's pipeline reads it with three rules of its own and, when the runner has none, fetches the GitLab SAST rules. JDUB's own pipeline reads its own three rules only so far.
- **Ruff.** A few of its security rules are switched off on purpose, each for a pattern JDUB and SAM use deliberately; the pipeline's settings say which.
- **Gitleaks.** The project calls itself feature complete. It is the secrets scanner, and a gate, in SAM's pipeline and in JDUB's own.
- **ClamAV.** The signatures are only as fresh as the pack from the builder.
- **OpenSCAP with ComplianceAsCode content.** The content is the community's, written to follow DISA's STIGs; it is not DISA's own release.
- **hadolint.** GPL-3.0: it runs unmodified as a separate program.
- **ShellCheck.** GPL-3.0: it runs unmodified as a separate program.
- **yamllint.** GPL-3.0: it runs unmodified as a separate program.
- **Cosign.** Offline it signs with a key pair that the pipeline makes. The keyless way needs Sigstore's public services and is not used.
- **Nuclei.** A report job in SAM's pipeline and in JDUB's own. It has run for real only against stand-in listeners, never against a cluster that JDUB made. Its templates are a folder of data that JDUB's lock files pin by hash like a program, and a release carries them.
- **DefectDojo.** Optional, and the server is yours to run.

### JDUB's own parts

Written for JDUB, not taken from a project. Their licence is not chosen yet.

| App | What it does | Why it is there |
| --- | --- | --- |
| **The jdub command** | Makes, looks at and removes a cluster (up, status, down, destroy, accept, seed, lint); the same command at every level. | One command that works the same on a laptop and in production, and whose checks (lint and tests) are the ones the pipeline runs. |
| **The access file and its reconciler** | One reviewed file for each environment says who gets what; the reconciler makes Kubernetes, Keycloak, Gitea and GitLab match it, and only ever changes what it made. | A maintainer adds a person once and every app follows; a customer reaches only their own namespaces (decision 21). |
| **Workspaces and their gateway** | One namespace for each person in the DSOP, with its own volumes and a gateway that sends a signed-in person to theirs. | Two people cannot reach each other's workspace, and the files survive a restart (decision 5). |
| **The release gate and the body of evidence** | Every image passes one gate on the builder; every run writes the same evidence folder, with a coverage number that is calculated from raw results. | Nothing ships on a claim: the gate hardens, scans, mitigates, checks, signs and records, and a command recomputes the coverage (decision 13). |
| **Bundles, the intake and the update path** | Signed bundles carry software in; the intake of each ops host checks the signature and the evidence again, and a target applies an update under its own policy. | An air gap has no registry to pull from and no update bot, so a release arrives as a signed file and is checked on the way in (decisions 9 and 15). |
| **The regression suite and rollback** | Every release candidate is installed, upgraded from the previous release and rolled back in a throwaway cluster before it ships. | A rollback is rehearsed, not written down, and a fix that touches no test is refused (decision 14). |

| App | Licence | State | standard | local-dev | DSOP | development | staging | production | OPS | PIPE | SAM's pipeline jobs (stage, mode) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **The jdub command** | JDUB's own; the licence is not chosen yet | `built` | on | on |  |  |  |  | on | job | - |
| **The access file and its reconciler** | JDUB's own; the licence is not chosen yet | `designed` |  | opt | on | on | on | on |  |  | - |
| **Workspaces and their gateway** | JDUB's own; the licence is not chosen yet | `designed` |  |  | on |  |  |  |  |  | - |
| **The release gate and the body of evidence** | SAM's pipeline, pinned; the licence is not chosen yet | `in-sam` |  |  |  |  |  |  |  | job | gate (gate, gate) |
| **Bundles, the intake and the update path** | JDUB's own; the licence is not chosen yet | `designed` |  |  |  |  |  |  | on | job | - |
| **The regression suite and rollback** | JDUB's own; the licence is not chosen yet | `designed` |  |  |  |  |  |  | on | job | - |

| App | NIST SP 800-53 | ISO 27002 | DoD guidebook | Fit | Documentation |
| --- | --- | --- | --- | --- | --- |
| **The jdub command** | CM-2, SA-11, SA-15 | A.8.9, A.8.25 | Develop: Unit test; Build: Regression Test (includes smoke tests) | `mechanism` | [The design record](dev/EVALUATION.md); [Milestone M1 notes](dev/M1.md) |
| **The access file and its reconciler** | AC-2, AC-2(1), AC-3, AC-5, AC-6, IA-4 | A.5.15, A.5.16, A.5.18, A.8.2, A.8.3 | - | `mechanism` | [The design record](dev/EVALUATION.md) |
| **Workspaces and their gateway** | AC-3, AC-4, SC-7 | A.8.22, A.8.31 | - | `mechanism` | [The design record](dev/EVALUATION.md) |
| **The release gate and the body of evidence** | RA-5, SA-11, SI-2, CM-6, CM-8, SR-3, IA-5(7), CA-7, SI-3 | A.8.8, A.8.29, A.5.21 | Release: Release go / no-go decision; Test: Software Factory Risk Continuous Monitoring | `mechanism` | [The design record](dev/EVALUATION.md); [NIST SP 800-190 (container security)](https://csrc.nist.gov/pubs/sp/800/190/final) |
| **Bundles, the intake and the update path** | CM-3, CM-5, CM-14, SI-2, SI-7, SR-4 | A.8.19, A.8.32, A.5.21 | Release: Artifacts replication; Deliver: Deliver released artifacts; Deploy: Artifact deployment | `mechanism` | [The design record](dev/EVALUATION.md); [Air-gapped operation](AIRGAP.md) |
| **The regression suite and rollback** | CM-3, CM-4, CP-4, CP-10, SA-11 | A.8.32, A.8.29 | Build: Regression Test (includes smoke tests); Operate: Roll Forward/Roll Back | `mechanism` | [The design record](dev/EVALUATION.md) |

- **The jdub command.** M1 is built and its acceptance run passed on one computer on 2026-11-15. The other own parts below are design unless a row says otherwise.
- **The access file and its reconciler.** Nothing of it is built or tried. Every change is a commit with an author and a date, and the reconciler's own log is one of four audit sources.
- **Workspaces and their gateway.** Nothing of it is built or tried. Namespaces and network policy separate people; they are not a hard boundary against a hostile one.
- **The release gate and the body of evidence.** SAM's pipeline runs it today, with stand-ins in its tests. JDUB's own gate (M8) is design. The evidence folder says what each check left behind for a control; it is not a claim that the control is met.
- **Bundles, the intake and the update path.** Nothing of it is built or tried; M1 has the seed for the helper containers only.
- **The regression suite and rollback.** Nothing of it is built or tried.

## What you bring yourself

JDUB does not carry a container engine. One of these has to be on the computer first.

| Program | Licence | Why | Note | Documentation |
| --- | --- | --- | --- | --- |
| **Docker Engine** | Apache-2.0 | Runs the containers of the two profiles on your own computer. M1's acceptance run passed on a real Docker. | Docker Desktop, the usual way to get Docker on Windows and macOS, is not open source and asks larger companies for a paid plan; Podman is the open-source way. | [Docker Engine documentation](https://docs.docker.com/engine/) |
| **Podman** | Apache-2.0 | The other container engine JDUB is meant to run on. | Supported only after M1 passes on it, which has not happened. | [Podman documentation](https://docs.podman.io/) |

## What this page does not say

- Keycloak and Gitea are to run in a small management cluster of their own, beside the DSOP, in every shape (decision 27, 18 Nov 2026). This table has no column for it yet, so it lists them under the DSOP and the profiles on your own computer, where the earlier decisions put them. Milestone M1d adds the column, and this page is made again then. Decision 28 puts a service mesh (Istio) and a SIEM (Wazuh) in the same cluster. Istio has a row, as the entry of every cluster (decision 4, amended on 4 Dec 2026), and the row says what its mesh adds. Wazuh has no row yet, and milestone M5b adds it.
- Each ops host is to have a time source, and the nodes sync to it, but the record names no program for it, so it has no row and no link.
- Licences are as the design record gives them, read from each project's own page on 14 to 16 Nov 2026. A licence can change in a later release, which is why the release gate reads them again for every release.

## The controls named on this page

59 controls of NIST SP 800-53 Rev 5, 28 controls of ISO/IEC 27002:2022 and 38 activities of the DoD guidebook are cited above. Each is shown with the apps that cite it.

### NIST SP 800-53 Rev 5

| Control | Title | Lowest NIST baseline | Apps |
| --- | --- | --- | --- |
| AC-2 | Account Management | Low | Keycloak, The access file and its reconciler |
| AC-2(1) | Automated System Account Management | Moderate | The access file and its reconciler |
| AC-3 | Access Enforcement | Low | Gitea, GitLab, Keycloak, The access file and its reconciler, Workspaces and their gateway |
| AC-4 | Information Flow Enforcement | Moderate | Workspaces and their gateway |
| AC-5 | Separation of Duties | Moderate | The access file and its reconciler |
| AC-6 | Least Privilege | Moderate | RKE2, Gitea runner, Keycloak, Kyverno, SAM, The access file and its reconciler |
| AC-12 | Session Termination | Moderate | Keycloak |
| AC-17 | Remote Access | Low | kubectl, kubelogin |
| AU-3 | Content of Audit Records | Low | VictoriaLogs, Fluent Bit |
| AU-4 | Audit Log Storage Capacity | Low | VictoriaLogs |
| AU-6 | Audit Record Review, Analysis, and Reporting | Low | VictoriaMetrics, VictoriaLogs, Grafana, k9s |
| AU-7 | Audit Record Reduction and Report Generation | Moderate | VictoriaLogs |
| AU-11 | Audit Record Retention | Low | VictoriaLogs |
| AU-12 | Audit Record Generation | Low | RKE2, Falco, Fluent Bit |
| CA-5 | Plan of Action and Milestones | Low | DefectDojo |
| CA-7 | Continuous Monitoring | Low | VictoriaMetrics, Grafana, DefectDojo, The release gate and the body of evidence |
| CM-2 | Baseline Configuration | Low | k3s, Flux, OpenTofu, Terragrunt, Helm, The jdub command |
| CM-3 | Configuration Change Control | Moderate | Flux, OpenTofu, Terragrunt, Gitea, GitLab, Helm, SAM, Bundles, the intake and the update path, The regression suite and rollback |
| CM-4 | Impact Analyses | Low | The regression suite and rollback |
| CM-5 | Access Restrictions for Change | Low | Flux, Gitea, GitLab, Bundles, the intake and the update path |
| CM-6 | Configuration Settings | Low | RKE2, Flux, Kyverno, OpenSCAP with ComplianceAsCode content, hadolint, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, The release gate and the body of evidence |
| CM-7 | Least Functionality | Low | RKE2, Kyverno, OpenSCAP with ComplianceAsCode content, Conftest with Open Policy Agent |
| CM-8 | System Component Inventory | Low | OpenTofu, CNCF Distribution, CouchDB, Syft, The release gate and the body of evidence |
| CM-14 | Signed Components | none of the three | Kyverno, Cosign, Bundles, the intake and the update path |
| CP-4 | Contingency Plan Testing | Low | Velero, The regression suite and rollback |
| CP-6 | Alternate Storage Site | Moderate | Garage |
| CP-9 | System Backup | Low | Longhorn, CloudNativePG, Velero, Kopia, Garage |
| CP-10 | System Recovery and Reconstitution | Low | Longhorn, CloudNativePG, Velero, CouchDB, The regression suite and rollback |
| IA-2 | Identification and Authentication (Organizational Users) | Low | Keycloak, kubelogin |
| IA-2(1) | Multi-factor Authentication to Privileged Accounts | Low | Keycloak |
| IA-2(2) | Multi-factor Authentication to Non-privileged Accounts | Low | Keycloak |
| IA-4 | Identifier Management | Low | Keycloak, The access file and its reconciler |
| IA-5 | Authenticator Management | Low | SOPS, Keycloak |
| IA-5(1) | Password-based Authentication | Low | Keycloak |
| IA-5(2) | Public Key-based Authentication | Moderate | step-ca |
| IA-5(7) | No Embedded Unencrypted Static Authenticators | none of the three | SOPS, Gitleaks, The release gate and the body of evidence |
| IR-5 | Incident Monitoring | Low | Falco |
| RA-5 | Vulnerability Monitoring and Scanning | Low | SAM, Grype, OpenSCAP with ComplianceAsCode content, Nuclei, DefectDojo, The release gate and the body of evidence |
| RA-5(2) | Update Vulnerabilities to Be Scanned | Low | Grype |
| SA-10 | Developer Configuration Management | Moderate | Flux, OpenTofu, Gitea, GitLab |
| SA-11 | Developer Testing and Evaluation | Moderate | Gitea runner, SAM, Opengrep, Ruff, Gitleaks, ShellCheck, kubeconform, Checkov, Nuclei, The jdub command, The release gate and the body of evidence, The regression suite and rollback |
| SA-11(1) | Static Code Analysis | none of the three | Opengrep, Ruff |
| SA-11(8) | Dynamic Code Analysis | none of the three | Nuclei |
| SA-15 | Development Process, Standards, and Tools | Moderate | Gitea runner, Ruff, hadolint, ShellCheck, yamllint, The jdub command |
| SC-4 | Information in Shared System Resources | Moderate | Valkey |
| SC-7 | Boundary Protection | Low | Istio, Conftest with Open Policy Agent, Workspaces and their gateway |
| SC-8 | Transmission Confidentiality and Integrity | Moderate | Istio, cert-manager |
| SC-12 | Cryptographic Key Establishment and Management | Low | SOPS, age, cert-manager, trust-manager, step-ca |
| SC-13 | Cryptographic Protection | Low | age |
| SC-17 | Public Key Infrastructure Certificates | Moderate | cert-manager, trust-manager, step-ca |
| SC-22 | Architecture and Provisioning for Name/Address Resolution Service | Low | CoreDNS |
| SC-23 | Session Authenticity | Moderate | Istio |
| SC-28 | Protection of Information at Rest | Moderate | SOPS, age |
| SI-2 | Flaw Remediation | Low | SAM, Grype, The release gate and the body of evidence, Bundles, the intake and the update path |
| SI-3 | Malicious Code Protection | Low | ClamAV, The release gate and the body of evidence |
| SI-4 | System Monitoring | Low | Metrics Server, Falco, VictoriaMetrics |
| SI-7 | Software, Firmware, and Information Integrity | Moderate | Kyverno, Cosign, Bundles, the intake and the update path |
| SR-3 | Supply Chain Controls and Processes | Low | CNCF Distribution, The release gate and the body of evidence |
| SR-4 | Provenance | none of the three | Syft, Cosign, Bundles, the intake and the update path |

### ISO/IEC 27002:2022

| Control | Title | Apps |
| --- | --- | --- |
| A.5.9 | Inventory of information and other associated assets | Syft |
| A.5.15 | Access control | Gitea, GitLab, Keycloak, The access file and its reconciler |
| A.5.16 | Identity management | Keycloak, The access file and its reconciler |
| A.5.17 | Authentication information | SOPS, Keycloak, Gitleaks |
| A.5.18 | Access rights | Keycloak, The access file and its reconciler |
| A.5.21 | Managing information security in the ICT supply chain | CNCF Distribution, Syft, Cosign, The release gate and the body of evidence, Bundles, the intake and the update path |
| A.8.2 | Privileged access rights | RKE2, Keycloak, kubectl, The access file and its reconciler |
| A.8.3 | Information access restriction | The access file and its reconciler |
| A.8.4 | Access to source code | Gitea, GitLab |
| A.8.5 | Secure authentication | Keycloak, kubelogin |
| A.8.6 | Capacity management | Metrics Server, VictoriaMetrics |
| A.8.7 | Protection against malware | ClamAV |
| A.8.8 | Management of technical vulnerabilities | SAM, Grype, DefectDojo, The release gate and the body of evidence |
| A.8.9 | Configuration management | RKE2, k3s, Flux, OpenTofu, Terragrunt, Kyverno, Helm, OpenSCAP with ComplianceAsCode content, hadolint, yamllint, kubeconform, Conftest with Open Policy Agent, Checkov, The jdub command |
| A.8.13 | Information backup | Longhorn, CloudNativePG, Velero, Kopia, Garage |
| A.8.14 | Redundancy of information processing facilities | Longhorn, CloudNativePG, CouchDB |
| A.8.15 | Logging | RKE2, VictoriaLogs, Fluent Bit |
| A.8.16 | Monitoring activities | Falco, VictoriaMetrics, VictoriaLogs, Grafana, k9s |
| A.8.19 | Installation of software on operational systems | CNCF Distribution, Kyverno, Bundles, the intake and the update path |
| A.8.20 | Networks security | Istio, Conftest with Open Policy Agent |
| A.8.21 | Security of network services | Istio, CoreDNS |
| A.8.22 | Segregation of networks | Workspaces and their gateway |
| A.8.24 | Use of cryptography | SOPS, age, Istio, cert-manager, trust-manager, step-ca, Cosign |
| A.8.25 | Secure development life cycle | Gitea, Gitea runner, Checkov, The jdub command |
| A.8.28 | Secure coding | SAM, Opengrep, Ruff, Gitleaks, hadolint, ShellCheck |
| A.8.29 | Security testing in development and acceptance | SAM, Opengrep, Nuclei, The release gate and the body of evidence, The regression suite and rollback |
| A.8.31 | Separation of development, test and production environments | Gitea runner, Workspaces and their gateway |
| A.8.32 | Change management | Flux, OpenTofu, Gitea, GitLab, Bundles, the intake and the update path, The regression suite and rollback |

### DoD DevSecOps activities

| Activity | Apps |
| --- | --- |
| Plan: IaC deployment | OpenTofu, Terragrunt |
| Develop: Code commit | Gitea, GitLab |
| Develop: Code Commit Logging | Gitea |
| Develop: Code commit scan | Gitleaks |
| Develop: Code review | Gitea, GitLab, SAM |
| Develop: Infrastructure code development | OpenTofu |
| Develop: Static analysis | Opengrep, Ruff, ShellCheck, yamllint |
| Develop: Static code scan before commit | SAM, Ruff, Gitleaks |
| Develop: Unit test | The jdub command |
| Build: Build | Gitea runner |
| Build: Build configuration control and audit | hadolint |
| Build: Dependency vulnerability checking | Grype |
| Build: Regression Test (includes smoke tests) | The jdub command, The regression suite and rollback |
| Build: Release packaging | Helm |
| Build: Static application security test and scan | SAM, Opengrep |
| Build: Store artifacts | CNCF Distribution |
| Test: Compliance scan | OpenSCAP with ComplianceAsCode content, kubeconform, Conftest with Open Policy Agent, Checkov |
| Test: Dynamic application security test (DAST) and scan | Nuclei |
| Test: SBOM Software Composition Analysis | Grype, Syft |
| Test: Software Factory Risk Continuous Monitoring | The release gate and the body of evidence |
| Test: Static application security test (SAST) and scan | Opengrep |
| Release: Artifacts replication | CNCF Distribution, Cosign, Bundles, the intake and the update path |
| Release: Release go / no-go decision | The release gate and the body of evidence |
| Release: SBOM Software Composition Analysis | Syft |
| Deliver: Deliver released artifacts | Cosign, Bundles, the intake and the update path |
| Deploy: Artifact deployment | Flux, Helm, Bundles, the intake and the update path |
| Deploy: Artifact download | CNCF Distribution |
| Deploy: Compliance Tests | Kyverno |
| Deploy: Infrastructure provisioning automation | RKE2, OpenTofu |
| Operate: Capacity Management | Metrics Server |
| Operate: Logging | VictoriaLogs, Fluent Bit |
| Operate: Roll Forward/Roll Back | Flux, Velero, The regression suite and rollback |
| Monitor: Asset Inventory to include SBOMs | Syft |
| Monitor: Compliance Monitoring (resources & services) | Kyverno |
| Monitor: Log Analysis & auditing | VictoriaLogs |
| Monitor: Log auditing | VictoriaLogs |
| Monitor: System performance monitoring | VictoriaMetrics, Grafana |
| Monitor: System Security monitoring | Falco |
