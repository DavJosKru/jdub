# JDUB: evaluation, decisions and plan

Nov 14, 2026 · David

Build JDUB on RKE2 as its own product, shipped as one container like SAM and built by SAM's own pipeline, with a Core made of the BB core apps (the lightest pick for each job, the same in every profile), SAM in the DSOP at production level to repair what breaks, work in the pipelines and serve the dev team as its IDE, JDUB's own DNS, a real two-level private CA, and updates, backups and moves that run themselves wherever they safely can. k3s takes RKE2's place only if a measurement shows a small laptop cannot carry it. UDS Core is not used, and we build no distribution. At production level JDUB is four clusters, each in its own network segment: a DSOP, the DevSecOps platform that holds the forge, the pipelines, SAM and every core tool, and dev, staging and prod environments for developers' apps, with promotion forward only. It is built to keep working on a link that is denied, disrupted, intermittent or limited, such as a ship's, and it is cloud agnostic first, so losing one environment is a rebuild and not a redesign.

JDUB is air-gapped only, like SAM: every install, upgrade, backup and restore works from signed offline bundles in every profile, and nothing in the platform reaches for the internet. Every decision below was held to that rule and to your later asks: a Core as light as a small laptop allows, one release gate and one body of evidence for every image, never a self-signed certificate, and no manual step unless nothing else can do the job. A link that is poor or missing for long stretches must never stop a site (decision 17). Nothing is built yet and nothing here is validated. This document fixes the design and the order of work, and each milestone's test is what turns a claim into a fact. The jdub repository holds only a README, so nothing needs reconciling. I carried on without the folders next to it on your Desktop, so any earlier work there is unchecked.

## What JDUB means

**JDUB is short for "just works".** Say the letter J, then "dub", the way many people say W: J-W, Just Works. It is the standard every decision below is held to, and the repository's one-line description says the same: "Just Works Kubernetes Deployments".

The name carries a second idea, the good Samaritan: the stranger who stops for whoever is in trouble, asks for nothing first and leaves things better than they found them. I use only that idea, a helper who asks nothing in return, and nothing about where the phrase comes from. SAM, whose full name is SAMARITAN, is built on the same idea, and JDUB is its companion. Four promises follow from it, and each is a design rule with a test behind it.

| Promise | What it means in the design | Where it is decided |
| --- | --- | --- |
| It stops for you | A failure names its cause and the way back: a rollback, a restore, or a fix on a branch that SAM, inside the Core, proposes and proves | Decisions 14 and 16 |
| It asks for nothing first | No licence, no account, no seat count, and no internet or even a good link. Every component is open source, and every release works from signed files, by link or by courier | Air-gapped only, Open source only, Decision 17 |
| It is the same for everyone | One design from a laptop to a hardened, highly available environment, on any cloud or none | Decision 2, Cloud agnostic first |
| It leaves things better | Every image is hardened, scanned and signed, and updates, backups and rollbacks run themselves | Decisions 9, 13 and 14 |

**The shrug.** JDUB's face is a smiling shrug, `¯\_(ツ)_/¯`: "meh, it just works". SAM's helm page shows it while no JDUB is installed, as a friendly empty state with nothing to fix and the way to install one line below. It is also the test of the whole product: a step that makes the person running it look worried is not finished. The two product pages in the documentation plan open with it.

## Decisions I need from you

Eight answers change what I build first; none blocks the first two milestones, and I use the default if you say nothing.

| # | Question | My default | Why I ask |
| --- | --- | --- | --- |
| 1 | Which Core apps come first? | The Core set in decision 4: BB core's apps, with a lighter pick wherever one does the same job. Gitea first, with its runner and built-in container registry; then identity, and in the DSOP the workspace gateway and the SAM image. The registry that feeds the cluster itself sits on the ops host (a small machine outside the cluster; on a laptop, the laptop itself). GitLab and the other PaaS apps come later, one per milestone. | The brief says "Core applications" but names none, and you asked for BB core's apps unless something lighter is better. |
| 2 | RKE2 or k3s for Profile A (laptop)? | Measure both on your laptop in milestone M1; use RKE2 if the platform and Gitea fit the memory budget in decision 12, otherwise k3s. | RKE2 documents a 4 GB minimum per node, k3s 2 GB for a server. On a 16 GB laptop with WSL capped at 12 GB, three RKE2 nodes would take all of it, so three logical nodes would need k3s. RKE2 also expects systemd, so running its nodes as containers is unproven. You asked for the lightest setup that still runs on a small laptop, so memory decides this. I still need to know whether you use Docker Desktop, Podman or WSL2. |
| 3 | Do you need smart-card (CAC) login, or users who sign themselves up? | No: Dex in every profile, behind one OIDC contract. If yes, Keycloak joins as a PaaS app behind the same contract and nothing else changes. | Dex is small but has no admin screen and no self-registration, and I do not know of a smart-card connector for it. Keycloak does those things and costs far more memory, so it stays off a laptop unless you need it. |
| 4 | Backup target software? | Garage on the ops host in every profile (in A, one small container next to the registry), so backup and restore run the same way everywhere. A folder or NFS share is the fallback if RAM is short. | MinIO's community edition was archived on 25 Apr 2026, so my earlier storage answer needs this replaced. Garage is AGPL-3.0; SeaweedFS and RustFS are alternatives. |
| 5 | Do you have Iron Bank (registry1) credentials? | Optional. Without them the release gate takes the upstream image by digest and hardens it (decision 13), so no release waits for an account. With them, Iron Bank images can be used per image. | You asked that a release not rely on an account. Registry1 allows no anonymous pulls, and an automated pull needs a robot-account request. |
| 6 | Does SAM start JDUB? | Only when you press its button. SAM's JDUB button (the helm wheel) runs `jdub up`, `jdub down` and `jdub destroy` and opens the Gitea pipeline; JDUB works the same without SAM. After `jdub up`, the nodes restart with the machine until `jdub down`. | You are fine with JDUB persisting when SAM starts; I want the lifecycle to be your choice, not a side effect. |
| 7 | Is there earlier work to reuse? | I looked only in `jdub`. Next to it on your Desktop are `modules`, `pipelines`, `applications`, `documentation`, `rke2-image-builder` and `aws-node-termination-handler`. | The system declined my request to read them because you named only `jdub`. Tell me which to read, or that they are unrelated. |
| 8 | Does your organisation have a PKI office that can issue an intermediate CA certificate? | I assume not and use `jdub-ca`, a real two-level private CA. If yes, use `external-ca`, so every certificate chains to your own root. | A certificate that chains to the DoD roots comes only from the DoD PKI or an authority it approves. No tool can create one, and I will not claim it. |

## Where things stand

No JDUB infrastructure code exists in either repository; what exists is design notes in the SAM repo and one finished piece of pipeline tooling. The jdub repo has a single "Initial commit" (9 Nov 2026) with a two-line README ("Just Works Kubernetes Deployments") and the remote github.com/DavJosKru/jdub, so there is nothing to preserve or conflict with.

| Item | State | Where in the SAM repo | Carries over to JDUB |
| --- | --- | --- | --- |
| JDUB design: layers 0 to 6, contracts, profiles, release train, values order, overrides | Design only | `docs/dev/IAC.md` | The layer contracts, "never two owners for one object", the release train and the values order. |
| Node roles, privileged node container, rolling upgrade, database hosts, load balancer pair | Design only | `docs/dev/HA_NODES.md` | Rolling-upgrade steps and "nodes are disposable, state is not". Not the SAM-owned node framework or the central Patroni database role. |
| Who can reach what: gateway, one session pod per person, broker, single sign-on | Design only | `docs/dev/ACCESS.md` | The per-person session pod, the broker and the audit trail. |
| Regal, Sovereign and Enterprise tiers; the team as the unit | Pricing and entitlements, not architecture | `docs/dev/TIERS.md` | Teams as tenants, defined by one file each. |
| Pipeline demo with Gitea Actions on a local git server | Design only | `docs/dev/DEMO_PIPELINE.md` | The Light and Full modes. |
| One pipeline definition exported to GitHub, GitLab and Gitea files; every job runs `./ci/run.sh job NAME` | Built; tested with stand-in programs only, first real run still yours | `ci/`, `vars/pipeline.env`, `docs/dev/PIPELINES.md` | The pattern: one definition, three generated files, a test that fails on drift. Copy the design, not a dependency. |
| JDUB view: k9s over your kubeconfigs, colour by environment, read-only for prod | Built | `core/jdub/`, `docs/JDUB.md` | Stays in SAM as one consumer of JDUB clusters. |
| Local k3d cluster helper and the Terraform providers baked into the SAM image | Built | `scripts/kube-connect.sh`, `vars/providers.tf` | Nothing; they are SAM tooling. |
| UDS tooling | Removed from SAM earlier | `docs/dev/ROADMAP.md` | Not used by JDUB: its apps come from the BB core set instead (decision 1). |

The notes were written with SAM as the console and owner of the node framework. This brief reverses that, so the notes move into the jdub repo and SAM keeps only an adapter. I did not read the six folders next to `jdub` on your Desktop, so anything reusable in them is unchecked.

## What I would change

You asked me to challenge decisions where there is a better way. These are the places where I do not follow the brief or the earlier SAM notes literally, with the reason.

| # | I would | Instead of | Because |
| --- | --- | --- | --- |
| 1 | Make air-gapped the only mode | A connected mode with an offline option | You said JDUB works air-gapped only, like SAM. A second mode is a second thing to test, and it hides the places that quietly reach out. |
| 2 | Move the design notes into the jdub repo and keep a small adapter in SAM | SAM as console and owner of the node framework (`IAC.md`, `HA_NODES.md`) | The brief makes JDUB standalone: it installs and runs without SAM. SAM then joins the DSOP at production level as an app and not as a dependency (decision 16). |
| 3 | Use Gateway API for traffic into the cluster | Ingress objects | Upstream retired ingress-nginx in March 2026, so a new platform built on Ingress starts on the legacy path. |
| 4 | Use Garage as the default backup store | MinIO | MinIO's community edition was archived on 25 Apr 2026. Garage is AGPL-3.0, and whether Velero, CloudNativePG and Longhorn accept it is untested; M4 settles that. |
| 5 | Give each Core app a wrapper chart with its own PostgreSQL (CloudNativePG) and cache | The bundled database sub-charts of upstream charts | Bitnami stopped offering its free PostgreSQL and Redis images on 29 Sep 2025, and charts such as GitLab's default to them. |
| 6 | Run the Gateway on every worker and list all workers in JDUB's own DNS | A pair of load-balancer nodes (HAProxy, keepalived) or a cloud load balancer | No extra machines, no provider load balancer, the same design on any VM. A virtual address (kube-vip, MetalLB) stays an option where the network allows it. |
| 7 | Run one PostgreSQL cluster per app, inside the app's namespace | A central database host (`HA_NODES.md`) | The brief requires per-app databases, and a central host would be the one shared failure. |
| 8 | Let Flux read the platform from an OCI artifact on the ops host | Flux reading it from Gitea | Gitea is a Core app. A platform that needs one of its own apps to repair itself cannot recover when that app is down. |
| 9 | Make one node the default for Profile A and three logical nodes opt-in | Logical HA always on | Three servers on one laptop cost RAM and prove less than they appear to. |
| 10 | Give each user a namespace, created from a `Workspace` resource | One pod per user in a shared namespace | Quotas, network rules, access rights and deletion all work per namespace. |
| 11 | Promise zero downtime per kind of workload | Zero-downtime upgrades as a blanket goal | Stateless services with two or more replicas can do it. A user's workspace is one pod: on a node drain it restarts elsewhere, files and settings survive, running processes do not. Kubernetes minor upgrades cannot be rolled back in place. |
| 12 | Use no third-party CI actions, no public certificate authority and no downloads at deploy time | The defaults of the three CI systems, cert-manager examples and most install guides | Every one of them reaches the internet by default. |
| 13 | Build Core from the lightest app that does each job, starting from BB core's list | Taking BB core whole, with a mesh, Prometheus, Loki, Keycloak and the rest | You asked for a deployment that fits a small laptop. Each departure and its reason is in decision 4, and M5 measures them against BB core's own choices. |
| 14 | Leave the service mesh out of the base | Istio in every profile, which is BB core's default | A sidecar mesh puts a proxy in every pod. Istio's own post says its ambient mode (stable since 1.24) cuts that overhead with a proxy per node instead, and I have measured neither on a laptop. Gateway API with Traefik handles entry and default-deny network policy handles isolation; a mesh stays an optional add-on. |
| 15 | Use Dex alone for identity, and add Keycloak only for smart-card login or self-registration | Dex on a laptop and Keycloak in production | Two identity products are two things to test, and Keycloak is heavy. The OIDC contract is the same either way. |
| 16 | Serve a wildcard zone from JDUB's own CoreDNS | A DNS record per app, or a cloud DNS service such as Route 53 | A new app needs no DNS change, and no provider service is involved (decision 6). |
| 17 | Run a real two-level CA, with renewal that is automatic for ordinary certificates and waits for a person on the risky ones, and never use a self-signed certificate | cert-manager's self-signed examples | A self-signed certificate teaches users to click through warnings. Decision 6 has the chain, the rotation classes and what a DoD CA can honestly mean. |
| 18 | Harden the upstream image ourselves, and use Iron Bank or Chainguard images only where you have access | Taking their images as shipped | A release then depends on no account, and the evidence shows exactly what we did (decision 13). |
| 19 | Make updates, backups and moves run themselves, each with a snapshot, a health gate and a pause switch | A runbook that a person follows | You asked for no manual step unless nothing else can do the job. What must stay manual is listed in decision 9 with the reason. |
| 20 | Build JDUB's own container with SAM's pipeline, as a pinned and checked copy | Writing a second, similar pipeline for JDUB, which was my earlier plan | You asked that the pipeline that produces JDUB be the same as SAM's. Two gates drift apart, and a shared one gets every fix once (decision 15). |
| 21 | Let people change JDUB through settings, overlays, extensions and a patch queue that the pipeline rebases onto each release | Editing JDUB's files in place, or forking | An edited file blocks every update, and a fork makes the operator the maintainer. The ladder keeps automatic updates the default and still lets the code change (decision 15). |
| 22 | Put SAM in the DSOP cluster at production level, as the repair agent, a helper in the pipelines and the dev team's IDE, under a policy file, and use the person's own SAM in a local build | Keeping SAM a laptop client only, or putting it in every cluster | You asked for fixes that happen by themselves, for SAM in the cluster at production level only, and for an IDE for the dev team. The platform's own repairs (rollback, restore) stay deterministic, and SAM adds reading a failure and proposing a fix that the same gate proves (decision 16). |
| 23 | Make cloud agnostic the first rule after the air gap, enforced by a lint | Using each provider's managed services where they look cheaper at first | A managed service turns a move into a rewrite, and being able to move is the point (Cloud agnostic first). |
| 24 | Name the two building blocks: CaiN for a machine and ABLE for an app | Leaving them as unnamed adapter and chart conventions | A name is something a test can check: an adapter passes the `nodes` contract, and an app passes `jdub app check` (decisions 3 and 4). |
| 25 | Split production level into four clusters, a DSOP and dev, staging and prod, each in its own network segment, with promotion forward only | One production-level cluster that holds both the factory and the apps, or an environment that carries its own forge | You described dev, staging and prod as the places where developers push and test, with every core tool and PaaS app in a DSOP cluster, segmented like VPCs, and nothing promoted onto the DSOP. A factory inside the thing it deploys cannot be rebuilt when it breaks (decision 2). |
| 26 | Treat a link that is denied, disrupted, intermittent or limited as normal: one signed file format for link and courier, a fixed priority order, and a small CouchDB ledger of what each side lacks | Assuming a good link, or only a carried drive | You asked that a ship's apps be brought up to date at once when a link appears, and suggested CouchDB. Everything a site runs is already local, so the new part is a transfer that resumes, goes in priority order and applies itself (decision 17). |

## Air-gapped only

**The rule.** After a bundle is on the target, nothing in install, run, upgrade, backup, restore or CI reaches the internet, in every profile. There is no connected mode that behaves differently, so what you test on a laptop is what runs in production. SAM works the same way: only its build step needs a network.

**Two roles and one hand-over**

| Role | Network | What it does |
| --- | --- | --- |
| Builder | Your choice: it may be online, or it may only receive finished bundles | Pulls images, charts, binaries and provider plugins, checks their checksums, hardens the images, runs the release gate with free scanners (decision 13), writes the evidence, signs, and produces bundles |
| Target (ops host, nodes, workspaces) | Never needs one | Verifies the signature, loads the bundle into the registry or the node image, and deploys |

On a laptop the builder and the target are the same machine: the network is used once, to build, and `jdub up` works with it switched off.

**When a link exists.** Air-gapped does not mean never connected. A ship in port, a pier-side cable or a narrow satellite link may give a site a link now and then. Nothing in JDUB needs the link to run, so the rule above is unchanged: a link only lets new signed bundles arrive faster and evidence go home, and it may be denied, disrupted, intermittent or limited (DDIL). Decision 17 is the design for that: signed files that resume after a cut, a fixed order so that a short window goes to what matters most, one-way operation, and the same files carried by hand when there is no link at all.

**What a bundle is.** A folder or one archive holding a manifest, checksums and a signature, so a person and SAM can read it without a special tool. There are four kinds: platform (distribution files, platform components, the toolbox image), app (one Core app: chart, images by digest, migration and restore hooks), provider (OpenTofu plugins and modules for the adapters in use) and node image. Each app has its own bundle, so you carry only what you install. Signing uses a key you hold; the matching public key is built into the node image, and unsigned bundles are refused. The files inside are named by their hash and sent in chunks, so a transfer can stop and resume part-way and never repeats what the target already has (decision 17).

**How the rule is enforced instead of hoped for**

1. Closed mirror: every node pulls through the registry on the ops host, with the fallback to the original registry switched off (containerd falls back by default; K3s and RKE2 have a setting for it, which I will confirm in M1) and a firewall rule as a second wall.
2. Egress default-deny: network policy blocks outbound traffic from every namespace except named internal targets.
3. Internal DNS answers only the JDUB zone, returns NXDOMAIN for everything else and logs every lookup.
4. A test installs, upgrades, backs up and restores in a network namespace with no route out, and fails on any outside lookup or connection attempt.
5. A lint test fails the build on an outside `uses:` action, `helm repo add`, `curl` piped into a shell, a registry other than the mirror, or a provider or module source that is not local.
6. Each Core app's web pages are loaded in a headless browser with outside hosts blocked, and any blocked request fails the test. This catches fonts and scripts that apps fetch from the web.

**What usually reaches out, and what replaces it**

| Usually fetched from the internet | JDUB instead |
| --- | --- |
| Container images from public registries | The ops host registry, filled from bundles |
| The distribution and its install script | The platform bundle. RKE2 documents installing from files: an image archive in `/var/lib/rancher/rke2/agent/images/` and `INSTALL_RKE2_ARTIFACT_PATH` |
| Helm charts and chart repositories | Charts stored as OCI artifacts in the bundle and the registry |
| OpenTofu providers and modules | A filesystem mirror in the provider bundle, and modules referenced by local path |
| CI actions (`uses:`) | None from outside: jobs run `jdub ci job NAME` in the toolbox image. Gitea can also take actions from itself (`self:`) or from a built-in set (`builtin:`) |
| Certificates from a public authority | JDUB's own two-level CA (decision 6), or an intermediate from your own CA; never a self-signed certificate |
| Operating-system packages | Baked into the node image (iSCSI and NFS clients for Longhorn, time sync, SELinux policy where used) |
| Scanner databases and advisories | A data bundle from the builder |
| Update checks and telemetry inside apps | Switched off per app and covered by tests 3 and 4 |
| Time | An internal time source on the ops host |
| Public DNS, or a cloud DNS service such as Route 53 | JDUB's own CoreDNS zone with a wildcard, on every worker and on the ops host (decision 6) |
| Security updates for images and packages, and update bots | The builder fetches and rebuilds, the release gate hardens and scans, and a signed bundle arrives through the intake. The target applies it by itself under its update policy (decision 9) |

**What it costs.** Bundles are large, which is why each app has its own. Security fixes arrive only as fast as bundles are built and carried, so a builder pipeline with scan, SBOM and signing is part of the product, as it is for SAM. Certificates and etcd depend on the clock, so each environment needs a time source. RKE2's air-gap guide also says nodes need a default route; a dummy interface with a black-hole route is enough.

## Cloud agnostic first

**The rule.** Nothing above layer 1 may know which cloud, hypervisor or machine room it runs in. A provider is a supplier of machines, disks and a network, and nothing more. When a choice is open, the one that works everywhere wins, even where a provider's own service would be quicker on that provider. It is the second rule after the air gap, and like the first it is enforced by a test, not left to good intentions.

**What it means, in plain terms.** Every cloud sells the same raw things (machines, disks, a private network) and then a shelf of services that exist only there. Use the services and your platform becomes that cloud's: moving is a rewrite, and when that cloud has a bad day, so do you. Use only the raw things and the platform is yours, and the cloud is a place you can leave.

| For this job | The cloud-specific way | JDUB's way, the same on every provider |
| --- | --- | --- |
| Kubernetes | A managed service (EKS, AKS or GKE) | RKE2 on plain machines, installed from a bundle |
| Entry | The provider's load balancer | The Gateway on every worker, with JDUB's own DNS listing all workers |
| Names | The provider's DNS service (Route 53 and its kind) | A CoreDNS zone with a wildcard |
| Databases | A managed database | CloudNativePG, one cluster per app |
| Volumes and snapshots | The provider's disk class and snapshot service | Longhorn, and Velero with Kopia for backups |
| Secrets, identity and keys | The provider's secret store, IAM and key service | SOPS with age, Dex and step-ca |
| Object storage | The provider's bucket service | Garage |
| Machines | Created by hand or in the provider's console | One OpenTofu module per provider: the only provider-specific code, in layer 1 |

**What it is not.** It does not mean using no cloud: AWS machines are fine, and the `nodes-aws` adapter creates them. It does not mean the lowest common denominator in every layer: an adapter may use its provider's fast disks and private networks. It means those are the adapter's business, and that you can replace the adapter without touching an app.

*Figure: cloud agnostic first · one platform, any place*

```mermaid
flowchart TB
  subgraph same["The same everywhere, from the same configuration and the same bundles"]
    P["<b>Layers 4 and 5</b><br/>Gateway, DNS, certificates, storage, identity, policy, Gitea<br/>and, in the DSOP, SAM and the workspaces"]
    C["<b>Layers 2 and 3</b><br/>The node image and the RKE2 cluster"]
    P --> C
  end
  C --> S["<b>Layer 1 · the substrate adapter</b><br/>the only provider-specific code"]
  S --> A1["<b>nodes-container (CaiN)</b><br/>a laptop with Docker or Podman"]
  S --> A2["<b>nodes-ssh</b><br/>virtual machines or servers you supply, in any cloud or room"]
  S --> A3["<b>nodes-aws</b><br/>AWS EC2 machines"]
  S --> A4["<b>nodes-azure</b><br/>not written: about the size of nodes-aws"]
  A3 -.->|"AWS is down: the same configuration and bundles,<br/>a restore, then the names switch"| A4
```

**How it is enforced.** A provider-neutral lint fails the build when any file above layer 1 names a provider: an API, a storage class, an annotation, a load-balancer type or a service. A contract test runs every adapter against a fake one that returns local machines, so the interface is tested and not the cloud. And the same configuration must give the same platform through the adapters on a laptop, on virtual machines and on cloud machines. Design only: M1 builds the lint and the laptop adapter, and M7 runs the rest on real machines.

**How it lowers the cost.** Each line says where the saving comes from and what I cannot promise. I have measured no bill, in either direction.

| Where the saving comes from | How | What I cannot promise |
| --- | --- | --- |
| No managed-service fees | You pay for plain machines and disks. There is no managed control plane, load balancer, NAT gateway, database, DNS service, key service or per-request charge | A managed service is sometimes cheaper than the time to run the equivalent yourself |
| Choice of place | A laptop for development, spare machines for staging, the cheapest provider or your own racks for production, all from one configuration | Your own machines cost people and power, and a cloud costs money: which is cheaper depends on you |
| Leverage on price | A move is an export, an import and a name switch (decision 9), so a better offer or a provider's bad year is something you can act on | Moving data out can cost egress fees, and the second copy of your backups costs storage |
| One skill set | The same commands, runbooks and tests in every place, so the people who run a laptop run production | Someone has to learn it, and the platform's upkeep is ours |
| No licences | Every component is open source (next section) | Support is yours, or ours |

**What it costs us.** We run what a cloud would have run for us: the control plane, the load balancing through DNS, the backups, the database operator and the upgrades. That is more design and more tests, and it is why so much of this document is about updates, backups and recovery. The adapter interface has to stay small, or every cloud will leak into it.

**When one environment goes down.** Because the platform is the same everywhere, losing a place is a rebuild, not a redesign. Four things must already sit outside the place that failed: the second copy of the backups, the configuration's Git bundle, the software bundles on the builder, and the keys (decision 9). Then: machines anywhere (`nodes-ssh` on any VMs), `jdub import`, a restore, and a switch of the names. Decision 9 has the AWS to Azure steps and the laptop move. Three limits stay. A move between CPU architectures needs bundles built for the new one and a logical dump of the databases. Anything your own apps keep in a provider's service (a storage bucket, say) is outside what JDUB moves. And I have timed no recovery: M7 does it between two environments and records the times.

## Open source only, and who built it

**The rule.** Every component of JDUB, in the product and in the pipeline that builds it, is open-source software under a licence that lets us use it, change it and pass it on without paying or asking. There is no licence server, key, seat count or call-home check to buy, renew or keep alive, so nothing in JDUB can fail in the air gap for lack of one. The rule is enforced, not only stated: the release gate reads the licence of every package in every image and fails on a denied one (SSPL, BUSL, Elastic, Commons Clause, non-commercial and proprietary licences). That is SAM's own licence gate, and JDUB gets it with the pipeline (decision 15).

**Why open source was chosen: for simplicity and for cost**

| Reason | What it means |
| --- | --- |
| Nothing to license | No fee, no renewal, no vendor audit and no meter. The software costs nothing, so the budget goes to machines and people |
| It works with no internet | A licence check that phones home cannot run in an air gap. Open software needs none |
| Anyone can read it | An assessor, a customer or you can read the code, the rules and the scanner output, so nothing in the evidence has to be taken on trust |
| Anyone can fix it | The source ships with JDUB (decision 15), and a fix is a commit, not a support ticket |
| A licence change is survivable | When Terraform moved to a source-available licence we chose OpenTofu, and when MinIO's community edition was archived we chose Garage. The gate would catch the next one |
| Many hands | Most of these projects belong to a foundation (the CNCF or the Linux Foundation) or have a large community, so no single company's decision ends them |

**What it costs, honestly**

- Support and integration are ours. Nobody is paid to answer the phone; the tests, the documentation and the evidence are the support.
- Some programmes and contracts require a particular commercial or accredited scanner. JDUB runs open equivalents and records what they found. It does not pretend to replace the required one, and that scan is still yours to run where it is required. SAM's pipeline guide says the same.
- Copyleft licences (GPL, LGPL and AGPL) carry duties when software is passed on: keep the notices and the way to the source. SAM's licence audit is the checklist and JDUB inherits it. The components that need a notice are hadolint, ShellCheck and yamllint (GPL-3.0), TruffleHog and Garage (AGPL-3.0), and Grafana (AGPL-3.0, only from Profile B). All run as separate programs, unmodified. Semgrep's registry rules are not under an open-source licence, so the pipeline uses Opengrep with the GitLab SAST rules instead.
- Free to use is not free of flaws. Open code has the same vulnerabilities as any other, which is exactly why the gate, the hardening and the evidence exist.

**Who built it: credit where it is due.** JDUB is a small amount of glue on top of work done by thousands of people, and these tables are how I say so. They name each project, its licence and the job it does for JDUB. The checks are the ones SAM's pipeline already runs, and SAM carries the same scanners in its image, so JDUB's gate, the pipeline and the developer's IDE use one set.

*The checks: the release gate and the pipeline*

| Job | Project | Licence | What it does for JDUB |
| --- | --- | --- | --- |
| Vulnerabilities | Grype | Apache-2.0 | Finds known vulnerabilities in images and packages |
| Bill of materials | Syft | Apache-2.0 | Lists every package in an image, in CycloneDX and SPDX |
| Dependencies | OSV-Scanner | Apache-2.0 | Checks lock files against the OSV database |
| Static analysis | Opengrep, with the GitLab SAST rules | LGPL-2.1; MIT | Reads source for flaws. Opengrep is a fork of Semgrep's engine |
| Python | Bandit; Ruff | Apache-2.0; MIT | Security checks and lint for Python code |
| Secrets | Gitleaks; TruffleHog | MIT; AGPL-3.0 | Find keys and passwords in code and images |
| Malware | ClamAV | GPL-2.0 | Scans the files of an image |
| Compliance | OpenSCAP with the SCAP Security Guide | LGPL-2.1+; BSD-3-Clause | Checks an image's operating system against STIG-based content |
| Recipes, scripts, YAML | hadolint; ShellCheck; yamllint | GPL-3.0 | Lint Dockerfiles, shell and YAML |
| Workloads | kube-linter; kubeconform; Conftest with Open Policy Agent | Apache-2.0 | Check charts for non-root, read-only roots, default-deny and valid schemas |
| Infrastructure as code | Checkov | Apache-2.0 | Checks OpenTofu and manifests |
| Signing and proof | Cosign, from Sigstore | Apache-2.0 | Signs images and attaches the evidence |
| Running apps | OWASP ZAP; Nuclei | Apache-2.0; MIT | Dynamic tests of a running app; off unless switched on |
| Findings over time | DefectDojo | BSD-3-Clause | Optional, on your own server |

*The platform*

| Job | Project | Licence | Note |
| --- | --- | --- | --- |
| Kubernetes | RKE2 | Apache-2.0 | SUSE's Rancher project |
| Delivery from Git | Flux | Apache-2.0 | A graduated CNCF project |
| Infrastructure as code | OpenTofu; Terragrunt | MPL-2.0; MIT | OpenTofu is the Linux Foundation's open fork of Terraform |
| Forge, registry and CI | Gitea and its runner | MIT | |
| Entry | Traefik | MIT | |
| DNS | CoreDNS | Apache-2.0 | A graduated CNCF project |
| Certificates | cert-manager; trust-manager; step-ca | Apache-2.0 | |
| Identity | Dex | Apache-2.0 | |
| Policy | Kyverno | Apache-2.0 | |
| Metrics and logs | VictoriaMetrics; VictoriaLogs; Fluent Bit | Apache-2.0 | |
| Runtime security | Falco | Apache-2.0 | A graduated CNCF project |
| Volumes | Longhorn | Apache-2.0 | |
| Backups | Velero; Kopia; CloudNativePG | Apache-2.0 | |
| Backup store | Garage | AGPL-3.0 | |
| Secrets | SOPS; age | MPL-2.0; BSD-3-Clause | |
| Cache | Valkey | BSD-3-Clause | A Linux Foundation project |
| Site ledger for DDIL, and an optional app bundle | CouchDB | Apache-2.0 | An Apache project. One container on each ops host (decision 17) |
| Dashboards | Grafana | AGPL-3.0 | From Profile B only |
| Cluster tools | Helm; kubectl; k9s | Apache-2.0 | |

I read the platform licences on each project's own page on 14 Nov 2026, except for four that I did not recheck today: Fluent Bit, age, Grafana, and Helm and kubectl. CouchDB's I read on its own home page and in its Helm chart's repository on 14 Nov 2026. Trust-manager and Garage I read earlier in this work. The checks' licences come from SAM's licence audit, read from each project's page on 6 Nov 2026. A licence can change in a later release, so the gate reads them again for every release. The credits shown to users are generated from each release's bill of materials, so the list cannot drift from what ships. That generator is design, and M8 builds it.

## DoD-grade, test-driven DevSecOps

**What I mean by DoD-grade.** The practices a DoD software factory is built from, done with open tools, in one product that runs with no internet. Containers are hardened to a STIG-based baseline, scanned for vulnerabilities, secrets and malware, given a bill of materials, signed, and described by a body of evidence that maps to NIST SP 800-53 controls. The cluster is hardened to the RKE2 STIG. Policy is code, checked at admission and in the pipeline. Networking is default-deny, runtime behaviour is watched, and no certificate is self-signed. One pipeline is passed by every change, whoever made it, a person or SAM.

**What it does not mean.** It is not an authorisation. No tool can make a system authorised, accredited or compliant: an authorising official decides that, from evidence like ours and from much that is not a file. JDUB produces the evidence and claims no control is met. It is not Iron Bank, whose hardening pipeline and assessments are its own; ours is our own selection of what such pipelines look at, built from free programs. I make no claim of FIPS 140 validated cryptography: that needs a check of every module and base image, which I have not made. And nothing here has run on a real image yet. M8 does that.

**Test-driven, by rule and not by habit**

| Rule | How it is enforced |
| --- | --- |
| The test comes first | Each milestone's acceptance test is written before the work. A Core app cannot ship without its smoke and restore tests: the `app.yaml` schema requires them |
| A bug becomes a test | A `fix` commit that touches no test is refused (decision 14) |
| Security is a stage, not a phase | The gate runs on every image, the same scanners run on every commit through the pipeline, and they run in the developer's IDE before the push (decision 16) |
| Nothing ships on a claim | The coverage number is calculated from raw results, and a command recomputes it (decision 13) |
| Every change has an author and a record | Git history and the body of evidence say who or what changed what, SAM included |
| Rollback is rehearsed, not written down | Every release candidate is rolled back in a rehearsal (decision 14) |

**DevSecOps, in one line.** The people who build, the people who secure and the people who run use the same repository, the same pipeline, the same evidence and the same commands.

## Target architecture

One architecture runs on a laptop and in production. What changes between profiles is how many nodes, replicas and failure domains each layer has, not which layers exist. Two places matter in every profile. The **ops host** is a small machine outside the cluster that holds the registry, the backup store, the infrastructure state, the keys, the root CA, a DNS server, a time source, the intake for new bundles, the platform runner and the `jdub` toolbox; on a laptop it is the laptop. The **cluster** is the nodes and everything on them. SAM on your laptop or bastion is an optional client of both. SAM in the Core is an app on layer 5 that the stack can run without, and it is installed in the DSOP only (decision 16).

**Four clusters at production level.** The stack below is built once for each cluster. A local build is one cluster. At production level JDUB is four, each with its own ops host and its own network segment: the DSOP, which holds the forge, the pipelines, identity, SAM and its workspaces, and the dev, staging and prod environments, which hold developers' apps (decision 2).

**Just works, in the architecture.** The architecture is where the name is kept: one command up, no account, no internet, the same on every provider, and a way back from every step (What JDUB means). Two names stand for the two things everything else is built from. **CaiN**, containers as an infrastructure node, is what a machine can be (decision 3). **ABLE**, App Bundle, Lifecycle and Evidence, is what an app is (decision 4).

*Figure: target architecture · 7 layers, their owners, the ops host and SAM*

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 760, "nodeSpacing": 18, "rankSpacing": 22, "htmlLabels": true}}}%%
flowchart BT
  SAM["<b>SAM on your laptop or bastion (optional)</b><br/>An optional client of the ops host and the cluster;<br/>it never changes a layer directly"]
  L0["<b>0 Ops host</b> (outside the cluster) · owner: OpenTofu<br/>Registry, backup store (Garage), OpenTofu state, keys, the CA root,<br/>DNS and time servers, the bundle intake, platform runner, jdub toolbox<br/>Nodes and Flux pull from its registry"]
  L1["<b>1 Substrate</b> · the only layer that is provider-specific · owner: OpenTofu<br/>Networks, machines or containers (CaiN), disks"]
  subgraph cluster["Inside the cluster: the nodes and everything on them"]
    L2["<b>2 Nodes</b> · owner: OpenTofu<br/>The node image: operating system, distribution files, runtime settings"]
    L3["<b>3 Cluster</b> · owner: OpenTofu<br/>Control plane, etcd, network plugin, cluster DNS"]
    L4["<b>4 Platform</b> · owner: Flux<br/>Flux, Gateway (Traefik), DNS (a CoreDNS zone), certificates<br/>(cert-manager, trust-manager, step-ca), storage, backup engine,<br/>identity (Dex), policy (Kyverno), metrics and logs<br/>(VictoriaMetrics, VictoriaLogs), runtime security (Falco)"]
    L5["<b>5 Core apps (ABLE)</b> · owner: Flux<br/>In the DSOP: Gitea, then SAM with the workspace gateway,<br/>then PaaS apps such as GitLab; each in its own namespace, database and volumes"]
    T[" "]:::ghost
    L6["<b>6 Workspaces</b> (the DSOP only) · owner: workspace controller<br/>One namespace per user with its own volumes"]
  end
  SAM -.->|"changes only through the jdub command and the configuration repository"| L0
  L0 ~~~ L1
  L1 ~~~ L2
  L2 ~~~ L3
  L3 ~~~ L4
  L4 ~~~ L5
  L5 ~~~ L6
  L6 ~~~ T
  classDef ghost fill:none,stroke:none,color:none
```

The ops host supplies what every layer above it needs, from signed bundles, and a move to another provider changes only the substrate.

| Layer | What it holds | Provider-specific? | Delivered by |
| --- | --- | --- | --- |
| 0 Ops host | Registry, backup store (Garage), OpenTofu state, signing and encryption keys, the CA root, DNS and time servers, the intake for new bundles, platform runner, toolbox | No | The seed archive, then platform bundles |
| 1 Substrate | Networks, machines or containers (CaiN), disks | Yes, the only layer that is | Provider bundle (OpenTofu plugins) |
| 2 Nodes | The node image: operating system, distribution files, runtime settings | No | Node image bundle |
| 3 Cluster | Control plane, etcd, network plugin, cluster DNS | No | Platform bundle (distribution files) |
| 4 Platform | Flux, Gateway (Traefik), DNS (a CoreDNS zone), certificates (cert-manager, trust-manager and the step-ca authority), storage, backup engine, identity (Dex), policy (Kyverno), metrics and logs (VictoriaMetrics and VictoriaLogs), runtime security (Falco) | No | Platform bundle |
| 5 Core apps | In the DSOP: Gitea, then SAM with the workspace gateway, then PaaS apps such as GitLab; each an ABLE app in its own namespace with its own database and volumes. The environments hold developers' apps here | No | One app bundle each |
| 6 Workspaces | In the DSOP, one namespace per user with its own volumes. In the environments and in a local build there are none: people use their own SAM or the DSOP's | No | The workspace image arrives in the SAM app bundle |

Three rules hold it together. Each object has one owner: OpenTofu owns layers 0 to 3, Flux owns 4 and 5, the workspace controller owns 6. Everything above layer 3 relies only on what any conformant cluster offers (a default storage class, Gateway API, network policy, a container runtime), so another distribution could take RKE2's place. And SAM changes JDUB only through the `jdub` command and the configuration repository, and its only direct access to the cluster is read-only.

## Decision 1: A distribution, and where Core's apps come from

**Recommendation: RKE2, plus a layer of our own made of standard tools (Flux, a Helm library chart, OpenTofu and Terragrunt, a small bundle tool). Core's apps are the ones BB core runs, with their images pulled from upstream by digest and hardened by our own release gate (decision 13); Iron Bank images are used where you have access. UDS Core is not used, neither as the foundation nor as a source. We do not build or maintain a distribution.** If the M1 measurement shows RKE2 does not fit a small laptop, k3s takes its place behind the same interface and nothing above it changes.

**Where Core's apps come from.** I read BB core's published package lists. Its core packages are the Istio family (control plane, ingress gateway, CNI and the ambient node proxy), Kiali, logging (Alloy with Loki by default, or Elasticsearch with Fluent Bit), policy (Kyverno by default, or Gatekeeper), Prometheus and Grafana, Tempo, runtime security (NeuVector by default, or a licensed alternative), cert-manager, the Gateway API and Renovate, a dependency-update bot. Its add-ons include Keycloak with Authservice, Vault and External Secrets, Velero, MinIO, Metrics Server, GitLab and its runner, Harbor, SonarQube and Argo CD. JDUB's Core starts from that list and departs from it only where something lighter does the same job (decision 4). An app's image need not come from Iron Bank (decision 13).

| Question | Answer |
| --- | --- |
| Recommended | RKE2 on every profile, installed from its air-gap files. JDUB adds a platform layer reconciled by Flux, a Helm library chart for Core apps, OpenTofu and Terragrunt for layers 0 to 3, and a bundle tool. Core's apps come from BB core's package list (decision 4), and every image passes the release gate (decision 13). |
| Alternatives considered | UDS Core as the foundation (its layers, Zarf packages and command line). BB core's own umbrella chart, taken whole. Our own distribution. k3s instead of RKE2. Talos, an immutable node operating system managed through an API. kubeadm, which is upstream tooling with everything else left to us. |
| For | RKE2 documents an air-gap install (an image archive per node, or a private registry with `registries.yaml`), an etcd snapshot and restore procedure, and release notes per Kubernetes minor. Our layer is small and every part of it is a standard tool, so each part can be replaced alone. BB core's list gives a known starting set for monitoring, logging, policy and security instead of one I invent. |
| Against | We own the integration: the version matrix, the upgrade order, the bundle tool and a wrapper chart for each app. I have not read BB core's charts, so I cannot say how much of them can be reused without its umbrella chart and its mesh. RKE2 expects systemd, so its nodes as containers on a laptop are unproven. Its documented minimum is 4 GB per node, double k3s's server baseline. |
| Cost and resources | RKE2: 4 GB RAM and 2 CPUs minimum per node, 8 GB and 4 CPUs recommended. k3s: 2 GB for a server and 512 MB for an agent, not counting workloads. I have no footprint figure for any BB core app. M1 and M5 measure them, and decision 12 sets the targets they are measured against. |
| Operations and upkeep | One distribution bundle per Kubernetes minor, applied server by server and then workers. Automated upgrades also need `rancher/rke2-upgrade`, `rancher/system-upgrade-controller` and `rancher/kubectl` in the registry. Owning a distribution would be a full-time job, so I would not take it on. |

**The seven criteria you named**

| Criterion | A packaged platform (UDS Core), not chosen | Our own distribution | Existing distribution plus a JDUB layer (recommended) |
| --- | --- | --- | --- |
| Complexity | Many parts from one vendor at once: packaging, an operator, a policy engine, a service mesh. Fast if you take all of it; `core-base` comes before every other layer. | Highest: build, patch and conformance-test every component. | Moderate: one distribution and a thin layer of standard tools. |
| Resource consumption | Not stated on the pages I read; a mesh and an operator in the base layer suggest more than a bare cluster. Unmeasured. | Smallest in theory; the saving is paid for in upkeep. | RKE2 4 GB or k3s 2 GB per node as documented; we add only what a profile needs. |
| Offline | Strong: Zarf is built for air gaps (Apache-2.0). Its method rewrites every pod's image reference through a webhook and bootstraps with a seed registry; I did not check what happens when the webhook is down. | Whatever we build. | RKE2 documents the air-gap install and a registry mirror; the bundle format is ours and plain. |
| Portability | Runs where its prerequisites hold; none of the pages I read states hardware needs, so fit on a laptop is unknown. | Portable only to what we test. | Any systemd Linux with iptables or nftables on x86\_64 or arm64; containers for Profile A to be proven in M1. |
| Upgrade management | Versioned packages (v1.15.0 when I looked), in their layer order and on their schedule. | Ours alone. | Distribution upgrades are documented (by hand or by an upgrade controller); apps upgrade separately through Flux. |
| Maintainability | A vendor's roadmap decides. Apps packaged by Defense Unicorns are licensed separately, its page says. | A team's full-time work. | Split: SUSE maintains the distribution, we maintain a layer made of standard tools. |
| Long-term independence | Lowest: AGPL-3.0 or a commercial licence, and hardened and FIPS images and support are a paid tier (UDS Premium). | Highest in principle. | High: every part can be replaced on its own. |

**Two checks before this is final.** The bundle tool must stay small: if `jdub bundle` needs more than loading, verifying and listing OCI content, adopt Zarf or Hauler (Hauler is listed on RKE2's own air-gap page) instead of growing our own. And M5 measures the Core set against BB core's own choices (Istio, Prometheus, Loki, Keycloak) on the same laptop, so each departure in decision 4 rests on a measurement and goes back to BB core's choice if it saves too little.

## Decision 2: Profiles, the four clusters at production level, and logical HA

**Recommendation: a profile is a values file plus pipeline gates, not different code.** One set of modules and definitions serves all four. Profile A runs one node by default (A1) and three logical nodes on request (A3), and is always labelled logical. At production level the same modules build four clusters, the DSOP and the environments B, C and D, each in its own network segment (below).

|  | A: local | B: production development | C: production staging | D: production |
| --- | --- | --- | --- | --- |
| Purpose | Build, test and demo on one machine; create and destroy in minutes | The shape of production for the team that builds on it | Rehearse changes before production with a production-shaped copy | Production |
| Nodes | 1 node (A1, default) or 3 logical nodes (A3, opt-in) | 3 control-plane and 2 workers | 3 control-plane and 3 workers, smaller machines than D | 3 control-plane in 3 failure domains and 3 or more workers |
| Runs on | Containers (Docker or Podman) or local VMs | VMs on any provider or on-premises hardware | Same as B | Same as B |
| Real HA | No, logical only: the nodes share one machine, kernel, disk and power | Yes, when the machines sit on separate hosts | Yes | Yes, with nodes in 3 failure domains |
| Ops host | The laptop | 1 small VM | 1 small VM, separate from B and D | 1 small VM (a second one is optional) |
| Storage | Local path (A1); Longhorn on one disk (A3) | Longhorn, 2 replicas | Longhorn, 2 replicas (3 where an app asks) | Longhorn, 2 replicas (3 where an app asks), dedicated disks |
| Entry and names | Gateway on host ports; `*.jdub.localhost` | Gateway on every worker; JDUB's DNS serves a wildcard zone that lists them | Same as B | Same as B |
| Identity | Dex | The DSOP's Dex, through the `sign-in` opening (below) | Same as B | Same as B |
| Core set (decision 4) | The full set in its light preset: one replica each, short retention, no Grafana | Layer 4 at production sizes. The Core and PaaS apps run in the DSOP | Same as B | Same as B |
| Forge | Gitea | None here: the DSOP's Gitea, and GitLab as a PaaS app when wanted | Same as B | Same as B |
| SAM (decision 16) | The SAM each person already runs, outside the cluster | None here: SAM runs in the DSOP | Same as B | Same as B |
| Metrics and logs | On, light: short retention | On, with Grafana | On, with Grafana | On, with Grafana and alerts |
| Backups (defaults) | Nightly to the local Garage, and a second copy to a folder or drive you name | Nightly, two copies | Nightly, two copies, and a weekly restore drill | Continuous database log archiving, nightly volumes, two copies with one off the site, a monthly drill |
| Updates (decision 9) | Automatic for patches; a new minor version asks first | Automatic for patches in a window; a new minor asks first | Automatic, and it runs every release before D | Only releases that ran in C for a set time (7 days by default), in a change window, with a signed approval |
| Pipeline gate | None: you are the approver | Merge to main | Signed approval | Signed approval in a change window |
| Data boundary | None | Own ops host, buckets and keys | Own ops host, buckets and keys; no credentials shared with D | Own ops host, buckets and keys |

The values in the table are defaults I chose, not measurements; each is a setting in the profile file. Longhorn's own guidance recommends 2 replicas as the default, a dedicated disk, SSD or NVMe, and 10 Gbps between nodes.

**Production level is four clusters.** You described it this way: dev, staging and prod are for developers to push and test their apps, and every core tool and PaaS they use lives in a fourth cluster, the DSOP, which I read as the DevSecOps platform. So B, C and D in the table are environments, and the DSOP is a cluster of its own with its own values folder (`live/DSOP/`), built by the same modules and driven by the same commands. A local build (Profile A) is the one case where a single cluster plays both parts.

| | The DSOP cluster | An environment: dev (B), staging (C) or prod (D) |
| --- | --- | --- |
| Its job | The factory. Software is written, built, scanned, signed and promoted here, and the platform is watched and repaired from here | The place developers' apps run, at three levels of trust: try in dev, rehearse in staging, run in prod |
| What runs in it | Layers 0 to 4, the Core apps and the PaaS apps: Gitea (and GitLab where wanted), the runners, the release gate, Dex, the documentation, and SAM with its workspaces (decision 16) | Layers 0 to 4 and the developers' apps. No forge, no runner and no SAM |
| What is promoted into it | Nothing. It is not in the promotion chain | An app, forward only: dev, then staging, then prod |
| If the other side is down | The environments keep running. What stops is new builds, promotions and sign-in through Dex, and each environment's ops host keeps a break-glass way in | The DSOP keeps working, and promotions to that environment wait |
| Size | Production sizes, like D, because every other cluster depends on it to change | The sizes in the table above |

**Fewer clusters.** Four is the full shape. A smaller shape is allowed and `jdub status` names it: the DSOP and dev sharing one cluster (three clusters), or Profile A (one cluster that is the factory and the environment together, with no segments inside it). One rule has no exception: prod never shares a cluster with the DSOP.

*Figure: production level · four clusters, each in its own network segment*

```mermaid
flowchart TB
  DEVS["<b>The dev team</b><br/>SAM's IDE in the browser"]
  subgraph DSOP["<b>DSOP cluster</b> · its own network segment · the factory"]
    WS["<b>Workspaces</b><br/>SAM's IDE, one per user"]
    FORGE["<b>Forge and PaaS</b><br/>Gitea, GitLab, runners, registry, Dex, docs"]
    GATE["<b>Pipeline and release gate</b><br/>build, scan, harden, sign, evidence"]
    PROMO["<b>Promotion jobs</b><br/>dev, then staging, then prod"]
    SAMA["<b>SAM</b><br/>repair agent and pipeline jobs"]
    WS --> FORGE --> GATE --> PROMO
  end
  subgraph ENVS["<b>Environments</b> · each in its own network segment · deny by default between them"]
    DEV["<b>dev</b> (B)<br/>push and test"]
    STG["<b>staging</b> (C)<br/>rehearse"]
    PRD["<b>prod</b> (D)<br/>run"]
  end
  DEVS --> WS
  PROMO -->|"1 · push"| DEV
  PROMO -->|"2 · push"| STG
  PROMO -->|"3 · push"| PRD
  SAMA -.->|"read only"| ENVS
```

**Each cluster is its own network segment.** A segment is a private network that belongs to one cluster, as a VPC does in a cloud. On AWS the adapter makes one VPC for each cluster. On premises it makes a VLAN or a subnet with firewall rules, and in CaiN one container network per cluster. Only layer 1 knows which, and the provider-neutral lint keeps the word "VPC" out of everything above it (Cloud agnostic first). Traffic between segments is denied, and everything allowed is one line in one file that a person approves. Each cluster also has its own `domain`, for example `dsop.corp.example`, `dev.corp.example`, `staging.corp.example` and `corp.example`, served by that cluster's own DNS (decision 6). The values below are illustrative.

```yaml
schemaVersion: 1
segments:
  dsop:    {cidr: 10.10.0.0/16}
  dev:     {cidr: 10.20.0.0/16}
  staging: {cidr: 10.30.0.0/16}
  prod:    {cidr: 10.40.0.0/16}
default: deny
openings:
  - {id: promote, from: dsop, to: [dev, staging, prod], to-host: ops, ports: [443], why: push a signed artifact into the intake}
  - {id: read, from: dsop, to: [dev, staging, prod], ports: [6443, 443], mode: read-only, why: SAM and the dashboards read}
  - {id: sign-in, from: [dev, staging, prod], to: dsop, to-host: id, ports: [443], why: fetch Dex's public signing keys}
```

| Opening | Direction | What crosses | What it is for | If it is closed |
| --- | --- | --- | --- | --- |
| `promote` | The DSOP to each environment's ops host | A signed artifact: an image by digest, its chart and its evidence | Getting an app, or a JDUB release, into an environment | Nothing can be promoted, and the running apps are untouched |
| `read` | The DSOP to each environment | Read-only requests to the Kubernetes API, the metrics and the logs | SAM's repair agent, the dashboards, and the brief before a promotion | The DSOP cannot see that environment, which still has its own metrics and logs |
| `sign-in` | Each environment to the DSOP | A fetch of Dex's public signing keys | People signing in to an environment with the DSOP's identity | Nobody signs in with Dex, and the break-glass way on the ops host still works |

Nothing else crosses. The environments cannot reach each other, and no data moves from prod to staging or dev through the platform: when a team wants production-like data in staging, a person carries an export (decision 9). Every ops host keeps a break-glass administrator credential for its own cluster, which a person unseals with keys held outside JDUB, and every use is logged. A second copy of the backups that lives in another segment needs an opening of its own, so the file stays the whole list.

**How the walls are enforced and tested**

1. The adapter makes one network per cluster and denies traffic between them except the listed openings. That is a VPC with security groups on AWS, a VLAN or subnet with firewall rules on premises, and a container network in CaiN.
2. Inside each cluster the default-deny network policy of decision 4 stays on, and the nodes' own firewall is a second wall.
3. `jdub segments check` starts a probe in every segment and tries every other segment on a set of ports. It fails when anything outside the openings connects, and when an opening in the file has no use, so the list cannot grow stale. It runs after every apply and as a pipeline job.
4. The segments file changes only by a reviewed merge request with a signed approval, and SAM may not change it (decision 16).

I have tested none of this on any provider. M7 proves it adapter by adapter.

**Promotion, from dev to staging and prod.** Developers push and test in dev, staging is the rehearsal, and prod is production. An app is built once, in the DSOP, and the same artifact moves forward. It is never rebuilt, so staging tests exactly what prod will run.

1. `jdub promote APP --to staging` is run by a person or by a pipeline, as the gate for that environment allows. The DSOP's promotion job checks the evidence against the floors of decision 13 and the app's health in the source environment.
2. It pushes the artifact, by digest and with its evidence, into the target's intake over the `promote` opening. Nothing pulls from the DSOP.
3. The target's ops host verifies the signature and the evidence floors again, because it does not take the DSOP's word, loads the artifact into its registry, and Flux applies it with the target's own values, from its own folder under `live/`.
4. The target's admission policy admits only images signed by the pipeline's key, so an image that skipped promotion cannot run there.
5. The target's health gate (decision 14) judges the result, and a failure rolls back inside that environment.

The gates are the ones in the table above: a merge to `main` for dev, a signed approval tag for staging, and a signed approval tag in a change window for prod. Promotion is forward only. A rollback is a promotion of the previous digest, and data is never promoted.

**Nothing is promoted on the DSOP.** JDUB's own releases reach the three environments in the order B, C, D, with the soak of decision 9. The DSOP is outside that chain: it is the system that does the promoting, and promoting through it would mean changing the engine while it runs. Its releases come straight from the builder through its own intake. The builder rehearses each one first on a copy: it restores the DSOP's latest backup into a throwaway CaiN cluster and runs the upgrade and rollback rehearsal of decision 14 there. Only then does the DSOP apply it, with a snapshot, a health gate and a rollback. If a DSOP update fails, the environments are untouched. Each ops host also keeps its own platform runner and a clone of the configuration, so any environment can still be updated or rolled back from its own bastion.

**What this costs.** It is the most expensive part of the design: four sets of machines, each with its own ops host. Every size is a setting and the counts in decision 12 are defaults. The cheapest honest shape is the DSOP and dev together on combined roles. I have measured nothing here.

**What stays identical in every profile:** the modules, the Core set and its app definitions (the forge aside, and SAM with its workspaces, which run in the DSOP only), the Gateway and DNS design, the configuration schema and the commands.

**Logical HA, said plainly.** A3 shows scheduling across nodes, replica placement, how etcd behaves when one logical node stops, and the steps of a rolling upgrade. It cannot show what happens when a disk, a host, power or a network link fails, because all three nodes share them. `jdub status` and every screen that lists nodes print 'logical HA: one machine' for A3.

| Question | Answer |
| --- | --- |
| Recommended | Profiles as values: one profile file each, the same modules everywhere. A1 by default, A3 opt-in and labelled logical. At production level, four clusters: the DSOP and the environments B, C and D, each in its own segment. |
| Alternatives considered | Three logical nodes always on in A. A separate local-only design (docker compose or a single binary). Real VMs for every test. For production level: one cluster that holds both the factory and the apps (cheaper, but a failed pipeline or a hostile build then shares a cluster with production), and a forge in every environment (four forges to run, scan and keep in step). |
| For | What works on the laptop works in production for the right reasons, because the same modules run in both. A1 leaves RAM for SAM. A3 still exercises scheduling, quorum and rolling upgrades when you want them. The factory can be rebuilt without touching production, and a broken or hostile build never runs next to it. |
| Against | A3 proves little about real failures. Three RKE2 nodes at the documented 4 GB minimum do not fit a 12 GB WSL budget, so A3 may mean k3s. Four clusters cost four sets of machines and four ops hosts, and every crossing between them is a rule to keep right. |
| Cost and resources | A needs no machine beyond the laptop. B needs 5 plus the ops host, C 6 plus its own ops host, D 6 or more plus its ops host. The DSOP is a fourth set of machines at production sizes, with its own ops host. Three machines that are both control plane and worker is a documented small-HA option (decision 12). |
| Operations and upkeep | A is created and destroyed freely. The DSOP and B to D change only through pipelines. Each cluster's values live in `live/` under its own folder, so changing one never edits another. |

## Decision 3: Docker, Podman, Kubernetes, cloud VMs and on-premises machines

**Recommendation: one `nodes` interface with three adapters, and a cluster module that installs the distribution on whatever machines an adapter returns.** An adapter's only job is to produce machines: a name, a role, an address, a way to run commands, and disks. Everything else is the same on every target. An adapter also makes one private network for each cluster, which is the segment of decision 2, and applies the openings that `live/segments.yaml` lists between them.

| Target | Adapter | What JDUB provisions | Provider-specific part | Limits |
| --- | --- | --- | --- | --- |
| Local Docker | `nodes-container` (CaiN) | Privileged node containers, a network, volumes, and the ops host containers (registry, backup store) | None | Needs cgroup v2. RKE2 inside a container is unproven (RKE2 expects systemd); M1 tests it. |
| Local Podman | `nodes-container` | The same | None | kind documents only rootless Podman, as experimental, with limits on ports below 1024 and on block storage. Podman is supported only after M1 passes on it. |
| Local virtual machines (Multipass, Lima, WSL2, Hyper-V) | `nodes-ssh` | Nothing: you supply machines | None | Heavier than containers and closest to production. |
| An existing Kubernetes cluster (kind, k3d, Docker Desktop) | Adopt mode | Layer 4 and above only | None | Cluster state and node upgrades are not JDUB's; the cluster must meet the conformance list in the architecture section. |
| AWS EC2 | `nodes-aws` | Instances, disks, security groups, and one VPC for each cluster with the openings of decision 2 as rules. No NAT or internet gateway is needed, because nothing reaches out | The OpenTofu AWS plugin, and how the node image is imported as an AMI | No EKS, RDS, ALB, Route 53, NAT gateway or cloud DNS or storage services |
| Other cloud VMs | `nodes-ssh`, or one new module per provider | The same as AWS where a module exists | That provider's plugin and image import | One module each, nothing above changes |
| On-premises VMs or physical servers | `nodes-ssh` | Nothing: you supply machines, installed from the node image | None | Physical machines need disks for Longhorn and a time source |

**The provider-specific dependencies that cannot be avoided**, which the documentation lists per adapter: the provider's compute API used to create machines; how a node image gets into that provider; private network and firewall primitives; block disks attached as plain disks; the format of the machine's first-boot data; and the operator's machine being able to reach the provider's API. Nothing else is allowed to depend on a provider.

**CaiN: containers as an infrastructure node.** On a laptop, and wherever a throwaway cluster is wanted, JDUB's machines are containers. I call that CaiN. A node in Kubernetes is only a machine that runs the node software, so the machine can be a container, provided the container gets what a machine has: its own init system, the kernel features Kubernetes needs, an address, disks and a way to run commands. CaiN is the `nodes-container` adapter doing exactly that, and everything above it is unchanged, which is why a laptop cluster is the same design as production.

*Figure: CaiN · how `jdub up` turns containers into a cluster*

```mermaid
flowchart TB
  U["<b>jdub up --profile A</b>"] --> AD["<b>nodes-container adapter</b><br/>asks for N machines"]
  AD --> NET["<b>A private network</b><br/>and a volume per node"]
  NET --> N1["<b>Node container 1</b><br/>node image, systemd, privileged"]
  NET --> N2["<b>Node container 2 ...</b>"]
  NET --> OPS["<b>Ops host containers</b><br/>registry, Garage, DNS, time"]
  N1 --> CL["<b>The cluster module</b><br/>installs RKE2 from the bundle<br/>with exec in place of SSH"]
  N2 --> CL
  OPS -->|"the one mirror every node pulls from"| CL
  CL --> UP["<b>Cluster ready</b><br/>Flux takes layers 4 and 5"]
```

| Step | What happens in CaiN | How it differs from a virtual machine |
| --- | --- | --- |
| 1 | The adapter creates a private container network and, for each node, a volume for its data: etcd, containerd and Longhorn's disk | A volume stands in for a disk |
| 2 | It starts each node from the node image, which holds the same operating system and RKE2 files a VM image holds. The container is privileged, uses cgroup v2, runs systemd as its first process and has a fixed address | Nothing above notices |
| 3 | It returns the machines in the `nodes` contract: a name, a role, an address, a way to run commands and disks. The way to run commands is `exec` on the container where a VM would use SSH | Only the access path |
| 4 | The ops host containers (registry, Garage, DNS and the time source) join the same network, and the nodes pull from that registry only | The same as with VMs, where the ops host is a machine |
| 5 | The cluster module installs RKE2 from the bundle over that access path, joins the nodes and hands over to Flux | Identical |
| 6 | Stopping a node container is a node failure. `jdub down` stops them all and the volumes stay. `jdub destroy` removes the containers, and the volumes only with `--purge` | Quick and cheap to repeat |

**What CaiN is for.** A laptop. The builder, where each release candidate gets a throwaway cluster for its smoke tests, its upgrade and rollback rehearsal and SAM's app tests. The rehearsal of a release for the DSOP, on a restored copy of its backup (decision 2). And drills on one machine: stop a node, upgrade, roll back.

**What CaiN is not.** It is not a security boundary and not a production profile. A privileged container is root-equivalent on the host, and nodes share the host's kernel, so anything that needs a kernel feature (Falco's driver, WireGuard, the iSCSI modules Longhorn wants) depends on the laptop's kernel, which M1 tests. Production level uses real machines through `nodes-ssh` and `nodes-aws`.

**The risk.** RKE2 expects systemd and is not known to run inside a container. k3s is (k3d runs it that way). If M1 shows RKE2 does not run in CaiN, Profile A uses k3s in CaiN, or a virtual machine through `nodes-ssh`, and nothing above layer 1 changes.

| Question | Answer |
| --- | --- |
| Recommended | The `nodes` interface with `nodes-container`, `nodes-ssh` and `nodes-aws` first. The cluster module installs RKE2 from bundle files over the adapter's access path. Adopt mode for existing clusters. |
| Alternatives considered | Managed Kubernetes modules (ruled out by the brief). Cluster API with a management cluster (a bootstrap problem on a laptop). One full stack per provider. kind or k3d as Profile A, which locks Profile A to k3s. |
| For | A new provider is one module that returns machines, and nothing above it changes. The SSH adapter makes on-premises and most clouds work without provider code. |
| Against | We own installation over SSH: retries and idempotence. Container nodes are privileged, which is root-equivalent on the host. RKE2 and Podman as node runtimes are unproven. |
| Cost and resources | No services beyond machines and disks. A cloud environment needs no NAT, load balancer or managed Kubernetes charge, and one small ops host per environment. |
| Operations and upkeep | Provider plugin versions are pinned and mirrored in the provider bundle. Every adapter passes the same contract test in CI, using a fake adapter that returns local machines. |

## Decision 4: The Core set, and each app's own dependencies

**Recommendation: start from BB core's list, swap in a lighter app wherever one does the same job, keep the set the same in every profile, and share the platform but never the dependencies.** The platform shares only what is safe to share: entry, names, certificates, the storage and backup engines, the identity issuer and the collectors. Every Core app brings its own database, cache, volumes, secrets and settings, and is installed, upgraded, removed, backed up and restored on its own.

**What Core contains.** Four rules. Start from BB core's list. Replace one of its apps only when the replacement does the same job and is lighter or easier to run with no internet, and write the reason in the table. Keep the set the same in every profile, so what runs on a laptop is what runs in production and only the sizes change. Two things differ by profile: the forge (Gitea everywhere, with GitLab joining in the HA profiles as a PaaS app), and SAM with its workspaces, which run in the DSOP only (decision 16). At production level the DSOP holds the Core apps and the PaaS apps, and the environments hold layers 0 to 4 and the developers' apps (decision 2). The BB core column below is from the package lists I read; the JDUB column is my choice, and M5 measures each swap.

| Job | BB core | JDUB Core | Why |
| --- | --- | --- | --- |
| Entry | Istio Gateway, plus a Gateway API package | Traefik through Gateway API | Traefik ships with RKE2 1.36, speaks Gateway API and needs no mesh. It takes Istio's ingress role only. The workspace gateway of decision 5 is a different thing: a small app that sends a signed-in user to their workspace. |
| Service mesh | Istiod, Istio CNI, the ambient node proxy, and Kiali as the console | None in the base | A mesh must be run, upgraded and tested, and puts a proxy in every pod or on every node. Network policy handles isolation. What this costs is below. |
| Policy | Kyverno with its policies and reporter; Gatekeeper as an option | Kyverno with its policies and reporter | One policy engine instead of two. |
| Metrics and alerts | Prometheus and Grafana; Mimir and Thanos as add-ons | VictoriaMetrics on a single node with its alert component; Grafana from Profile B | Its documentation says it reads Prometheus formats and uses less memory; I have not checked either here. M1 compares it with Prometheus, and BB core's choice is the fallback. |
| Logs | Alloy with Loki; Elasticsearch, Kibana and Fluent Bit as an option | VictoriaLogs with Fluent Bit as the collector | Its FAQ says it is ready for production from v1.0.0, usually needs less RAM and disk than Loki, and up to 30 times less RAM than Elasticsearch. Those are the project's claims and unmeasured here. M1 compares it with Loki. |
| Tracing | Tempo | Off in the base; Tempo can be added | Nothing in Core is instrumented for traces yet. |
| Runtime security | NeuVector by default, or a licensed alternative | Falco | I expect it to be lighter than NeuVector, which is unmeasured. M1 tests whether it loads on a laptop kernel; if not, it is off in Profile A and the reason is recorded. |
| Certificates | cert-manager | cert-manager, trust-manager and the step-ca authority | cert-manager is BB core's own pick. The other two add trust distribution and a real CA (decision 6). |
| Identity | Keycloak with Authservice, as add-ons | Dex | Keycloak is heavy on a laptop, and Authservice goes with the mesh we leave out, as I understand it. Keycloak can join later (question 3). |
| Secrets | Vault and External Secrets, as add-ons | SOPS with age, and no secrets server | A secrets server is one more stateful app to run, back up and unseal. SOPS files in Git need none and work offline. |
| Backup | Velero and MinIO, as add-ons | Velero with Kopia, the CloudNativePG plugin, RKE2 snapshots and Garage | Velero is BB core's own pick. Garage replaces MinIO, whose community edition is archived. |
| Metrics API | Metrics Server, as an add-on | Metrics Server | Autoscaling and `kubectl top` need it, and it is small. |
| Forge and CI | GitLab and GitLab Runner, as add-ons | Gitea with its runner everywhere; GitLab as a PaaS app in the DSOP at production level | Gitea is the lightweight forge you asked for and launches clusters. GitLab fits where many teams share pipelines (decision 8). |
| Container registry | Harbor, as an add-on | Gitea's built-in registry for customers' images; a registry on the ops host for the platform's own | One fewer app, and the cluster never depends on an app inside it to start. |
| Scanners | Anchore Enterprise, SonarQube and Fortify, as add-ons | The free scanners from the toolbox, run as pipeline jobs, and the same ones in SAM's image for the IDE | The same tools SAM carries (decisions 13 and 16). They run in Gitea's runner, and in GitLab's runners in the HA profiles, and a team can tune them as SAM's scanning guide says (decision 16). |
| Dependency updates | Renovate | The builder and the intake (decision 9) | Renovate fetches from the internet, so it can run only on a connected builder; the intake carries its result in. |
| Repair, pipeline help and the IDE | Nothing in BB core | SAM, in the DSOP only | It fixes what breaks as code in Git, helps in the pipelines and is the dev team's IDE (decision 16). In a local build, the SAM each person already runs does this from outside the cluster. |
| Site ledger for a poor link | Nothing in BB core | CouchDB on each ops host, and as an optional app bundle | A small replicated database that tells each end what the other lacks (decision 17). It is Apache-2.0 and needs no licence. |

**What differs between profiles.** Sizes, the forge, and SAM with its workspaces, nothing else. The sizes are values in the profile file: replicas, memory, retention and disks. The forge is Gitea everywhere, because it launches clusters and holds the platform's repositories. GitLab joins in the DSOP at production level, where teams want merge requests, runners and the scanning pipelines at scale. SAM and the workspaces are installed in the DSOP only. In a local build people use the SAM they already run (decision 16).

**Profile A's light preset.** One replica of everything; metrics and logs kept for 3 days; no Grafana, because the stores' own web pages answer one person's questions; Falco off when the kernel cannot load it; local-path storage in A1; one runner. It changes values only, so the same apps and charts run. Every figure here is a setting I chose, not a measurement.

**What leaving the mesh costs.** There is no automatic mutual TLS between pods, no mesh-level authorization policy and no service graph, and any BB core chart that expects Istio objects needs a wrapper without them. Mutual TLS between two pods is therefore opt-in per app (cert-manager issues the certificates), and every app namespace has default-deny network policy. Traffic between nodes can also be encrypted without a mesh: RKE2's network-options page describes a WireGuard setting for its default plugin (Canal) and for Cilium. That protects the link between nodes, not each pod's identity, and I have not tested it; it is a setting to decide in M1, because RKE2 says to choose the plugin before the first start. If a customer needs a mesh, Istio's ambient mode is the first add-on I would test, because it removes the per-pod proxies. I have not tested it.

**Shared and per-app, piece by piece**

| Piece | Shared or per app | How |
| --- | --- | --- |
| Gateway and routes | Shared Gateway, one route per app | The app owns its route and hostname |
| DNS | Shared | One wildcard zone, so a new app needs no DNS change |
| Certificates | Shared authority, per-app certificates | The library chart requests one per hostname, and cert-manager renews it |
| Network plugin and rules | Shared mechanism, per-app policies | Default deny in every app namespace, with only the needed openings |
| Storage system (Longhorn) | Shared system, per-app volumes | Each app sizes and names its own volumes |
| Backup engines (Velero with Kopia, the CloudNativePG plugin) | Shared engine, per-app schedule, retention and restore test | Declared in the app's own file |
| Identity | Shared issuer (Dex), per-app client | One OIDC client per app |
| Metrics and logs | Shared stores and collectors, per-app scrape rules, alerts and retention | The library chart adds the scrape and alert objects |
| Policy and runtime security | Shared engines, per-app exceptions | An app asks for an exception in its own file, with a reason and an end date |
| PostgreSQL | Per app | One CloudNativePG cluster in the app's namespace: the operator is shared, the databases are not |
| Cache | Per app | Valkey or Redis, chosen per app by what it supports and by licence |
| Secrets | Per app | Encrypted in Git with SOPS and decrypted into that namespace only |
| Object storage for app data | Per app | The app's own small instance or volume-backed storage, decided per app |

**What a Core app is.** One folder, `core/apps/NAME/`, holding an `app.yaml` descriptor, a wrapper chart over the upstream chart, values per profile, tests and a documentation page. A Helm library chart (`jdub-app-lib`) renders the standard parts from the descriptor, so an app's folder holds only what is different about it. The standard parts are the namespace, default-deny network policies, the route, its certificate, a resource quota, a disruption budget, metrics, backup schedules and labels. The values below are illustrative.

```yaml
schemaVersion: 1
name: gitea
requires: {platform: '1.x'}
hostnames: [git]
dependencies:
  postgres: {instances: {A: 1, B: 2, C: 3, D: 3}, size: 10Gi}
  cache: {kind: valkey, instances: {A: 1, B: 1, C: 1, D: 1}}
storage: {data: {size: 20Gi}}
resources: {A: {memory: 512Mi}, D: {memory: 2Gi}}
backup: {volumes: [data], databases: [postgres], schedule: '0 2 * * *', retention: 14d}
upgrade: {strategy: rolling}
tests: {smoke: tests/smoke.sh, restore: tests/restore.sh}
```

The commands are `jdub app install NAME`, `jdub app upgrade NAME`, `jdub app remove NAME` (keeping data unless told otherwise), `jdub app backup NAME` and `jdub app restore NAME`. No app needs another app installed. Where one app knows another's address (SAM uses Gitea), that is configuration, not install order, and the framework refuses to remove an app that another app's configuration still names.

**ABLE: App Bundle, Lifecycle and Evidence.** Three things make an app part of JDUB, and ABLE is the name for having all three. I picked it because it says what an app must be: able to install, upgrade, roll back, back up, restore, remove and prove it did. It pairs with CaiN: CaiN says what a machine is in JDUB, and ABLE says what an app is.

| Part | What it holds | Where it lives | Who checks it |
| --- | --- | --- | --- |
| **A**pp **B**undle | The descriptor (`app.yaml`), the wrapper chart, every image by digest, the migration and restore hooks, the values per profile and the documentation page | `core/apps/NAME/`, shipped as one signed app bundle | The schema, the signature check at the intake and the air-gap lint |
| **L**ifecycle | The verbs `install`, `upgrade`, `rollback`, `remove`, `backup` and `restore`, each with a strategy (rolling, blue/green or recreate), a health gate, a smoke test and a restore test | `jdub app` commands, the hooks and `tests/` | The app lifecycle suite of decision 14: install, upgrade from the previous release, roll back, remove, back up and restore |
| **E**vidence | The body of evidence of the app's images (decision 13), its test results and the lifecycle's records | `boe/1`, attached to the bundle and to each deployment | The release gate and the coverage floors |

An app is ABLE when `jdub app check NAME` passes: the descriptor is valid, its images are pinned and gated, every lifecycle verb has run once in a throwaway namespace, and its evidence meets the floors. A Core app must be ABLE to ship. A customer's app can be ABLE too, and it uses the same descriptor, so an app moves from a developer's workspace to Core with no rewrite. `jdub test run --project PATH` (decision 10) runs the first part of the check on a project: the pods come up and the smoke test passes. `jdub app check` runs all of it. The result names the part that failed and the pod's reason.

| Question | Answer |
| --- | --- |
| Recommended | A Core set that starts from BB core's list with the lighter swaps above, the same in every profile; a shared platform and per-app dependencies, as in the tables. Each app folder is complete on its own. |
| Alternatives considered | BB core whole, mesh included: the most complete and the heaviest. One shared PostgreSQL and cache for all apps: the cheapest, but the brief rules it out and one upgrade or failure would touch every app. SQLite inside an app that supports it: useful for a tiny Profile A, but different from production. A database operator per app: too heavy. |
| For | Independent upgrade, backup, restore and removal. A database problem stays inside one app. An app's definition can be copied to another JDUB unchanged. A laptop carries fewer processes than BB core's default and the same set that production runs. |
| Against | More processes, because each app carries a database and a cache. More backups to schedule and more upgrades to track. Every swap away from BB core is something we test and maintain ourselves, and a base with no mesh gives up automatic mutual TLS. |
| Cost and resources | One PostgreSQL pod per app per replica. I have no measured figure yet: M1 records the platform's idle memory, and M5 records each app's and compares the swaps with BB core's own choices. The results are published as a table. Profile A runs a single database instance per app. |
| Operations and upkeep | One backup and restore definition per app. The framework restores into a scratch namespace and runs the app's own restore test, so every app proves its own backup. |

## Decision 5: User workspaces, isolation and persistence

**Scope.** Workspaces exist in the DSOP only (decision 16). The environments carry none, and in a local build there are none: each person uses the SAM they already run, with its own persistence, and JDUB reaches it through the three surfaces (decision 10). Everything below is about the DSOP's workspaces, which are the dev team's IDE.

**Recommendation: one `Workspace` resource per user, turned by a small JDUB controller into a namespace of its own.** The namespace (`ws-` plus a short hash of the user's identity) holds two persistent volumes (`state` for settings and history, `data` for files), one pod, default-deny network rules open only to the gateway, cluster DNS and the services the workspace needs, a resource quota, and a service account with no cluster rights. The workspace gateway signs the user in with OIDC, finds or creates their workspace, starts it if it is stopped, and routes the session to it. The gateway is not a mesh and does not take Istio's place: it only signs users in and sends each session to its own workspace, behind the same Gateway that serves every other app.

**Isolation options compared**

| Option | Security | Resources | Scale | Simplicity |
| --- | --- | --- | --- | --- |
| One pod per user in a shared namespace | Weakest: quotas, network rules and access rights are per namespace, so users cannot differ | Lowest overhead | Fine | Simplest at first, hard to retrofit |
| **One namespace per user (recommended)** | Per-user quota, network rules, rights and deletion; shared kernel | Low: a namespace costs objects, not memory | The limit to test is object count at your user count | Needs a controller |
| A virtual cluster or VM per user | Strongest | Highest: a control plane or VM per user | Poor on small hardware | Heaviest |
| A sandbox runtime (gVisor or Kata) added to the namespace model | Strongest short of a VM for untrusted code, which matters because SAM runs commands a model wrote | Extra cost per pod, unmeasured | Same | Needs nodes with that runtime; unverified here |

**Lifecycle.** A workspace is Running, then Stopped after an idle timeout (the pod goes, both volumes stay, so only disk is used), then Archived (exported to the backup store, volumes released), and finally Deleted after a retention period. A stopped workspace starts again on the user's next request.

**What survives what**

| Event | Files and settings | Running processes | Notes |
| --- | --- | --- | --- |
| Browser closed, new browser or device | Kept | Kept while the pod runs | State lives in the volumes, never in the browser |
| App or container restart | Kept | Lost |  |
| Pod rescheduled after a drain | Kept | Lost | The volume re-attaches elsewhere; a replica on another node serves it |
| Node failure | Kept, because the volume is replicated | Lost | Kubernetes by default waits 300 seconds before evicting from an unreachable node (a default I have not rechecked; I have not measured this setup) |
| Host reboot | Kept | Lost | The nodes restart with the machine |
| Platform upgrade | Kept | Lost | Nodes are drained one at a time, idle workspaces first |
| Disk loss | Kept if the volume is replicated; otherwise restored from backup | Lost |  |

A workspace is one pod, so there is no live migration. That is the honest limit of zero downtime for per-user workloads.

**Backup, export and migration.** Each workspace is backed up on a schedule from its policy (Velero with Kopia on the two volumes). `jdub workspace export USER` writes one archive: `workspace.yaml` (schema version, owner username and email, image and its version, quotas), `state/`, `data/` and checksums. `jdub workspace import FILE` creates the workspace for a named owner and restores both volumes. The same format moves a user between two JDUBs that have workspaces, for example from one DSOP to another. A person's local SAM folder could seed a workspace the same way; I have not checked what SAM can export, so that is for M6. Identities can differ between two JDUBs (another directory, or Keycloak added later), so import maps the owner by username or email, not by the identity provider's internal id. The program inside the workspace (SAM) migrates its own state on first start after taking a snapshot, as in your earlier storage answer.

**On agent-sandbox.** `kubernetes-sigs/agent-sandbox` (Apache-2.0; its install examples pin v1.0.2 and use API `v1beta1`) defines a `Sandbox` resource for 'a single, stateful pod with a stable identity and persistent storage', plus templates and warm pools, and leaves isolation to runtimes such as gVisor and Kata. It is close to what the controller does. In M6 I compare it with our own controller and adopt it if it covers stop and start, volumes and export hooks and can be bundled and pinned. Deep hibernation and resume on connection appear on its page only as goals, so I do not count on them.

| Question | Answer |
| --- | --- |
| Recommended | A `Workspace` resource and controller giving one namespace per user, two volumes, default-deny network rules, a quota and an idle timeout, behind an OIDC-protected gateway. |
| Alternatives considered | The four options above. A Helm release per user created through Git (pure GitOps, but slow and noisy for many users). Adopting agent-sandbox instead of writing the controller. |
| For | The same objects locally and hosted. Per-user quotas, network rules and deletion. No assumption that data lives in a container. |
| Against | A controller to write and maintain, unless agent-sandbox fits. Processes do not survive rescheduling. A shared kernel unless a sandbox runtime is added. Singletons cannot be zero-downtime. |
| Cost and resources | An idle workspace costs only its disk; a running one costs its requests. Whether SAM's language model runs once per deployment or once per workspace is SAM's choice; per workspace it would dominate memory, so I assume one shared model service. M6 measures this. |
| Operations and upkeep | A per-user backup schedule from the workspace policy, export and import commands, idle timeout and quota edits on the `Workspace`, and a mapping step on import. Two users must never reach each other's namespace, volume or network, and M6 has negative tests for that. |

## Decision 6: DNS, entry and certificates with no internet

**Recommendation: Gateway API for entry; JDUB's own DNS, with a wildcard zone, on every worker and on the ops host; and a real two-level private CA (step-ca) behind cert-manager that renews certificates by itself and waits for a person on the risky ones. No certificate is ever self-signed, and nothing here needs the public internet, locally or in production.**

**Names**

| Profile | How a browser finds JDUB | Notes |
| --- | --- | --- |
| A | `*.jdub.localhost` resolves to the laptop itself | RFC 6761 reserves `.localhost` for loopback and many resolvers send its subdomains to 127.0.0.1. I could not verify the details for your browsers and operating system, so `jdub up` checks and offers to write a hosts-file entry if needed. |
| B to D, and the DSOP | One zone for each cluster (its `domain` setting; for example `dsop.corp.example` for the DSOP and `dev.corp.example`, `staging.corp.example` and `corp.example` for the environments), each served by CoreDNS on that cluster's workers and on its ops host, with a wildcard record listing the workers that are Ready and fixed names for the ops host's services | Your DNS forwards each zone to that cluster's servers, or clients use them directly. A new app needs no DNS change, because the wildcard already covers its name, and no cloud DNS service is involved. Every worker is both a name server and a Gateway, so the entry point has no single machine. |

Each app gets one name from the wildcard of the cluster it runs in: `git.DOMAIN`, `id.DOMAIN` and `sam.DOMAIN` in the DSOP's zone, and `NAME.DOMAIN` in the zone of the environment where a developer's app runs. Installing an app never edits DNS, and a customer's own app deployed through the pipeline gets its name the same way. Users do not get names, because the workspace gateway routes a session to its workspace. The registry and the backup store on the ops host get names in the same zone.

**Entry, and what it does not replace.** The Gateway (Traefik first) listens on every worker, and all workers are listed in the zone. Browsers try the other addresses when one does not answer, and the zone generator drops a worker that is not Ready. Where the network allows it, a virtual address (kube-vip or MetalLB) can sit in front instead. The API server address works the same way: a name with the control-plane addresses behind it. This takes over Istio's ingress gateway and nothing else. Istio's mesh functions are not replaced (decision 4), and the workspace gateway has nothing to do with either: it is the small app that sends a signed-in user to their workspace (decision 5).

**HTTPS: one chain, three issuers.** Every certificate JDUB serves comes from one chain: an offline root, an online intermediate, and the certificates that apps present. No server presents a certificate that signed itself. The only self-signed object is the root, which is a trust anchor by definition (every root, DoD's included, signs itself); it is handed out as a trust anchor and never served from a port. The issuer setting chooses where the root and intermediate come from.

| Issuer | What it is | Use it for |
| --- | --- | --- |
| `jdub-ca` (default) | A root made by `jdub pki init` and kept on the ops host, offline and never in the cluster, and an online intermediate run by step-ca inside the cluster. cert-manager asks step-ca for certificates over ACME | Every profile when you have no CA of your own |
| `external-ca` | An intermediate certificate issued to JDUB by your organisation's CA (a chain to a DoD root only if your PKI office can issue one), run by step-ca in the same way | Production in an organisation with its own PKI |
| `provided` | Certificates you supply for each hostname | Anything else, such as server certificates that your PKI office or an approved external authority issues for you |

There is no public certificate authority in the list, because nothing air-gapped can reach one. Browsers and operating systems must trust the root: `jdub pki export-root` writes it with instructions per system. The clock matters, so a time source is part of every environment.

**One root, an intermediate for each cluster.** With four clusters there is still one root. It is made once, kept offline on the DSOP's ops host and used only to sign intermediates. Each cluster runs its own step-ca with an intermediate of its own, so no cluster holds a key that can issue for another, and a breach of one intermediate is revoked and replaced without touching the rest. trust-manager gives every cluster the same root, so a browser that trusts the root trusts all four, and a call that crosses an opening of decision 2 is checked against it. I have run none of this.

**A DoD CA, said plainly.** You asked for our own DoD CA if possible. I looked for a way and found none. The DoD PKI FAQ I read calls the DoD root the trust anchor for DoD PKI subscribers and does not say that anyone else may run a CA under it. The one page I could read about DoD-trusted certificates for outsiders, IdenTrust's description of the External Certification Authority program, describes certificates for individuals affiliated with an organisation that deals with DoD. The cyber.mil pages on external PKIs would not load for me. So JDUB does not claim a DoD CA, and no tool could create one. It gives two honest routes: `jdub-ca`, built to the TLS settings below, and `external-ca`, where your PKI office or an approved authority issues JDUB an intermediate and everything chains to a root your systems already trust. Whether a program can obtain such an intermediate, and on what terms, I could not find out; that is question 8.

**Rotation, by class.** Each class of certificate has a lifetime and a rotation mode. Both are settings, and the values below are ones I chose, not a standard I checked. `auto` means cert-manager or the platform renews it with no one involved. `suggest` means JDUB prepares the renewal, tests it, and waits for a person to approve. `manual` means JDUB reminds a person and writes out the steps.

| Class | Lifetime | Mode | What happens |
| --- | --- | --- | --- |
| Server certificates for apps and ops-host services | 90 days, renewed after 60 | `auto` | cert-manager renews it from step-ca. A pipeline test shortens the lifetime to prove a renewal happens. |
| step-ca's intermediate | 3 years | `suggest` | Six months before expiry JDUB makes a new key and request, tests the swap on a scratch cluster, and asks for approval. With `external-ca` the request goes to your PKI office. |
| The root | 10 years | `manual` | JDUB reminds at one year, six months and 30 days, and writes out the ceremony. Moving a root means redistributing trust, so a person does it. |
| RKE2's own cluster certificates | 365 days | `auto` in A to C; `suggest` in D | RKE2 renews certificates within 120 days of expiry whenever it starts. JDUB schedules the rolling restart that does it and lists each certificate's days left with `jdub pki status`. |
| RKE2's own CAs | 10 years | `manual` | RKE2 does not renew them. `rke2 certificate rotate-ca` exists, and a person runs it. |
| Signing keys (image signing, the age key) | 1 year | `manual` | JDUB reminds, and checks that the new key verifies the old bundles. |

The RKE2 rows rest on its certificate page, which I read: certificates valid for 365 days, renewed within 120 days of expiry at start, CAs valid for 10 years and not renewed automatically.

**How `suggest` waits.** cert-manager's signers sign only requests that carry an Approved condition, and its built-in approver can be switched off (`disableAutoApproval`, cert-manager 1.15 and later). JDUB switches it off and runs a small approver of its own. It approves requests for `auto` classes at once and leaves `suggest` requests waiting until a person runs `jdub pki approve`, which needs the Kubernetes permission to approve that signer. I read cert-manager's approval documentation but have not run any of this. M3 tests that a `suggest` request waits and an `auto` one does not.

**Apps get certificates without asking.** An app lists its hostnames in its descriptor. The library chart creates the certificate request, cert-manager gets it signed by step-ca, and the Gateway serves it. trust-manager copies the CA bundle into every app namespace, so one app can call another over HTTPS and trust it. The ops host's registry and backup store get theirs from the same step-ca through an ACME client. SAM works the same way: as a workspace it receives the bundle, and on a laptop outside the cluster it takes the root from `jdub pki export-root`, which writes the root and chain with instructions for each operating system and browser.

**TLS settings, as design intent.** NIST SP 800-52 Rev. 2, which I read only as far as its abstract, says government TLS servers and clients must support TLS 1.2 with FIPS-based cipher suites and TLS 1.3 from 1 January 2024. JDUB's Gateway and apps therefore accept TLS 1.2 and 1.3 only, with approved suites, and the CA uses ECDSA P-384 or RSA 3072 keys with SHA-384. The key choice is mine from general key-size guidance and is unchecked. A laptop left off for longer than a certificate's life renews on start and may show one warning. Nothing here is accredited, and nothing here certifies anything.

| Question | Answer |
| --- | --- |
| Recommended | Gateway API with Traefik first; JDUB's DNS with a wildcard zone on every worker and on the ops host; a real two-level CA through step-ca, cert-manager and trust-manager, with rotation by class; trust exported by `jdub pki`. |
| Alternatives considered | Envoy Gateway, NGINX Gateway Fabric, Istio or Cilium as the Gateway implementation (all listed as conformant on the Gateway API site). Ingress objects (legacy). A load-balancer pair or a virtual address in front. cert-manager's own CA issuer with no step-ca: lighter, but nothing outside the cluster could get a certificate over ACME. A public ACME certificate (unavailable offline). A DNS record per app, or a cloud DNS service. |
| For | Gateway API is the current Kubernetes API for entry traffic, and its weighted routes serve blue/green. Its split between the Gateway (platform) and the route (app) matches shared platform and per-app dependencies. No load balancer, DNS or certificate service is needed outside the cluster, and a new app needs no DNS change and no manual certificate step. RKE2 1.36 ships Traefik by default and includes its images in the core image archive. |
| Against | I have not run WebSocket traffic (SAM's browser terminal) through Traefik's Gateway API support; if it fails, Envoy Gateway or NGINX Gateway Fabric take its place. DNS failover works at connection-retry speed, not instantly, and I have not measured it. A private CA needs its root installed on every client. step-ca is one more small service, and I have not run it with cert-manager on Gateway API. |
| Cost and resources | No extra machines. The Gateway and DNS run on the workers that exist, and step-ca adds one small pod that I have not measured. |
| Operations and upkeep | The root stays offline. The intermediate renews on the `suggest` path, and `jdub pki status` shows every certificate's days left and its next action. The zone is regenerated on every `jdub apply`, and `jdub pki` redistributes the trust bundle. |

## Decision 7: Where OpenTofu and Terragrunt fit, and the repository layout

**Recommendation: OpenTofu and Terragrunt build and tear down layers 0 to 3 only (ops host, machines, the cluster itself). From layer 4 up, Git and Flux are the source of truth.** State files describe machines that exist, so they suit machines and do not suit apps that change every day. OpenTofu was at 1.12.3 (MPL-2.0) and Terragrunt at 1.1.4 when I looked.

| Job | Tool | Why |
| --- | --- | --- |
| Create machines and networks | OpenTofu `nodes-*` modules | The only provider-specific work |
| Install the distribution | OpenTofu `cluster-rke2` module, running the installer from bundle files | One path from nothing to a cluster |
| Hand over to Flux, once | OpenTofu `bootstrap-flux` module, applying manifests from the bundle | Flux then takes over layer 4 |
| Platform and Core apps | Flux with Helm, reading Git and OCI artifacts | Continuous reconciliation and drift correction |
| Validate configuration | JSON Schema, `kubeconform` and `tofu validate` | Fails before anything is applied |
| Secrets | SOPS with age | No server needed, and it works offline |
| Drift in layers 0 to 3 | A scheduled `tofu plan` that only reports | Applying stays a person's decision |

**Terragrunt** gives each unit its own state and a dependency graph (ops host, then nodes, then cluster, then bootstrap), and one `live/` layout in which only the inputs differ between profiles. A failure in one unit does not take the others with it, which is what you asked for. The four production-level clusters are four stacks with four states, so an apply in one cannot touch another (decision 2). **Air-gapped use:** providers come from a filesystem mirror in the provider bundle, modules are referenced by local path, and state lives on the ops host. OpenTofu and Terragrunt document those settings upstream; I have not run them offline, so M1 proves it. Which state backend the ops host uses (an S3 bucket on Garage, or a file) is decided in M7 after testing locking.

**Profile A uses the same modules.** `nodes-container` uses the Docker plugin. If that plugin cannot drive Podman, the container adapter calls a small script behind the same output contract. Either way the cluster module above it is unchanged.

**Repository layout**

```text
jdub/
  README.md        three commands to a running local JDUB
  jdub             one entry point; runs the pinned toolbox image
  docs/            user guide (beginner first) and docs/dev (design records)
  schemas/         JSON Schemas: jdub, profile, app and workspace
  modules/         OpenTofu: state, nodes-container, nodes-ssh, nodes-aws, cluster-rke2, bootstrap-flux
  live/            Terragrunt, one folder per cluster (A, DSOP, B, C, D), plus segments.yaml and sync.yaml between them
  platform/        layer 4, reconciled by Flux: gateway, dns, certificates, storage, backup, identity, monitoring
  core/apps/NAME/  one folder per Core app: app.yaml, chart, values per profile, tests, docs
  lib/             jdub-app-lib, the Helm library chart
  workspaces/      Workspace resource, controller, gateway
  overlays/        the operator's own changes beside what JDUB ships (decision 15)
  pipelines/       shared/ (SAM's pipeline, pinned), definition.yaml, generated forge files, jobs/ with the logic
  bundles/         bundle tool and the lock file (versions and digests)
  tests/           unit, contract, air-gap and drill tests
  examples/        a complete configuration for each profile
```

`jdub` is a single wrapper, like SAM's `sam`: its only prerequisite is a container runtime (or SSH access to machines at production level). It loads its toolbox image (OpenTofu, Terragrunt, Helm, kubectl, Flux, kubeconform, cosign, skopeo, oras, Kopia) from the seed archive when missing, so nothing else is installed on the host.

| Question | Answer |
| --- | --- |
| Recommended | OpenTofu and Terragrunt for layers 0 to 3 in every profile, Flux and Helm above that, SOPS with age for secrets, and one repository with the layout above. |
| Alternatives considered | Plain OpenTofu with a folder and a variables file per profile (simpler for a beginner, but no dependency graph or per-unit state). Terraform (its licence moved to a source-available one in 2023, which cuts against independence). Ansible for node setup. Pulumi. Cluster API. |
| For | Per-unit state and a dependency graph. Profiles differ only by inputs. Every tool is a standard, replaceable one. |
| Against | Terragrunt is one more tool to learn. The Docker plugin with Podman is unverified. Offline plugin mirroring must be proven. |
| Cost and resources | No runtime cost: the tools run in the toolbox container on demand. |
| Operations and upkeep | Plugin and tool versions are pinned in the lock file and bundled. `tofu plan` runs on a schedule to report drift. Modules have contract tests and a fake adapter. |

## Decision 8: One pipeline definition for GitHub, Gitea and GitLab

**Recommendation: define the pipeline once, generate the three forge files from it, and put all logic in scripts that every forge calls.** SAM already works this way: one definition, three generated files, every job running one command, and a test that fails when a generated file drifts. JDUB uses SAM's pipeline itself for everything it releases, as a pinned copy that a test checks, and adds its own jobs beside it (decision 15). SAM's version has been tested with stand-in programs only, and its first real run on a forge is still yours.

| Part | Where it lives | Same on all three? |
| --- | --- | --- |
| Stages, jobs, order, triggers, per-profile gates | `pipelines/shared/` (SAM's pipeline, pinned) and `pipelines/definition.yaml` (JDUB's own jobs and gates) | The pinned copy is never edited by hand; `definition.yaml` is the place to edit |
| What a job does | `pipelines/jobs/NAME.sh`, run as `jdub ci job NAME` | Identical |
| Forge files | `.github/workflows/`, `.gitea/workflows/` and `.gitlab-ci.yml`, all generated | Differ only in syntax |
| Tools a job needs | One toolbox image in the local registry | Identical |
| Approvals | A signed approval tag checked by the `gate` job | Identical, because the forges differ here |
| A customer's own app pipeline | `pipelines/templates/NAME/`, copied into the customer's repository in Gitea | The same files; exported to GitLab or GitHub on request |

Every generated job does the same four things: fetch the repository with plain `git` (no checkout action), run in the toolbox image, call `jdub ci job NAME`, and keep the log. No third-party action is used. Anyone with no forge at all can run `jdub ci job validate` by hand.

**Why approvals are a signed tag.** Gitea ignores the `environment` key of a job, so a GitHub-style approval environment does not carry over. A signed tag that the `gate` job verifies works the same on all three forges and leaves an audit trail in Git.

**Air-gapped limits that shape the files.** By default Gitea's runner downloads each `uses:` action from github.com, so JDUB's files contain none. If one is ever needed, Gitea can fetch actions from itself (`self:`) or take mirrored ones. Actions that download tools at run time (such as `setup-go`) cannot work offline, so the toolbox image carries everything. Gitea's runner also has `builtin:` actions that need no download; I test them in M2.

**Two kinds of runner.** A platform runner lives on each ops host, outside the cluster it operates, with the toolbox, SSH access to nodes and the right to apply. Tenant runners live in the DSOP, are low-trust, and build and test users' own projects (SAM's demo pipeline); no runner runs inside dev, staging or prod. They never share credentials.

**Pipelines for customers' own apps.** The same definition format serves a customer's repository. JDUB ships templates in `pipelines/templates/` for build and test, scan, build the image, deploy to a test namespace and release. They are written once and exported to a Gitea file, a GitLab file and a GitHub file like every other pipeline. In a local install a template is seeded into the customer's repository in Gitea, so an app pushed there is scanned, tested and built into an image with no setup. Gitea is where JDUB always offers its deployment pipeline: it launches clusters, the HA ones included. In the HA profiles GitLab joins as a PaaS app with the same scanning pipelines preseeded, so a team that moves to GitLab keeps the same jobs. The free scanners from the toolbox run in Gitea's runner and in GitLab's.

**Templates you can edit, by hand or through SAM.** A template is plain files, copied into the repository and not linked back to JDUB. JDUB records the template's version and the hash of every file it seeded in `.jdub/template.json`. From then on the repository's own copy is what runs, whoever starts it: `jdub ci job NAME` and SAM's `./ci/run.sh job NAME` read the same definition, so an edit made by hand, by SAM or in the forge's editor takes effect on the next run. JDUB never overwrites a file whose hash has changed. A newer template arrives as a branch in the customer's repository, merged three ways against the version it was seeded from, and the customer merges it or not. `jdub ci export --check` says when a generated forge file no longer matches the definition, and `jdub ci adopt` reads a hand edit back into the definition where it fits the common subset and says what it cannot. The definition schema shared with SAM is agreed in M2. Today only SAM's exporter exists, tested with stand-in programs.

| Profile | Triggered by | Jobs | Gate |
| --- | --- | --- | --- |
| A | You, locally or on the Gitea runner | validate, up, smoke | None |
| B | A merge to `main` | validate, plan, apply, smoke | Automatic |
| C | A merge to `staging` | validate, plan, apply, smoke, upgrade rehearsal; a weekly restore drill | Signed approval tag |
| D | A `release/` tag | validate, plan, backup check, apply, smoke | Signed approval tag, in a change window |

At production level these jobs run in the DSOP, which hands each result to the target environment's intake over the `promote` opening of decision 2. The target's own ops host verifies it and applies it, so no environment has to reach the DSOP to be updated.

Three tests guard it: a fresh export must equal the committed files (drift fails the build), a lint fails on any `uses:` that is not allowed, and every job runs once inside the air-gap test.

| Question | Answer |
| --- | --- |
| Recommended | One definition, three generated forge files, all logic in `jdub ci job`, approvals by signed tag, no third-party actions, and a platform runner plus tenant runners. |
| Alternatives considered | Three hand-written pipelines (three places to fix). One forge only (the brief wants three). A pipeline engine such as Tekton or Dagger (one more thing to bundle and run). Makefile-driven jobs, which is a fine variant: `jdub ci job` is a thin dispatcher of that kind. |
| For | Changing a job changes it everywhere. A forge's outage or licence change costs one generated file. It works offline and by hand. |
| Against | A generator to maintain. Forge-specific features (environments, caching, matrix details) are used only through the common subset. |
| Cost and resources | Runners are small. The platform runner shares the ops host, and tenant runners are sized per profile. |
| Operations and upkeep | The generator and the drift and lint tests run on every change. A new forge is one new generator. |

## Decision 9: Updates, backups, recovery and moving between environments

**Recommendation: everything that can update itself does, from signed bundles, one component at a time, with a snapshot before and a health check after. Backups run on their own to two places and are proven by restore drills. Moving to another provider or another laptop is an export, an import and a name switch.** A person is asked only where a mistake could lose data or trust: approvals in production, new Kubernetes minors, the root key, and carrying bundles into a closed network. All of it was designed in from the first milestone, not added later.

**What updates itself**

| What | Updated by | Default mode | Safety |
| --- | --- | --- | --- |
| Core apps and platform components | Flux, from a new lock file that arrived through the intake | `auto` for patches; `suggest` for a new minor | A snapshot first, a health gate, a way back (decision 14) |
| Container images with security fixes | The builder rebuilds and re-gates on a schedule and ships a new bundle | `auto` | The release gate and the app's smoke test |
| Scanner databases | A data bundle from the builder, versioned | `auto` | The previous data pack is kept |
| Kubernetes patch version (RKE2) | system-upgrade-controller, servers one at a time, then workers | `auto` in A to C; `suggest` in D | An etcd snapshot first |
| Kubernetes minor version | The same, from the next minor's bundle | `suggest` | Rehearsed in C; cannot be undone in place |
| Node operating system image | Replace nodes: add new, drain old, remove | `auto` in A; `suggest` elsewhere | Old nodes stay until the new ones are healthy |
| Certificates | cert-manager and `jdub pki` | By class (decision 6) | Renewal tests in the pipeline |
| Workspace image | At the workspace's next start | `auto`, after a snapshot | The previous image starts from that snapshot |
| JDUB itself (the `jdub` command, schemas and toolbox) | A new toolbox image through the intake | `auto` for patches in A to C; `suggest` for a new minor and in D | `jdub config migrate` keeps the old files in Git, and the wrapper replaces itself last |
| The DSOP's own components | Straight from the builder through its own intake, after a rehearsal on a restored copy (decision 2) | `suggest` | A snapshot first, and the rollback of decision 14 |
| A developer's app | `jdub promote APP --to ENV`, forward only, by digest and with its evidence (decision 2) | `auto` into dev; a signed approval tag into staging and prod | Promote the previous digest |

**The intake.** The target fetches nothing. New bundles arrive in one of three ways: a folder or drive on the ops host (removable media, a share or SFTP) that `jdub intake` watches, a push from the builder to the ops host's registry, or, where a link comes and goes, a sync window (decision 17) that carries the same signed files in resumable pieces. The intake checks the signature, the checksums and the version rules (not older than what is installed, and compatible with the platform's `requires`). It also checks that the bundle's evidence meets the floors of decision 13, stages the bundle, and starts the update the policy allows. Unsigned, unknown or older bundles are refused and listed in `jdub status`. A person's only routine task, in every profile, is carrying a bundle to the intake, and on a site with a link even that is done by the sync window. At production level each of the four clusters has an intake of its own, and the DSOP feeds the three environments' intakes over the `promote` opening (decision 2).

**The rules every automatic update follows.** One component at a time, in a declared order. A snapshot before and a health gate after (decision 14). A maintenance window per profile, which is a setting and is absent in A. Two updates never run at once. `jdub updates pause` stops all of them, and `jdub updates status` says what is waiting and why. A release reaches D only after it has run in C for a set time, 7 days by default, and a failure in C holds it back. The channel is a setting too: `stable` (releases that passed C's rehearsal), `candidate` (newer, for B and C) or `pinned` (nothing moves).

**What stays manual, and why.** Carrying bundles across the air gap where there is no link at all, which is physical. The root key (decision 6). Approvals in production, which are a signed tag. A new Kubernetes minor or node image in D. Credentials for a cloud account. Everything else runs on its own. Each mode is a setting, so you can tighten or loosen it, and I would not turn `suggest` into `auto` for Kubernetes minors.

**How each kind of update is applied, its downtime and its way back**

| What | How | Downtime | Rollback |
| --- | --- | --- | --- |
| A JDUB release (a lock file of versions and digests) | Load the bundles, `jdub plan`, `jdub apply` | Per component, below | The previous lock file and its bundles |
| The Kubernetes distribution | A bundle per minor; servers one at a time, then workers. Automated upgrades need `rancher/rke2-upgrade`, `rancher/system-upgrade-controller` and `rancher/kubectl` in the registry | None with 3 servers; in A1 the control plane restarts | Not in place: restore an etcd snapshot onto a rebuilt cluster of the old version |
| Platform components (Gateway, certificates, storage and so on) | A Flux release upgrade with a health check, in a declared order | None for components with 2 or more replicas | Helm rollback if nothing migrated; otherwise restore |
| A Core app | `jdub app upgrade NAME` after an automatic backup. Strategy per app: rolling, blue/green or recreate | None for a rolling app with 2 or more replicas; a short restart for a singleton | Helm rollback if no schema migration ran; otherwise restore the pre-upgrade backup |
| Blue/green | A second release beside the first and a weighted route in the Gateway | None | Move the route back |
| Node operating system | Replace the node with a new image: add, drain the old one, remove | None with enough capacity | Keep the old image until the new node is healthy |
| Configuration schema | `jdub config migrate` rewrites the files forward, and the old version stays in Git | None | `git revert` |
| A workspace image | Takes effect at the workspace's next start; the program inside migrates its own state after a snapshot | Per user, at next start | Start the previous image from the snapshot |

**Backups, automatic and in two places**

Backups run on their own. Every app declares its schedule in its own file, and the defaults are on: nightly for volumes, and continuous log archiving for databases in D. Each backup goes first to Garage on the ops host and then, automatically, to a second place you name in the configuration: a folder, a drive, another host's Garage or another site. The second copy is what lets you recover when the first host is gone, as in the AWS example below, and `jdub status` warns when it sits in the same provider as the cluster. The design is that backups are encrypted with a key held outside the backup store, and I have not checked how each backup tool handles that. `jdub status` fails a check when any app's last good backup is older than its policy. A restore drill runs by itself, restoring into a scratch namespace and running each app's own restore test: weekly in C, monthly in D, and monthly in A when the laptop is idle. A failed drill blocks the next update to D.

| What | Tool | Where it goes | How it is proven |
| --- | --- | --- | --- |
| Configuration | Git, plus a nightly `git bundle` of every repository | The backup store | A fresh clone rebuilds the same plan |
| Secrets key | The age key, copied offline by a person | Outside every JDUB system | Documented, with a yearly check that the copy decrypts |
| Cluster state | RKE2 etcd snapshots (twice a day by default, 5 kept per server, optional S3 upload) | Local disk, copied to the backup store | A restore into a scratch cluster |
| App volumes | Velero with Kopia, which works on any storage class and so moves between profiles | The backup store | A restore into a scratch namespace plus the app's own test |
| Databases | CloudNativePG with the Barman Cloud Plugin: base backups plus log archiving for point-in-time recovery | The backup store | A restore to a chosen time in a scratch namespace |
| Workspaces | The same volume backup, per user, plus `jdub workspace export` | The backup store | An import into a second JDUB |
| The backup store itself | `jdub backup export` to removable media or another site | Off the site (for an air-gapped network, another isolated site or removable media) | A listed restore from the copy |

A volume backup of a running app is crash-consistent, not application-consistent. Apps with a database are protected by the database backup; for the rest the app's file can name a hook that quiesces or dumps first. CloudNativePG's built-in Barman backup is deprecated since 1.26 in favour of the plugin, and volume snapshots are a native alternative only where the storage class supports them (local path does not). Garage's compatibility table leaves out bucket policies, ACLs and versioning, and I have not tested it with Velero, Kopia, CloudNativePG or Longhorn. M4 tests Garage first, with RustFS and SeaweedFS as candidates if it fails.

**Disaster recovery** rebuilds from three artifacts and one key: the configuration bundle, the software bundles (or the ops host registry), the latest backups, and the age key. The steps: a new ops host from the seed archive; load the bundles; `jdub up` with the saved configuration, which recreates the machines and the cluster; restore identity, then Gitea, then the other apps with `jdub app restore`; restore workspaces on first login or in bulk; run the smoke tests. Restoring an etcd snapshot onto a new host also needs the original server token, and RKE2 can restore a snapshot onto a higher minor version than made it. At production level the DSOP is restored first, because it holds identity, the forge and the pipelines, and then each environment from its own backups, while the environments that survived keep running. I promise no recovery times until M7 measures them in timed drills.

**Moving between environments.** What is portable and what is not:

| Kind | Portable? | How it moves |
| --- | --- | --- |
| Configuration | Yes | The Git repository; profile values change, structure does not |
| App state (volumes, databases, workspaces) | Yes | Backup and restore, or a workspace export; a logical dump for moves across database versions or CPU architectures |
| Secrets and the CA | Yes, if the keys move too | SOPS files travel with the repository; the age key and the CA keys travel separately, carried by a person |
| Software (the bundles) | Yes | From the builder or the ops host registry; bundles are built per CPU architecture |
| Infrastructure state (OpenTofu state) | No | It describes particular machines; you recreate it in the new place from the same configuration |
| Node images | The image, yes; the import step, no | AWS imports it as an AMI, on-premises installs it from the image; that step is provider-specific |
| Names | Kept, if you keep the `domain` | Point your DNS at the new workers; JDUB prints the change |
| Certificates | Issued again | The same CA issues them, so clients keep trusting the root |

**A move is three steps and one switch.** Create the new environment from the same configuration, restore the app state into it, check it, then switch the names. The old environment stays untouched until you switch, so a failed move costs nothing but time. At production level the clusters move one at a time, the DSOP first, because it holds identity and the pipelines (decision 2).

**The commands.** `jdub export ENV --to PATH` writes a move bundle: the configuration as a Git bundle, the release's lock file, a fresh backup of every app and workspace, and a manifest with checksums and a signature. The keys are not in it; a person carries them separately. `jdub import PATH --profile P --adapter ADAPTER` creates the environment from that bundle with the adapter you name, loads the software, restores the state, runs the smoke tests and prints the name switch. `--dry-run` shows what would move and what would not. Both commands are design only, and their exact options are settled in M7.

**AWS is down, bring it up on Azure.** This works only if four things sat somewhere AWS is not: the second copy of the backups, the configuration's Git bundle, the software bundles on the builder, and the age and CA keys. Put the second copy in another provider or on premises. Nothing here is timed.

| Step | What happens | Manual? |
| --- | --- | --- |
| 1. Gather | The second copy, the builder's bundles and your key store | A person fetches the keys |
| 2. Machines | `nodes-ssh` on VMs you create in Azure, or a `nodes-azure` module, which does not exist yet and would be about the size of `nodes-aws` (not measured) | Creating the VMs, unless the module exists |
| 3. Import | A new ops host from the seed archive, the bundles loaded, and the cluster rebuilt from the same configuration with the new adapter | No |
| 4. Restore | Identity, then Gitea, then the other apps; workspaces at first login or in bulk | No |
| 5. Check | The smoke tests, and the deployment's evidence | No |
| 6. Switch | Point your DNS forwarder, or the clients, at the new workers. The `domain` and the CA are unchanged, so URLs and trust stay as they were | One DNS change |

To make this fast, keep a warm copy: the restore drill in C or D can target the other provider, so the second environment, its images and recent data already exist, and a switch restores only the last backup and moves the names. It costs the second provider's machines while it exists, and I have not timed it.

**Your laptop changes.** Backups already go to a second place every night, so even a dead laptop is recoverable from that place and the keys. The export makes a planned move deliberate.

| Step | What happens |
| --- | --- |
| 1 | On the old laptop, `jdub export local --to` a folder or drive. It holds the repositories in Gitea and the databases. Your own SAM and its projects live outside the cluster, so they move with your own folders |
| 2 | Carry the folder and the keys to the new laptop |
| 3 | On the new laptop, start the `jdub` wrapper (it loads the toolbox from the seed archive) and run `jdub import` on that folder |
| 4 | Open the same `https://git.jdub.localhost`. The same root signs the new certificates, so the browser keeps trusting it |
| 5 | When you are satisfied, run `jdub destroy` on the old laptop |

What does not move: running processes, and anything tied to the old machine's CPU architecture. A move between Intel and Arm needs bundles built for the new one and a logical dump of the databases.

| Question | Answer |
| --- | --- |
| Recommended | Updates as signed bundles through an intake, applied by Flux and the upgrade controller one component at a time, automatic where safe and asking where not. Velero with Kopia, CloudNativePG's plugin and RKE2 snapshots to Garage, with a second copy made by itself and a backup and restore test per app. Restore drills by pipeline. Recovery by rebuild, and moves by export and import. Where a link comes and goes, the same bundles travel in resumable pieces in priority order (decision 17). |
| Alternatives considered | Longhorn's own backups alone (fast, but tied to Longhorn and to one storage class). CSI volume snapshots (not in local path). Velero alone for databases (crash-consistent only). A commercial backup product. A new cluster beside the old one for major upgrades, then a cutover: the strongest rollback, at double the machines for a while. Fully automatic updates in production with no approval, where one bad release reaches every user. |
| For | The target never fetches, so the air gap holds. Each app proves its own backup. Storage-class-independent backups move between profiles and providers. Databases recover to a point in time. A person is asked only where a mistake could lose data. |
| Against | Several backup mechanisms to understand. Garage compatibility is unproven. File-level volume backups are crash-consistent. A Kubernetes minor upgrade cannot be undone in place. Automatic updates are only as safe as the health gate, which is why a release must run in C before D. |
| Cost and resources | Storage on the ops host (or a separate backup host) sized by retention, plus the second copy. Backup jobs add I/O at their schedule. A warm copy in another provider costs its machines while it exists. |
| Operations and upkeep | Retention, schedules, windows, channels and modes are per profile and per app, all settings. Drills run by pipeline: weekly in C, monthly in D, and monthly in A when idle. Every update is rehearsed in C first. For realistic data, a person carries an export of D's latest backup to C, and C holds no credentials for D. |

## Decisions 10 and 11: How SAM works with JDUB, and who owns the configuration

**Decision 10. Recommendation: JDUB never imports SAM, and SAM never reaches into JDUB. They meet at three published surfaces.**

| Surface | What it is | Used for |
| --- | --- | --- |
| The `jdub` command | Subcommands with `--json` output, stable exit codes and a version (`jdub.dev/v1`) | Status, plan, drift, versions, apps, workspaces, apply |
| The configuration repository | YAML files with JSON Schemas, in Git | Reading and proposing changes |
| Read access to the cluster | A kubeconfig or a read-only service account | SAM's JDUB view (the k9s view that exists today) |

**Discovery.** `jdub up` writes an instance record (`~/.jdub/instances/NAME.json`: name, profile, configuration repository, kubeconfig path, contract version, bundle versions, last status). SAM lists the records. For a hosted JDUB, `jdub instance add` makes the same record from an address. With no records SAM shows 'no JDUB found' and works normally, so JDUB is never a dependency.

**What SAM may do:** inspect (status, plan, drift, versions), propose configuration changes as commits on its own branch, run `plan`, start and stop the local cluster from its button, run `jdub test run` on a project, and run `apply` or app upgrades, backups and restores after a person confirms. **What it may not do:** edit files JDUB owns, hold the secrets key, bypass Git, or run `destroy` without a person. This is the SAM on your laptop or bastion. The SAM in the DSOP follows the same rules (decision 16), and a standing policy file can stand in for a person's confirmation on named classes of fix.

**SAM's JDUB button.** The button becomes the Kubernetes helm wheel (⎈). It opens the JDUB page, which keeps its shrugging smiling face when no JDUB is found and otherwise lists the instance records. Each button on the page runs one `jdub` command through the published surface and reaches into nothing else.

| Button | Runs | What you see |
| --- | --- | --- |
| Run local cluster | `jdub up --profile A` | The nodes and the ops host start. SAM then opens the deployment pipeline in Gitea, whose address is in the instance record. If JDUB is not installed, SAM says so and shows where the guide is |
| Open pipeline | `jdub open pipeline` | The Gitea Actions page of the deployment repository |
| Stop | `jdub down` | The nodes stop cleanly and all data stays |
| Tear down | `jdub destroy` | The ordered shutdown below |

The JDUB documentation is built as its own page and kept as the second favourite in SAM's Browser, next to the first.

**Tearing down gracefully, at any size.** `jdub down` and `jdub destroy` run the same ordered steps in every profile: take a final backup of every app that has data, stop the workspaces, scale the apps down in reverse dependency order, drain the nodes one at a time, and only then remove machines, the ops host last. In A that takes seconds to minutes. At production level the order is the same over more machines. `destroy` works on one cluster at a time, and destroying the DSOP leaves the environments running. It needs a signed approval tag and the cluster's name typed back, and the ops host and its backups stay unless `--purge` is added and confirmed twice. The order is design; M1 builds it for A and M7 proves it on real machines.

**Testing an app in the background.** SAM can ask JDUB to prove that an app's pods come up, whether the app is a Helm chart, a C++ service, a Python program or anything else that runs in a container. `jdub test run --project PATH` works in a disposable namespace named `test-` plus a short hash, with its own limits, and touches no other namespace.

1. The project's Gitea pipeline, seeded from the template, builds the image, scans it and pushes it to the registry on the ops host.
2. JDUB installs the chart, or a generated one for a bare container, into the test namespace and waits for every pod to be Ready within a time limit.
3. It runs the app's smoke test, collects pod status, events and logs, and removes the namespace.
4. It prints a `--json` result: passed, or the failing pods and the reason (image pull failure, crash loop, failing probe, quota).
5. On a failure SAM reads the result, fixes the project's code in its own checkout, commits to a `sam/fix/` branch and runs again. Each push starts a new pipeline run in Gitea, so the fix is tested the way a person's change would be. SAM either repeats until the test passes, up to a limit you set, or stops after each round and offers the branch for you to review. That choice is a setting.

SAM already has a verify-and-fix loop for deployments that uses a throwaway local cluster; with JDUB present it calls `jdub test run` instead of building its own. SAM may change only the project's files, never the files JDUB owns (the ownership table in decision 11), and the test needs no more rights than a pipeline run in that repository. Nothing in this section is built. M9 builds and tests it. At production level the same test runs as a pipeline job and reaches dev through the DSOP (decision 16).

**Contract tests in both directions.** JDUB publishes recorded outputs of every command, and SAM's adapter is tested against those recordings, so SAM's tests need no JDUB. JDUB's own tests fail if an output changes shape without a version change.

| Question | Answer |
| --- | --- |
| Recommended | The three surfaces above, a version on the command contract, instance records for discovery, and recorded outputs as the contract tests. |
| Alternatives considered | SAM embedding JDUB's code (a dependency, ruled out). A JDUB daemon with an API for SAM (one more service to keep running; worth adding later as a Core app that wraps the same commands, mainly for hosted management). SAM shelling into nodes (ruled out). |
| For | Neither side can break the other silently. People and SAM do the same things the same way. SAM and JDUB are tested apart. |
| Against | A command contract takes discipline: versions and deprecation periods. Status is polled, not pushed. |
| Cost and resources | None at run time. |
| Operations and upkeep | Keep two contract versions during a transition. Contract tests run in both repositories. |

**Decision 11. Recommendation: Git is the source of truth. Flux reconciles layers 4 and 5 continuously, a person or pipeline applies layers 0 to 3 with `apply`, and a scheduled plan reports drift. Nothing is overwritten blindly.** The ops host is the bastion: a person edits the configuration there (a clone of the repository with the toolbox) or in Gitea.

| What happens | What JDUB does | Visible in |
| --- | --- | --- |
| A person commits a change | The pipeline or `jdub apply` applies it | Git history, pipeline log |
| A person edits files and does not commit | `jdub status` says the working copy differs, and `apply` refuses until it is committed or a flag says otherwise. SAM sees the dirty state and leaves those files alone | `jdub status` |
| SAM proposes a change | A commit on a `sam/` branch. A person merges it, or it merges itself for the classes of fix that the policy file allows for that target (decision 16) | The branch and its author |
| Someone changes the cluster with kubectl | Flux reverts it for objects it owns, and `jdub drift` lists what was reverted. An object can carry an override annotation with an owner and an end date; JDUB then keeps the change and reports it until the date | `jdub drift`, Flux events |
| Someone changes machines outside OpenTofu | The scheduled plan reports it, and applying is a person's decision | `jdub drift` |
| A new bundle arrives | A commit updates the lock file, then it goes as any change does | Git history |

Every change is a commit with an author (a person, or `sam`), and every apply writes a record on the ops host: who, which revision, what result. Reverting is `git revert` followed by an apply.

**Who owns which paths**

| Path | Owner | Everyone else |
| --- | --- | --- |
| `platform/`, `modules/`, `lib/`, `schemas/`, and each app's `app.yaml` and chart | JDUB; changed only by installing a newer JDUB | Read-only for operators and SAM |
| `live/` (one folder for each cluster), `core/apps/NAME/values/` and `overlays/` | Operators | SAM proposes by branch, except the guard files: `live/DSOP/sam-policy.yaml`, `live/segments.yaml`, SAM's own app folder, the signing keys the admission policy trusts, the gate's settings, the accepted-findings file and the scanners' own settings and ignore files, which it may not change (decision 16) |
| Secrets files (SOPS) | Operators | SAM never sees plaintext |
| `Workspace` objects | The controller and admins | Users change only their own settings |
| Workspace data | The user | Backed up and exported by JDUB on the user's behalf |

| Question | Answer |
| --- | --- |
| Recommended | Git as the source of truth, Flux for layers 4 and 5, apply plus a scheduled plan for layers 0 to 3, the ownership table above, and expiring overrides. |
| Alternatives considered | Argo CD instead of Flux for the platform (keep it only as an optional Core app for customer teams, as in the SAM notes). An imperative `jdub apply` with no continuous reconcile. Terraform for everything. SAM writing straight to the cluster. |
| For | One history for every change. Drift is found and shown, not hidden. A person and SAM can both edit safely. |
| Against | Flux reverting a hand edit can surprise a person; the override annotation and a clear message reduce that. Two reconcilers (Flux and OpenTofu) mean two kinds of drift to explain. |
| Cost and resources | Flux's controllers are small. A scheduled plan costs a few minutes of the platform runner. |
| Operations and upkeep | Overrides expire and show in `jdub status` until removed. A test and a pre-commit check enforce the ownership paths. |

**The local lifecycle, which was your question 6**

| Command | What it does | What survives |
| --- | --- | --- |
| `jdub up` | Creates or starts the nodes and the ops host containers, then reconciles | Everything stored |
| Machine reboot | The node containers restart with the machine | Everything stored |
| `jdub down` | Stops the nodes cleanly | All data and configuration |
| `jdub status` | Shows nodes, apps, drift and versions, and labels logical HA | Nothing changes |
| `jdub destroy` | Removes the nodes. Data stays unless you add `--purge`, which asks for confirmation | Backups, and data unless purged |

## Decision 12: The most resource-efficient architecture, from small to HA

**Recommendation: share the platform, keep the apps independent, make every size a setting, and measure on every change.** The same design grows from one laptop node to a highly available environment by changing values, not code.

**Machines per profile**

| Profile | Machines | Notes |
| --- | --- | --- |
| A1 | The laptop only | One node; the ops host runs as containers |
| A3 | The laptop only | Three logical nodes |
| B | 3 control-plane, 2 workers, 1 ops host | 6 machines |
| C | 3 control-plane, 3 workers, 1 ops host | 7 machines, smaller than D, and separate from B and D |
| D | 3 control-plane, 3 or more workers, 1 ops host | 7 or more machines |
| DSOP | 3 control-plane, 3 or more workers, 1 ops host | 7 or more machines at production sizes, separate from B, C and D |

At production level the full shape is the DSOP's 7 or more machines plus the three environments' 6, 7 and 7 or more, so 27 or more before any worker is added. With combined roles each cluster is 4 machines (three nodes and the ops host), and with the DSOP and dev sharing a cluster the smallest honest shape is three clusters and 12 machines. These are design counts and I have measured nothing.

**Where the saving comes from, largest first**

1. Combine roles where cost matters. Three machines that are both control plane and worker give real HA (when they sit on separate hosts) with three machines instead of five or six. The trade-off is that a busy workload can starve etcd, so it is a setting (`roles: combined`) that is off by default in C and D.
2. One ops host per cluster holds the registry, backup store, state, runner, keys, root CA, DNS and time source, instead of a machine per service.
3. No load-balancer machines, NAT gateways or managed services: the Gateway and DNS run on the workers.
4. No service mesh in the base, and the lighter app wherever one does the same job (decision 4).
5. Idle workspaces cost only disk. They stop after an idle timeout and start on the next request.
6. Requests and limits are sized per profile in each app's `app.yaml`, so a laptop does not carry production sizes.
7. Metrics and logs are on in every profile and kept light in A: short retention and no Grafana.
8. Node labels (`storage`, `workspaces`, `platform`) keep a busy workspace from starving the platform.
9. One app scales alone: replicas and resources are per app and per profile.

**What is shared and what never is.** Safe to share: the Gateway, DNS, the certificate issuer, the network plugin, the storage and backup engines, the identity issuer and the monitoring collector. Never shared: databases, caches, volumes and secrets (decision 4).

**The numbers I have, and the ones I do not.** I have documented minimums only. RKE2 asks for 4 GB and 2 CPUs per node (8 GB and 4 CPUs recommended). k3s asks for 2 GB for a server and 512 MB for an agent, before workloads. Longhorn recommends a dedicated SSD or NVMe disk and 10 Gbps between nodes. An article on Garage suggests three small servers for a replicated store. I have no measurement of idle memory for any JDUB component, because nothing runs yet. M1 produces the first table and M5 adds the apps. From then on a budget file in the repository sets the limit for each component and profile, and a test fails the build when one grows past it.

**A target for a small laptop, which is not a measurement.** You asked for the lightest setup that still deploys properly on a small laptop, so there is a number to measure against. Picture a 16 GB laptop that gives JDUB 8 GB. The target is that Profile A1 in its light preset, with the whole platform layer, Gitea and Dex, sits inside 6 GB at idle. SAM runs outside the cluster in a local build (decision 16), so neither its model nor a workspace counts against it. That is above RKE2's documented 4 GB minimum for one node and below its 8 GB recommendation, so the target is tight, and I chose it as a goal rather than from a measurement. If M1 shows it does not fit, the cuts come in this order: Falco off, a shorter log retention, k3s in place of RKE2, and then a smaller Core in A. I would not cut the CA, the DNS or the backups. The budget file in the repository starts from whatever M1 measures.

| Question | Answer |
| --- | --- |
| Recommended | Profiles as values, a shared platform with independent apps, combined roles as a small-HA option, one ops host, and measured budgets enforced by test. |
| Alternatives considered | Always separate roles (safer isolation, more machines). Shared databases (cheaper, ruled out). A service mesh everywhere (heavier than the need). Always-on workspaces (simpler, wasteful). |
| For | A small HA environment on three machines. A laptop that carries only what it uses. Cost grows by adding workers, not by changing the design. |
| Against | Combined roles share failure modes. Idle stop makes the first request after a pause slower. Budgets need upkeep as apps change. |
| Cost and resources | No extra machines for A, 6 for B, 7 for C, 7 or more for D, 7 or more for the DSOP, and 4 for a combined small HA (three nodes and the ops host). These are design counts; the size of each machine comes from M1 and M5. |
| Operations and upkeep | A measurement job records idle CPU and memory per component for each profile, and the budget test compares it with the file in the repository. |

## Decision 13: The release gate, one body of evidence, and calculated scan coverage

**Recommendation: every image, from any source, passes one gate on the builder before it can ship. Every DoD-grade run writes the same body of evidence, and that evidence carries a coverage number that is calculated, not claimed.** The easy way is to reuse what SAM already has (its jobs, policy files and evidence bundle) instead of designing a second gate. JDUB takes SAM's pipeline as a pinned, checked copy and gets the same free scanners from its own toolbox image, the same programs that SAM carries in its image, so it still does not depend on SAM (decisions 15 and 16). BOE here means body of evidence, my reading of your term; SAM calls it the evidence bundle.

**Where an image comes from.** The apps are the packages of the BB core set (decision 1), but the bytes need not come from Iron Bank. The default is the upstream project's own image, pinned by digest and hardened by us, so a release depends on no account.

| Source | Account needed? | What JDUB does with it | Why |
| --- | --- | --- | --- |
| Upstream image, by digest (default) | No | Verify the signature where the project publishes one, then harden, scan, mitigate, STIG-check, gather evidence and sign | A release never waits for an account or for someone else's rebuild |
| Iron Bank, chosen per image | Yes. Registry1 allows no anonymous pulls, and an automated pull needs a robot-account request. The service is free | The same gate. Its own checks are recorded, not trusted in place of ours | A better starting point when you have access |
| Chainguard, chosen per image | I did not check their terms | The same gate | The same |
| Our own code (the SAM image, the workspace image, the toolbox) | No | Built from source in the pipeline, then the same gate | The same |

The Iron Bank FAQ lists what its pipeline does to every container: vulnerability and operating-system STIG scans, a malware scan, a secrets scan, an SBOM, a signature, and a rebuild every 24 hours. It also says Iron Bank does not authorize or approve containers itself (it gives an assessment you can use for your own authorization), does not run or test them, and does no static code analysis. We run an equivalent of each check with free tools on every release, and we add the tests it leaves out.

**The path of an image.** The job names are the ones in SAM's pipeline, and JDUB's toolbox image carries the same tools.

*Figure: release gate · 7 steps on the builder, 4 kinds of run, 1 evidence layout*

```mermaid
flowchart TB
  S["<b>Where an image comes from</b> (chosen per image)<br/>Upstream image: by digest, no account<br/>Iron Bank image: needs an account<br/>Chainguard image: terms not checked<br/>Our own code: built in the pipeline"]
  G1["<b>1 Fetch</b> (the gate runs on the builder)<br/>verify signature, record source"]
  G2["<b>2 Harden</b><br/>pin, standard, strict or rebuild"]
  G3["<b>3 Scan</b><br/>CVEs, SBOM, secrets, malware, STIG"]
  G4["<b>4 Mitigate, then scan again</b><br/>fix, patch or record an exception"]
  G5["<b>5 Check the workload</b><br/>non-root, read-only, default-deny"]
  G6["<b>6 Smoke test</b><br/>the app still starts and answers"]
  G7["<b>7 Evidence, sign, bundle</b><br/>hash, sign, attach SBOM, verdict"]
  H["<b>Hardening level</b><br/>pin: change nothing<br/>standard: non-root, patched<br/>strict: also drop the shell<br/>rebuild: build from source"]
  M["<b>Mitigation ladder</b><br/>1 newer upstream image<br/>2 rebuild, patched packages<br/>3 patch from source<br/>4 exception, ends on a date<br/>5 replace or leave out"]
  R["<b>Four kinds of run write the same evidence</b><br/>SAM's release pipeline · JDUB's release gate (the one above)<br/>a customer's scan pipeline · a JDUB deployment"]
  BOE["<b>One body of evidence (boe/1)</b><br/>manifest.json · reports/ · run/ · policy/ · controls.json<br/>coverage.json · exceptions.json · SHA256SUMS"]
  S --> G1 --> G2 --> G3 --> G4 --> G5 --> G6 --> G7
  H -.-> G2
  M -.-> G4
  G7 -.->|"this gate is one of the four"| R
  R --> BOE
```

The picture shows the order and the three details that matter most; the table below gives each step's tools and what it leaves in the evidence.

| Step | What happens | Jobs and tools | Left in the BOE |
| --- | --- | --- | --- |
| 1 Fetch | Pull by digest, verify the signature where one exists, record source, digest and date | `pinned-urls`, cosign | Provenance |
| 2 Harden | Apply the recipe below to make a derived image | `hadolint` on the recipe, `image-hardening`, `image-unauthorized` | The recipe version and the level reached |
| 3 Scan | Vulnerabilities, SBOM, secrets, malware, the STIG profile | `grype`, `sbom`, `osv-scanner`, `image-secrets`, `clamav-scan`, `oscap` | One result and one raw report per job |
| 4 Mitigate | The ladder below. Scan again until the gate passes or an exception is recorded | `gate`, `issues`, `fix` | Findings, exceptions, VEX |
| 5 Check the workload | The chart that runs the image: non-root, read-only root, no extra rights, default-deny network, limits | `kube-linter`, `kubeconform`, `conftest`, `checkov` | One result per job |
| 6 Smoke test | The app still starts and answers after hardening | The app's own test | Its result |
| 7 Evidence, sign, bundle | Gather the folder, hash it, sign the image, attach the SBOM, the verdict, the provenance and the hash of the BOE | The evidence stage, cosign | The BOE |
| 8 Admit | On the target, only images signed by the bundle's key are admitted | The registry mirror and an admission policy (Kyverno; not tested offline) | The admission log |

**The hardening recipe.** Four levels, set per image in its descriptor. Hardening can break an app, so step 6 runs after it and a failure stops that image's release.

| Level | What it does | Use it for |
| --- | --- | --- |
| `pin` | Pins the digest and records where it came from; changes nothing inside | An image that breaks when touched, with the reason recorded |
| `standard` (default) | Runs as a non-root user, removes setuid and setgid bits, updates operating-system packages to the current patch level, removes files that must not ship (test keys, package caches), sets labels | Most images |
| `strict` | `standard`, plus removing the shell and the package manager where the app does not need them, and the fixes the STIG profile suggests for the base | Images with no need for a shell at run time |
| `rebuild` | Builds from source on a hardened base we choose | A component that needs a patch nobody has released |

**The mitigation ladder.** Stop at the first step that works.

1. Take a newer upstream release or digest that no longer has the finding.
2. Rebuild with updated operating-system packages. Iron Bank does this every 24 hours; our builder does it on every release build and on a schedule you set.
3. Patch or rebuild the component from source and carry the patch.
4. Record an exception: the reason, who approved it, where it applies and an end date, in the accepted-findings file. When the vulnerable code cannot be reached, a VEX statement says `not_affected` with its justification. After the end date the gate fails again.
5. Replace the component, or leave the app out of the release.

A finding with no fix waits at step 4 and is never silently skipped. The gate may still pass over it (SAM's does by default, with `SCAN_IGNORE_UNFIXED=1`), but the BOE always lists it as open, so it counts against the mitigated number below.

**STIG, at three scopes**

| Scope | What is checked | How | State |
| --- | --- | --- | --- |
| The image's operating system | OpenSCAP with the SCAP Security Guide profile that fits the base. Rules that cannot apply to a container are recorded as not applicable. A base with no profile is recorded as "no profile", and the other checks still run | SAM's `oscap` job. With `SCAN_STIG_UNCHECKED=fail`, a rule nobody could check counts as a finding | Built in SAM and tested with stand-ins. Whether content exists for each base is unverified |
| The workload | Pod security and network rules, rendered from the chart | `kube-linter`, `conftest`, `kubeconform`, `checkov` | Built in SAM |
| The cluster (RKE2) | The RKE2 STIG, V2R1 of 24 Jul 2024: 23 rules, 7 of them CAT I and 16 CAT II. Its checks are manual commands such as `ps -ef`, `kubectl get` and `ls -l`, and the page I read names no SCAP content | One script per rule that prints its evidence. A rule I cannot automate is a manual step whose pasted output goes into the BOE | Design only; built in M7 |

I read the RKE2 STIG through a mirror, not on DISA's own site, so confirm the version there before relying on it.

**One body of evidence for every DoD-grade run.** The layout is SAM's evidence bundle, extended. It shows what a run produced and that nobody changed it afterwards, and it certifies nothing.

| File | What it holds | Against SAM today |
| --- | --- | --- |
| `manifest.json` | The schema id (`boe/1`), the subject (an image digest, a commit or a deployment), what ran it, the tool versions by digest, every file with its SHA-256, and what was left out and why | Extended |
| `reports/` | The scanners' own reports, the SBOMs, the gate's verdict and findings | The same |
| `run/` | The result and the log of every job | The same |
| `policy/` | The files that decide how findings are judged: severity, hardening rules, coverage settings | The same |
| `controls.md`, `controls.json` | What the checks left behind for each NIST SP 800-53 control. It is not a claim that a control is met | The same, plus the data form |
| `coverage.json` | The coverage and mitigation numbers with their inputs (below) | New |
| `exceptions.json` | Every accepted finding and VEX statement, with reason, approver and end date | New. SAM keeps these in `vars/cve-ignore.yaml` and `openvex.json` |
| `SHA256SUMS`, `README.md` | The hashes in the form `sha256sum -c` reads, and what the folder is | The same |

Four kinds of run write it. Only the subject and the unit of coverage differ.

| Run | Subject | Runs where | Unit of coverage |
| --- | --- | --- | --- |
| SAM's release pipeline | The SAM image and its source | GitHub, Gitea or GitLab, from SAM's definition | Code lines, and the packages of the image |
| JDUB's release gate | Each Core image and bundle | The builder | Packages and files of the image; code lines of our own code |
| A customer's scanning pipeline | The customer's repository and the image it builds | Gitea locally and GitLab in the PaaS tier, from the preseeded template | Code lines, and packages |
| A JDUB deployment (`up`, `apply`, `upgrade`) | The deployed release: lock file, bundle and BOE hashes, configuration commit, plan and apply records, and the checks run against the live cluster | The platform runner on the ops host | Checks: the air-gap tests, the policy checks, the RKE2 STIG rules and a restore smoke test |

Parity is tested, not hoped for. Each repository holds a copy of one schema file and a recorded BOE made by the other. A test validates that recorded BOE against the schema and reads its coverage, so a change that breaks the layout fails on both sides. A change to the layout raises the schema id, and SAM keeps reading `sam-evidence/1` until it moves.

**How scan coverage is calculated.** You asked for a way to show that at least 80% of the code was scanned and mitigated, aiming as high as possible, calculated and not claimed. This is the calculation. `coverage.json` holds it with all its inputs, and a verify command recomputes it from the stored raw results and fails when the two differ.

1. Count the code without asking the scanners. For a repository the units are code lines (blank and comment-only lines left out) in the tracked files, counted by a line counter in the toolbox. For an image they are the packages in its SBOM and the files in its filesystem. For a deployment they are checks.
2. Say which classes of scanner must examine each kind of file (the table below, kept in the policy folder and editable).
3. Take what each scanner says it examined. Where a scanner reports the files it scanned, use that list; I believe Semgrep and Bandit do, but I have not checked their current output. Where it does not, use the files the job passed to it, if it ended cleanly. Before each run the toolbox runs every scanner on a small fixture with a planted finding, and a scanner that misses it counts for nothing in that run. Anything unknown counts as not examined.
4. A file is scanned when every class required for its kind examined it.
5. Declare the exclusions. Generated, vendored and third-party files may be left out only through the policy folder, each with a reason. The BOE lists them with their line counts, the numbers are calculated on the code that remains, and the gate fails when exclusions pass 10% of all code, so 80% cannot be reached by excluding what is hard to scan.
6. Give every finding a status and attach it to a file: fixed (in the baseline run, gone now), accepted (an exception on record that has not expired), not affected (a VEX statement with a justification), or open.
7. Calculate.

| File kind | Classes that must have examined it |
| --- | --- |
| Source code (Python, Go, JavaScript, shell, C and C++, Rust) | Static analysis; secrets |
| Dockerfiles, Helm charts, manifests, Terraform | Policy and IaC checks; secrets |
| Dependency files (lockfiles, `go.mod`, requirements) | Dependency vulnerabilities; secrets |
| Other text files | Secrets |
| Binary and data files (models, archives) | Counted and shown as not applicable, never hidden |

```text
scanned               = lines in files examined by every required class / lines not excluded
scanned and mitigated = lines in scanned files that have no open finding / lines not excluded
mitigation rate       = (fixed + accepted + not affected) / all findings
```

For an image the same formulas count packages and files instead of lines: a package is scanned when the vulnerability scanner could match it by a package URL or CPE, and a file is scanned when the malware and secret scans read it. For a deployment they count checks: a check is scanned when it ran, or when a person's pasted output is in the BOE, and mitigated when it passed or has an exception.

**An example with made-up numbers.** A repository has 10,000 code lines, of which 600 are excluded and declared (6%). The 9,400 that remain include 8,930 lines in files that every required class examined, so scanned is 95.0%. Files with an open finding hold 520 of those lines, so scanned and mitigated is (8,930 - 520) / 9,400 = 89.5%. Both are above the floor of 80, so the coverage part of the gate passes. This shows the method; it is not a measurement of any project.

| Setting | Default | What it does |
| --- | --- | --- |
| `COVERAGE_MIN_SCANNED` | 80 | The gate fails below this percentage of scanned code |
| `COVERAGE_MIN_MITIGATED` | 80 | The gate fails below this percentage of scanned and mitigated code |
| `COVERAGE_TARGET` | 95 | Shown in the report as the aim; never enforced |
| `COVERAGE_MAX_EXCLUDED` | 10 | The gate fails when more than this percentage of code is excluded |
| `COVERAGE_RATCHET` | 1 | A release may not score lower than the one before on either number, unless a recorded exception says why |

**What the number does not mean**

- It measures reach, not detection. A scanner can examine a file and still miss a flaw, so 80% is a floor on what was looked at, not a level of assurance.
- It is not test coverage (how much code the tests run). A BOE may carry that too, as a separate number that is never added to this one.
- It certifies nothing, and it is only as good as the policy files in the BOE, which any reader can open.

**State.** None of this exists yet. SAM's evidence stage gathers reports and hashes and checks them, but it has no coverage calculation. I would write the calculation once, as a small program with recorded test inputs, and carry the same program into both repositories, with adapters for the scanners whose output I can confirm and "unknown" for the rest.

| Question | Answer |
| --- | --- |
| Recommended | One gate for every image whatever its source, with upstream by digest as the default and Iron Bank or Chainguard optional. A hardening recipe by level, the mitigation ladder, one BOE layout for four kinds of run, and a calculated coverage with floors of 80 and a ratchet. |
| Alternatives considered | Trust Iron Bank or Chainguard images as shipped: needs an account, lets their schedule decide ours, and Iron Bank neither runs the containers nor does static analysis. Scan without hardening: leaves what a scanner cannot see. A second gate for JDUB: two gates drift apart. Coverage taken from each scanner's own totals: the scanner grades itself. A pass or fail with no number: the thing that bothered you. |
| For | A release depends on no account. Mitigation happens on the day of the build. Assessors get one format from SAM, JDUB and customer pipelines. Anyone can recompute the number. |
| Against | We own hardening upkeep for every image, and hardening can break an app, so every image needs a smoke test. An image we hardened is not an Iron Bank image and carries no Iron Bank assessment; the BOE shows what we did and nothing more. Coverage adapters are work per scanner, and their formats are unverified. The first real run of SAM's gate is still yours. |
| Cost and resources | The builder needs scanner databases (size unmeasured), CPU and time per image. The target needs nothing extra. |
| Operations and upkeep | Scanner databases and the toolbox are versioned data bundles with rollback, as in SAM's scan-data folder. Recipes, floors and exceptions live in Git, and exceptions fail on their end date. A scheduled rescan of the shipped images on the builder finds a CVE published after release; the target never scans, so the fix arrives as a new bundle. |

## Decision 14: Regression testing and rollback

**Recommendation: no change ships unless the regression suite passes on the builder, every upgrade takes a snapshot first and judges itself with a health gate, and one command, `jdub rollback`, puts back the previous release.** Rollback is rehearsed in every release candidate, not written down for the day it is needed.

**The regression suite**

| Suite | What it checks | When it runs | What it blocks |
| --- | --- | --- | --- |
| Static | Schemas validate the examples; links, names and the air-gap lint pass; generated pipeline files equal a fresh export | Every commit | A merge |
| Contract | `jdub` command outputs against the recorded ones; the BOE schema against a recorded SAM bundle; the `app.yaml` schema | Every commit | A merge |
| App lifecycle | For each Core app: install, upgrade from the previous release, roll back, remove, back up, restore, and its own smoke test on the hardened image | A change to the app, and nightly | A release |
| Upgrade and rollback rehearsal | The previous release to this one on a fresh Profile A that holds data, a health check, a rollback, and a comparison of the state with where it started. For a DSOP release, the same on a restored copy of the DSOP's backup (decision 2) | Every release candidate | A release |
| Air-gap | The six tests in the air-gapped section | Every release candidate, and nightly | A release |
| Segments | A probe in every segment tries every other segment and fails on any connection outside the openings, and on an opening that nothing uses (decision 2) | Every release candidate, after every apply, and nightly | A release |
| DDIL | The link cut at random points in every transfer, a tampered chunk, a wrong signature, each direction alone, a capped rate, a short window and a stepped clock (decision 17) | Every release candidate | A release |
| Fault bench | A fixed list of faults injected into a test cluster, and the rate at which SAM fixes them within its round limit, for each model size (decision 16) | A change to SAM, its policy or its model | A release of the SAM app |
| Release gate | Every image's gate, the coverage floors and ratchet, and BOE parity (decision 13) | Every release candidate | A release |
| Budget | Idle memory and CPU per component against the budget file | A change to a component | A merge |
| Drills | Restore and rebuild from the backup store, and certificate renewal | Weekly in C, monthly in D | The next release to D |

**How a bug becomes a test.** Every fix lands with a test that fails without it, kept under `tests/regression/` and named after the issue. A lint fails a `fix` commit that touches no test unless its message says `no-test:` and why. The suite only grows, and a test is removed only by a commit that says why.

**What decides that it does not work.** The health gate after an upgrade passes when every pod of the app is Ready, its smoke test passes, and the release's BOE meets the floors. In Profile D it also needs a soak period without restarts (10 minutes by default, a setting). A failure inside the time limit starts the rollback.

**Rollback, by kind of change**

| Change | Command | What happens | Limit |
| --- | --- | --- | --- |
| A whole JDUB release | `jdub rollback` | Applies the previous lock file and bundles again through Flux. The last 3 releases stay on the ops host (a setting). Apps whose data changed are restored from their pre-upgrade snapshot | Data written after the snapshot is lost for those apps, and the command lists them before it starts |
| One Core app | `jdub app rollback NAME` | Moves the Helm revision back if no schema migration ran, and otherwise restores the snapshot taken at upgrade (volume and database) | A restore means a short outage for that app |
| Configuration | `jdub rollback --config` | A `git revert` of the configuration commit, then an apply | Machine changes made by OpenTofu come back through a plan that you approve |
| A node image | `jdub node rollback` | The old nodes stay until the new ones are healthy. Rollback cordons the new ones and moves the workloads back | Possible only while the old nodes exist |
| The Kubernetes minor version | Not in place | A rebuild of the cluster at the old version, an etcd snapshot restore, then the app restores. Rehearsed in C | A real outage. I found upstream guidance for restoring snapshots only, so I do not promise an in-place downgrade |
| A workspace image | `jdub workspace rollback USER`, or the user's next start | Starts the previous image from the snapshot taken before migration | Per user; running processes restart |
| A promoted app | `jdub promote APP --to ENV` with the previous digest | A rollback is a promotion of an older digest, so it passes the same checks and leaves the same evidence | Data is never promoted, so a data change needs the app's own restore |
| A customer's pipeline template | `git revert` in their repository | JDUB proposes template updates on a branch and never overwrites an edited copy | None |

**What graceful means here**

- A snapshot comes first, and it is automatic for apps with data. `--no-snapshot` is refused in Profile D.
- One health gate decides, and a person can read why in the BOE.
- Rollback happens by itself only where it cannot lose data: stateless apps and platform components that ran no migration. For the rest the command stops and says what a restore would cost.
- Every rollback prints what it restored and the time it returned to, and writes that into the BOE of the deployment.
- `jdub rollback --dry-run` shows the plan and changes nothing.
- A rollback in one cluster never touches another: each has its own ops host, state and snapshots (decision 2).

**Honest limits.** Rollback brings code and configuration back quickly. It cannot undo data written after a snapshot or anything an app did outside the cluster. I have measured no rollback time: M2 measures the platform rollback, M5 the app rollbacks and M7 the cluster rebuild.

| Question | Answer |
| --- | --- |
| Recommended | The suite above, a snapshot before every upgrade, a health gate, `jdub rollback` and its per-kind commands, and a rehearsal in every release candidate. |
| Alternatives considered | Written runbooks only (untested when needed). Blue/green for everything (the safest and the most expensive: double the resources while it lasts). Automatic rollback in every case (it can lose data). |
| For | A bad release costs minutes, not a night. Each kind of change has one known way back. The rehearsal finds a broken rollback before you need it. |
| Against | Snapshots cost disk and time on every upgrade. Rollback of stateful apps costs data written since the snapshot. The suite grows and needs upkeep, and a rehearsal needs a machine that can hold a copy of the data. |
| Cost and resources | Snapshot storage on the ops host sized by retention, and one rehearsal environment (Profile A on the builder, or C). |
| Operations and upkeep | The number of releases kept, the soak time and the snapshot retention are settings. A failed rehearsal blocks the release, and a failed drill blocks the next release to D. |

## Decision 15: How JDUB ships, how it is built and how you change it

**Recommendation: JDUB is a container, like SAM: one signed image and a thin wrapper command. The same pipeline that builds SAM builds it, so it gets the same gate and the same evidence. Updates arrive as signed files and apply themselves. A change you need goes next to JDUB's files and not into them, so updates stay automatic, and when the code itself must change there is a supported way to carry your change forward.**

**What you install.** Yes: JDUB is a container like SAM, and decision 7 already gave it SAM's kind of wrapper. It has two halves. The tool is one OCI image, the toolbox, run by a small script named `jdub`. What the tool makes, the cluster, is not that container: it is the nodes (CaiN containers on a laptop, machines elsewhere) and the ops host.

| Piece | What it is | Where it runs | How it arrives |
| --- | --- | --- | --- |
| The `jdub` wrapper | A small script that finds Docker or Podman, mounts your working folder and state folder, and runs the toolbox. Handing the toolbox the container socket is how CaiN makes node containers | Your machine, or the bastion | In the seed archive, checked by hash |
| The toolbox image | The `jdub` program, OpenTofu, Terragrunt, the Flux, Helm and kubectl clients, the scanners of the gate (the same programs SAM's image carries), the bundle tool, the guides and a read-only copy of the source of everything JDUB owns | The ops host, and the builder | A signed image: the seed archive first, then the intake |
| Platform and app bundles | The cluster files, the platform and each Core app | The ops host registry, then the cluster | Signed bundles through the intake |
| The node image | The operating system and RKE2 files of a node | Node containers or virtual machines | A signed node image bundle |

It has SAM's shape on purpose: one image and one wrapper, settings in files with every value named and nothing hardcoded, and the guides inside the image, so `jdub docs` works offline and SAM's helm page reads the same guides. The difference is that JDUB is a tool that makes clusters, not a long-running app. Only its platform runner stays up, on the ops host.

**One pipeline builds SAM and JDUB.** You asked that the pipeline that produces the JDUB container be the same as SAM's, so that both get the same protection against vulnerabilities. This replaces my earlier plan to copy SAM's design and write a second pipeline, because two gates drift apart. Here is how the sameness is made true and kept true.

*Figure: one pipeline · SAM and JDUB come out of the same definition*

```mermaid
flowchart TB
  DEF["<b>One pipeline definition</b><br/>stages, jobs, scanners, the gate, evidence, signing<br/>released as a version that can be pinned"]
  DEF --> SAMB["<b>SAM repository</b><br/>builds the SAM image"]
  DEF --> JB["<b>JDUB repository</b> · a pinned, checked copy<br/>builds the toolbox, the node image and the bundles"]
  DEF --> CUST["<b>A customer's repository</b><br/>the same jobs, from the seeded template"]
  JB -.-> EXTRA["<b>JDUB's own jobs, beside the shared ones</b><br/>bundle build, air-gap lint, provider-neutral lint,<br/>regression suite, upgrade rehearsal"]
  SAMB --> OUT["<b>The same gate · the same scanners · the same boe/1</b>"]
  JB --> OUT
  CUST --> OUT
```

| What it is | How |
| --- | --- |
| One definition | SAM's pipeline is one definition (`vars/pipeline.env`) that the runner, the gate and the writers of the three forge files all read, and every job is one command (`./ci/run.sh job NAME`). JDUB takes that definition and its jobs unchanged |
| A pinned, checked copy | The JDUB repository holds the pipeline as a copy of one SAM release, recorded by version and hash in `pipelines/shared/PINNED`. A test fails when the copy differs from the release it names, and a script moves the pin to a newer release and shows the difference. Today the pipeline lives inside SAM's repository; if the copy becomes a chore it moves to a repository of its own that both products pin |
| Only additions | JDUB's own jobs sit beside the shared ones in `pipelines/definition.yaml`. A test fails if a shared job is removed, switched off or loosened, in its mode or its floors |
| The same gate and evidence | The toolbox, the node image, every bundle and every Core image pass the gate of decision 13 and leave the same `boe/1`. The toolbox's evidence is attached to the toolbox, as SAM's is to SAM |
| A fix is made once | A new scanner, a better rule or a bug fix lands in the shared definition and reaches both products at their next pin. A product cannot fall behind by forgetting |
| No dependence on SAM | The copy travels in JDUB's repository and runs from JDUB's toolbox, so JDUB builds without SAM |

From SAM's pipeline guide, JDUB inherits: the checks on source (unauthorised paths and words, secrets, static analysis, lint, licences, dependencies); a build with the network blocked once the downloads are fetched and checked; the checks on images (bill of materials, vulnerabilities, hardening, malware, STIG content); the checks on workloads; one judge for every finding, with an accepted-findings file whose entries end on a date; signatures, attestations, and the evidence bundle with its map of controls. It also inherits SAM's fix stage: when the gate fails, SAM reads the reports, fixes the cause on a `sam/` branch and opens a merge request. Decision 16 widens that stage into the repair agent.

What this does not mean: a pass is a floor and not a certificate, and a pipeline cannot find a flaw that no scanner knows. SAM's pipeline has so far run against stand-in programs only (decision 13), so its first real run is still yours, and JDUB inherits whatever that finds.

**Updates, when you changed nothing.** This is the default and it needs nobody. A new release (the toolbox, the platform, the apps, the node image and the scanner data) is built by the builder through the shared pipeline and signed. A person carries it to the intake once, and on a laptop the builder role can fetch it itself. The intake checks the signature, the version rules and the evidence floors, and it also puts the release's source into the read-only `jdub` repository in your Gitea. Then the update policy of decision 9 applies it: a snapshot first, one component at a time, a health gate after, and a rollback if the gate fails. The wrapper replaces itself last. A release that passed the gate, the regression suite and the rehearsal, with a snapshot behind it, is as safe to apply as any other component, so JDUB's own row in decision 9 is `auto` for patch releases in A to C and `suggest` for a new minor and in D. At production level the three environments take a release in the order dev, staging, prod, with the soak of decision 9, and the DSOP takes it on its own track after a rehearsal on a restored copy (decision 2). Where the link is poor, a release arrives through the sync window of decision 17, and the policy applies it the moment its last piece has been verified.

**Changing it for your environment.** Most people never need to, and the ladder below is why. Stop at the first rung that does the job. The rule behind it: never edit what JDUB owns (decision 11's ownership table); put your change beside it, so that an update can still apply by itself.

| Rung | Use it when | What you do | What an update does to it |
| --- | --- | --- | --- |
| 1 Settings | Names, sizes, schedules, windows, channels, modes, where the CA comes from | Edit your values under `live/PROFILE/` and `core/apps/NAME/values/`, and commit | Nothing: they are yours. `jdub config migrate` moves them to a new schema and keeps the old files in Git |
| 2 Overlays | You need to add or change a Kubernetes object, a policy, a pipeline step or a value JDUB does not expose, or to add a layer to the node image | Add files under `overlays/` that patch the shipped chart or manifests (Kustomize), add OpenTofu variables, or add a layer to the node image recipe | They are applied on top of the new release. `jdub update --dry-run` tells you, before anything changes, whether each overlay still applies |
| 3 Extensions | You want a new app, a provider adapter, a scanner, a policy pack or a pipeline template | Make your own bundle (`jdub bundle new KIND`) that fits a published contract: the app descriptor, the `nodes` interface or the job definition. It passes the same gate | It is a separate bundle. The contracts are versioned, and contract tests say whether a release would break it |
| 4 Patches | The code itself must change: a bug that blocks you, or a quirk of your environment | `jdub eject COMPONENT` puts the exact source of the installed version in a repository of yours (`jdub-site`, in your Gitea), on a branch based on that release's tag. You commit your changes there, each with a reason | Your commits are a patch queue. When a release arrives, the pipeline rebases the queue onto it on a branch, runs the gate and the regression suite, and offers it as an update only when they pass |
| 5 Fork | You want to take the product another way | Fork the repository. The same pipeline builds it | You merge new releases yourself |

**What to know about patches (rung 4)**

1. The source is open and always at hand: inside the toolbox, read-only, and as a read-only `jdub` repository in your Gitea, so people can read, diff and branch without leaving the platform.
2. A site build is yours. Your pipeline builds it through the same gate and signs it with your site key, and its evidence says "release X plus these patches", with their hashes. The intake and the admission policy trust your site key as well as ours, as a setting.
3. A modified build is no longer the build our evidence describes. Yours does, so keep patches few and small.
4. A conflict stops that release only. The rebase names the patch and the file, and SAM can offer a branch with a proposed resolution that starts a new pipeline. The site stays on the release it has and is never half updated.
5. A patch that we adopt drops out of your queue by itself, because the rebase finds it already applied. `jdub patch export` writes a patch and an evidence summary that you can carry back to us across the air gap.
6. `jdub status` lists every overlay, extension and patch, who added it and why (the reason is a required field), and whether the next release will conflict with it.
7. Some things cannot be edited in place: signed bundles in the registry (loading a changed one is refused unless it is re-signed), and the keys the admission policy trusts. Change those through rung 4 and your site key.

**Which rung for which need**

| You want to | Rung |
| --- | --- |
| Change the domain, a size or a backup schedule | 1 |
| Take your organisation's own CA | 1 (`external-ca`, decision 6) |
| Block a registry with one more Kyverno policy | 2 |
| Put a monitoring agent on every node | 2 (a layer in the node image) |
| Change a customer pipeline template | In the customer's own repository, as decision 8 says |
| Run an internal app beside Core | 3 (an ABLE bundle) |
| Support a hypervisor JDUB does not have | 3 (a `nodes-` adapter) |
| Fix a bug in a module JDUB owns | 4 |

SAM helps at every rung: it proposes values, overlays and patches on its own branches, and the pipeline proves them (decision 16).

| Question | Answer |
| --- | --- |
| Recommended | One signed toolbox image and a wrapper; SAM's own pipeline, pinned and checked, with JDUB's jobs added beside it; updates through the intake, automatic where safe; and a ladder of settings, overlays, extensions, patches and forks, with a patch queue the pipeline rebases onto each release. |
| Alternatives considered | Installing JDUB as packages on the host (it differs per operating system, and the air-gap story is weaker). A second, similar pipeline for JDUB (two gates drift apart). Editing JDUB's files in place (every update then conflicts). A fork-only model (each customer becomes the maintainer). Hooks and plugins only (they cannot fix a bug). |
| For | The same shape as SAM. The same protection, from one pipeline. Updates are automatic by default. A change either survives an update or fails loudly before anything changes. The source ships, so nothing is a black box. |
| Against | The wrapper hands the toolbox the container socket, which is root-equivalent on that host. The pinned pipeline needs a sync step. A patch queue needs upkeep and a rebase conflict needs a person. A site build is outside our evidence. |
| Cost and resources | The toolbox image is large because it carries the scanners and the OpenTofu plugins; I have not measured it. No run-time cost beyond the ops host. |
| Operations and upkeep | The pin moves with each release and the sameness test runs on every change. `jdub status` reports every customisation, and a customisation with no reason fails a lint. Patches are reviewed whenever a release adopts them. |

## Decision 16: SAM in the Core, in the pipelines and as the IDE

**Recommendation: at production level SAM runs in the DSOP cluster, and only there, and it does three jobs: it repairs the platform and the environments, it works inside the pipelines, and its web UI is the IDE for the dev team. The environments (dev, staging and prod) hold developers' apps and carry no SAM. In a local build, on a laptop or a bastion, there is no SAM in the cluster, and JDUB uses the SAM that each person already runs. JDUB works without any of it, because everything automatic that matters is done by deterministic parts (health gates, rollbacks, drills), and SAM adds the part that reads a failure and writes a fix.**

Production level means the DSOP cluster and the three environments (decision 2).

**Where SAM runs, by level**

| | A: a local build, on a laptop or a bastion | The DSOP cluster | Dev, staging and prod |
| --- | --- | --- | --- |
| SAM in the cluster | None. It is not installed, so it costs the cluster nothing | A Core app, installed by default, with its own namespace, volumes and tests. It is an ABLE app | None: no SAM and no workspaces |
| The repair agent | The SAM each person already runs, working through the three surfaces of decision 10 and under the environment's policy file | The SAM in the DSOP, running all the time, reading the DSOP and the three environments, under one policy file | Watched and repaired by the DSOP's SAM. A fix arrives as a reviewed commit, through the pipeline and the intake |
| In the pipelines | The person's SAM calls the same jobs (`./ci/run.sh job NAME`) | SAM's jobs run in the DSOP's runners (job 3 below) | They never run inside an environment |
| The IDE | That person's own SAM and projects. The local cluster is where they deploy and test | One workspace per developer, running SAM's web UI (job 2 below) | Where the apps run: test namespaces and deployments in dev, then staging and prod by promotion |
| The model | The one SAM already uses on that machine. JDUB adds none | One shared model service in the DSOP, sized per profile: small on CPU, larger on GPU nodes where there are any | None |
| When it acts | While that person's SAM is running | Continuously | Never from inside |

The loop, the policy and the safety rules are the same in every column. Only where the SAM process lives differs. If someone wants SAM in the cluster of a local build anyway, it is an ordinary app bundle they can install, and nothing in A relies on it. SAM's own minimum is 8 cores and 12 GB, which is one more reason it is not there by default on a laptop.

**How this agrees with decision 10.** JDUB never imports SAM, and SAM never reaches into JDUB. The SAM in the DSOP meets JDUB through the same three surfaces as the SAM on a laptop, and a JDUB with SAM left out still installs, runs, updates and rolls back. What decision 10 lets SAM do applies to both. Where it says a person confirms, the standing policy below can stand in for named classes of fix.

**Job 1: the repair agent.** When something breaks, SAM does what a good engineer does: it looks first, finds the cause, makes the fix as a change in Git, proves it, and applies it only as far as the policy allows. It reads each environment through the `read` opening of decision 2, and it writes only to Git.

*Figure: the repair loop · one loop, whether SAM runs on a laptop or in the DSOP*

```mermaid
flowchart TB
  D["<b>1 Detect</b><br/>a failed job, health gate or drill,<br/>a crash loop, a pod that cannot start,<br/>an expiring certificate, a gate finding"]
  X["<b>2 Diagnose</b><br/>reads events, logs, metrics and the evidence;<br/>asks for output it cannot see"]
  P["<b>3 Propose</b><br/>a commit on a sam/ branch:<br/>values, an overlay, an app fix or a patch"]
  T["<b>4 Prove</b><br/>the same pipeline and gate as anyone's change,<br/>jdub plan, and jdub test run in a throwaway namespace"]
  C{"<b>5 Decide</b><br/>the policy for this class and target:<br/>auto, suggest or off"}
  R["A person reviews the branch"]
  A["<b>6 Apply</b><br/>merge, the pipeline pushes it to the cluster's intake,<br/>Flux applies, health gate, rollback if it fails"]
  L["<b>7 Learn</b><br/>the fix and its proof go into the evidence,<br/>and a regression test is added"]
  D --> X --> P --> T --> C
  C -->|"auto"| A
  C -->|"suggest"| R --> A
  A --> L
  T -.->|"the proof fails: try again, up to the limit"| P
```

**What it can fix, by class**

| Class | An example | Where the fix goes | Default mode |
| --- | --- | --- | --- |
| Values and settings | A pod killed for memory, a probe that is too strict, a quota that is too small, a wrong hostname | Your values under `live/PROFILE/` and `core/apps/NAME/values/` | `auto` in dev and staging when the proof passes; `suggest` in prod and the DSOP |
| A customer's app | A chart that will not install, an image that will not build, code that will not start, a failing test (the app test of decision 10) | The project's own repository, on a `sam/` branch | `suggest`; `auto` in dev for a project that says so |
| Pipeline and gate | A failed job, a stale scanner database, a flaky step, a finding that has a fix available (the mitigation ladder of decision 13) | The pipeline files, the lock file and the image recipe | `auto` for steps 1 and 2 of the ladder in dev and staging; `suggest` for the rest and in prod |
| Certificates | A renewal that is stuck or about to lapse | The request is retried or issued again; the risky classes still wait for a person (decision 6) | By class of certificate |
| JDUB's own code | A bug in a module JDUB owns | A site patch (rung 4 of decision 15) on a branch, or a report for us: the failure, the evidence and the patch, as a file to carry across the air gap | `suggest` only |
| Never automatic | `destroy`, key and CA root changes, exceptions and waivers, a restore over live data, a Kubernetes minor upgrade, anything in prod without its approval tag, and turning the gate or the policy down | Not done by SAM | A person only |

The policy that sets this is one file, `live/DSOP/sam-policy.yaml` (in a local build, `live/A/sam-policy.yaml`), validated by a schema, with a column for each target. The values below are illustrative.

```yaml
schemaVersion: 1
targets:
  dev:     {values: auto,    customer-app: auto,    pipeline: auto,    certificates: auto}
  staging: {values: auto,    customer-app: suggest, pipeline: auto,    certificates: auto}
  prod:    {values: suggest, customer-app: suggest, pipeline: suggest, certificates: suggest}
  dsop:    {values: suggest, pipeline: suggest, certificates: suggest, jdub-code: suggest}
attempts: 6
rate: {changes-per-hour: 4}
```

**What keeps it safe**

1. **No special path.** A fix is a commit on a `sam/` branch, with its author, its diagnosis and its proof attached. It passes the same pipeline and the same gate as a person's change, reaches an environment through the same intake as any promotion, and Flux applies it as it applies any commit.
2. **SAM holds no write credential for any cluster.** Its service account in each cluster, the DSOP included, is read-only, and Kubernetes access rules and Kyverno policies enforce that, so SAM's own promises are not what protects you. It may write only to `sam/` branches in the configuration and project repositories, start pipelines, and run `jdub plan`, `status` and `test run`. It never holds the secrets key, which stays outside the cluster (decision 11).
3. **A person owns the guard files.** SAM may not change `live/DSOP/sam-policy.yaml`, `live/segments.yaml`, its own app folder `core/apps/sam/`, the list of signing keys that the admission policy trusts, the gate's settings, the accepted-findings file, or any scanner's own settings and ignore files. They sit with the operators' files in decision 11's table, and a rule refuses a commit by SAM to any of them. SAM's own pipeline already works this way: after its fix job it puts back, as they were, the pipeline files, the policy files, the accepted-findings file and the scanners' settings and ignore files, and refuses a change that only adds a comment to switch a check off.
4. **The model proposes and the pipeline decides.** A model can be wrong, so every output is untrusted until the tests, the gate and the health gate say otherwise. A change that passes only because SAM said so is not accepted.
5. **Limits and a pause.** A number of attempts per fix (SAM's own loop stops after 6 rounds by default), a rate limit and optional hours. `jdub sam pause` stops all automatic fixing at once.
6. **A record.** Every action is in the deployment's body of evidence, and a `fix` commit must carry a test, as decision 14 requires of every fix.
7. **It works with no internet.** The model runs on your own machines, so nothing leaves the network, and it works over a poor link too (decision 17).

**Why a small model can do it, and what a bigger one adds.** SAM's method is to look first: it reads before it guesses, asks for the output it lacks, and keeps each step small. That is why a small model can work in a local build on a laptop, and a larger one in the DSOP fixes bigger faults in fewer rounds. Where nobody is there to paste output, SAM opens an issue in Gitea that names what it could not see. I have measured neither. To keep the claim honest the regression suite gets a fault bench: a fixed list of faults injected into a test cluster (a bad value, a missing image, a wrong probe, a quota, an expired certificate, a failing job, a broken chart), and the rate at which SAM fixes them within its round limit is published for each model size. Until M9 has run it, "fixes things automatically" is a design goal and not a measurement.

**Ahead of other distributions?** I have not compared this with other distributions' features, and I make no claim that nobody else offers something like it. The shape is what I believe sets it apart, and the fault bench can prove or disprove that: the fix is made as code in Git, proved by the same gate as any change, applied by the same GitOps path, undone by the same rollback, explained in the evidence, and it works with no internet. The self-healing I know of elsewhere restarts a pod or reverts a revision. This reads why it failed and changes what caused it.

**Job 2: the IDE for the dev team.** SAM's web UI is the IDE. A developer opens a browser, signs in at the DSOP's SAM address (`https://sam.DOMAIN`, decision 6) and finds SAM's terminal interface: an editor, their files, a terminal, the chat and agent, Git and the Browser, in a workspace of their own. They build, test and deploy to dev from there, under a pipeline that scans what they make. In a local build the same experience comes from the person's own SAM, outside the cluster, and the local cluster is where it deploys. Decision 5 gave each user a namespace and a pod. This is what is in it.

| Part | What the dev team gets | Built from |
| --- | --- | --- |
| The IDE | SAM's terminal screen in the browser: editor, files, terminal, chat and agent, Git and the Browser. Nothing to install on the developer's machine | The SAM image, run as the workspace (decision 5). SAM already has the browser terminal, and its page loads nothing from outside |
| The team | The team is the unit: it owns its repositories, its quota and its namespaces in dev, and each member's workspace shows the team's projects (the team model is from SAM's tiers notes) | Decision 11's ownership and one file per team |
| Toolchains | The compilers and runtimes of the languages a project uses (C and C++, Python, Go, Node and others), as workspace images per language | Workspace image bundles, through the gate |
| Their repositories | An account in Gitea, the team's repositories, and the scanning pipeline template seeded in each | Gitea (decision 8) |
| Scanners | The free scanners SAM carries, in the IDE itself: a developer scans the project from the editor or with `sam pipeline scan` and sees each finding as a problem beside the code, before anything is pushed. At first gitleaks, bandit, osv-scanner, grype, tflint, hadolint and syft are on, and semgrep, checkov, kube-linter, trufflehog and nuclei are off until someone switches them on | SAM's `full` profile, and SAM's scanning guide for tuning. I have not compared the versions in SAM's image with the toolbox's. M0 adds a test that does |
| Packages with no internet | Dependencies come from the package registries inside Gitea (container, Python, npm, Go, Cargo and others). The builder fills them from a project's lock files as a dependency bundle, scanned like any bundle | Gitea's registries. The dependency bundle is new, and M6 proves the flow |
| A place to run the app | In dev: a test namespace for `jdub test run` and a deploy namespace through the pipeline, with a name like any app (decision 6). Then staging and prod by promotion (decision 2) | Decisions 2, 6 and 10 |
| An assistant | SAM's chat and agent working on the project's files, offline, on the shared model, with SAM's permission rules and review branches | SAM |
| Safety | No cluster rights, a quota, a backup of both volumes and no way to reach another user (M6 has negative tests) | Decision 5 |
| Proof | Every project gets the scanning pipeline, so what a team builds is scanned and gets a body of evidence like JDUB's own | Decision 13 |

The workflow in one line: write in the IDE, run `jdub test run` (do the pods come up?), let SAM fix on a branch if they do not, push, let the pipeline gate it, deploy to dev, promote to staging and then to prod, and keep the evidence. At production level `jdub test run` is a pipeline job: the DSOP pushes the build into dev, dev's own ops host runs the test in a disposable namespace, and the DSOP reads the result back. A test never runs in the DSOP, so a broken or hostile app cannot touch the factory. Moving from a local build to production level is a push, because a local project is already a Git repository. Seeding a production workspace from a person's local SAM folder is possible in principle, and I have not checked what SAM can export, so that is design for M6.

Everything in job 2 depends on M6 and M9. Whether one model service can serve many workspaces fast enough is unmeasured, and M6 measures it.

**Job 3: SAM in the pipelines.** SAM is also a set of jobs in the pipelines that build and promote software. They run in the DSOP's runners, in the same pipeline as every other job (decision 15), and each one is advisory.

| Job | What it does | What it can change |
| --- | --- | --- |
| `fix` | When the gate fails, reads the reports, fixes the cause on a `sam/` branch and opens a merge request (SAM's fix stage, off by default) | A branch and a merge request |
| `review` | Reads a merge request's diff and the scanner results and leaves review notes | Comments |
| `explain` | Turns a failed job's log or a finding into a plain account of the cause and the next step | A comment |
| `test-gap` | Reads the coverage calculation in the evidence (decision 13) and proposes tests for the uncovered code | A branch with tests. The coverage number moves only when the scanners' output says it moved |
| `promote-brief` | Before a promotion into staging or prod, writes a one-page brief for the approver: what changed, what the evidence says, how the source environment is doing, and the way back | A comment. The approver signs the approval tag, never SAM |

Three rules keep it honest. The gate reads evidence, never SAM's opinion. A pipeline with every SAM job off, or with SAM down, passes or fails exactly as it would with SAM there, apart from the help. And SAM never signs an approval. What exists today is the `fix` stage. The other four jobs are design, built and tested in M9.

**SAM carries the scanners, and they are tunable.** The scanners are the same programs in three places: the developer's IDE, the pipeline's scan stage and the release gate. SAM's image carries them, JDUB's toolbox image carries the same ones, and the scan stage of the shared pipeline (decision 15) runs them. What a team can tune follows SAM's own scanning guide:

| What | Who may change it | Where it is changed |
| --- | --- | --- |
| Which scanners are on | The developer, for their own IDE. The operators, for the pipeline | `sam --pluggables on NAME` or `off NAME`; the pipeline definition (each job is `gate`, `report` or `off`) |
| The command a scan runs | The developer, for their own IDE | One line per kind of scan in SAM's settings file; an empty line switches that kind off |
| A scanner's own rules | The team, per project | The scanner's own settings file in the repository, reviewed like code |
| What counts as a failure | The operators set the floor. A project may make it stricter | The severity, unfixed and skip settings of the pipeline's rules. Today SAM's pipeline takes them from the project's own files and has no floor above the project, so the floor is new work (M5) |
| Accepting a finding on purpose | A person, with a reason and an end date | The accepted-findings file. An entry with no reason or no end date accepts nothing, and an end date passes |
| The scanners' data | The builder, then the intake | A data pack carried in (decisions 9 and 17), with a setting for how old is too old |

Tuning an IDE scan changes only that developer's own scan. The gate reads the repository's rules and the operators' floor, so a looser local setting cannot loosen it, and a change to the repository's rules goes through review like any other file. A scan that did not run is never shown as clean. SAM's guide also says what no tuning can change: SAM runs each scanner unmodified under its own licence, and a free scanner does not replace an assessment by people or a scanner that a contract names. I have read SAM's guide and tested nothing in a cluster.

**What exists in SAM today.** The browser terminal, the verify-and-fix loop with a throwaway cluster, the pipeline's fix stage (off by default), review branches named `sam/TYPE/TOPIC-COMMIT`, the scanners in its image with a guide to tuning them, and the method of looking first and asking for pasted output. All of it has been tested with stand-in programs or scripted models only. What does not exist: the SAM Core app, the policy file, the in-cluster model service, the four other pipeline jobs, the fault bench and JDUB itself.

| Question | Answer |
| --- | --- |
| Recommended | SAM as a Core app in the DSOP with three jobs: the repair agent under a policy file, advisory jobs in the pipelines, and the web IDE for the dev team. No SAM in the environments. The user's own SAM at the local level. The same pipeline and gate as any change, and a fault bench. |
| Alternatives considered | No AI in the platform: only rules that restart or revert, which is the safest and cannot read why something failed. SAM only as a laptop client, as before: it needs a person at the keyboard. SAM in every cluster: it needs a write path into each environment and costs memory in all of them. An agent with full cluster rights: fast and dangerous. A hosted model: ruled out by the air gap. SAM in the cluster of a local build: it costs memory a laptop does not have. |
| For | Fixes are code in Git, proved by the same gate and undone by the same rollback. SAM holds no write credential for any cluster. It works offline, and with a small model. Repeated toil goes away. Developers get one environment, and production gets continuous repair. |
| Against | A model can be wrong, and the loop's value is unmeasured until M9. A model service costs memory and, for bigger models, GPUs. A workspace that runs commands a model wrote is a large attack surface, which decision 5's sandbox runtime option addresses. An automatic fix in production can hide a deeper problem, so each fix is recorded and counted. SAM sees the environments only through the `read` opening, so a fault it cannot read from there it cannot diagnose. |
| Cost and resources | One shared model service in the DSOP, sized per profile and not yet measured. Nothing in the environments or in a local build. |
| Operations and upkeep | The policy file, the model size and the fault bench results are reviewed with each release. A fix that SAM makes more than twice for the same cause is reported as a problem to solve at its root. |

## Decision 17: DDIL, a link that is denied, disrupted, intermittent or limited

**Recommendation: assume the link is not there. Everything a site needs to run is on the site. Everything that crosses a link is a signed file that can arrive in pieces, in any order, by any carrier. A small replicated ledger tells each end what the other lacks, so a window of minutes goes to what matters first and the site catches up by itself, without stopping anything. CouchDB holds that ledger, and it is also available to apps that need the same kind of sync.**

**What DDIL is, and what you asked for.** DDIL stands for denied, disrupted, intermittent and limited connectivity. I found two expansions of the letters, "denied, disrupted, intermittent and limited" and "disrupted, degraded, intermittent and low-bandwidth", so I use the letters and describe the conditions. Your example is a navy ship that has no link for long stretches and a narrow one now and then. When a link appears, the apps the ship runs and the systems it is connected to must be brought up to date at once. The air gap already covers "denied": nothing in JDUB needs a link to run. DDIL adds three things: the link may drop in the middle of a transfer, it may be very slow, and it may carry data in one direction only. I know no ship's network and have run JDUB over no such link, so everything below is design.

**Seven rules, each with its test**

| Rule | What it means in JDUB | How it is tested |
| --- | --- | --- |
| 1. Local first | Identity, names, certificates, the registry, the documentation, the models, the scanner data and the backups are all on the site. The link brings new things and is never needed to run | The air-gap tests of the first section, with the link cut for the whole run |
| 2. Signed, so the carrier is untrusted | A bundle is checked the same way whoever carried it: a satellite link, a pier-side cable or a courier's drive | A tampered chunk and a bundle with a wrong signature are refused over every carrier |
| 3. Resumable and named by hash | A transfer is in chunks named by their hash, so it resumes where it stopped, never sends what the site already has, and nothing half-received is ever used | The link is cut at random points during a transfer, and every transfer completes across windows with no bad state |
| 4. Most important first | A fixed priority order, so a short window goes to what matters most | A sync planned for a short window finishes the first classes and says what is left |
| 5. One way is enough | A site that can only receive still gets updates, and one that can only send still gets its evidence home | Each direction run alone |
| 6. Apply without waiting | When everything for a component has arrived and verified, the update policy applies it at once, unless the site says hold | A timed run from the last chunk to the update applied, recorded |
| 7. Limits are settings | A rate cap so the sync does not starve the ship's other traffic, a window length, the priority classes and a hold switch | A capped sync stays under its cap |

**What goes first**

| Class | What | Why it goes first |
| --- | --- | --- |
| 1 Trust and security | Revoked keys, a new trust bundle, and fixes for what the site runs that the gate rates serious | A site that cannot trust what it receives, or cannot be patched, is the risk |
| 2 Scanner and malware data | The data packs of decision 9 | Every scan the site does is only as good as its data |
| 3 The apps the site runs | New versions and their configuration, in the order the site uses them | It is what the crew uses |
| 4 The platform's own releases | Components, the toolbox, the node image | Important, but a release the site already runs keeps working |
| 5 Everything else | Documentation, new apps, models and the second copy of the backups | Large and not urgent |

Going home the order is the reverse of size: evidence and health first, then SAM's reports and the fixes it proposes for JDUB's own code, then the second copy of the backups.

**What happens when a link appears**

*Figure: a sync window · one link window, from handshake to catch-up*

```mermaid
flowchart TB
  L["<b>A link appears</b><br/>satellite, pier-side cable or any carrier"] --> H["<b>1 Handshake</b><br/>the site's sync agent dials out to one named address<br/>over mutual TLS; nothing dials in"]
  H --> E["<b>2 Exchange the ledger</b><br/>the site's inventory goes up, the home's release index comes down:<br/>two one-way replications that resume from a checkpoint"]
  E --> PL["<b>3 Plan</b><br/>what the site lacks, in priority order,<br/>with an estimate at the current rate (jdub sync plan)"]
  PL --> F["<b>4 Fetch by hash</b><br/>in chunks, resumable, skipping what the site has;<br/>every piece verified on arrival"]
  F --> I["<b>5 Hand to the intake</b><br/>when a component is complete and verified,<br/>the update policy applies it: snapshot, health gate, rollback"]
  I --> U["<b>6 Send home</b><br/>evidence and health first, then SAM's reports,<br/>then the second copy of the backups"]
  U --> Z["<b>7 The link drops</b><br/>everything stops cleanly;<br/>the ledger records where each transfer stopped"]
  Z -.->|"the next window starts at step 1 and resumes"| H
```

By "immediately" I mean what you described. The moment the last piece of a component arrives and checks out, the update policy of decision 9 applies it, with its snapshot and its health gate, and nothing waits for a maintenance window unless the site set one. How long the transfer takes depends on the link and on the size of what is missing. JDUB prints the estimate before it starts and promises no time, and I have measured no link.

**Courier mode is the same thing with no link.** `jdub sync export --to PATH` at home writes what one site lacks: the missing bundles, the release index and the ledger's changes. A person carries it, and `jdub sync import PATH` at the site feeds it to the intake. What goes home travels the same way in reverse. These are plain files with signatures, so they can also pass a cross-domain transfer system or a guard where your rules require one.

**One link point, and many sites.** A site has one place where the link ends: the ops host that holds the sync agent, which at production level is the DSOP's ops host. It dials out to one named address at home and accepts nothing from outside. From there the DSOP pushes into each environment's intake over the `promote` opening of decision 2, so the three environments need no link of their own. One home can serve many sites, and its ledger keeps one row for each site, so it can say which sites are behind. Because bundles are signed and named by their hash, any site can also serve another: a ship that has a release can pass it to a ship in port, over a cable or a drive, and the second ship checks it exactly as if it had come from home. That is design, and M7 tests it between two sites.

The settings are in one file, `live/sync.yaml`. The values below are illustrative.

```yaml
schemaVersion: 1
sync:
  home: https://home.corp.example
  link-point: ops
  max-rate: 512kbit
  window: 6h
  hold: false
  courier: {path: /mnt/courier}
scan: {max-data-age: 30d, on-stale: warn}
clock: {warn-behind: 1m}
```

**Why CouchDB, and where it stops.** You mentioned CouchDB, and I use it for one job in the platform: the site ledger, a small database of what each side knows about the other. It holds the site's inventory (what is installed, its health and its evidence digests), the home's release index, the outbox of what waits to go home, the position of every transfer, approvals waiting to be carried, and the progress of every update, so an update cut off by a power loss resumes where it stopped. It never holds configuration, secrets or app data. Git stays the source of truth for configuration, etcd for the cluster, PostgreSQL for app databases and Garage for objects.

What I read in CouchDB's own documentation today (14 Nov 2026) is why I chose it:

- Replication moves only what the other side lacks, and it resumes after a failure. A document the target already has in the same revision is not transferred, checkpoint records are kept so that a restarted task continues from where it stopped, and the protocol runs over HTTP/1.1 with JSON documents. Each replication task goes one way, and two of them make a two-way sync, which is rule 5.
- Conflicts are kept, not lost. When two copies change the same document, both revisions exist on both sides, every peer picks the same winner by a deterministic rule, and the application settles it by updating one revision and deleting the others. Nothing is lost silently.
- The documentation calls the storage a "crash-only" design. On disk CouchDB never overwrites committed data, a partly flushed update is simply forgotten on restart, and apart from the header area no consistency check or fix-up is needed after a crash or a power failure. So a power loss should leave the ledger with nothing to repair, provided the disk honours its flushes, which I have not checked.
- It is Apache-2.0, its own page calls its replication the foundation of "Offline First" applications, and it is also a clustered database. The Apache Helm chart's default is three nodes, and it says production deployments should turn persistent volumes on (they are off by default).

It runs as one container on each site's ops host, next to the registry and Garage, as a single node by default, replicating to the home when there is a link and to a standby ops host where the site has one. The cluster must start without it, as it must without Gitea. It is off in Profile A, where the builder and the target are one machine and there is no link. I have not run it with any of this, and I have not measured its memory.

**CouchDB for apps too.** It is also an ABLE bundle (`couchdb`: the Apache chart wrapped by the library chart, with its own namespace, volumes, backup and restore test). An app that must keep its data in step with a counterpart at home can use it: when a link appears the app's database replicates from its last checkpoint, both ways, and conflicts stay for the app to settle. PostgreSQL apps do not get live replication over a poor link. Their backups travel as files in the sync window, in class 5.

**Zero downtime and persistence, honestly.** You suggested CouchDB may be part of the zero-downtime upgrades and the persistence. This is what I can and cannot say.

| Part | What I can say | What I cannot say |
| --- | --- | --- |
| The ledger on the ops host | CouchDB's documentation says committed data is never overwritten and a crash needs no repair, apart from the header area. It replicates to the home and to a standby ops host where there is one, so a lost host is recovered by a restore and then a catch-up | It is one container. It restarts when the ops host does, and the sync agent queues meanwhile, so I make no zero-downtime claim for it |
| A CouchDB cluster of three, as an app option | CouchDB's upgrade guide describes a rolling restart across a cluster, one node at a time, "for a zero downtime upgrade", and says 2.x and 3.x are designed to allow mixed clusters while it happens | The guide is written around moving from 2.x to 3.x, and I found nothing for other versions. The Apache chart's README covers chart upgrades only and has no rolling-update guidance. I have no outage figure of my own, zero or otherwise |
| An app moving between versions | An app with its data in CouchDB can run the old and the new version against two databases that continuous replication keeps in step, switch the route in the Gateway, and keep the old one as the way back | None of it has been run |

**Clocks.** A ship may have no time source for weeks. Each ops host's time source (decision 6) is the site's clock. It can be a GPS receiver or the ship's own master clock where there is one, and with neither, the ops host's own clock is the reference and drifts. The intake compares the clock with the newest signed timestamp it has seen and flags a clock that is behind it, because a clock earlier than a signed release is wrong by definition. A step change is made with `jdub time set`, which checks certificate validity and etcd first. This is design, and M7 jumps a clock.

**Scan data goes stale.** The scanners' data and the malware signatures age while there is no link. The body of evidence already names each tool by digest (decision 13). The date of each scanner's data pack is the one thing I would add, in the shared evidence writer, so that both products record it (M8). Each environment has a setting, `scan.max-data-age`, and when the data is older than that the scan job warns or fails, as the setting says. A scan on old data is recorded as such and never hidden.

| Question | Answer |
| --- | --- |
| Recommended | The seven rules, the priority classes, a resumable sync by hash with a courier mode that uses the same files, one link point per site, and CouchDB as the site ledger and as an optional ABLE bundle for apps. |
| Alternatives considered | Plain signed files with no ledger: simpler, and a link window then spends time listing what exists. Registry replication alone: it moves images and nothing else. A message queue or a Raft-based store: both need peers that are usually connected. rqlite or Litestream: one-way, or they need a quorum. A file-sync tool such as Syncthing: it moves files and has no notion of a signed release or a priority. I read none of these projects' documents for this. |
| For | A short window is spent on the most important changes, and an interrupted transfer costs nothing. The carrier is untrusted, so courier and link are the same path. CouchDB's replication, conflict handling and crash safety are written down and need no code of ours. Apache-2.0 keeps the no-licence rule. |
| Against | One more stateful component, in Erlang, to run and back up. A ledger of state about sync is state that can disagree with Git, so it is never a source of truth. The conflict rule is CouchDB's, and the app must settle it. Everything here is untested. |
| Cost and resources | One small container on each ops host. Memory is unmeasured. Link time is what it is: the estimate comes from `jdub sync plan`. |
| Operations and upkeep | The priority classes, the rate cap, the window, the hold switch and the staleness limit are settings. The ledger is backed up and replicated like any state. The drills of M7 cut the link on purpose. |

## Roadmap: milestones, each with a test

I give an order, not dates: nothing has been timed, and after M1 I can estimate the rest from real time spent. Each milestone leaves a working deployment and has an acceptance test that I run before calling it done. Until the test has run, the milestone is not done.

*Figure: roadmap · 10 milestones, order only, no dates*

```mermaid
flowchart TB
  M0["M0 Settle"] --> skeleton
  subgraph skeleton["Walking skeleton: M1 to M3 come first, in order"]
    direction LR
    M1["M1 Walking skeleton, Profile A"] --> M2["M2 Flux, Gitea and the three forges"] --> M3["M3 Entry, DNS and certificates"]
  end
  skeleton --> overlap
  subgraph overlap["M4 and M5 can overlap"]
    direction LR
    M4["M4 Storage, backup and restore"]
    M5["M5 Core apps and the update path"]
  end
  overlap -->|"needs M3 to M5"| M6["M6 Workspaces and the development environment"]
  M6 --> M7["M7 Production level on real machines<br/>four clusters, segments and DDIL; needs real machines or a cloud account from you"]
  M7 --> M8["M8 Release gate, evidence and regression<br/>starts once M2 has a runner; done before any release to D"]
  M8 --> M9["M9 SAM integration and handover<br/>last; SAM's side can start against recorded outputs"]
```

The picture gives the order; the table below says what exists at the end of each milestone and how I test it.

| # | Milestone | What exists at the end | Acceptance test |
| --- | --- | --- | --- |
| M0 | Settle | The answers to the eight questions, design records for the seventeen decisions, a check of BB core's package list against its current release, the repository skeleton (layout, schemas, docs index, lint), and SAM's pipeline pinned in `pipelines/shared/` with a skeleton toolbox image built and gated by it | The skeleton passes its own lint: schemas validate the examples, links resolve, and the no-internet and name checks pass. The skeleton image passes the shared gate and leaves a body of evidence. The sameness test passes, and fails when a shared job is removed. A test compares the scanner versions in SAM's image with the toolbox's and says where they differ |
| M1 | Walking skeleton, Profile A (CaiN) | `./jdub up`, `status --json`, `down` and `destroy` on your laptop with Docker, through the `nodes-container` adapter (CaiN) and the provider-neutral lint; the ops host containers (registry, Garage, DNS, time source); the first idle-memory table, with RKE2 against k3s, VictoriaMetrics and VictoriaLogs against Prometheus and Loki, and Falco on your kernel; Podman tried | From the seed archive, with the network disabled, `up` reaches 'cluster ready'. In A3, stopping one logical node leaves the cluster serving. The table says whether the 6 GB target fits. The provider-neutral lint fails on a planted provider name |
| M2 | Flux, Gitea and the three forges | Flux bootstrapped from an OCI artifact; Gitea with its own PostgreSQL, a runner and the toolbox; seeded repositories, including the customer pipeline template; the three generated forge files | A pipeline run on Gitea passes validate and smoke with no internet. The seeded template scans and builds a sample app. The generated files equal a fresh export, a hand edit to the template survives, and the lint finds no outside action |
| M3 | Entry, DNS and certificates | The Gateway, JDUB's DNS with its wildcard zone, step-ca with cert-manager and trust-manager, `jdub pki` (init, export-root, status, approve) and the trust bundle | A browser on the laptop opens `https://git.jdub.localhost` with no warning once the root is installed. A new test app gets a name and a certificate with no DNS or certificate step. A short-lived certificate renews by itself, a `suggest` request waits until approved, no served certificate is self-signed, and the air-gap test passes |
| M4 | Storage, backup and restore | Storage by profile, Garage tested with Velero, Kopia and CloudNativePG, etcd snapshots, nightly backups with a second copy, and the restore drill | For Gitea: push a repository, back up, delete the namespace, restore into a scratch namespace and clone it back. A database restores to a chosen time. The second copy restores onto a clean ops host. The backup store choice is recorded |
| M5 | Core apps and the update path | The library chart, the `app.yaml` schema, the `jdub app` commands, the Core set of decision 4 (policy, metrics, logs, runtime security, identity), the intake with automatic patch updates, `jdub app check` (ABLE), overlays, `jdub eject` and the patch queue with its rebase, and a floor under a project's scan rules | Install A, upgrade A, remove B, and nothing else changes. Each app passes its restore test. A new patch bundle placed in the intake updates one app by itself, and a bad one rolls itself back. The per-app memory table and the comparison of each swap with BB core's own choice exist. An overlay and a one-line patch survive an update, and a conflicting patch stops that release, names itself and leaves the old release running. `jdub app check` fails an app with no restore test. A project that loosens its scan rules below the floor is refused by the gate |
| M6 | Workspaces and the development environment (in the DSOP) | The `Workspace` resource and controller (or agent-sandbox), the gateway with OIDC, the SAM image as a workspace with its scanners, the language toolchain images, the package registries filled from a dependency bundle, and dev as a second cluster | Two users cannot reach each other's namespace, volume or network. Files survive a restart, a drain and a host reboot. A workspace exported from one DSOP imports into a second JDUB with another identity provider. A user builds a sample app in the browser with no internet, scans it in the IDE, pushes it, and the pipeline deploys it into dev |
| M7 | Production level on real machines | `nodes-ssh` and `nodes-aws`, HA, replicated storage, the DSOP and the three environments each in its own network segment with `jdub segments check` and `jdub promote`, a Kubernetes minor upgrade, a rebuild from the three artifacts, `jdub export` and `jdub import` between two environments, and the sync window with its courier mode, the CouchDB ledger and the clock checks (decision 17) | Timed drills: lose a control-plane node, lose a worker, upgrade a minor from a bundle, rebuild an environment, rebuild the DSOP while the environments keep running, and move an environment to a second provider or to on-premises machines. A probe from each segment reaches nothing outside the openings. An app is promoted by digest from dev to staging to prod, and a promotion that skips a stage is refused. The link is cut at random points and every transfer completes across windows with no bad state, a short window finishes the first classes, each direction works alone, and a jump of the clock is caught. The recovery times are recorded |
| M8 | Release gate, evidence and regression | The gate for every Core image (fetch, harden, scan, mitigate, workload checks, smoke test, evidence, signing), the body of evidence with calculated coverage, the regression suites and `jdub rollback` | A seeded vulnerable image is mitigated or blocked. The coverage numbers recompute from the stored results and reach the floors on a sample. A deliberately broken release rolls back inside the health gate's time limit, and the state matches where it started |
| M9 | SAM integration and handover | The SAM contract v1 with tests in both repositories, SAM's helm button with run and tear-down, `jdub test run`, SAM as a Core app in the DSOP with the repair agent, its policy file, the pipeline jobs of decision 16 and the fault bench, a security review, scans of every bundle, the consolidated guides and the product pages | SAM's recorded outputs validate, and SAM works as before with no JDUB. From SAM's button a local cluster comes up and opens its Gitea pipeline. `jdub test run` fails a broken chart with the pod's reason and passes the fixed one. The fault bench runs and its rate is recorded for each model size. A change outside the policy's paths or to a guard file is refused, and `jdub sam pause` stops automatic fixing. A person who has never seen the project deploys Profile A from the README alone, and the steps and time are recorded |

M1 to M3 are the walking skeleton and come first, in order. M4 and M5 can overlap. M6 needs M3 to M5. M7 needs real machines or a cloud account from you. M8 can start once M2 has a runner and must finish before any release to D. M9 comes last, though SAM's side of the contract can be written against recorded outputs earlier.

## Documentation plan

Documentation is part of every milestone's definition of done: a milestone is not finished until its pages exist and have been followed from scratch. The user guide lives in `docs/`; design records and notes for maintainers live in `docs/dev/`. The user guide never asks you to read source files or build anything.

| Page | The question it answers | First written |
| --- | --- | --- |
| Start here | What is JDUB and why is it called that, what do I need, and how do I get a local JDUB running in three commands? | M1 |
| Air-gapped operation | What is a bundle, who is a builder, what is the intake, and how do I carry software in and check it? | M1 |
| Deployment profiles | Which profile do I need, and what does each one prove? | M1 |
| Installation | How do I install on a laptop, on virtual machines and on AWS? | M1 (laptop), M7 (the rest) |
| Configuration | What can I set, where, and how is it checked? | M1, with schemas in M2 |
| Independent operation | How do I run JDUB without SAM? | M2 |
| Cloud agnostic by design | What does it mean, what does it save and cost, and what do I do when one environment goes down? | M1, rewritten in M7 |
| Credits and licences | Which projects is JDUB built from, under which licences, and why only open source? | M1, generated in M8 |
| CI/CD | How do the three forges share one pipeline, how do I edit a template, and how do I run a job by hand? | M2 |
| Networking and DNS | How do names and the Gateway work, why does a new app need no DNS change, and how do I point my DNS at JDUB? | M3 |
| Certificates and trust | How do I install the root, see what renews itself, approve a risky renewal, or use my own CA? | M3 |
| Backups and restoration | What is backed up, where, and how do I restore one app, one user or everything? | M4 |
| Core apps | What is in Core, why is each piece there, and how do I install, upgrade, remove, back up and restore an app? | M5 |
| Updates and upgrades | What updates itself, how do I pause it, and how do I upgrade JDUB, Kubernetes, an app or a node by hand? | M5, M7 |
| Users and workspaces | How are users isolated, how do they keep their data, and how do I export one? | M6 |
| Customising JDUB | What can I change, where, and how does it survive an update? | M5 |
| SAM and the development environment | Where does SAM run at each level, what does it fix by itself, how do I limit it, what scanners does it carry and how are they tuned, and what does a developer get? | M6, M9 |
| Production level | What are the four clusters, how are they kept apart, and how do I promote an app from dev to staging to prod? | M7 |
| Working with a poor link (DDIL) | What happens when a link appears, how do I carry updates by hand, and what do the settings mean? | M7 |
| Disaster recovery | How do I rebuild from nothing? | M7 |
| Moving between environments | How do I go from laptop to laptop, laptop to cloud, between clouds, or to on-premises? | M7 |
| Rollback and regression tests | How do I go back to the previous release, and what is tested before one ships? | M8 |
| Release gate and evidence | How is an image hardened and scanned, what does the body of evidence say, and how is the coverage number calculated? | M8 |
| Scanning and how to tune it | Which scanners run, in the IDE, the pipeline and the gate, what can I tune, and what can I not? | M8 |
| Security | What is isolated from what, what is hardened, and what are the limits? | M3, M6, reviewed in M9 |
| SAM integration | How does SAM find and manage JDUB, how does its helm button run and tear down a cluster and test an app, and what can it not do? | M9 |
| Troubleshooting | What do I check first, and what do the common failures mean (including a missing default route, a wrong clock and a mirror with no image)? | Grows with each milestone |
| Architecture and repository structure | How is it built, and who owns what? | M0, rewritten in M9 |

Every page has the same shape: what you will have at the end, what you need first, numbered steps with the output to expect, and what to do if it does not work. Three tests guard the pages. Every command block marked as runnable is extracted and run by the air-gap test, so the guide and the behaviour cannot drift. A lint checks links, schemas and that the platform and its apps are never called by the name you ruled out. And the beginner test in M9 has a person who has never seen the project deploy Profile A from the README alone.

**Product pages.** JDUB and SAM each get a product page of their own, in the style you described: large type, a laptop-style frame that shows the real interface with working buttons, the smiling shrug, and a diagram of every layer of the architecture that draws itself as you scroll, so a reader can see how each layer works. The JDUB page also draws CaiN, ABLE, the move between clouds, the one pipeline, the four clusters with their segments and promotion, the sync window, SAM's repair loop and IDE, and the credits for every open-source project it uses. They are built from the same files as the guides, so they cannot drift from them. They load nothing from outside (no web fonts, scripts or images from the web), so they work in the air gap and pass the same headless-browser test as the Core apps. A samaritan site could host both later. The JDUB guide is also published as its own page for SAM's Browser (decision 10).

## What I checked and what I did not

Nothing for JDUB has been built or run, so no behaviour described here is validated. What I did check is what I read: the SAM repository, the jdub repository, and the pages in the sources list.

**Read, and relied on**

| Claim | Where it comes from |
| --- | --- |
| BB core's core packages, and which are on by default: the Istio family and Kiali, logging (Alloy with Loki on by default; Elasticsearch with Fluent Bit optional), policy (Kyverno on by default; Gatekeeper optional), Prometheus and Grafana, Tempo, runtime security (NeuVector on by default, or a licensed alternative), cert-manager, the Gateway API and Renovate | BB core's pages titled "Package categorization" and "Packages" |
| BB core's add-ons, which Core replaces or leaves out: Keycloak with Authservice, Vault and External Secrets, Metrics Server, Mimir and Thanos, Velero and MinIO, GitLab and its runner, Harbor, SonarQube, Anchore Enterprise, Fortify and Argo CD | The same two pages |
| Iron Bank's pipeline gives every container vulnerability and operating-system STIG scans, a ClamAV malware scan, a TruffleHog secrets scan, a Syft SBOM, a Cosign signature and a rebuild every 24 hours. It does not authorize containers, does not run or test them and does no static analysis, and registry1 allows no anonymous pulls | The Iron Bank FAQ |
| UDS Core's `core-base` layer (Istio, the UDS operator and policy engine) comes before every other layer, and layers are published as Zarf packages. Used only to compare options in decision 1 | The UDS functional layers page |
| UDS Core is AGPL-3.0 or a commercial licence; hardened and FIPS images and support are paid (UDS Premium); apps packaged by Defense Unicorns are licensed separately | The repository's licensing page and the UDS Premium page |
| Zarf is Apache-2.0, and its init package bootstraps a registry and uses a webhook that rewrites image references | pkg.go.dev and the Zarf init package page |
| RKE2's minimums, its systemd requirement, its air-gap files and methods, etcd snapshots and restore, Traefik by default in 1.36, and the retirement of ingress-nginx | RKE2 requirements, air-gap, backup and release pages |
| RKE2's certificates last 365 days and are renewed at start when within 120 days of expiry, its CAs last 10 years and are not renewed, and `rke2 certificate rotate` and `rotate-ca` exist | RKE2's certificates page |
| RKE2's automated upgrades: the system-upgrade-controller runs plans per group of nodes, by version or channel, with a set concurrency, cordon and drain, and a privileged upgrade job | RKE2's automated upgrade page |
| RKE2's network plugins: Canal by default, with Cilium, Calico and Flannel supported, WireGuard encryption available for Canal and Cilium, and the plugin to be chosen before the first start | RKE2's network options page |
| k3s sizing | The k3s requirements page |
| Gitea fetches actions from github.com by default, offers `self:` and `builtin:`, ignores `environment`, and cannot run actions that download tools offline | The Gitea Actions pages |
| Which Gateway API implementations are listed as conformant | The Gateway API site |
| MinIO's community edition is archived; Garage is AGPL-3.0 and lacks bucket policies, ACLs and versioning | The MinIO repository and a comparison article |
| CloudNativePG recommends the Barman Cloud Plugin, and the in-tree object store is deprecated since 1.26 | CloudNativePG 1.30 backup docs |
| Longhorn's guidance on replicas, disks and network | The Longhorn best-practices page |
| Bitnami ended its free PostgreSQL and Redis images on 29 Sep 2025 | A GitLab chart issue |
| cert-manager's built-in approver approves every request that names an internal issuer and can be switched off from 1.15; signers sign only Approved requests, which an external approver sets through an RBAC `approve` right | cert-manager's CertificateRequest page |
| trust-manager copies CA bundles into namespaces through a Bundle resource, and is Apache-2.0 | cert-manager's trust page and the trust-manager repository |
| step-ca answers ACME requests from any ACMEv2 client and can run as an online intermediate under an offline root | The step-ca introduction |
| VictoriaLogs is ready for production from v1.0.0, and the project claims it needs less RAM and disk than Loki and up to 30 times less RAM than Elasticsearch | The VictoriaLogs FAQ |
| Istio's ambient mode became generally available in 1.24 (Nov 2024), with a proxy per node, optional waypoints and Gateway API support | Istio's ambient announcement |
| NIST SP 800-52 Rev. 2 says TLS 1.2 with FIPS-based cipher suites must be supported and TLS 1.3 from 1 Jan 2024, and that the publication is under review | The NIST publication page (abstract only) |
| The DISA PKI FAQ does not say who may run a CA under the DoD roots. IdenTrust describes External Certification Authority certificates for individuals affiliated with organisations that deal with DoD. Two cyber.mil pages returned no text | The DISA PKI FAQ and IdenTrust's page on the DoD ECA programs |
| The RKE2 STIG, V2R1 of 24 Jul 2024: 23 rules (7 CAT I, 16 CAT II), checked by manual commands, with no SCAP content named | A mirror of the STIG (cyber.trackr.live), not DISA's own site |
| agent-sandbox's resources, licence and status | Its repository |
| kind's rootless Podman limits | The kind documentation |
| Licences: Apache-2.0 for RKE2, Flux, CoreDNS, cert-manager, step-ca, Dex, Kyverno, Falco, VictoriaMetrics and VictoriaLogs, Longhorn, Velero, Kopia, CloudNativePG and CouchDB; MIT for Gitea, Traefik and Terragrunt; MPL-2.0 for OpenTofu and SOPS; BSD-3-Clause for Valkey | Each project's own page, read on 14 Nov 2026. OpenTofu's comes from Wikipedia, step-ca's from Smallstep's knowledge base and VictoriaMetrics' from its documentation |
| Falco, Flux and CoreDNS are graduated CNCF projects; Longhorn and Kyverno are incubating; CloudNativePG and SOPS are sandbox projects | The same pages |
| The licences and jobs of the scanners (Grype, Syft, OSV-Scanner, Opengrep, Bandit, Ruff, Gitleaks, TruffleHog, ClamAV, OpenSCAP, hadolint, ShellCheck, yamllint, kube-linter, kubeconform, Conftest, Checkov, Cosign, ZAP, Nuclei, DefectDojo) | SAM's licence audit (`docs/dev/LICENSES.md`), read from each project's page on 6 Nov 2026 |
| Which scanners SAM carries and which are on at first, how a scan is run in the editor and in a pipeline, what a team can tune, and what no tuning can change | SAM's scanning guide (`docs/SCANNING.md`), written for this work and tested against SAM's own settings, not against a real scanner run |
| CouchDB replication sends only what the target lacks, keeps checkpoints and resumes from the last point of success, goes one way for each task, and runs over HTTP/1.1 with JSON documents | CouchDB's pages "Introduction to Replication" and "CouchDB Replication Protocol" |
| When two copies of a document change, CouchDB keeps both revisions, every peer picks the same winner by a deterministic rule, and the application settles it | CouchDB's page "Replication and conflict model" |
| CouchDB's storage is a "crash-only" design: committed data is never overwritten on disk, a partly flushed update is forgotten on restart, and apart from the header area no fix-up is needed after a crash | CouchDB's page "Technical Overview" |
| CouchDB is Apache-2.0, calls its replication the foundation of "Offline First" applications, and is also clustered. Its Apache Helm chart defaults to three nodes with persistent volumes off, and its README covers chart upgrades only | CouchDB's home page, and the chart's repository and README |
| CouchDB's upgrade guide describes a rolling restart across a cluster, one node at a time, "for a zero downtime upgrade", and says 2.x and 3.x are designed to allow mixed clusters meanwhile | CouchDB's page "Upgrading from prior CouchDB releases" |
| DDIL is expanded two ways: "denied, disrupted, intermittent and limited" and "disrupted, degraded, intermittent and low-bandwidth" | One vendor page that gives both |

**Not verified.** These are design, or my own knowledge, and the milestone named is where each is proved.

| Item | Proved in |
| --- | --- |
| RKE2 running in Docker or Podman containers | M1 |
| Podman as the node runtime, and the Docker plugin driving Podman | M1 |
| RKE2 and k3s switching off containerd's fallback to the original registry | M1 |
| `.localhost` names resolving in your browsers and operating system | M1 |
| OpenTofu and Terragrunt offline with a filesystem mirror and local modules; state locking on Garage | M1, M7 |
| Idle memory and CPU of every component, and whether Profile A fits the 6 GB target | M1, M5 |
| Falco's driver loading on a WSL2 or Docker Desktop kernel, and its footprint | M1 |
| VictoriaMetrics and VictoriaLogs: their footprint on a laptop, and how closely they answer Prometheus and Loki queries and alert rules | M1, M5 |
| Node-to-node encryption with WireGuard through RKE2's network plugin, and whether it works in container nodes | M1 |
| Flux reading the platform from an OCI artifact; SOPS with Flux; Gitea runner `builtin:` actions | M2 |
| The licences of Fluent Bit, age, Grafana, Helm, kubectl, Metrics Server and k3s, which I did not recheck, and every licence again at each release | Before M2, then by the gate at each release |
| Traefik with Gateway API and WebSockets; how fast the multi-address DNS fails over | M3 |
| step-ca issuing through cert-manager's ACME issuer behind the Gateway | M3 |
| The `suggest` flow: cert-manager with its built-in approver off and JDUB's own approver | M3 |
| RKE2 certificate renewal on a schedule, and whether `rke2 certificate rotate` can run server by server without an outage | M3 |
| The TLS suites and key sizes (I read only the abstract of NIST SP 800-52 Rev. 2) | M3 |
| A route to an intermediate CA under the DoD roots | Your PKI office, before M7 |
| Garage, RustFS and SeaweedFS with Velero, Kopia, CloudNativePG and Longhorn | M4 |
| BB core's package list against its current release | M0 |
| The footprint of each BB core package and of each lighter swap | M5 |
| Dex's limits (I know of no smart-card connector) and Gitea and the other apps signing in through it; Authservice without the mesh, which I assume is not needed because the apps speak OIDC themselves | M5 |
| The intake and automatic updates: signature checks, version rules, health gates and automatic revert | M5, M7 |
| agent-sandbox pause and resume and its behaviour on node loss; gVisor or Kata on your nodes; the Kubernetes default of 300 seconds before eviction from a lost node | M6 |
| A Kubernetes minor upgrade through the system-upgrade-controller from an offline bundle, with its privileged job admitted by the policy engine | M7 |
| Moving between providers and between CPU architectures; a `nodes-azure` module does not exist | M7 |
| Hardening levels on real images, scanner output formats for the coverage numbers, STIG content for each base image, the coverage settings' defaults, and Iron Bank's and Chainguard's access terms | M8 |
| SAM's helm button, the graceful tear-down and `jdub test run` | M9 |
| CaiN: whether RKE2 or k3s runs well as node containers on Docker Desktop, WSL2 and Podman, and the wrapper's use of the container socket on Windows | M1 |
| The provider-neutral lint, and the contract test of every adapter | M1, M7 |
| SAM's pipeline pinned into the JDUB repository, with the sameness test, and the scanner versions in SAM's image against the toolbox's | M0 |
| Overlays, `jdub eject`, site builds, the rebase of a patch queue onto a new release, `jdub app check`, and a floor under a project's scan rules | M5 |
| The development environment: toolchain images, package registries inside Gitea filled from a dependency bundle, scanners in the IDE, and a user building and deploying with no internet | M6 |
| SAM as a Core app in the DSOP: its policy enforced by Kyverno and access rules, the model service's footprint, the pipeline jobs, and the fault bench result for each model size | M9 |
| The four clusters: one network for each on every adapter, `jdub segments check`, promotion by digest between clusters, and a DSOP release rehearsed on a restored copy | M7 |
| DDIL: a transfer cut at random points, courier mode, priority classes in a short window, the CouchDB ledger after a power loss, the sync agent's mutual TLS, a clock step, stale scanner data, and a second site passing a release to a first | M7, M8 |
| CouchDB's memory footprint on an ops host, its behaviour with the chart's defaults, and a rolling restart of a three-node cluster | M7 |
| Any recovery time or recovery point | M7 |

**Also unchecked.** The six folders next to jdub on your Desktop (modules, pipelines, applications, documentation, rke2-image-builder and aws-node-termination-handler), which I carried on without. If `rke2-image-builder` already builds node images, M7 gets smaller. SAM's pipeline exporter, whose design I reuse, has been tested only with stand-in programs. I read BB core's package lists but not its charts or images, and I have not run any scanner or hardening step on a real image.

## Sources

The pages I opened, read on 14 Nov 2026. Inside the project I also read the SAM repository's design notes and code (`docs/dev/IAC.md`, `HA_NODES.md`, `ACCESS.md`, `TIERS.md`, `DEMO_PIPELINE.md`, `PIPELINES.md`, `docs/JDUB.md`, `docs/SCANNING.md`, `ci/`, `vars/pipeline.env`) and the jdub repository.

**UDS and Zarf**

- [UDS Core functional layers](https://uds.defenseunicorns.com/reference/uds-core/functional-layers/)
- [UDS Core overview](https://uds.defenseunicorns.com/reference/uds-core/overview/)
- [UDS Core prerequisites](https://uds.defenseunicorns.com/reference/uds-core/prerequisites/)
- [Resource configuration and high availability](https://uds.defenseunicorns.com/reference/configuration/resource-configuration-and-ha/)
- [UDS Core repository](https://github.com/defenseunicorns/uds-core), its [releases](https://github.com/defenseunicorns/uds-core/releases) and its [licensing page](https://raw.githubusercontent.com/defenseunicorns/uds-core/main/LICENSING.md)
- [UDS Premium](https://defenseunicorns.netlify.app/uds-premium)
- [Zarf init package](https://docs.zarf.dev/ref/init-package) and [Zarf on pkg.go.dev](https://pkg.go.dev/github.com/zarf-dev/zarf@v0.85.0)

**Kubernetes distributions**

- [RKE2 requirements](https://docs.rke2.io/install/requirements), [air-gap install](https://docs.rke2.io/install/airgap), [datastore backup and restore](https://docs.rke2.io/datastore/backup_restore) and [releases](https://github.com/rancher/rke2/releases)
- [k3s requirements](https://docs.k3s.io/installation/requirements), [air-gap install](https://docs.k3s.io/installation/airgap) and [releases](https://github.com/k3s-io/k3s/releases)
- [Talos quickstart](https://docs.siderolabs.com/talos/v1.13/getting-started/quickstart.md)
- [kind: rootless](https://kind.sigs.k8s.io/docs/user/rootless/)

**Entry traffic and names**

- [Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)
- [Gateway API implementations](https://gateway-api.sigs.k8s.io/implementations/)
- [The .localhost name](https://en.wikipedia.org/wiki/.localhost)

**CI/CD**

- [Gitea Actions overview](https://docs.gitea.com/usage/actions/overview), [comparison with GitHub Actions](https://docs.gitea.com/usage/actions/comparison) and [design](https://docs.gitea.com/next/usage/actions/design)
- [Gitea runner 2.0.0](https://blog.gitea.com/release-of-runner-2.0.0/)

**Infrastructure tools**

- [OpenTofu](https://en.wikipedia.org/wiki/OpenTofu)
- [Terragrunt releases](https://github.com/gruntwork-io/terragrunt/releases)

**Storage, backup and databases**

- [MinIO repository](https://github.com/minio/minio) and an article on [self-hosted S3 alternatives](https://glukhov.org/data-infrastructure/object-storage/self-hosted-s3-alternatives/)
- [CloudNativePG 1.30 backup](https://cloudnative-pg.io/docs/1.30/backup/)
- [Longhorn best practices](https://longhorn.io/docs/latest/best-practices/)
- [Velero releases](https://github.com/vmware-tanzu/velero/releases)
- [GitLab chart issue on the Bitnami change](https://gitlab.com/gitlab-org/charts/gitlab/-/issues/6089)

**Workspaces**

- [agent-sandbox](https://github.com/kubernetes-sigs/agent-sandbox)

**Core set and release gate**

- BB core's package lists: the pages titled "Packages" and "Package categorization" on its documentation site (the address is left out because it contains the name you asked me not to use)
- [Iron Bank FAQ](https://docs-ironbank.dso.mil/faq/)
- [RKE2 STIG, V2R1](https://cyber.trackr.live/stig/Rancher_Government_Solutions_RKE2/2/1), read on a mirror site and not on DISA's own
- [VictoriaLogs FAQ](https://docs.victoriametrics.com/victorialogs/faq/)
- [Istio: ambient mode reaches general availability](https://istio.io/latest/blog/2024/ambient-reaches-ga/)

**RKE2 operations**

- [RKE2 certificates](https://docs.rke2.io/security/certificates), [automated upgrade](https://docs.rke2.io/upgrade/automated_upgrade) and [network options](https://docs.rke2.io/networking/basic_network_options)

**Certificates and trust**

- [cert-manager: CertificateRequest approval](https://cert-manager.io/docs/usage/certificaterequest)
- [cert-manager: distributing trust](https://cert-manager.io/docs/trust/) and the [trust-manager repository](https://github.com/cert-manager/trust-manager)
- [step-ca](https://smallstep.com/docs/step-ca/)
- [NIST SP 800-52 Rev. 2](https://csrc.nist.gov/pubs/sp/800/52/r2/final), abstract only
- [DISA PKI FAQ](https://crl.gds.disa.mil/faqs) and [IdenTrust: DoD ECA programs](https://www.identrust.com/dod-eca-programs)

**DDIL and CouchDB**

- [What is DDIL?](https://www.rubrik.com/insights/ddil), which gives both expansions of the letters
- CouchDB: [Introduction to Replication](https://docs.couchdb.org/en/stable/replication/intro.html), [Replication and conflict model](https://docs.couchdb.org/en/stable/replication/conflicts.html) and [CouchDB Replication Protocol](https://docs.couchdb.org/en/stable/replication/protocol.html)
- CouchDB: [Technical Overview](https://docs.couchdb.org/en/stable/intro/overview.html) and [Upgrading from prior CouchDB releases](https://docs.couchdb.org/en/3.5.1/install/upgrading.html)
- [Apache CouchDB](https://couchdb.apache.org/), the [couchdb-helm repository](https://github.com/apache/couchdb-helm) and its [README](https://cdn.jsdelivr.net/gh/apache/couchdb-helm@main/couchdb/README.md)

**Licences and credits**

- [Falco](https://github.com/falcosecurity/falco), [Dex](https://cdn.jsdelivr.net/gh/dexidp/dex@master/README.md) and [Kyverno](https://github.com/kyverno/kyverno)
- [VictoriaMetrics and VictoriaLogs](https://docs.victoriametrics.com/victoriastack/)
- [Traefik](https://cdn.jsdelivr.net/gh/traefik/traefik@master/README.md) and [Gitea](https://github.com/go-gitea/gitea)
- [step-ca's licence](https://support.smallstep.com/what-is-the-license-agreement-for-step-ca-and-step), [cert-manager](https://github.com/cert-manager/cert-manager) and [CoreDNS](https://github.com/coredns/coredns)
- [RKE2](https://github.com/rancher/rke2), [Flux](https://github.com/fluxcd/flux2), [Longhorn](https://github.com/longhorn/longhorn) and [CloudNativePG](https://github.com/cloudnative-pg/cloudnative-pg)
- [Velero](https://github.com/vmware-tanzu/velero), [Kopia](https://github.com/kopia/kopia), [SOPS](https://github.com/getsops/sops) and [Valkey](https://github.com/valkey-io/valkey)
- [Terragrunt](https://github.com/gruntwork-io/terragrunt) and [OpenTofu](https://en.wikipedia.org/wiki/OpenTofu)
- SAM's licence audit for the scanners: `docs/dev/LICENSES.md` in the SAM repository
