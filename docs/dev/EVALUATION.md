# JDUB: evaluation, decisions and plan

Nov 14, 2026 · David

Build JDUB on RKE2 as its own product, shipped as one container like SAM and built by SAM's own pipeline, with a Core made of the BB core apps (the lightest pick for each job, the same in every profile), SAM in the DSOP at production level to repair what breaks, work in the pipelines and serve the dev team as its IDE, JDUB's own DNS, a real two-level private CA, and updates, backups and moves that run themselves wherever they safely can. k3s takes RKE2's place only if a measurement shows a small laptop cannot carry it. UDS Core is not used, and we build no distribution. At production level JDUB is four clusters, each in its own network segment: a DSOP, the DevSecOps platform that holds the forge, the pipelines, SAM and every core tool, and dev, staging and prod environments for developers' apps, with promotion forward only. It is built to keep working on a link that is denied, disrupted, intermittent or limited, such as a ship's, and it is cloud agnostic first, so losing one environment is a rebuild and not a redesign.

JDUB is air-gapped only, like SAM: every install, upgrade, backup and restore works from signed offline bundles in every profile, and nothing in the platform reaches for the internet. Every decision below was held to that rule and to your later asks: a Core as light as a small laptop allows, one release gate and one body of evidence for every image, never a self-signed certificate, and no manual step unless nothing else can do the job. A link that is poor or missing for long stretches must never stop a site (decision 17). Nothing is built yet and nothing here is validated. This document fixes the design and the order of work, and each milestone's test is what turns a claim into a fact. The jdub repository holds only a README, so nothing needs reconciling. I carried on without the folders next to it on your Desktop, so any earlier work there is unchecked.

*Status, 17 Nov 2026: the paragraphs above and the section "Where things stand" were written on 14 Nov, before any code. M0 and M1 are built, and M1 passed its acceptance run on a real Docker; [M1](M1.md) records what was built and what happened. Decision 18 and milestone M1b were added after that run, and the probe they rest on has since run three times on your PC; the decision says what it found. Decision 19, the JDUB Console, was accepted the same day, when you answered its questions, and is milestone M1c after M1b. On 16 Nov it was amended, and you accepted the amendment by answering "yes for decision 19": JDUB runs without any console and the console is SAM's. Nothing of it is built. Decisions 20 and 21 came after it, as design only: decision 20 on one provider contract and an empty account, and decision 21, on 16 Nov 2026, on identity and access, which replaces Dex and adds milestone M3b. Decision 22, the same day, on the apps by level and how JDUB stands to FedRAMP: its data, its check and its two pages are built, and the mapping on them is design only. Decision 23, the same day, on the release job that builds, signs, proves with no network and publishes the seed and the kit, came last, and is design only: nothing of it is built or tried. Decision 24, the same day, on throwaway clusters and test machines besides container nodes, came after that and is design only: a virtual cluster is the first thing to try, you answered its six questions that afternoon (five are decided and one is open), and nothing of it is built or tried. Decision 25, the same day, on how maintainers and customers get their Git accounts, came last, with an amendment to decision 8 on one pipeline path for every target, which is a recommendation and is not yet answered. You decided two things in decision 25 yourself: Gitea is for the maintainers of an environment only, and a customer's Git account is a seeded GitLab account. The rest of it is a recommendation with seven open questions. I tried Gitea 1.27.3 for it in a throwaway ([the trial note](GITEA_TRIAL.md)), and nothing of JDUB's is built for it. Decision 26, on 17 Nov 2026, on who administers the platform, who owns a tenant and how the first administrator starts, came after it as design only: you agreed to its model in your last message, you answered its first question the same afternoon, its other six questions are open, and nothing of it is built. What Keycloak does for it I tried on 18 Nov 2026, alone and outside Kubernetes, in a throwaway ([the trial note](KEYCLOAK_TRIAL.md)), after you approved the trial. Decision 27, on 18 Nov 2026, on a small management cluster that holds the sign-in and the maintainers' Git, came last, as design only: you proposed it and confirmed its design that morning, its five questions are open, and nothing of it is built or tried. It adds a fifth cluster at production level, so "four clusters" in the paragraphs above and in the decisions means the DSOP and the three environments, and it amends decisions 2, 21, 25 and 26. Milestone M1d, after M1c, builds it. Decision 28, on 18 Nov 2026, on the management cluster's own watching, came next, as design only: you asked that morning for logging and monitoring, a security mesh and an open-source SIEM there, and confirmed that they belong to JDUB and not to SAM. Its six questions are open, and nothing of it is built or tried. It puts Istio's ambient mode and Wazuh in that cluster at production level, adds milestone M5b, and amends decisions 2, 4, 12 and 27. Decision 29, the same morning, on one installer for SAM and JDUB, came last, as design only: you asked that one release make one offline installer that checks for Docker, Podman and WSL 2, brings what is missing, and unpacks everything in the right places with nothing to configure. Its seven questions are open, nothing of it is built or tried, and it amends decisions 18 and 23. Anything below marked as not verified is still open unless M1's page says otherwise.*

*Amended on 4 Dec 2026, at your messages of that morning (07:02 and 07:07), which rename the profiles and say what the two on a laptop are for. The text of this record keeps the names it was written with, and these are the names now:*

| In this record | Now | What it is |
| --- | --- | --- |
| A1, and A | `standard` | One node on your own computer, for quick tests: the cluster, its DNS and its storage, with the helper containers, and nothing else unless it is switched on. It is the one an AI agent starts |
| A3 | `local-dev` | Three logical nodes on your own computer: the logical high availability that Development, Staging and Production have, with only the essentials that matter when an app is tested (names, storage, Istio, certificates, policy, runtime security, and the logs and metrics that let a person test their own logging setup). A database, a cache, backups and delivery from Git are there and off |
| B | `development` | RKE2 on real machines or in a cloud account such as AWS or GCP. JDUB's own testing on a full cluster is meant for this one |
| C | `staging` | The rehearsal before production |
| D | `production` | Production |
| the DSOP | `dsop` | The cluster that holds the pipelines and the workspaces |
| the cluster `jdub-a` | `jdub-local` | A cluster made under the old name keeps it until it is destroyed, and the commands find it |

*A, A1 and A3 still work as aliases, because SAM's helm button runs `jdub up --profile A`. Decision 9 holds with the new names: one node is the default and three logical nodes are on request. What changes is that `local-dev` is no longer the same cluster with three nodes: it carries the essentials above, and the apps page has a column for each of the two, so that the difference is shown there. `standard` and `local-dev` are the two profiles built in M1; `development`, `staging`, `production` and `dsop` arrive with M7 and are only named today, and the fleet files already use those four kind names. Not decided: whether `local-dev` should run RKE2 in place of k3s (nothing has measured it, and k3s stays), and the third thing your 07:07 message may have meant, which ended at "or".*


*Amended on 4 Dec 2026 by decision 31, at your messages of that morning from 09:21: the repository's folders for the cluster's files are now one folder, `iac/`, with `iac/config` for you and `iac/shipped` for JDUB. Where this record names `live/`, `modules/`, `platform/`, `core/`, `lib/`, `workspaces/` or `overlays/`, read the folder that decision 31 gives.*

*Amended on 3 and 5 Dec 2026 by decision 35, at your messages of 3 Dec (the scanners to keep and to drop) and of 5 Dec at 07:54 and 08:02: the programs that scan, check and sign are one list, and it is JDUB's (`vars/tools.env` and its two lock files). Semgrep, TruffleHog, Bandit, OSV-Scanner, kube-linter, ZAP and SAM's NeuVector scan job are out, and Opengrep, Gitleaks, Ruff's security rules and Nuclei are in. On 9 Dec 2026, at your message of 18:49, NeuVector's scanner came back for one job of JDUB's own, the scan of the images in its seed (see the paragraph "The scan of the images" in decision 35); SAM's scan stays Grype. Where this record names one of the five tools that are out, or says that SAM's image carries the scanners or that the toolbox image carries "the same programs" as SAM's, read the list of decision 35.*

*Amended on 11 Dec 2026 by decision 35, at your message of that day at 08:44: the toolbox image, the host kit and every runner carry, besides the programs of the lock files, the programs that the jobs and the release start and that the system holds (`zstd`, the command of the container engine, `git`, `bash`, `openssl`, `gh` and Python with its `venv` module). They are one list, `vars/host-programs.env`, and a test keeps it whole. Where this record says that the toolbox image carries the programs of the lock files and nothing else for scanning, read "and the programs of that list".*

*Amended on 11 Dec 2026 by decision 35, at your messages of that day at 11:37 and 13:11: the toolbox image of decision 15 now has a recipe (`image/Containerfile`), and SAM's jobs that build and scan an image run on it under SAM's names (`build-image`, `image-secrets`, `grype`, `sbom`, `neuvector-scan` and, since that evening, `image-hardening` and `image-unauthorized`). Where this record says that JDUB builds no image, or that its jobs for an image are off, read the paragraphs "The image of JDUB" and "The two checks of what is in the image" in decision 35: seven of SAM's nine jobs for an image run on it, and it has never been built with a real engine, so it is a skeleton.*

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
| 3 | Do you need smart-card (CAC) login, or users who sign themselves up? | **Answered on 15 Nov 2026:** nobody signs themselves up, and only a maintainer creates people (decision 26 makes that a deployer). Smart cards come later, through Keycloak's X.509 sign-in. Keycloak is the one identity and permissions store from the DSOP down, and it is off by default on a laptop (decision 21; decision 27 puts it in a management cluster and asks again, in its question 1, whether a laptop runs it by default). | Dex's own accounts are only a name, an email and a password, and its documentation names no groups, roles or admin screen, which the rules you gave need, so it is dropped. Keycloak costs 1,250 MB of RAM by its own sizing page, about a fifth of the laptop target, which is why a laptop leaves it off unless asked. |
| 4 | Backup target software? | Garage on the ops host in every profile (in A, one small container next to the registry), so backup and restore run the same way everywhere. A folder or NFS share is the fallback if RAM is short. | MinIO's community edition was archived on 25 Apr 2026, so my earlier storage answer needs this replaced. Garage is AGPL-3.0; SeaweedFS and RustFS are alternatives. |
| 5 | Do you have Iron Bank (registry1) credentials? | Optional. Without them the release gate takes the upstream image by digest and hardens it (decision 13), so no release waits for an account. With them, Iron Bank images can be used per image. | You asked that a release not rely on an account. Registry1 allows no anonymous pulls, and an automated pull needs a robot-account request. |
| 6 | Does SAM start JDUB? | Only when you press its button. SAM's JDUB button (the helm wheel) runs `jdub up`, `jdub down` and `jdub destroy` and opens the Gitea pipeline; JDUB works the same without SAM. One exception is proposed in decision 27: SAM may start a management cluster that exists and is stopped, after asking you one question. After `jdub up`, the nodes restart with the machine until `jdub down`. On Windows with the host kit they come back with the next `jdub` command instead (decision 18). | You are fine with JDUB persisting when SAM starts; I want the lifecycle to be your choice, not a side effect. |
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
| 13 | Build Core from the lightest app that does each job, starting from BB core's list | Taking BB core whole, with a mesh, Prometheus, Loki and the rest | You asked for a deployment that fits a small laptop. Each departure and its reason is in decision 4, and M5 measures them against BB core's own choices. |
| 14 | Leave the service mesh out of the base | Istio in every profile, which is BB core's default | A sidecar mesh puts a proxy in every pod. Istio's own post says its ambient mode (stable since 1.24) cuts that overhead with a proxy per node instead, and I have measured neither on a laptop. Gateway API handles entry and default-deny network policy handles isolation; a mesh stays an optional add-on. Decision 28 amends this: the management cluster gets Istio's ambient mode at production level, and its question 2 asks whether the other production-level clusters take it by default. A laptop left it off. Amended again on 4 Dec 2026 (decision 4): the entry is Istio's gateway in every cluster, so every cluster runs its own Istio control plane, and whether the mesh runs beside the gateway is the `mesh` setting of the fleet file, which its sample sets to `ambient` for all five clusters. What that weighs on a laptop is for M1 to measure. |
| 15 | Make Keycloak the one identity and permissions store from the DSOP down, and leave it off by default on a laptop | Dex alone, with Keycloak only for smart cards or self-registration, which was my first plan | The rules you gave on 15 Nov need people, groups and roles that a maintainer edits in one place. Dex keeps none of them that its documentation names, so it could only sit in front of Keycloak, and two identity products are two things to test (decision 21). Decision 27 moves it into the management cluster and asks again whether a laptop runs it by default. |
| 16 | Serve a wildcard zone from JDUB's own CoreDNS | A DNS record per app, or a cloud DNS service such as Route 53 | A new app needs no DNS change, and no provider service is involved (decision 6). |
| 17 | Run a real two-level CA, with renewal that is automatic for ordinary certificates and waits for a person on the risky ones, and never use a self-signed certificate | cert-manager's self-signed examples | A self-signed certificate teaches users to click through warnings. Decision 6 has the chain, the rotation classes and what a DoD CA can honestly mean. |
| 18 | Harden the upstream image ourselves, and use Iron Bank or Chainguard images only where you have access | Taking their images as shipped | A release then depends on no account, and the evidence shows exactly what we did (decision 13). |
| 19 | Make updates, backups and moves run themselves, each with a snapshot, a health gate and a pause switch | A runbook that a person follows | You asked for no manual step unless nothing else can do the job. What must stay manual is listed in decision 9 with the reason. |
| 20 | Build JDUB's own container with SAM's pipeline, as a pinned and checked copy | Writing a second, similar pipeline for JDUB, which was my earlier plan | You asked that the pipeline that produces JDUB be the same as SAM's. Two gates drift apart, and a shared one gets every fix once (decision 15). |
| 21 | Let people change JDUB through settings, overlays, extensions and a patch queue that the pipeline rebases onto each release | Editing JDUB's files in place, or forking | An edited file blocks every update, and a fork makes the operator the maintainer. The ladder keeps automatic updates the default and still lets the code change (decision 15). |
| 22 | Put SAM in the DSOP cluster at production level, as the repair agent, a helper in the pipelines and the dev team's IDE, under a policy file, and use the person's own SAM in a local build | Keeping SAM a laptop client only, or putting it in every cluster | You asked for fixes that happen by themselves, for SAM in the cluster at production level only, and for an IDE for the dev team. The platform's own repairs (rollback, restore) stay deterministic, and SAM adds reading a failure and proposing a fix that the same gate proves (decision 16). |
| 23 | Make cloud agnostic the first rule after the air gap, enforced by a lint | Using each provider's managed services where they look cheaper at first | A managed service turns a move into a rewrite, and being able to move is the point (Cloud agnostic first). |
| 24 | Name the two building blocks: CaiN for a machine and ABLE for an app | Leaving them as unnamed adapter and chart conventions | A name is something a test can check: an adapter passes the `nodes` contract, and an app passes `jdub app check` (decisions 3 and 4). |
| 25 | Split production level into four clusters, a DSOP and dev, staging and prod, each in its own network segment, with promotion forward only | One production-level cluster that holds both the factory and the apps, or an environment that carries its own forge | You described dev, staging and prod as the places where developers push and test, with every core tool and PaaS app in a DSOP cluster, segmented like VPCs, and nothing promoted onto the DSOP. A factory inside the thing it deploys cannot be rebuilt when it breaks (decision 2). Decision 27 adds a fifth cluster, the management cluster, which holds the sign-in and the maintainers' Git and no customer code. |
| 26 | Treat a link that is denied, disrupted, intermittent or limited as normal: one signed file format for link and courier, a fixed priority order, and a small CouchDB ledger of what each side lacks | Assuming a good link, or only a carried drive | You asked that a ship's apps be brought up to date at once when a link appears, and suggested CouchDB. Everything a site runs is already local, so the new part is a transfer that resumes, goes in priority order and applies itself (decision 17). |
| 27 | Bring the engine, a base system and Python with JDUB, and check the few things that cannot be brought | Telling the person to install Docker and Python first, which is what M1 does | You asked that nobody should have to worry about dependencies, for SAM and for JDUB, "like a real program". The first run on Windows showed the cost of the other way: no Python, a Store shortcut that is not Python and a window that closed at once. A kit that makes its own small Linux on Windows needs nothing but WSL 2 itself, which it can also bring with an administrator's approval, and says plainly what cannot be brought (decision 18; decision 29 widens it to one installer for SAM and JDUB). |
| 28 | Make the cluster console a part of JDUB, with k9s, its settings and the cluster list in it, a window of its own when JDUB is alone, and SAM's JDUB view using it | Keeping the console in SAM and leaving JDUB alone with `kubectl`, which is what "Where things stand" says | You asked that JDUB's console hold the k9s dependencies SAM has today, with buttons for what k9s does and extras it lacks. Two owners of one list of clusters drift apart, and after the host kit JDUB on its own has no way to look at a cluster (decision 19, accepted as milestone M1c). |
| 29 | Drive every cluster and app from one reviewed access file and one command, and protect a customer's seeded limits with a policy of the cluster's own | Handing out kubeconfigs and app accounts by hand, or trusting a customer's own `admin` role not to remove a network policy | You asked that a customer reach only their own namespaces and that a maintainer add people in one place. Kubernetes' `edit` and `admin` roles can write NetworkPolicies, so a seeded default-deny is not safe by roles alone (decision 21). |
| 30 | Keep the map from apps to NIST, ISO, the DoD guides and FedRAMP as checked data, with the two pages made from it and a lint check | Writing the apps table and the FedRAMP page as prose, which was the plan when you asked | Prose cannot say that an id is not a control, that a link was never opened or that a count is out of date, and the site would need a copy of it. A page that is made from checked data cannot drift, and each page says "designed, not tested" until something has been assessed (decision 22). |
| 31 | Make one release job, run on a tag, that builds the seed and the kit, works the assurance flags out from the gate's results, signs, proves the signed files with the network blocked and publishes only on a pass, and publish the key's fingerprint apart from the release | Publishing by hand, flags typed into the code, and the fingerprint in the release notes | You asked that a release not be published unless it passed, and that the key be told apart from the files it vouches for. A person forgets a step and a typed flag can be wrong, and whoever can replace a release can replace the notes beside it (decision 23). Decision 29 adds the installer folder to that job, and the hash of each release's signed list to what is published apart. |
| 32 | Keep disposable namespaces, container nodes and virtual machines, and add a virtual cluster (the open-source vCluster, after a trial) as the first choice for a person who wants a cluster of their own to test an app in, in dev | Making one tool the main source of every cluster | You asked whether a virtual cluster could be JDUB's main source, because it gives a developer a quick throwaway with no extra nodes and no root. It needs a host cluster, shares the host's kernel and cannot test nodes, and its stronger mode needs the vendor's platform, so it fits one job well and the others not at all (decision 24). You answered its six questions on 16 Nov 2026: five are decided, and the sixth, how test machines are made, is open. |
| 33 | Keep JDUB free of any console, with `jdub clusters` and `jdub open k9s` as its whole way to look at a cluster, and let SAM's JDUB view be the console | Making the console a part of JDUB with k9s, tmux and a strip (row 28), which you accepted on 15 Nov | You said that JDUB's repository should run without any console, so that someone could clone it, follow its rules and run, and that SAM incorporates the console for ease of cluster management. A console in JDUB would be one more thing to carry, pin and test for a person who may never open it, and SAM already has the screens and the person's marks (decision 19, amended and accepted on 16 Nov 2026) |
| 34 | Run the same pipeline definition and job scripts on every target, on Gitea for the maintainers and on GitLab for the customers' throwaways, with the gate and the identity as the only differences | A cluster made by hand on a laptop and a forge for production, or customers in the platform's own Gitea | You asked for parity between local, dev and prod, and then said that Gitea is for the maintainers only. A path that differs between local and prod is tested nowhere, and a customer in Gitea would sit beside JDUB's code (the amendment of decision 8, and decision 25). It is a recommendation and you have not answered it |
| 35 | Make a person's accounts and Git credential before they first sign in, and keep the credential in one folder that `git` and SAM both read | Letting people make their own Gitea account on first sign-in, make their own token and paste it into each tool | You asked that maintainers be seeded already signed in, and that a customer's GitLab account exist from the moment their user does. A first sign-in that makes an account lets anyone with a Keycloak login make one, and a pasted token is a secret in each tool's own place (decision 25). Tried on Gitea 1.27.3 only, with a stand-in for Keycloak |
| 36 | Make the deployers the only administrators of the platform's apps, through one group, and call a customer's top role owner, with full control of their own space and no administrator right in any app | Letting every maintainer be an administrator in each app and calling a customer's top role admin, which decision 21 did | You said that only the deployers are admin in the platform's apps, that a customer never is, and that a customer has full control of what they make. "Admin" meant two things, Kubernetes' role in a namespace and an app's own administrator, and a name that cannot be read both ways stops a customer's role being mistaken for a platform one (decision 26) |
| 37 | Start the first administrator from a random one-time credential that is shown once and is removed when a deployer has a second factor, and after 72 hours at the latest | A default password that is the same on every install and is changed at the first sign-in, which you suggested | A published password is a known password, and anyone who has read the documentation could sign in to a new DSOP before its owner. DISA's STIG item V-222409 asks that temporary accounts be removed or disabled 72 hours after they are made, and V-222536 asks for at least 15 characters, which is the figure you named. Keycloak makes a temporary administrator for its first start, and its operator keeps that password in a Secret, which JDUB makes and deletes with the account. Read, not tried (decision 26) |
| 38 | Make each person's account in each app from the access file, with one service identity for each app that the reconciler holds and people never sign in with | One service account that all of SAM's administrators sign in with in every other app, which you raised | It meets your aim, that nobody makes accounts by hand in each app, and it keeps each person named in each app's own log and removable with one disable. NIST's AC-2(9) and IA-2(5) and SAM's own identity note go against a shared administrator login (decision 26) |
| 39 | In prod, give a customer's owner `view` by hand and let their changes arrive through the pipeline | `admin` in their own namespaces in prod, as decision 21 has it | An app reaches staging and prod only by promotion through the gate (decisions 2 and 9), and NIST's CM-3 and CM-5 ask for changes that are reviewed and for restricted access to make them. SAM's access note made the same call for prod and said that the owner's words left it open. You answered on 17 Nov, "They or SAM can make edits, but it should go through a pipeline" (decision 26, question 1) |
| 40 | Make a small management cluster the first thing JDUB makes, in every shape, with Keycloak and the maintainers' Gitea in it and nothing that runs customer code, one for each DSOP | Keycloak and Gitea in the DSOP, a laptop with one cluster and Keycloak off, which decisions 2, 21 and 25 had | You asked whether Keycloak, the gatekeeper for all users, belonged in a small cluster of its own with Gitea beside it, started by JDUB and used by SAM, and you said the shape should be the same everywhere. The sign-in is then up while the DSOP is rebuilt, customer code never runs beside it, and a laptop has the production shape. The cost is a fifth cluster, four more machines at production sizes (a design count) and a second control plane on a laptop that I have not measured (decision 27) |
| 41 | Let SAM start a stopped management cluster after asking one question, and never make one, never start another cluster this way and never start it in an unattended job | SAM starting JDUB only when a button is pressed, or SAM starting any stopped cluster | You said that SAM may need to autostart that part when running. One question keeps the rule of SAM's helm module in spirit, and the limits keep the loosening to the one cluster that sign-in and Git wait for (decision 27) |
| 42 | Make the realm's second factor a copy of Keycloak's browser flow with the one-time-password step required, and close the password grant for every client with a client policy | The `Configure OTP` default action alone, which decision 26 offered as the other way | In the trial of 18 Nov (Keycloak 26.8.2, alone, in development mode) the default action missed a person made before it was set and did not come back when an administrator deleted a credential, and the password grant gave a token with the password alone to a person with no second factor. The copy and the policy stopped both (decision 26, "The trial of Keycloak 26.8.2") |
| 43 | Put a service mesh, Istio's ambient mode, in the management cluster at production level, with its certificates from JDUB's own CA, and let the other clusters take it by default once M5b has measured it (question 2) | Leaving the mesh out of every cluster's base, which row 14 said | You asked for a security mesh in the management cluster, since it is still a cluster. That cluster holds the sign-in and the maintainers' Git, so identity and rules between its pods are worth their cost there first, and ambient mode needs no proxy in each pod. The cost is a proxy on each node, istiod and a CNI agent, which I have not measured, and a mesh failure there is a sign-in failure (decision 28). Amended on 4 Dec 2026: the sample of the fleet file gives all five clusters the mesh, since Istio's gateway is the entry in each (decision 4) |
| 44 | Add a SIEM, Wazuh, to the management cluster, fed one way by an agent on every node and ops host through a new `events` opening, with no active response of its own (a SOAR may respond, decision 28 as amended on 3 Dec 2026), and keep each cluster's own metrics and logs | No SIEM, or one central store for every cluster's logs | You asked for a free, open-source SIEM like Wazuh, or like Splunk. One central collector of security events survives the loss or wipe of a node, and a central log store would hold every tenant's data in one cluster and send it across the segments. Wazuh passes the licence rule, and its pages document an install and a vulnerability update with no internet. Read, not tried (decision 28) |
| 45 | Keep the mesh and the SIEM in JDUB and its seed, off on a laptop unless asked, with nothing of them in SAM, and take each image from upstream by digest through the gate, or from Iron Bank where that is the better start | Putting the weight in SAM, or taking Iron Bank's images as shipped | You said it belongs to the JDUB deployment, apart from SAM, which keeps SAM light, and that an image need not come from Iron Bank if the pipeline scans, patches, STIG-checks, hardens and mitigates before a release, unless Iron Bank is the better start, since it does part of that already. That is decision 13 as written (decision 28) |
| 46 | Make one release produce one offline installer folder that holds the kit, JDUB, the seed and SAM's offline folder, with a thin entry for each system in front of one program and one signed list over all of it | Two installers, one for each product, which is what the design had until now | You asked for one installer that checks for Docker, Podman and WSL 2, brings what is missing from the folder, unpacks everything in the right places and needs no configuration, and you asked whether the JDUB installer would do only JDUB. One folder carries both, and each part still installs alone (decision 29) |
| 47 | Use an engine that already works before the kit brings one, send a Red Hat family host with no engine to the site's own Podman, and make rootless Podman the default for a part only when that part's trial has passed | Always bringing a Docker, or making rootless Podman the default for everything now | You asked whether to default to rootless Podman, and to Docker where nothing is installed. Red Hat calls Docker from upstream unsupported in RHEL 9, and a Kubernetes node in a rootless container needs cgroup v2 with delegation, is experimental in k3s and is not mentioned in RKE2's quick start, which says its install runs as root. I have tried none of it (decision 29) |
| 48 | Make post-quantum key exchange a setting of the fleet for every channel that has a tool for it today, keep secrets on SOPS with age's hybrid recipients, and make no new tool | A separate tool made from SOPS, or a fork of it, in a public repository of its own | You asked for post-quantum encryption on all traffic and every way in, for SAM and JDUB, and for the secrets that go into a vault, and then whether to make a tool called ABLE "unless a tool already exists". SOPS 3.13.0 already takes post-quantum recipients, and ABLE already names an app bundle (decision 30) |
| 49 | Make the management cluster the global control plane: `jdub init` makes it (provider: this computer or a named provider such as an AWS account, or join one that exists; shape: light or HA, and HA by default for any provider but this computer), it holds the secrets store (OpenBao, with External Secrets in each cluster), it collects every cluster's metrics, logs and traces beside the security events, and SOPS keeps only the bootstrap and recovery bundle | Secrets in Git with SOPS and no server, each cluster's metrics and logs kept in that cluster only, a management cluster that `jdub up` makes with no say in where, and SAM that never makes it (decisions 4, 27, 28 and 30) | You asked for the management cluster to be responsible for users, access, secrets, logging, metrics and monitoring as the global control plane, for one init that makes it light or HA and is told where, for one cluster and not two, and for SAM to bring it up by itself. It is the one cluster that is always on and backed up, which a secrets server needs, and it already holds the sign-in that the store trusts. The cost is a bigger cluster to size, and one place where a breach reaches every tenant's logs (decision 32) |
| 50 | Find a machine's base image by what it is (`image: auto`) and check it at first boot, with no container engine in a node's image and no custom image required | Typing an image ID, or a node image that JDUB builds and imports as an AMI (the early text of the air-gapped section and decision 9) | You asked whether a provider such as AWS needs an AMI with Docker in it, and whether any available AMI of the system we need could be enough. It can, when the system is one that the kit has packages for (decision 33) |
| 51 | Keep each cluster's own control plane, and treat hosted control planes in the management cluster as a later trial for throwaway and dev clusters | Making the management cluster the control plane of the DSOP and the three environments, which would then hold worker nodes only | You asked whether that could save cost. It would not be RKE2, it makes every cluster wait for the management cluster, and in the small shape it saves no machine (decision 33) |
| 52 | Add a fourth scope to the STIG checks, the operating system of a machine, and allow CaiN on EC2 only for throwaway clusters | Three scopes that leave the operating system of a real machine to nobody, and CaiN with no word about EC2 | You asked whether the hosts of CaiN on EC2 need hardening. They do, and with a stock image and the kit nobody else does it (decision 33) |
| 53 | Make a JDUB node image (a hardened system, RKE2 and its air-gap images, the first-boot check) the way a production machine starts at a provider, built from a recipe in `iac` and imported once by a person, found by its tags (`image: jdub`), with `image: ID` for a site's own image and `image: auto` for try-outs | The stock image and the kit as the only path (decision 33), with a custom image as an optional speed-up (decision 20) | You said that we may have to bring a hardened image that is imported by hand into each provider and is always up to date. In an air gap the stock path needs an offline package mirror and `rke2-selinux` put in by hand, and the hardening happens on the machine (decision 34) |
| 54 | Build the image with an open tool: nothing newer than Packer 1.9.5, and a trial of osbuild's image-builder and of the Defense Unicorns RKE2 templates | Packer of any version, because the RKE2 templates are written for it | You said to use the RKE2 image-builder templates for Packer. Packer has been under the Business Source License since 1.10, and the CNCF's board ruled that it is not open source (decision 34) |
| 55 | Keep RKE2's control plane in each cluster, and get failover, backup and quick recovery from three servers in three zones, etcd snapshots in the management cluster's store and a replacement from the image | Hosted control planes for the RKE2 clusters | You asked whether hosted control planes can work with RKE2. As far as I could read they cannot: an RKE2 node joins through an RKE2 server's supervisor, and SUSE's own hosted control plane is built on K3s (decision 34) |
| 56 | Start every cluster from one image built from one recipe: a machine at a provider from its disk form, a CaiN node from its container form, with a test that the two hold the same package list and file hashes | Local nodes on the k3s project's own image, a different base from a production machine (decision 3) | You said that everything local and in production should use the same base image so that testing is representative, and that a secure image is still needed for providers. A container cannot test the kernel, so the container form proves the layers above it and the disk form stays the production path (decision 34) |
| 57 | Make RKE2 in CaiN the aim for local clusters, after a trial of RKE2 as a container, with k3s on the same image as the fallback for local and throwaway clusters | k3s as the distribution of every local cluster, with RKE2 only if M1 showed that it fits (decisions 1, 2, 3 and 12) | You said that local and throwaway clusters can still be k3s but with the image of the main clusters, and then that ideally RKE2 in CaiN makes it easier for both. RKE2 in a container is not proved and needs 4 GB a node at its documented minimum, so the trial comes first (decision 34) |
| 58 | Treat a STIG on the base as one of six layers that make RKE2 secure, keep the recipe able to change base, and score a base that has no certified STIG content (Rocky Linux) against its closest content, as a score and not a certification | A STIG on the base image as the whole of the hardening, and a Rocky Linux image that could be called certified | You asked whether only the STIGs on the base make RKE2 secure and whether we can STIG Rocky and use any distribution. DISA has no operating system STIG for Rocky Linux as far as I found, and Rocky's scanner content is RHEL's with changes (decision 34) |
| 59 | Make the programs that scan, check and sign one list that is JDUB's (`vars/tools.env`, two lock files written by `jdub ci pin`, one installer in the program a release ships), run the same programs on a runner and give them to a customer from a release folder, and take SAM's own copies out | Two lists, JDUB's and SAM's, kept alike by a test, with the scanners in SAM's image (decisions 13, 15 and 16) | You asked why Nuclei was off when the tools for the pipelines were already chosen, and then that all the scanning tools be JDUB's, extracted out of SAM, the same ones on the runner and at the customer, so that SAM is lighter in a cluster as an agent. Two lists are the duplicate you did not want (decision 35) |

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
| Operating-system packages | Baked into the node image of a container node, and into the JDUB node image of a machine at a provider (decision 34). On a machine that starts from a stock image they are installed at first boot from the kit's offline repository for that system (decisions 20 and 33). They include the iSCSI and NFS clients for Longhorn, time sync and SELinux policy where used |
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
| Secrets, identity and keys | The provider's secret store, IAM and key service | SOPS with age, Keycloak and step-ca |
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
| Entry | Istio's gateway | Apache-2.0 | Istio is also the mesh where a cluster turns it on (decisions 4 and 28) |
| DNS | CoreDNS | Apache-2.0 | A graduated CNCF project |
| Certificates | cert-manager; trust-manager; step-ca | Apache-2.0 | |
| Identity | Keycloak | Apache-2.0 | Off by default on a laptop (decision 21) |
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
| Cluster tools | Helm; kubectl; k9s; kubelogin | Apache-2.0 | |

I read the platform licences on each project's own page on 14 Nov 2026, except for four that I did not recheck today: Fluent Bit, age, Grafana, and Helm and kubectl. Keycloak's and kubelogin's I read from their licence files on 16 Nov 2026. CouchDB's I read on its own home page and in its Helm chart's repository on 14 Nov 2026. Trust-manager and Garage I read earlier in this work. The checks' licences come from SAM's licence audit, read from each project's page on 6 Nov 2026. A licence can change in a later release, so the gate reads them again for every release. The credits shown to users are generated from each release's bill of materials, so the list cannot drift from what ships. That generator is design, and M8 builds it.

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

**Five clusters at production level.** The stack below is built once for each cluster. A local build is one cluster beside the management cluster. At production level JDUB is five, each with its own ops host and its own network segment: the DSOP, which holds the pipelines, GitLab where it is wanted, SAM and its workspaces, the dev, staging and prod environments, which hold developers' apps (decision 2), and the management cluster, which holds Keycloak and the maintainers' Gitea and nothing that runs customer code (decision 27).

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
    L4["<b>4 Platform</b> · owner: Flux<br/>Flux, Gateway (Istio), DNS (a CoreDNS zone), certificates<br/>(cert-manager, trust-manager, step-ca), storage, backup engine,<br/>identity (Keycloak), policy (Kyverno), metrics and logs<br/>(VictoriaMetrics, VictoriaLogs), runtime security (Falco),<br/>and Istio's mesh (ambient) where the cluster turns it on"]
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
| 4 Platform | Flux, Gateway (Istio), DNS (a CoreDNS zone), certificates (cert-manager, trust-manager and the step-ca authority), storage, backup engine, identity (Keycloak), policy (Kyverno), metrics and logs (VictoriaMetrics and VictoriaLogs), runtime security (Falco), and Istio's mesh (its ambient mode) in the clusters whose `mesh` setting turns it on (decisions 4 and 28) | No | Platform bundle |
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

**Two checks before this is final.** The bundle tool must stay small: if `jdub bundle` needs more than loading, verifying and listing OCI content, adopt Zarf or Hauler (Hauler is listed on RKE2's own air-gap page) instead of growing our own. And M5 measures the Core set against BB core's own choices (Istio, Prometheus and Loki) on the same laptop, so each departure in decision 4 rests on a measurement and goes back to BB core's choice if it saves too little.

## Decision 2: Profiles, the four clusters at production level, and logical HA

*Amended by decision 27 on 18 Nov 2026: production level has a fifth cluster, a small management cluster that holds Keycloak and the maintainers' Gitea and no customer code, in a segment of its own, `mgmt`. Where a line below still says four clusters, it means the DSOP and the three environments. The rows that said where Keycloak and Gitea run, what stops when the DSOP is down, how many clusters there are, the segments file, the `sign-in` opening, the machine counts and the cost are reworded below, and the figure shows the fifth. Where this decision and decision 27 differ, decision 27 wins.*

*Amended by decision 28 on 18 Nov 2026: a new opening, `events`, carries a Wazuh agent's events from each node and ops host of the DSOP and of the environments to the SIEM in the management cluster, and the figure and the table of openings show it. The agent opens the connection, so the management cluster still starts none of its own. Where this decision and decision 28 differ, decision 28 wins.*

*Amended on 3 Dec 2026, at your yes to question 11 of the cluster map (draft 6, answer 21): a segment is a name for one cluster's machines inside the fleet's one network, and no longer a private network of its own. The provider's subnets, address ranges and access lists separate nothing: on AWS the adapter makes one VPC for the fleet, and the walls are JDUB's own, which are a firewall on every machine, an IPsec tunnel in FIPS mode between the ops hosts of two segments only where an opening names that pair, and default-deny network policy inside each cluster. The paragraph on segments, the example file and the first item under how the walls are enforced are reworded below, and where this decision and this amendment differ, the amendment wins. Nothing of it is built or tried: the cluster map's checker validates the two files only, and whether EC2 honours a next hop inside one subnet is not checked, with IPsec from host to host as the fallback.*

*Amended on 4 Dec 2026: the profile names changed (A1 and A are `standard`, A3 is `local-dev`, B, C and D are `development`, `staging` and `production`); the table at the head of this record maps them, and the text below keeps the names it was written with.*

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
| Identity | Keycloak, in the management cluster (decision 27). Whether it runs by default is that decision's question 1, and `jdub app install keycloak` turns it on where it does not | The management cluster's Keycloak, through the `sign-in` opening (below) | Same as B | Same as B |
| Core set (decision 4) | The full set in its light preset: one replica each, short retention, no Grafana | Layer 4 at production sizes. The Core and PaaS apps run in the DSOP | Same as B | Same as B |
| Forge | Gitea, in the management cluster (decision 27) | None here: the management cluster's Gitea, and GitLab as a PaaS app in the DSOP when wanted | Same as B | Same as B |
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
| What runs in it | Layers 0 to 4, the Core apps and the PaaS apps: GitLab where wanted, the tenant runners, the release gate, the documentation, and SAM with its workspaces (decision 16). Keycloak and the maintainers' Gitea are not here: they run in the management cluster (decision 27) | Layers 0 to 4 and the developers' apps. No forge, no runner and no SAM |
| What is promoted into it | Nothing. It is not in the promotion chain | An app, forward only: dev, then staging, then prod |
| If the other side is down | The environments keep running. What stops is new builds and promotions, and each environment's ops host keeps a break-glass way in. New sign-ins no longer wait for the DSOP: they wait for the management cluster (decision 27) | The DSOP keeps working, and promotions to that environment wait |
| Size | Production sizes, like D, because every other cluster depends on it to change | The sizes in the table above |

**Fewer clusters.** Four is the full shape of the DSOP and the environments, and five with the management cluster of decision 27. A smaller shape is allowed and `jdub status` names it: the DSOP and dev sharing one cluster (three clusters, four with the management cluster), or Profile A (one cluster that is the factory and the environment together, with no segments inside it, and the management cluster beside it, so two). Two rules have no exception: prod never shares a cluster with the DSOP, and the management cluster shares with none.

*Figure: production level · five clusters, each in its own network segment*

```mermaid
flowchart TB
  DEVS["<b>The dev team</b><br/>SAM's IDE in the browser"]
  subgraph DSOP["<b>DSOP cluster</b> · its own network segment · the factory"]
    WS["<b>Workspaces</b><br/>SAM's IDE, one per user"]
    FORGE["<b>Forge and PaaS</b><br/>GitLab, tenant runners, registry, docs"]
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
  subgraph MGMT["<b>Management cluster</b> · its own network segment · sign-in, Git and the SIEM, no customer code"]
    KC["<b>Keycloak</b><br/>one realm, one issuer"]
    GITEA["<b>Gitea</b><br/>the maintainers' forge"]
    SIEM["<b>Wazuh</b><br/>the SIEM: security events from every cluster"]
  end
  DEVS --> WS
  PROMO -->|"1 · push"| DEV
  PROMO -->|"2 · push"| STG
  PROMO -->|"3 · push"| PRD
  SAMA -.->|"read only"| ENVS
  DSOP -.->|"sign-in, git,<br/>events"| MGMT
  ENVS -.->|"sign-in, git,<br/>events"| MGMT
```

**Each cluster is its own segment of the one network.** A segment is a name for one cluster's machines inside the fleet's one network. It has no private network or address range of its own, and a machine belongs to a segment by its cluster, never by its address, subnet or route. On AWS the adapter makes one VPC for the fleet. On premises it is one network of the site's own, and in CaiN one container network. Only layer 1 knows which, and the provider-neutral lint keeps the word "VPC" out of everything above it (Cloud agnostic first). The separating is done by JDUB's own rules: a firewall on every machine that refuses what the file does not list, a tunnel (IPsec in FIPS mode, through libreswan) between the ops hosts of two segments only where an opening names that pair, and default-deny network policy inside each cluster. Traffic between segments is denied, and everything allowed is one line in one file that a person approves. Each cluster also has its own `domain`, for example `mgmt.corp.example`, `dsop.corp.example`, `dev.corp.example`, `staging.corp.example` and `corp.example`, served by that cluster's own DNS (decision 6). The values below are illustrative.

```yaml
schemaVersion: 1
default: deny
encryption: fips                  # between segments: IPsec in FIPS mode, between the ops hosts of a pair
network:
  range: 10.0.0.0/16              # the one network every machine sits in; a segment has no range of its own
segments: [dsop, dev, staging, prod, mgmt]   # names only: a machine belongs to a segment by its cluster
openings:
  - {id: promote, from: dsop, to: [dev, staging, prod], to-host: ops, ports: [443], why: push a signed artifact into the intake}
  - {id: read, from: dsop, to: [dev, staging, prod], ports: [6443, 443], mode: read-only, why: SAM and the dashboards read}
  - {id: sign-in, from: [dsop, dev, staging, prod], to: mgmt, to-host: id, ports: [443], why: fetch Keycloak's public signing keys, sign people in from a bastion, and let the reconciler call the admin API}
  - {id: git, from: [dsop, dev, staging, prod], to: mgmt, to-host: git, ports: [443], why: the platform runners on the ops hosts fetch their jobs and clone the repositories from Gitea}
  - {id: events, from: [dsop, dev, staging, prod], to: mgmt, to-host: events, ports: [1514, 1515], why: a Wazuh agent on each node and ops host sends its security events to the SIEM and enrols}
```

| Opening | Direction | What crosses | What it is for | If it is closed |
| --- | --- | --- | --- | --- |
| `promote` | The DSOP to each environment's ops host | A signed artifact: an image by digest, its chart and its evidence | Getting an app, or a JDUB release, into an environment | Nothing can be promoted, and the running apps are untouched |
| `read` | The DSOP to each environment | Read-only requests to the Kubernetes API, the metrics and the logs | SAM's repair agent, the dashboards, and the brief before a promotion | The DSOP cannot see that environment, which still has its own metrics and logs |
| `sign-in` | The DSOP and each environment to the management cluster | A fetch of Keycloak's discovery document and public signing keys, the sign-in of a person who works from that cluster's bastion, and the DSOP's reconciler calling the admin API | People signing in to any cluster or app with the one identity | Nobody new signs in, tokens already issued work until they end, and the break-glass way on the ops host still works |
| `git` | The ops host of the DSOP and of each environment to the management cluster | A platform runner's request for jobs, and the clone of the `jdub` and `config` repositories | The platform runners get their jobs from the maintainers' Gitea | No new job runs and no clone is made. What is running is untouched, and Flux still reads its artifact on the ops host |
| `events` | Each node and ops host of the DSOP and of each environment to the management cluster | A Wazuh agent's security events on 1514, and its enrolment on 1515. The agent opens the connection | One central record of security events, which survives a node that is lost or wiped (decision 28) | No new event arrives. Everything else keeps working, each cluster keeps its own metrics and logs, and what an agent holds meanwhile is for M5b to test |

Nothing else crosses. The environments cannot reach each other, and no data moves from prod to staging or dev through the platform: when a team wants production-like data in staging, a person carries an export (decision 9). Every ops host keeps a break-glass administrator credential for its own cluster, which a person unseals with keys held outside JDUB, and every use is logged. A second copy of the backups that lives in another segment needs an opening of its own, so the file stays the whole list.

**How the walls are enforced and tested**

1. The adapter makes the fleet's one network, and the walls between segments are JDUB's own: a firewall on every machine that refuses what the openings do not list, and a tunnel between the ops hosts of a pair that an opening names. That is one VPC on AWS, with a security group that JDUB asks to be as open as it needs so that the filtering is done on the machines (whether a customer's account policy lets it is untried), one network of the site's own on premises, and a container network in CaiN. (Amended on 3 Dec 2026. Decision 20 no longer makes how isolated a segment is a setting: with the provider doing none of the separating, there is nothing left for it to mean.)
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

**What this costs.** It is the most expensive part of the design: four sets of machines, each with its own ops host, and a fifth with the management cluster of decision 27. Every size is a setting and the counts in decision 12 are defaults. The cheapest honest shape is the DSOP and dev together on combined roles. I have measured nothing here.

**What stays identical in every profile:** the modules, the Core set and its app definitions (the forge aside, and SAM with its workspaces, which run in the DSOP only), the Gateway and DNS design, the configuration schema and the commands.

**Logical HA, said plainly.** A3 shows scheduling across nodes, replica placement, how etcd behaves when one logical node stops, and the steps of a rolling upgrade. It cannot show what happens when a disk, a host, power or a network link fails, because all three nodes share them. `jdub status` and every screen that lists nodes print 'logical HA: one machine' for A3.

| Question | Answer |
| --- | --- |
| Recommended | Profiles as values: one profile file each, the same modules everywhere. A1 by default, A3 opt-in and labelled logical. At production level, five clusters: the DSOP, the environments B, C and D, and the management cluster of decision 27, each in its own segment. |
| Alternatives considered | Three logical nodes always on in A. A separate local-only design (docker compose or a single binary). Real VMs for every test. For production level: one cluster that holds both the factory and the apps (cheaper, but a failed pipeline or a hostile build then shares a cluster with production), and a forge in every environment (four forges to run, scan and keep in step). |
| For | What works on the laptop works in production for the right reasons, because the same modules run in both. A1 leaves RAM for SAM. A3 still exercises scheduling, quorum and rolling upgrades when you want them. The factory can be rebuilt without touching production, and a broken or hostile build never runs next to it. |
| Against | A3 proves little about real failures. Three RKE2 nodes at the documented 4 GB minimum do not fit a 12 GB WSL budget, so A3 may mean k3s. Four clusters cost four sets of machines and four ops hosts (five and five with decision 27), and every crossing between them is a rule to keep right. |
| Cost and resources | A needs no machine beyond the laptop. B needs 5 plus the ops host, C 6 plus its own ops host, D 6 or more plus its ops host. The DSOP is a fourth set of machines at production sizes, with its own ops host. The management cluster of decision 27 is a fifth: three nodes and its own ops host. Three machines that are both control plane and worker is a documented small-HA option (decision 12). |
| Operations and upkeep | A is created and destroyed freely. The DSOP and B to D change only through pipelines. Each cluster's values live in `live/` under its own folder, so changing one never edits another. |

## Decision 3: Docker, Podman, Kubernetes, cloud VMs and on-premises machines

*Amended by decision 33 on 4 Dec 2026: for a machine at a provider the node image of this decision is the account's stock image plus the kit, as decision 20 said, and a custom image is an optional speed-up. The node image of CaiN is still built, because a container has no stock image. CaiN stays for laptops, builders and throwaway clusters, and at a provider it is allowed for a throwaway cluster only, never for the DSOP or an environment.*

*Amended by decision 34 on 4 Dec 2026, at your messages of 19:38 and 19:47: a CaiN node is to start from the same image as every other cluster, in its container form, so that a local result says something about a production machine. RKE2 is the aim for local clusters too, with k3s as the fallback for local and throwaway clusters, and the risk below, RKE2 inside a container, is what a trial settles first. Today a node is the k3s project's own image and nothing is changed in code. Where this and decision 34 differ, decision 34 wins.*

**Recommendation: one `nodes` interface with three adapters, and a cluster module that installs the distribution on whatever machines an adapter returns.** An adapter's only job is to produce machines: a name, a role, an address, a way to run commands, and disks (decision 20 adds a preflight, a capability report and an `account` for each segment). Everything else is the same on every target. An adapter also makes one private network for each cluster, which is the segment of decision 2, and applies the openings that `live/segments.yaml` lists between them.

| Target | Adapter | What JDUB provisions | Provider-specific part | Limits |
| --- | --- | --- | --- | --- |
| Local Docker | `nodes-container` (CaiN) | Privileged node containers, a network, volumes, and the ops host containers (registry, backup store) | None | Needs cgroup v2. RKE2 inside a container is unproven (RKE2 expects systemd); M1 tests it. |
| Local Podman | `nodes-container` | The same | None | kind documents only rootless Podman, as experimental, with limits on ports below 1024 and on block storage. Podman is supported only after M1 passes on it. |
| Local virtual machines (Multipass, Lima, WSL2, Hyper-V) | `nodes-ssh` | Nothing: you supply machines | None | Heavier than containers and closest to production. Decision 24 looks at making them, and at KubeVirt. |
| An existing Kubernetes cluster (kind, k3d, Docker Desktop) | Adopt mode | Layer 4 and above only | None | Cluster state and node upgrades are not JDUB's; the cluster must meet the conformance list in the architecture section. |
| AWS EC2 | `nodes-aws` | Instances, disks, security groups, and by default one VPC for each cluster with the openings of decision 2 as rules (decision 20 lets a segment be subnets in a shared VPC). No NAT or internet gateway is needed, because nothing reaches out | The OpenTofu AWS plugin, and how the node image is imported as an AMI | No EKS, RDS, ALB, Route 53, NAT gateway or cloud DNS or storage services |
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
| Alternatives considered | Managed Kubernetes modules (ruled out by the brief). Cluster API with a management cluster (a bootstrap problem on a laptop; the management cluster of decision 27 makes no cluster, so it is not this one). One full stack per provider. kind or k3d as Profile A, which locks Profile A to k3s. |
| For | A new provider is one module that returns machines, and nothing above it changes. The SSH adapter makes on-premises and most clouds work without provider code. |
| Against | We own installation over SSH: retries and idempotence. Container nodes are privileged, which is root-equivalent on the host. RKE2 and Podman as node runtimes are unproven. |
| Cost and resources | No services beyond machines and disks. A cloud environment needs no NAT, load balancer or managed Kubernetes charge, and one small ops host per environment. |
| Operations and upkeep | Provider plugin versions are pinned and mirrored in the provider bundle. Every adapter passes the same contract test in CI, using a fake adapter that returns local machines. |

## Decision 4: The Core set, and each app's own dependencies

*Amended on 4 Dec 2026, at your messages of 3 Dec (05:57: Istio should be the only front door, no Traefik at all; 05:59: Traefik is removed). The fleet files already follow them: the gateway class is `istio`, and the catalogue has Istio as the one program that provides both `gateway` and `mesh`. The entry is Istio's gateway in every cluster, a laptop's included, and Traefik is out of the Core. RKE2 is to start with `ingress-controller: none`, which its networking page names as the way to turn off the Traefik that RKE2 1.36 deploys by default, and k3s already starts with Traefik disabled (`JDUB_K3S_DISABLE`). Each cluster runs its own Istio control plane, so the mesh is no longer left out of the base: whether it runs beside the gateway is the `mesh` setting of the fleet file (`none`, `ambient` or `sidecar`), and the sample sets `ambient` for all five clusters. Where this decision, or anything below it, says that Traefik is the entry or that the base has no mesh, this note wins, and the text is left as it was written so that its reasons stay readable. Not tried: a gateway on every worker (Istio makes one Deployment and one Service for each Gateway, and the pages I read name no DaemonSet or host port), WebSocket traffic for SAM's browser terminal, and what Istio weighs on a laptop, which M1 measures. Ingress traffic does not use a service's waypoint unless the service carries the label `istio.io/ingress-use-waypoint` set to `true`, and istiod's `ENABLE_INGRESS_WAYPOINT_ROUTING` is on, which defaults to off (Istio's page on waypoint proxies), so a rule that must hold for people coming in is set on the gateway as well. Nothing of this is built.*

*Amended by decision 32 on 4 Dec 2026: the secrets row changes. OpenBao in the management cluster is the store at run time, with External Secrets in each cluster, and SOPS with age keeps only the bootstrap and recovery bundle of that cluster. The metrics and logs rows gain a center in the management cluster, and each cluster keeps a short store of its own. Nothing of it is built. Where this decision and decision 32 differ, decision 32 wins.*

**Recommendation: start from BB core's list, swap in a lighter app wherever one does the same job, keep the set the same in every profile, and share the platform but never the dependencies.** The platform shares only what is safe to share: entry, names, certificates, the storage and backup engines, the identity issuer and the collectors. Every Core app brings its own database, cache, volumes, secrets and settings, and is installed, upgraded, removed, backed up and restored on its own.

**What Core contains.** Four rules. Start from BB core's list. Replace one of its apps only when the replacement does the same job and is lighter or easier to run with no internet, and write the reason in the table. Keep the set the same in every profile, so what runs on a laptop is what runs in production and only the sizes change. Two things differ by profile: the forge (Gitea everywhere, with GitLab joining in the HA profiles as a PaaS app), and SAM with its workspaces, which run in the DSOP only (decision 16). At production level the DSOP holds the Core apps and the PaaS apps, and the environments hold layers 0 to 4 and the developers' apps (decision 2). The BB core column below is from the package lists I read; the JDUB column is my choice, and M5 measures each swap.

| Job | BB core | JDUB Core | Why |
| --- | --- | --- | --- |
| Entry | Istio Gateway, plus a Gateway API package | Istio's gateway through Gateway API (amended on 4 Dec 2026; the first choice was Traefik) | One program for the way in and for the rules between pods, where two would each hold rules about who may come in and each need patching and scanning. Traefik, which RKE2 1.36 ships, is turned off with `ingress-controller: none`, and k3s's with `--disable=traefik` (`JDUB_K3S_DISABLE`, already set). Each cluster runs its own Istio control plane, so a cluster that is cut off from management keeps its entry. The workspace gateway of decision 5 is a different thing: a small app that sends a signed-in user to their workspace. |
| Service mesh | Istiod, Istio CNI, the ambient node proxy, and Kiali as the console | Istio's ambient mode where a cluster's `mesh` setting turns it on (amended on 4 Dec 2026; this row said none in the base, except Istio's ambient mode in the management cluster at production level, decision 28) | A mesh must be run, upgraded and tested, and puts a proxy in every pod or on every node. Network policy handles isolation. What this costs is below. Istio is in every cluster as the entry, and the sample of the fleet file sets the mesh to `ambient` for all five, so the mesh is a setting and is no longer left out of the base. M1 and M5b measure what it weighs. |
| Policy | Kyverno with its policies and reporter; Gatekeeper as an option | Kyverno with its policies and reporter | One policy engine instead of two. |
| Metrics and alerts | Prometheus and Grafana; Mimir and Thanos as add-ons | VictoriaMetrics on a single node with its alert component; Grafana from Profile B | Its documentation says it reads Prometheus formats and uses less memory; I have not checked either here. M1 compares it with Prometheus, and BB core's choice is the fallback. |
| Logs | Alloy with Loki; Elasticsearch, Kibana and Fluent Bit as an option | VictoriaLogs with Fluent Bit as the collector | Its FAQ says it is ready for production from v1.0.0, usually needs less RAM and disk than Loki, and up to 30 times less RAM than Elasticsearch. Those are the project's claims and unmeasured here. M1 compares it with Loki. |
| Tracing | Tempo | Off in the base; Tempo can be added | Nothing in Core is instrumented for traces yet. |
| Runtime security | NeuVector by default, or a licensed alternative | Falco | I expect it to be lighter than NeuVector, which is unmeasured. M1 tests whether it loads on a laptop kernel; if not, it is off in Profile A and the reason is recorded. |
| Certificates | cert-manager | cert-manager, trust-manager and the step-ca authority | cert-manager is BB core's own pick. The other two add trust distribution and a real CA (decision 6). |
| Identity | Keycloak with Authservice, as add-ons | Keycloak, without Authservice; off by default in Profile A | One store for people, groups and roles that a maintainer edits through one file (decision 21). Authservice goes with the mesh we leave out, as I understand it, and each app speaks OIDC itself, which M5 checks. It needs 1,250 MB of RAM by its own sizing page, so a laptop leaves it off unless asked. |
| Secrets | Vault and External Secrets, as add-ons | SOPS with age, and no secrets server | A secrets server is one more stateful app to run, back up and unseal. SOPS files in Git need none and work offline. |
| Backup | Velero and MinIO, as add-ons | Velero with Kopia, the CloudNativePG plugin, RKE2 snapshots and Garage | Velero is BB core's own pick. Garage replaces MinIO, whose community edition is archived. |
| Metrics API | Metrics Server, as an add-on | Metrics Server | Autoscaling and `kubectl top` need it, and it is small. |
| Forge and CI | GitLab and GitLab Runner, as add-ons | Gitea with its runner everywhere; GitLab as a PaaS app in the DSOP at production level | Gitea is the lightweight forge you asked for and launches clusters. GitLab fits where many teams share pipelines (decision 8). |
| Container registry | Harbor, as an add-on | Gitea's built-in registry for the maintainers' images; a registry on the ops host for the platform's own. A customer has no Gitea account, so where their images live is an open question of decision 25 | One fewer app, and the cluster never depends on an app inside it to start. |
| Scanners | Anchore Enterprise, SonarQube and Fortify, as add-ons | The free scanners of JDUB's lock files, run as pipeline jobs, and the same ones for SAM's IDE (decision 35 amended this row, which said that SAM's image carries them) | The same tools in all three places (decisions 13, 16 and 35). They run in Gitea's runner, and in GitLab's runners in the HA profiles, and a team can tune them as SAM's scanning guide says (decision 16). |
| Dependency updates | Renovate | The builder and the intake (decision 9) | Renovate fetches from the internet, so it can run only on a connected builder; the intake carries its result in. |
| Repair, pipeline help and the IDE | Nothing in BB core | SAM, in the DSOP only | It fixes what breaks as code in Git, helps in the pipelines and is the dev team's IDE (decision 16). In a local build, the SAM each person already runs does this from outside the cluster. |
| Site ledger for a poor link | Nothing in BB core | CouchDB on each ops host, and as an optional app bundle | A small replicated database that tells each end what the other lacks (decision 17). It is Apache-2.0 and needs no licence. |

**What differs between profiles.** Sizes, the forge, and SAM with its workspaces, nothing else. The sizes are values in the profile file: replicas, memory, retention and disks. The forge is Gitea everywhere, because it launches clusters and holds the platform's repositories. GitLab joins in the DSOP at production level, where teams want merge requests, runners and the scanning pipelines at scale. SAM and the workspaces are installed in the DSOP only. In a local build people use the SAM they already run (decision 16).

**Profile A's light preset.** One replica of everything; metrics and logs kept for 3 days; no Grafana, because the stores' own web pages answer one person's questions; Falco off when the kernel cannot load it; Keycloak off, because the one person administers their own cluster (decision 21); local-path storage in A1; one runner. It changes values only, so the same apps and charts run. Every figure here is a setting I chose, not a measurement.

**What leaving the mesh costs.** There is no automatic mutual TLS between pods, no mesh-level authorization policy and no service graph, and any BB core chart that expects Istio objects needs a wrapper without them. Mutual TLS between two pods is therefore opt-in per app (cert-manager issues the certificates), and every app namespace has default-deny network policy. Traffic between nodes can also be encrypted without a mesh: RKE2's network-options page describes a WireGuard setting for its default plugin (Canal) and for Cilium. That protects the link between nodes, not each pod's identity, and I have not tested it; it is a setting to decide in M1, because RKE2 says to choose the plugin before the first start. If a customer needs a mesh, Istio's ambient mode is the first add-on I would test, because it removes the per-pod proxies. I have not tested it.

**Where there is a mesh (decision 28).** The management cluster has Istio's ambient mode at production level, so there the costs above turn into the mesh's own: a proxy on each node, istiod, the CNI node agent, certificates from JDUB's own CA, and one more thing to upgrade and to keep from breaking sign-in. The other clusters keep what is written above until question 2 of decision 28 is answered or M5b has measured a node. A BB core chart that expects Istio objects still needs a wrapper in a cluster without a mesh.

**Shared and per-app, piece by piece**

| Piece | Shared or per app | How |
| --- | --- | --- |
| Gateway and routes | Shared Gateway, one route per app | The app owns its route and hostname |
| DNS | Shared | One wildcard zone, so a new app needs no DNS change |
| Certificates | Shared authority, per-app certificates | The library chart requests one per hostname, and cert-manager renews it |
| Network plugin and rules | Shared mechanism, per-app policies | Default deny in every app namespace, with only the needed openings |
| Storage system (Longhorn) | Shared system, per-app volumes | Each app sizes and names its own volumes |
| Backup engines (Velero with Kopia, the CloudNativePG plugin) | Shared engine, per-app schedule, retention and restore test | Declared in the app's own file |
| Identity | Shared issuer (Keycloak), per-app client | One OIDC client per app, made by the reconciler of decision 21 |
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

**Recommendation: one `Workspace` resource per user, turned by a small JDUB controller into a namespace of its own.** The namespace (`ws-` plus a short hash of the user's identity) holds two persistent volumes (`state` for settings and history, `data` for files), one pod, default-deny network rules open only to the gateway, cluster DNS and the services the workspace needs, a resource quota, and a service account with no cluster rights. The workspace gateway signs the user in with OIDC through Keycloak (decision 21), finds or creates their workspace, starts it if it is stopped, and routes the session to it. The gateway is not a mesh and does not take Istio's place: it only signs users in and sends each session to its own workspace, behind the same Gateway that serves every other app. The namespace gets the same seeds as a customer's, and its owner is the administrator of it and of nothing else (decision 21).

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

**Backup, export and migration.** Each workspace is backed up on a schedule from its policy (Velero with Kopia on the two volumes). `jdub workspace export USER` writes one archive: `workspace.yaml` (schema version, owner username and email, image and its version, quotas), `state/`, `data/` and checksums. `jdub workspace import FILE` creates the workspace for a named owner and restores both volumes. The same format moves a user between two JDUBs that have workspaces, for example from one DSOP to another. A person's local SAM folder could seed a workspace the same way; I have not checked what SAM can export, so that is for M6. Identities can differ between two JDUBs (another directory, or another realm), so import maps the owner by username or email, not by the identity provider's internal id. The program inside the workspace (SAM) migrates its own state on first start after taking a snapshot, as in your earlier storage answer.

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

*Amended on 3 Dec 2026, by your question that evening about keeping the websites up whatever goes down. The zones that `jdub fleet render` writes are answered by every machine of the kinds that `dns.answer-on` names, which the sample sets to the ops host and the control-plane nodes, and no longer by the ops host alone. A cluster with an ops host and three control-plane nodes has four name servers, `ns1` to `ns4`, and loses its names only when all four are gone. Each page still has a record of its own, a `CNAME` to a name `edge` that lists the Ready workers, and not a wildcard: that part of the departure of earlier the same day stays, and whether you want the wildcard is still open. The cost is that a tenant's new app has a name only when a line of `expose` gives it one, until the app bundle of M5 says how apps are named. The paragraph after "Entry" below gives the reasons, and says why BIND is not needed.*

*Amended on 4 Dec 2026: the Gateway is Istio's, in every cluster, and Traefik is removed (decision 4, amended the same day). Where this decision said "Traefik first" or named Traefik in its table, the text below now reads Istio's gateway, and the fallbacks are the record's own.*

**Recommendation: Gateway API for entry; JDUB's own DNS, with a wildcard zone, on every worker and on the ops host; and a real two-level private CA (step-ca) behind cert-manager that renews certificates by itself and waits for a person on the risky ones. No certificate is ever self-signed, and nothing here needs the public internet, locally or in production.**

**Names**

| Profile | How a browser finds JDUB | Notes |
| --- | --- | --- |
| A | `*.jdub.localhost` resolves to the laptop itself | RFC 6761 reserves `.localhost` for loopback and many resolvers send its subdomains to 127.0.0.1. I could not verify the details for your browsers and operating system, so `jdub up` checks and offers to write a hosts-file entry if needed. |
| B to D, and the DSOP | One zone for each cluster (its `domain` setting; for example `dsop.corp.example` for the DSOP and `dev.corp.example`, `staging.corp.example` and `corp.example` for the environments), each served by CoreDNS on that cluster's workers and on its ops host, with a wildcard record listing the workers that are Ready and fixed names for the ops host's services | Your DNS forwards each zone to that cluster's servers, or clients use them directly. A new app needs no DNS change, because the wildcard already covers its name, and no cloud DNS service is involved. Every worker is both a name server and a Gateway, so the entry point has no single machine. |

Each app gets one name from the wildcard of the cluster it runs in: `git.DOMAIN`, `id.DOMAIN` and `sam.DOMAIN` in the DSOP's zone, and `NAME.DOMAIN` in the zone of the environment where a developer's app runs. Installing an app never edits DNS, and a customer's own app deployed through the pipeline gets its name the same way. Users do not get names, because the workspace gateway routes a session to its workspace. The registry and the backup store on the ops host get names in the same zone.

**Entry, and what it does not replace.** The Gateway (Istio's since 4 Dec 2026; Traefik was the first choice) listens on every worker, and all workers are listed in the zone. Browsers try the other addresses when one does not answer, and the zone generator drops a worker that is not Ready. Where the network allows it, a virtual address (kube-vip or MetalLB) can sit in front instead. The API server address works the same way: a name with the control-plane addresses behind it. This is Istio's own ingress gateway, so the entry and the rules between pods are one program (decision 4), and the workspace gateway has nothing to do with it: it is the small app that sends a signed-in user to their workspace (decision 5). Istio makes one Deployment and one Service for each Gateway, and the pages I read name no DaemonSet or host port, so a gateway on every worker is something M3 has to show with a patch, or a virtual address in front.

**Keeping the names, and so the sites, up when a machine goes down (3 Dec 2026).** You asked whether something like BIND is the answer. It is not, because no DNS program makes names survive. Four things decide it: how many machines answer, whether an answer ever points at a dead machine, how long a wrong answer lives, and what the client does when one address fails. The renderer now writes the first three, and the fourth is how browsers behave.

1. *More than one name server, on machines that do not go together.* `dns.answer-on` names the kinds of machine that answer a cluster's zone. The sample says the ops host and the control-plane nodes, which are few, fixed in number (a control plane has 1, 3 or 5 members) and never scaled. The zone names them `ns1` to `ns8` at most, in a fixed order: the ops host first, then the control-plane nodes by number. The delegation in your own DNS lists every one. A cluster with one name server is noted, and one with none is an error.
2. *Answers that stop pointing at a dead machine.* The name `edge` lists only the workers that are Ready. Each name server works the list out for itself, so none waits for another, and keeps serving the last list it had when it cannot ask the cluster, because a stale list is better than no answer. The lifetime of an answer, 10 seconds in the sample, is how long a client may keep a dead address. CoreDNS's `loadbalance` plugin shuffles the order of the addresses, so that clients spread over the workers.
3. *A client that tries the next address.* A browser that cannot connect to one of several addresses of a name tries another, so a dead worker costs a moment and not an outage. A connection that was open on the dead machine is lost, as it would be in any design.
4. *Nothing in front of the workers that can fail alone.* With a `dns` edge the name lists the workers themselves, so there is no load balancer and no floating address to lose.

What this does not do. It does not keep a site up when its whole cluster is gone, which is a question about several clusters that this decision does not touch. DNS does not notice a worker that is Ready and whose app is broken: the replicas and the gateway's own checks cover that. When no name server can ask the cluster, which is when the control plane has lost its majority, every list is as old as the last one it had. And a name server's address must not change when its node is replaced, because your DNS's delegation names it: a replacement has to take the old address, which the module that makes the machines does not yet promise, because it is not built. None of this has run.

**Why not BIND.** It would be a second DNS program for a job that CoreDNS already does. BIND serves the same zone, and zone transfers would copy it between name servers, but BIND does not know which workers are alive, so a program of ours would still have to write the `edge` list: nothing is gained and one more program is kept, against the rule of one tool for a job. BIND 9 does have a DISA STIG (the stigviewer listing has a release of 25 Feb 2026), and I did not look for one for CoreDNS. If your authorising official needs a name server that has a STIG, the zone files are ordinary master files, so only the `Corefile` would give way to a `named.conf`; that is not built. PowerDNS has health-checked records of its own, its Lua records such as `ifportup`, which fits the job and would be a second program as well.

**HTTPS: one chain, three issuers.** Every certificate JDUB serves comes from one chain: an offline root, an online intermediate, and the certificates that apps present. No server presents a certificate that signed itself. The only self-signed object is the root, which is a trust anchor by definition (every root, DoD's included, signs itself); it is handed out as a trust anchor and never served from a port. The issuer setting chooses where the root and intermediate come from.

| Issuer | What it is | Use it for |
| --- | --- | --- |
| `jdub-ca` (default) | A root made by `jdub pki init` and kept on the ops host, offline and never in the cluster, and an online intermediate run by step-ca inside the cluster. cert-manager asks step-ca for certificates over ACME | Every profile when you have no CA of your own |
| `external-ca` | An intermediate certificate issued to JDUB by your organisation's CA (a chain to a DoD root only if your PKI office can issue one), run by step-ca in the same way | Production in an organisation with its own PKI |
| `provided` | Certificates you supply for each hostname | Anything else, such as server certificates that your PKI office or an approved external authority issues for you |

There is no public certificate authority in the list, because nothing air-gapped can reach one. Browsers and operating systems must trust the root: `jdub pki export-root` writes it with instructions per system. The clock matters, so a time source is part of every environment.

**One root, an intermediate for each cluster.** With five clusters (decision 27 adds the management cluster) there is still one root. It is made once, kept offline on the DSOP's ops host and used only to sign intermediates. Each cluster runs its own step-ca with an intermediate of its own, so no cluster holds a key that can issue for another, and a breach of one intermediate is revoked and replaced without touching the rest. trust-manager gives every cluster the same root, so a browser that trusts the root trusts all five, and a call that crosses an opening of decision 2 is checked against it. I have run none of this.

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
| Recommended | Gateway API with Istio's gateway; JDUB's DNS with a wildcard zone on every worker and on the ops host; a real two-level CA through step-ca, cert-manager and trust-manager, with rotation by class; trust exported by `jdub pki`. |
| Alternatives considered | Traefik (the first choice, and RKE2's own default from 1.36), Envoy Gateway, NGINX Gateway Fabric or Cilium as the Gateway implementation (all listed as conformant on the Gateway API site). Ingress objects (legacy). A load-balancer pair or a virtual address in front. cert-manager's own CA issuer with no step-ca: lighter, but nothing outside the cluster could get a certificate over ACME. A public ACME certificate (unavailable offline). A DNS record per app, or a cloud DNS service. |
| For | Gateway API is the current Kubernetes API for entry traffic, and its weighted routes serve blue/green. Its split between the Gateway (platform) and the route (app) matches shared platform and per-app dependencies. No load balancer, DNS or certificate service is needed outside the cluster, and a new app needs no DNS change and no manual certificate step. Istio is in every cluster already, so the entry is not a second program to patch and scan. RKE2 1.36 ships Traefik by default, and `ingress-controller: none` turns it off. |
| Against | I have not run WebSocket traffic (SAM's browser terminal) through Istio's gateway; if it fails, Envoy Gateway or NGINX Gateway Fabric take its place. A gateway on every worker is untried too (M3). DNS failover works at connection-retry speed, not instantly, and I have not measured it. A private CA needs its root installed on every client. step-ca is one more small service, and I have not run it with cert-manager on Gateway API. |
| Cost and resources | No extra machines. The Gateway and DNS run on the workers that exist, and step-ca adds one small pod that I have not measured. |
| Operations and upkeep | The root stays offline. The intermediate renews on the `suggest` path, and `jdub pki status` shows every certificate's days left and its next action. The zone is regenerated on every `jdub apply`, and `jdub pki` redistributes the trust bundle. |

## Decision 7: Where OpenTofu and Terragrunt fit, and the repository layout

*Amended on 4 Dec 2026 by decision 31: the folders `modules/`, `live/`, `platform/`, `core/`, `lib/`, `workspaces/` and `overlays/` of the layout below are one folder, `iac/`, in two halves. `iac/config` is what a person edits, and is where `live/` and `overlays/` were: not a folder for each cluster at the top of the repository, but files that are layered (`all.yaml`, a profile, a cluster, a program in a cluster). `iac/shipped` is JDUB's, and holds the defaults, the catalogue, `modules/`, the Terragrunt units, and the charts that were `lib/`, `platform/` and `core/apps`. What the decision says of the tools stands. What is built of it is the module `nodes-container` and one unit, `nodes`; `jdub up` still makes the nodes with its own adapter (decision 31, "What I did not do").*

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

*Amended on 16 Nov 2026: see the amendment at the end of this decision, which changes where a customer's pipelines run (GitLab, and not Gitea) and recommends one path for every target. Where the text below puts a customer's repository in Gitea, the amendment and decision 25 win.*

**Recommendation: define the pipeline once, generate the three forge files from it, and put all logic in scripts that every forge calls.** SAM already works this way: one definition, three generated files, every job running one command, and a test that fails when a generated file drifts. JDUB uses SAM's pipeline itself for everything it releases, as a pinned copy that a test checks, and adds its own jobs beside it (decision 15). SAM's version has been tested with stand-in programs only, and its first real run on a forge is still yours.

| Part | Where it lives | Same on all three? |
| --- | --- | --- |
| Stages, jobs, order, triggers, per-profile gates | `pipelines/shared/` (SAM's pipeline, pinned) and `pipelines/definition.yaml` (JDUB's own jobs and gates) | The pinned copy is never edited by hand; `definition.yaml` is the place to edit |
| What a job does | `pipelines/jobs/NAME.sh`, run as `jdub ci job NAME` | Identical |
| Forge files | `.github/workflows/`, `.gitea/workflows/` and `.gitlab-ci.yml`, all generated | Differ only in syntax |
| Tools a job needs | One toolbox image in the local registry | Identical |
| Approvals | A signed approval tag checked by the `gate` job | Identical, because the forges differ here |
| A customer's own app pipeline | `pipelines/templates/NAME/`, copied into the customer's project in GitLab when their user is made (decision 25), and on a laptop into the one person's own repository in Gitea | The same files; exported to GitHub on request |

Every generated job does the same four things: fetch the repository with plain `git` (no checkout action), run in the toolbox image, call `jdub ci job NAME`, and keep the log. No third-party action is used. Anyone with no forge at all can run `jdub ci job validate` by hand.

**Why approvals are a signed tag.** Gitea ignores the `environment` key of a job, so a GitHub-style approval environment does not carry over. A signed tag that the `gate` job verifies works the same on all three forges and leaves an audit trail in Git.

**Air-gapped limits that shape the files.** By default Gitea's runner downloads each `uses:` action from github.com, so JDUB's files contain none. If one is ever needed, Gitea can fetch actions from itself (`self:`) or take mirrored ones. Actions that download tools at run time (such as `setup-go`) cannot work offline, so the toolbox image carries everything. Gitea's runner also has `builtin:` actions that need no download; I test them in M2.

**Two kinds of runner.** A platform runner lives on each ops host, outside the cluster it operates, with the toolbox, SSH access to nodes and the right to apply. Tenant runners live in the DSOP, are low-trust, and build and test users' own projects (SAM's demo pipeline); no runner runs inside dev, staging or prod. They never share credentials.

**Pipelines for customers' own apps.** The same definition format serves a customer's repository. JDUB ships templates in `pipelines/templates/` for build and test, scan, build the image, deploy to a test namespace and release. They are written once and exported to a Gitea file, a GitLab file and a GitHub file like every other pipeline. On a laptop the one person is a maintainer, so a template is seeded into their own repository in Gitea, and an app pushed there is scanned, tested and built into an image with no setup. Gitea is where JDUB always offers the platform's deployment pipeline, for maintainers: it launches clusters, the HA ones included. Where a DSOP has customers, GitLab is the customers' forge (decision 25): the same template is seeded into the customer's project when their user is made, so a customer's app is scanned, tested and built with no setup there too, by the same jobs. The free scanners from the toolbox run in Gitea's runner and in GitLab's.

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

**Amendment of 16 Nov 2026 (recommended; the question is yours to answer): one path for every target, with the platform's pipelines in Gitea and a customer's in GitLab.** You asked whether, even when a local cluster is deployed, it should use the pipeline in Gitea, so that local, dev and prod keep one path, and whether that should be the standard for the virtual clusters that people make in dev, with those people not getting the JDUB code that deploys the environment. Then you corrected something I had assumed: Gitea is for the maintainers of an environment only, and a customer's pipelines, when they run a throwaway, come from a GitLab account that is seeded when the customer's user is made. Your words are quoted in decision 25. Nothing below is built or tried.

**What I recommend.** The pipeline definition and the job scripts are the same everywhere, and that is the parity you asked for: `jdub ci job NAME` does the work, whichever forge or runner calls it. Three things differ between targets, and only three.

| What differs | The platform, for maintainers | A customer's throwaway |
| --- | --- | --- |
| Where it runs | Gitea, on the platform runner on the ops host | GitLab, on a tenant runner, which is low-trust, in the DSOP |
| Who reaches the pipeline and the code | The maintainers of that environment, through their Gitea teams (decision 25). JDUB's code is read-only for them | The customer, in their own GitLab group. They have no Gitea account, so they never see JDUB's code, the live configuration or the platform's pipelines |
| The gate and the identity it deploys with | Profile A: none. B: a merge. C and D: a signed approval tag, and D in a change window. The platform runner's rights | No gate for a throwaway, and an identity that reaches only the customer's own virtual cluster or throwaway namespace |

A customer's build reaches staging or prod only by promotion by image digest through the platform's gate, which a customer cannot run. A maintainer runs the promotion, or a pipeline of the platform that a maintainer controls does.

**What it costs and what it assumes.**

- JDUB's source is open, so what a customer does not get is the deploying instance and its rights. It is not secrecy of the code.
- A customer can edit their own pipeline file, so the safety is in the runner and in the identity that it deploys with, and not in the file. A virtual cluster shares its host's kernel (decision 24), so a tenant runner is low-trust by where it runs and by its network rules, and not because the cluster is virtual.
- A laptop runs Gitea and its runner so that the local path is the same as production's. What that costs on a laptop I have not measured, and M1's memory table will say. Running `jdub ci job NAME` by hand stays as the fallback, and nothing in JDUB's own start or repair depends on Gitea being up: Flux reads an OCI artifact on the ops host (row 8 of the table of changes).
- On a laptop the one person is a maintainer, so no GitLab runs there and their own apps use Gitea. Where a DSOP has customers, GitLab is their forge. GitLab is far heavier than Gitea, which I have not measured, and decision 8 had it optional. Decision 25 asks whether it may be installed whenever the access file names a tenant.

**What this leaves open, as questions and not decisions.** Customers' images and dependency mirrors cannot live in Gitea's registry when customers have no Gitea account, so they go in GitLab's registries or in a registry on the ops host, and which is your question 2 in decision 25. Decisions 4, 13, 21 and 24 each say something about a customer and Gitea. I reworded the lines in 4, 13 and 21 that would now be wrong, and decision 25 lists what else is affected. Where they differ, decision 25 wins.

| Question | Answer |
| --- | --- |
| Recommended | One definition and one set of job scripts for every target. Gitea for the platform and the maintainers, GitLab for customers, and the gate and the identity as the only differences. `jdub ci job NAME` by hand stays as a fallback |
| Alternatives considered | Gitea for everyone (A): your correction rules it out, and a customer would sit beside JDUB's code. GitLab for everyone (B): the platform's code would be in the customers' forge, and a laptop would carry GitLab. A hand-run path on a laptop and a forge path elsewhere (C): the one path that is tested everywhere would be gone. Pipelines run only by SAM for customers (D): no parity, and SAM would be a dependency of the path |
| For | A path that passes on a laptop is the path that runs in production. A customer is kept away from the platform by what they can reach and not by what they are asked not to touch. The platform's own start and repair stay independent of the forge |
| Against | Two forges to run, patch and back up in a DSOP that has customers, and the heavier one for the customers. A laptop pays for a forge and a runner to run one job. The customer's file is theirs to edit, so a tenant runner and a scoped identity carry the weight, and both are unproven |
| Cost and resources | Gitea's idle memory on a laptop and GitLab's in a DSOP are unmeasured here. One reading of a throwaway Gitea, with SQLite and no runner, was about 165 MiB resident (the trial note) and says nothing about a real laptop |
| Operations and upkeep | One generator and one set of drift and lint tests, as before. A second forge's patches and backups, in a DSOP with customers. The tenant runner's image is pinned and scanned like the toolbox |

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
| Node images | The kit, yes. The JDUB node image of decision 34 is imported once by a person, and with `image: auto` there is no import step | A production machine at AWS or on premises starts from the JDUB node image (decision 34). A try-out starts from the account's stock image and takes the kit (decisions 20 and 33). Importing an image is provider-specific |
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

*Amended on 9 Dec 2026 by decision 35: SAM also reads one folder that JDUB fills, the tools folder that `jdub tools install` puts the scanners in (`jdub-ci` in the cache folder, or the folder `CI_HOME` names). It reads it by path and read-only, and it never writes to it or downloads into it. It is how SAM finds Gitleaks, Opengrep and Checkov for its editor scan and its pipeline. The folder is a fourth thing that JDUB publishes, beside the three surfaces below, and still no code of one product is imported by the other.*

*Amended on 4 Dec 2026 by decision 31: in the ownership table of decision 11, `live/` and `overlays/` are `iac/config`, and `core/apps/NAME/values/` is `iac/config/clusters/NAME/apps/`. `platform/`, `modules/`, `lib/` and each app's chart are `iac/shipped`. The rule is the same and is easier to see: a person, or SAM on a person's behalf by a branch, changes `iac/config`, and nothing else.*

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

At production level the full shape is the DSOP's 7 or more machines plus the three environments' 6, 7 and 7 or more, so 27 or more before any worker is added, and 31 or more with the management cluster of decision 27, whose three nodes and ops host are four machines. With combined roles each cluster is 4 machines (three nodes and the ops host), and with the DSOP and dev sharing a cluster the smallest honest shape is three clusters and 12 machines, or 16 with the management cluster. These are design counts and I have measured nothing.

**Where the saving comes from, largest first**

1. Combine roles where cost matters. Three machines that are both control plane and worker give real HA (when they sit on separate hosts) with three machines instead of five or six. The trade-off is that a busy workload can starve etcd, so it is a setting (`roles: combined`) that is off by default in C and D.
2. One ops host per cluster holds the registry, backup store, state, runner, keys, root CA, DNS and time source, instead of a machine per service.
3. No load-balancer machines, NAT gateways or managed services: the Gateway and DNS run on the workers.
4. One program for the entry and the mesh, Istio, with the mesh a setting of each cluster (decisions 4 and 28, amended on 4 Dec 2026), and the lighter app wherever one does the same job (decision 4).
5. Idle workspaces cost only disk. They stop after an idle timeout and start on the next request.
6. Requests and limits are sized per profile in each app's `app.yaml`, so a laptop does not carry production sizes.
7. Metrics and logs are on in every profile and kept light in A: short retention and no Grafana.
8. Node labels (`storage`, `workspaces`, `platform`) keep a busy workspace from starving the platform.
9. One app scales alone: replicas and resources are per app and per profile.

**What is shared and what never is.** Safe to share: the Gateway, DNS, the certificate issuer, the network plugin, the storage and backup engines, the identity issuer and the monitoring collector. Never shared: databases, caches, volumes and secrets (decision 4).

**The numbers I have, and the ones I do not.** I have documented minimums only. RKE2 asks for 4 GB and 2 CPUs per node (8 GB and 4 CPUs recommended). k3s asks for 2 GB for a server and 512 MB for an agent, before workloads. Longhorn recommends a dedicated SSD or NVMe disk and 10 Gbps between nodes. An article on Garage suggests three small servers for a replicated store. I have no measurement of idle memory for any JDUB component, because nothing runs yet. M1 produces the first table and M5 adds the apps. From then on a budget file in the repository sets the limit for each component and profile, and a test fails the build when one grows past it.

**A target for a small laptop, which is not a measurement.** You asked for the lightest setup that still deploys properly on a small laptop, so there is a number to measure against. Picture a 16 GB laptop that gives JDUB 8 GB. The target is that Profile A1 in its light preset, with the whole platform layer and Gitea, and with Keycloak off (decision 21), sits inside 6 GB at idle. Keycloak adds 1,250 MB by its own sizing page when it is turned on, a figure I have not measured with JDUB's sizes. SAM runs outside the cluster in a local build (decision 16), so neither its model nor a workspace counts against it. That is above RKE2's documented 4 GB minimum for one node and below its 8 GB recommendation, so the target is tight, and I chose it as a goal rather than from a measurement. If M1 shows it does not fit, the cuts come in this order: Falco off, a shorter log retention, k3s in place of RKE2, and then a smaller Core in A. I would not cut the CA, the DNS or the backups. The budget file in the repository starts from whatever M1 measures.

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

**The path of an image.** The job names are the ones in SAM's pipeline, and the tools are the programs of JDUB's lock files (decision 35), which the toolbox image carries (its recipe is written and it is not yet built for real).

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

*Amended by decision 33 on 4 Dec 2026: a fourth scope, the operating system of a machine of a cluster (a stock image and the kit), is checked at first boot with OpenSCAP and the SCAP Security Guide profile for that system. Report first, and fixes only from a tailoring tested with RKE2. Design only.*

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
| A customer's scanning pipeline | The customer's repository and the image it builds | Gitea on a laptop and GitLab where a DSOP has customers (decision 25), from the preseeded template | Code lines, and packages |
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

*Amended on 4 Dec 2026 by decision 31: in the ladder of changes below, rung 1 (settings) is your files in `iac/config`, whose layers and checks decision 31 describes, and rung 2 (overlays) is `iac/config/overlays`, which waits for milestone M5. Where the ladder says `live/PROFILE/`, `core/apps/NAME/values/` or `overlays/`, read those folders.*

**Recommendation: JDUB is a container, like SAM: one signed image and a thin wrapper command. The same pipeline that builds SAM builds it, so it gets the same gate and the same evidence. Updates arrive as signed files and apply themselves. A change you need goes next to JDUB's files and not into them, so updates stay automatic, and when the code itself must change there is a supported way to carry your change forward.**

**What you install.** Yes: JDUB is a container like SAM, and decision 7 already gave it SAM's kind of wrapper. It has two halves. The tool is one OCI image, the toolbox, run by a small script named `jdub`. What the tool makes, the cluster, is not that container: it is the nodes (CaiN containers on a laptop, machines elsewhere) and the ops host.

| Piece | What it is | Where it runs | How it arrives |
| --- | --- | --- | --- |
| The `jdub` wrapper | A small script that finds Docker or Podman, mounts your working folder and state folder, and runs the toolbox. Handing the toolbox the container socket is how CaiN makes node containers | Your machine, or the bastion | In the seed archive, checked by hash |
| The toolbox image | The `jdub` program, OpenTofu, Terragrunt, the Flux, Helm and kubectl clients, the scanners of the gate (the programs of JDUB's lock files, decision 35), the bundle tool, the guides and a read-only copy of the source of everything JDUB owns | The ops host, and the builder | A signed image: the seed archive first, then the intake |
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

**Job 2: the IDE for the dev team.** SAM's web UI is the IDE. A developer opens a browser, signs in through Keycloak at the DSOP's SAM address (`https://sam.DOMAIN`, decisions 6 and 21) and finds SAM's terminal interface: an editor, their files, a terminal, the chat and agent, Git and the Browser, in a workspace of their own. They build, test and deploy to dev from there, under a pipeline that scans what they make. In a local build the same experience comes from the person's own SAM, outside the cluster, and the local cluster is where it deploys. Decision 5 gave each user a namespace and a pod. This is what is in it.

| Part | What the dev team gets | Built from |
| --- | --- | --- |
| The IDE | SAM's terminal screen in the browser: editor, files, terminal, chat and agent, Git and the Browser. Nothing to install on the developer's machine | The SAM image, run as the workspace (decision 5). SAM already has the browser terminal, and its page loads nothing from outside |
| The team | The team is the unit: it owns its repositories, its quota and its namespaces in dev, and each member's workspace shows the team's projects (the team model is from SAM's tiers notes) | Decision 11's ownership and one file per team |
| Toolchains | The compilers and runtimes of the languages a project uses (C and C++, Python, Go, Node and others), as workspace images per language | Workspace image bundles, through the gate |
| Their repositories | An account in Gitea, the team's repositories, and the scanning pipeline template seeded in each | Gitea (decision 8) |
| Scanners | The free scanners SAM carries, in the IDE itself: a developer scans the project from the editor or with `sam pipeline scan` and sees each finding as a problem beside the code, before anything is pushed. At first gitleaks, bandit, osv-scanner, grype, tflint, hadolint and syft are on, and semgrep, checkov, kube-linter, trufflehog and nuclei are off until someone switches them on | SAM's `full` profile, and SAM's scanning guide for tuning. I have not compared the versions in SAM's image with the toolbox's. M0 adds a test that does (decision 35 replaces it with one list: SAM's runner takes JDUB's lock files) |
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

*Amended by decision 35 on 5 Dec 2026: the programs are JDUB's, in `vars/tools.lock`, and SAM's image no longer carries them (since 9 Dec 2026; Grype, Syft and Cosign are the exception, decision 35 question 8). Where this decision says that SAM's image carries the scanners, read that SAM uses JDUB's.*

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

## Decision 18: The host kit, so nobody installs anything first

*Amended by decision 29 on 18 Nov 2026: the kit is one part of a larger installer folder that also carries JDUB's seed and SAM's offline folder, and Linux gets a `setup.sh` entry in front of the same `jdub host` program. An engine that already works is used before the kit brings one, and a Red Hat family host with no engine is told the one command that installs the site's own Podman, because Red Hat does not support Docker from upstream on RHEL 9. Rootless Podman is the aim, and question 7 below is split by part. Where this decision and decision 29 differ, decision 29 wins.*

**Recommendation: JDUB brings what it runs on and checks what it cannot bring, the way an installer does. On Windows it makes its own small Linux, a per-user WSL 2 distribution called `jdub`, and puts a container engine, Python and JDUB inside it, so Windows needs neither Docker nor Python and `jdub.cmd` only forwards into it. Where WSL 2 itself is missing, an optional part of the kit carries Microsoft's own offline package for it, and `install-wsl.cmd` runs it once with an administrator's approval. On Linux it uses a Docker or Podman that already works, and brings a private engine and a standalone Python only when the host has none. Everything the kit brings is built by `jdub seed build`, pinned by version and hash in the lock file and checked before use, so every host gets the same bytes and they are the newest stable releases on the day the seed is built. Every step is said before it is taken. Approval is asked for only where rights are needed, through the system's own prompt or the administrator terminal the person opens, and when something is refused or missing the kit says in one plain sentence what it was and what to do, and changes nothing more. The few things no program can bring (virtualization switched on in the firmware, a site's own policy, an approval that is not given) are found by `jdub host check` or by the step that meets them. The kit ends in the terminal it was started in with the next command printed, and it is written to give a security program nothing to be suspicious of.**

**What you asked for, and what is true today.** You asked that whoever receives JDUB or SAM on an air-gapped Windows or Linux computer need as little as possible: bring the folder, run one thing, have it work, with no administrator rights where that can be avoided, and with every part the newest stable release, pinned and versioned the way SAM's are. You asked how to make it behave like a real program. I take that to mean a few words that each do one thing and are safe to repeat: set up, use, check and remove. Today, at M1, the person installs a container runtime and Python 3.10 or newer first ([Installation](../INSTALLATION.md), [Air-gapped operation](../AIRGAP.md)). The first real run on Windows (15 Nov 2026) showed what that costs: the PC had no Python, only the Microsoft Store shortcut that is not Python, and `jdub.cmd` ended in a window that closed at once. The batch file now says what is missing, but saying so still leaves the person to install Python and Docker, and this decision removes that step. SAM's own page says the same in one line, "On Windows the only things to install are WSL 2 with Docker and your graphics driver", and the kit is meant to take "with Docker" out of that sentence for both products. JDUB's half comes first and SAM's follows it (question 6).

**What you added the same afternoon.** You asked for these next, and I take each as a design rule. The table says where each is answered.

| You asked | The answer | Where |
| --- | --- | --- |
| That a Windows with no WSL, or a Linux with no engine, be given what is missing, offline, even if an administrator must approve it, and then be left with JDUB's terminal or SAM's console | For WSL 2, yes: an optional part of the kit carries Microsoft's offline package, and `install-wsl.cmd` runs it once with approval. For a Linux with no engine, the kit's private engine. Not for the firmware setting, which no program can change | When WSL 2 is not there; The Linux route |
| That it behave like any installer: ask for permission, and when something is not allowed or not available, say so | Every stop is one sentence saying what it was, why and what to do, and the computer is left as it was found. The approval is Windows' own prompt, an administrator terminal or `sudo` | What no kit can do |
| That it bring up a terminal or, when it is already in one, set up the next command, on a headless or minimal machine as on a desktop | It starts no terminal of its own: it runs in the one it was started in, and ends by printing the next command | What the person sees at the end |
| That the READMEs of both products state the bare minimum for Linux and Windows, on a desktop and headless | One table in each, with every figure tied to its source by a test | The system requirements the READMEs will state |
| That SAM can do the same, on a desktop or headless, because it carries a terminal, and that the documentation be careful about what that terminal cannot do | Once SAM is running, its terminal can run the later steps. A short list of steps cannot be run from it, and the guides mark each one | What SAM's terminal cannot do |
| That it be the same on most systems and as easy as possible: the kit brings the engine with what it needs, and the rest is in the containers | The kit brings the engine, Python and JDUB. What lives in the kernel or the firmware it checks and names | What the kit holds; What no kit can do |
| That it not set off antivirus alerts like Avast's, and whether that was only because it was a probe | I think it was where the probe wrote and not the word probe, and the third run, which wrote in the temporary folder, drew no prompt. That fits and does not prove it. Rules for the kit, and a run with the program on | Security software |

**What I measured, and what I did not.** The probe (`scripts/spikes/windows-wsl/probe.cmd`) imports a throwaway distribution named `jdub-probe`, tries each thing, writes what it saw to a report and removes the distribution again. It has run three times on your PC, always as an ordinary user. The first run stopped at once because of a mistake of mine: a batch test read the -1 that `wsl.exe` answers for a missing distribution as success. The second measured most of it, and Avast asked about it, so I made the third quieter: it writes its report in the temporary folder, starts no hidden window and no PowerShell, and copies the report next to itself in one last line. Everything below is about one computer, yours, and about WSL 2.3.17 on it.

| What | What the runs showed | Run |
| --- | --- | --- |
| Windows | Build 26200, version 25H2, which is a Windows 11 build (the registry's product name still reads "Windows 10 Pro"), AMD64, not running as an administrator | 1 to 3 |
| WSL | 2.3.17.0, kernel 5.15.153.1-2, WSLg 1.0.64. `wsl.exe` is in `System32`; `wslg.exe` is in `%ProgramFiles%\WSL` and is not on the PATH. One distribution, Ubuntu-22.04, version 2, which stayed running throughout | 1 to 3 |
| Your `.wslconfig` | `memory=12GB`, `processors=8`, `swap=4GB`, and no idle-time settings | 3 |
| Engine and cgroups in your Ubuntu | Docker 29.8.0 from a snap, on cgroup v1; `./jdub accept` passed 13 of 13 | The M1 acceptance run |
| Python | None, only the Microsoft Store shortcut | The first run of `jdub.cmd` |
| Import without administrator rights | Works. A 3.7 MB root file system was imported in about 0.8 s, and the distribution starts as root | 2, 3 |
| A fresh distribution's kernel and cgroups | The same as your Ubuntu: cgroup v1 in the hybrid layout, 8 processors, 11,966 MB of memory, a NAT network. All 27 kernel options checked are built in, and overlay, 9p and fuse are offered | 2 |
| The boot command | Ran as root at every start | 2, 3 |
| Drives and the Windows path, with `[automount] enabled = false` and `appendWindowsPath = false` | `/mnt/c` was empty and the mount table held no Windows drive. The Windows directories were gone from the PATH | 3 |
| Windows programs, with `[interop] enabled = false` | **No visible effect.** `WSLInterop` and `WSLInterop-late` were still registered and enabled afterwards, and only the PATH changed | 3 |
| Arguments through `wsl -e` | Spaces and the symbols ampersand, vertical bar, greater-than, caret, percent, brackets, quote, semicolon, dollar, tilde and star arrived unchanged | 3 |
| Files through standard input and output | 3.7 MB in 0.24 s. 200 MiB out of the distribution in 2.3 s and back in in 1.2 s, with the same SHA-256 on both sides each time. `certutil -hashfile` works from a batch file | 3 |
| Staying alive | With nothing using it the distribution stopped: after a 45 s wait in run 2, and within about 20 s of the last session closing in run 3, which fits Microsoft's 15 s default. A session held open kept it running | 2, 3 |
| Programs left behind | Started from a short session, a `nohup` program, a `setsid` program and both together were all gone when that session ended. Programs started by the boot command lived while a session was held open, and died with the distribution | 3 |
| Reaching a port from Windows | A listener started by the boot command answered `curl.exe` at `localhost:18081` and at `127.0.0.1:18082`, and did not answer at `127.0.0.1:18081`. By `netstat` the first listener was on the IPv6 wildcard and the second on `127.0.0.1`, which may explain it; I have not proved that | 3 |
| One network for every distribution | A fresh distribution listed Ubuntu's listeners (`127.0.0.1:8000`, `0.0.0.0:8080` and others). Every WSL 2 distribution shares one network, so a port JDUB wants may already be taken by another | 3 |
| Holding a distribution open | Both `wslg.exe -d NAME -- sleep 30` and a minimized `wsl.exe -d NAME -e sleep 30` kept it running (`ps` inside showed the `sleep 30` a few seconds after each started). Whether either showed a window or a taskbar button: the probe recorded "cannot tell" for both, which is also what a question records when no key is pressed for 20 seconds, and afterwards you told me "no window". That is one report, made afterwards, on one computer, and it does not say why | 3 |

**What this settles, and what it does not.** For your PC and WSL 2.3.17 it settles the four questions the design depended on. An ordinary user can import a distribution and start it (question 1). The engine cannot be left running with no session open (question 2). A port opened inside is reachable from Windows while a session is held, with one oddity (question 3). A fresh distribution has the same cgroup layout as your Ubuntu (question 4). It also settles that drives and the Windows path can be switched off, that arguments and large files pass through `wsl.exe` intact, and that two quiet ways of holding a distribution open work, though neither showed you a window. It does not settle whether Windows programs can be kept from starting inside the distribution, because the switch had no visible effect; why neither holder showed anything on your screen; why `127.0.0.1:18081` did not answer; the exact delay before the distribution stops; anything on Windows 10, on a Windows with no desktop, on WSL 2.5 or later (which is cgroup v2 only), or on a PC with no WSL; and how any security program but yours reacts. Those are questions 10 to 14, and every claim below is limited to what the table shows.

**What each kind of computer needs from the person**

| Computer | What the person does | What the kit does | What no kit can do |
| --- | --- | --- | --- |
| Windows 11 with WSL 2 already working (yours) | Unzip the kit, run `setup.cmd`, then `jdub.cmd up` | Checks, verifies its own files, makes the `jdub` distribution, and forwards every `jdub.cmd` command into it. `up` starts the engine as a held session (below) | Nothing is missing, as far as three runs on your PC show. The kit itself is not built |
| Windows with no WSL 2, on a desktop | Once per computer: right-click `install-wsl.cmd`, choose Run as administrator, approve Windows' prompt, restart if asked. Then, as an ordinary user, `setup.cmd` | `install-wsl.cmd` needs the optional `wsl/` part of the kit. It refuses if WSL already answers, checks the Windows build and the package's hash, installs the package, turns on the Virtual Machine Platform component and says whether a restart is needed | Switch virtualization on in the firmware, or approve for the person. Not yet tried: I have no Windows without WSL to try it on (question 11) |
| Windows with no desktop (Server Core, a remote command prompt) | The same two files from an administrator command prompt. The elevated terminal is the approval, and there is no prompt to click | The same. The batch files open no window and ask no dialog, and the held session is a job of the open terminal | Not measured: I have run nothing without a desktop, and Microsoft's install page does not mention Windows Server (question 10) |
| Windows 10, version 2004 (build 19041) or later | The same as Windows 11 | The same. The package and `install-wsl.cmd` refuse older builds and say so | Not measured: I have no Windows 10. The held-session design does not use the boot command, which Microsoft's page documents only for Windows 11 and Server 2022 |
| Linux, with a desktop or without, and a working Docker or Podman | Run `./jdub` | Installs nothing: it uses what works, as M1 does | JDUB has not been run on Podman |
| Linux with no engine | Run `./jdub host install` once. The one step that needs root goes through `sudo`, and the system asks for the password | Unpacks a private engine into its own folder with its own socket and data directory, and touches no package manager and no engine that is already there | Bring what the kernel and the host provide: cgroups, the networking modules and `iptables` (question 14). Run without root at all (rootless is later, question 7) |
| macOS | Docker Desktop or any engine, as today | Nothing | The kit does not cover macOS, and I have none to measure on |

**The Windows route.** `setup.cmd` is a batch file, because it must run on a Windows that has nothing on it: no Python to run a script with, and a site may limit PowerShell (execution policy and constrained language are common controls, and I have not met yours). It uses only programs that Windows ships: `wsl.exe` and `certutil.exe`, and in `install-wsl.cmd` also `dism.exe`, `msiexec.exe` and one small program that shows whether the session is elevated. It keeps the lessons of the probe: every exit code is saved as text before it is tested, because `wsl.exe` answers -1 for a distribution that does not exist and a negative number passes the batch test `if not errorlevel 1`; it never runs `wsl --shutdown`, which would stop your Ubuntu too; and it passes arguments and files through `wsl.exe` the way the third run showed they pass, unchanged. `setup.cmd` never installs WSL. The one step that changes the whole computer is a separate file that the person starts on purpose.

*Figure: setup.cmd and install-wsl.cmd · what happens, and where each stops*

```mermaid
flowchart TB
  S["<b>setup.cmd</b><br/>double-click or run in a terminal;<br/>no PowerShell, no Python"] --> C1["<b>1 Check</b><br/>Windows build, WSL 2 answering,<br/>the name jdub free, ports free, disk space"]
  C1 -->|"WSL 2 missing"| A["<b>Stop, change nothing</b><br/>name install-wsl.cmd, or Microsoft's one step<br/>where the kit has no wsl part"]
  C1 -->|"refused, not allowed<br/>or virtualization off"| Q["<b>Stop, change nothing</b><br/>one sentence: what it was,<br/>why, and what to do"]
  C1 -->|"all present"| H["<b>2 Verify</b><br/>the kit's files against their hashes<br/>(certutil, part of Windows)"]
  H -->|"a hash differs"| X["<b>Stop</b><br/>name the file; nothing was imported"]
  H -->|"all match"| I["<b>3 Import</b><br/>wsl --import jdub into a folder under your profile,<br/>as a version 2 distribution"]
  I --> W["<b>4 Configure</b><br/>wsl.conf: no drive mounts, no Windows path;<br/>logs under your profile, none in the kit's folder"]
  W --> R["<b>5 Start and prove</b><br/>the engine runs as a held session and answers;<br/>one container runs and is removed"]
  R --> Z["<b>Ready, and the next command is printed</b><br/>jdub.cmd forwards every command into the distribution"]
  A -.->|"the person runs it, once per computer"| IW
  subgraph IW["install-wsl.cmd, run as administrator"]
    direction TB
    W1["<b>a Refuse if WSL answers</b><br/>the package could replace a newer one"] --> W2["<b>b Check</b><br/>administrator, Windows build 19041 or later,<br/>the package's hash"]
    W2 --> W3["<b>c Install</b><br/>the package, then the<br/>Virtual Machine Platform component"]
    W3 --> W4["<b>d Say what is left</b><br/>restart if Windows asks, then run setup.cmd"]
  end
```

**When WSL 2 is not there.** Microsoft's install page has an "Offline install" section, and it gives three steps. Download and install the latest WSL package, an MSI, from the project's releases page on GitHub. Open a PowerShell window with administrator privileges and run `dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart` to turn on the Virtual Machine Platform component, after which the page says you will likely need to restart. Install a distribution from a `.wsl` file. The third step is not needed, because the kit imports its own root file system. So everything WSL 2 needs can travel on the kit, and what cannot travel is the person's approval and a restart. Microsoft names PowerShell for the second step; `dism.exe` is an ordinary program, so I expect an elevated command prompt to run it as well, and that is part of question 11.

What the package is, from its own source (read on 15 Nov 2026). It installs for the whole computer (`Scope="perMachine"`), under `%ProgramFiles%\WSL`, which is why it needs an administrator and why `wslg.exe` was found there on your PC. It does not turn on the Virtual Machine Platform component itself, which is why Microsoft's second step exists. And it allows downgrades (`MajorUpgrade AllowDowngrades="yes"`), so running an older package on a PC that has a newer WSL would replace the newer one. That decides the first step of `install-wsl.cmd`: if `wsl.exe --version` answers, it stops and says WSL is already there, so it never touches a PC where WSL works. The package also runs its own check of the system before it installs (`WslValidateInstallation`), which as I read its source earlier that day refuses Windows builds older than 19041, Microsoft's stated minimum. The script checks that first and says it in a sentence.

Two versions are in play. The newest release not marked as a pre-release was 3.0.3, published on 9 Oct 2026, whose notes say the kernel package was updated to 6.18.54.1; its package, `wsl.3.0.3.0.x64.msi`, is 367,575,040 bytes. The newest of the 2.x line, 2.7.14, is 258,990,080 bytes. The kit carries 3.0.3 and records 2.7.14 as the fallback, to be carried only if a run shows 3.0.3 failing; it does not carry both. The 3.0.4 pre-release of 20 Oct is not used. Two consequences follow. The package is large, so the `wsl/` part of the kit is optional, and a kit for computers that already have WSL leaves it out. And a WSL from the kit is cgroup v2 only, since release 2.5.1's notes say "Remove cgroupv1 support", whereas M1 passed on cgroup v1, so the acceptance of this part has to run on v2 (question 12).

What `install-wsl.cmd` does, in order, with each step said before it is taken and written to a log under `%LOCALAPPDATA%\jdub\logs`:

1. Stop if WSL answers, and say so.
2. Stop if it was not run as an administrator, which a small Windows program can show (`whoami /groups` lists the elevated integrity level, as far as I know; to be tried), with one sentence: this step needs an administrator, so right-click the file and choose Run as administrator, or ask the person who looks after the computer.
3. Stop if the Windows build is older than 19041.
4. Check the package against its hash with `certutil`.
5. Install it with `msiexec`, which writes its own log.
6. Turn on the Virtual Machine Platform component with `dism.exe`.
7. Say what is left: a restart, if Windows asked for one, and then `setup.cmd`.

It raises no rights by itself: the person starts it as an administrator, so the prompt is Windows' own and the approval is the person's own act, and on a computer with no desktop the elevated terminal is that approval. If approval is not given, the script has changed nothing and says so. A batch file has no dependable way to read whether virtualization is on in the firmware (`systeminfo` prints it in the language of the Windows, and `wmic` is gone from newer Windows 11 builds, as far as I know), so the script does not guess: WSL 2 tries to start, and when Windows says virtualization is off, the kit passes the message on and says where the setting is. The README tells the person how to look first (Task Manager, Performance, CPU, which shows whether virtualization is enabled, as far as I know).

It is the one step that changes the whole computer, so it is a separate file that the person starts on purpose, and `setup.cmd`, which any person can run for themselves, never starts it. It needs an administrator once per computer, and `setup.cmd` is then once per person. `install-wsl.cmd` has not been run on anything: your PC has WSL, and I will not ask you to remove it. The way to try it is a Windows 11 virtual machine with no WSL (question 11).

**How the engine stays up.** The runs say that a distribution stops soon after its last session ends, and that nothing started from a short session survives it: not a `nohup` program, not a `setsid` program, not both. Programs started by the boot command live, but only while some session holds the distribution open, and they die with it. So the engine cannot be started and left, and nothing on the Windows side keeps it up short of a service or a scheduled task, which the kit does not make. The design that follows is that the held session is the engine: `jdub.cmd up` starts one long session that runs the engine in the foreground, and every other `jdub.cmd` command is a short second session that talks to it. That works the same on every Windows because it does not use the boot command, which Microsoft's page documents only for Windows 11 and Server 2022.

Two quiet ways of holding a session worked in the probe: a minimized console window (`start /min wsl.exe ...`) and `wslg.exe` from `%ProgramFiles%\WSL` (it is not on the PATH, so the kit would call it by its full path). Neither hides anything, and on your PC neither showed you anything: afterwards you told me "no window", where the probe's own record says "cannot tell". That is one report on one computer, and I do not know why a minimized console left no taskbar button, if that is what happened. One guess, not tried: Windows 11 can hand a new console to Windows Terminal, which may open it as a tab, and the probe's question asked about a window and a taskbar button only. So the kit cannot count on the person seeing the engine. It starts the held session as a minimized console titled "jdub engine", because that needs nothing special, and it says in the terminal the person is in what it started, that there may be no window to see, how to ask whether the engine is held (`jdub.cmd status`) and how to end it (`jdub.cmd host stop`). `jdub.cmd down` stops the cluster. If there is a window and it is closed, the engine stops within about twenty seconds, and the README says so. `wslg.exe` has no console of its own, as far as I know, so it may suit better, and the first build of `jdub.cmd up` on your PC will show which of the two is better (question 10). A hidden window, or a hidden PowerShell started to do the holding, would do the same job and is exactly what security programs look for, so the kit uses neither.

On a computer with no desktop there is no taskbar, and a minimized window may not exist. The held session then has to be a job of the terminal the person is in, and it may end when that terminal's session does. Whether it survives on a remote shell is open (question 10), and if it does not, the README will say so plainly: on such a machine the engine runs only while one terminal is kept open.

A restart of Windows ends everything, and the kit adds no startup entry, so after a restart nothing runs until the next `jdub.cmd` command starts the held session and the engine starts the nodes again. That answers question 8 by a rule and not by a measurement, and it changes my answer to the sixth question at the top of this record, which said the nodes restart with the machine: on Windows they come back with the next command. Two global settings would change the picture: `[general] instanceIdleTimeout` (15 s by default, and as I read Microsoft's page -1 turns it off) and `vmIdleTimeout` (60 s). They live in `.wslconfig`, which every distribution shares, and a change needs `wsl --shutdown`, which would stop your Ubuntu too, so the kit never edits it. It tells the person that they exist and does nothing more.

**What it changes on your PC, and nothing else.** `setup.cmd` changes one folder under your profile (`%LOCALAPPDATA%\jdub`), which holds the distribution's disk file and the kit's logs, and adds one registration of the distribution `jdub`, which WSL itself makes. That is all: nothing is written in the kit's own folder, which a person may have unzipped on the Desktop (see Security software below), and there is no `.wslconfig` (every distribution shares it, and a change needs `wsl --shutdown`, so the kit only tells you), no path entry, no service, no scheduled task, no startup item, no firewall rule and no change to your other distributions. `jdub.cmd host remove` takes away exactly this with `wsl --unregister`, which Microsoft's page says deletes the distribution's data for good, and it offers a backup first with `wsl --export`. `install-wsl.cmd` is the exception, and says so before it starts: it changes the computer and not the profile, since the package installs for every user under `%ProgramFiles%\WSL` and turns on the Virtual Machine Platform component. `host remove` does not undo that, because other programs may use WSL by then. Taking WSL away is `wsl --uninstall`, which `wsl --help` on your PC lists, and it is the person's decision, and the README says so.

**Why a distribution of its own, and not your Ubuntu.** A platform that runs privileged containers should not live in the distribution the person uses for everything else. A distribution of its own can be backed up, removed and hardened without touching anything else. Microsoft's defaults mount your drives under `/mnt` and let Linux start Windows programs, which is what most people want from their own Ubuntu. The `jdub` distribution switches them off with `[automount] enabled = false`, `[interop] enabled = false` and `appendWindowsPath = false`, and the third run measured what that does on your WSL 2.3.17. Drives: nothing is mounted, and `/mnt/c` is empty. The Windows path: gone from the PATH. Interop: **no visible effect**. The entries that let Linux start a Windows program were still registered and enabled afterwards, so I do not claim that nothing inside can start one, and I did not test whether one can. This lowers the exposure and is not a wall: Microsoft's page says a drive can still be mounted by hand or through `fstab`, so root inside the distribution could mount one, and the wall is the virtual machine around it. Because the drives are not mounted, files go in and out through standard input and output (`wsl -d jdub -e tar -x < file`), which the third run showed working for 200 MiB, out in 2.3 s and in in 1.2 s, and mounting by hand is also how SAM's project folder could come in (question 6).

**Security software.** Your Avast asked about the second probe run, and you wondered whether that was only because it was a probe. I think not. What I have is what its prompt said, as you pasted it: a "protected folder" prompt about `probe.cmd` changing `probe-report.txt` on the Desktop. I read that as a new, unsigned script writing into a folder the program guards, and not as a reaction to the word probe or to anything the script did to WSL. That is a reading and not a measurement, and Avast's own log would say more. The third run wrote its report in the temporary folder and copied it next to itself in one last line, and you told me afterwards that Avast said nothing to it. That fits the reading and does not prove it: it is one run on one computer, one copy may be treated differently from many writes, and Avast may be remembering how the first prompt was answered, which I do not know. So a quiet run of the probe cannot stand in for the acceptance run, which has to start from a folder and a state that Avast has not seen (question 13). The kit keeps to these rules, and a test over its files checks each one, as the probe's tests do:

1. It writes only under `%LOCALAPPDATA%\jdub`, and treats its own folder as read-only, because a person may unzip it on the Desktop or in Documents, which security programs guard.
2. It hides nothing: no hidden window, no PowerShell and no script host. The held session is started minimized and with a title, and where Windows shows nothing for it, as on your PC, the kit says in the terminal it was started in what it started and how to end it.
3. It leaves nothing that survives a restart: no startup item, no scheduled task, no service and no registry write of its own. `install-wsl.cmd` installs Microsoft's package and turns on a Windows component, and says so before it does.
4. It raises no rights by itself. The person runs `install-wsl.cmd` as an administrator, so the prompt is Windows' own.
5. It uses no network and downloads nothing, which the air gap's rule already requires.
6. It says each step before it takes it and writes it to a log, so that when a program blocks a step, the person and I can see which.
7. It runs only programs that Microsoft ships: `wsl.exe` and `certutil.exe`, and in `install-wsl.cmd` also `dism.exe`, `msiexec.exe` and the one program that shows whether it is elevated.

What this cannot promise is silence on every security product. A batch file cannot carry a digital signature, as far as I know, and many programs trust signed code and question unsigned scripts. The answers that last are two. One is a signed installer package that wraps the same steps; it needs a code-signing identity, so it waits, and the steps are written so that a package can wrap them without change. The other is a list of the kit's files with their hashes that a site's administrator can put on an allow list, which is what `SHA256SUMS` already is. The README has a short paragraph on what to do when a program asks: which step it was, and what that step does. The acceptance of M1b runs the kit with Avast on and Windows Security's controlled folder access on, and writes down every prompt (question 13).

**What the kit holds**

| Part | What I intend | Pinned by | Licence, as far as I know |
| --- | --- | --- | --- |
| Base system | A minimal root file system. The probe uses Alpine's mini root file system, 3.24.4; a glibc base is the alternative (question 5) | Release and SHA-256 of the file | Not read |
| Engine | Docker Engine's static binaries. Docker's download listing shows `docker-29.9.3.tgz` as the newest on 15 Nov 2026, and your snap is 29.8.0. Docker's page says the archive gives `dockerd` and `docker`; I expect `containerd` and `runc` in it too and have not listed its files | Version and SHA-256 | Not read for the binaries |
| Python | The base system's package inside the Windows distribution. On a Linux host with no Python 3.10 or newer, a standalone build (python-build-standalone: its repository's own licence is MPL-2.0, and the archives carry Python's and their libraries' licences, which I have not read) | Version and SHA-256 | Not read |
| WSL's own package (the optional `wsl/` part) | Microsoft's installer for WSL 2: `wsl.3.0.3.0.x64.msi`, 367,575,040 bytes, SHA-256 `ae977286974255bd26bf925f00f40f5692c6b2084155cbc0563c09aea091f211` as GitHub's release listing showed it on 15 Nov 2026. The newest of the 2.x line, 2.7.14 (258,990,080 bytes, `db084e538279a59e90a26ec598d8aa8a4dff8309f41d078fd06242953ac1ebcd`), is recorded as the fallback and not carried | Release and SHA-256, compared with the listing the first time `seed build` fetches it, then recorded in the lock | The repository's licence file is MIT. The package also holds Microsoft's Linux kernel build, whose notices I have not read |
| JDUB | This repository, as one release | The release's hash | Ours |
| The seed | The images of M1 (k3s, the registry, Garage, CoreDNS), loaded into the engine inside the distribution | Tag and digest, as today | As today |

Docker's page says: "We do not recommend installing Docker using binaries in production environments as they don't have automatic security updates." It adds that the static binaries' build-time dependencies are not patched by the Linux distribution's updates, that updating means installing each new release by hand, and that static binaries "may not include all functionalities provided by the dynamic packages". That is the cost of this route. The kit pays it by being rebuilt, pinned and scanned at every release (M8) instead of waiting for an engine that updates itself, and M1b's acceptance run is what shows whether JDUB needs anything the static build lacks. Until M8 the kit's files are pinned and not scanned, which `jdub host status` says every time, as `seed status` already does for the images.

**Versions, pinned the way SAM's are.** SAM keeps `vars/dependencies.env`, from which it generates `dependencies.lock` and `docs/VERSIONS.md`, and ships `SHA256SUMS`. JDUB's equivalent is `bundles/lock.json`, which already holds each image's tag and digest. The kit adds a `host` section to it: the base, the engine, Python and, for the optional part, WSL's package, each with its release, its address and its SHA-256. A hash is blank until `jdub seed build` first sees the file, then it is recorded, and from then on a changed hash is a stop and never a silent update. Taking a newer release is a reviewed change to the lock with the release notes read, as the bumps of registry 3, k3s 1.37 and CoreDNS 1.15 were. The kit's own `SHA256SUMS` protects against a damaged or mixed-up copy. It does not protect against someone who replaces the kit and its list together, which only a signature does, and signing arrives with the release gate (decision 13, M8).

**The Linux route.** In this order, and it stops at the first that works:

1. An engine that already answers (`docker info` or `podman info`). It is used and nothing is installed, because a site that approved an engine should keep it. The host I would expect at a Department of Defense site is Red Hat Enterprise Linux, whose own engine is Podman (Red Hat's RHEL 9 guide lists Podman first among its container tools, says that Red Hat removed Docker's engine in RHEL 8 and calls Docker from upstream projects unsupported in RHEL 9, as decision 29 records). M1 left Podman out on purpose, so M1b tries it (below).
2. A private engine from the kit, started by `jdub host install` with root once (decision 29 makes an exception for a Red Hat family host, where the installer stops and prints the command that installs the site's own Podman): its own socket, data directory and execution directory, set by `dockerd`'s own options (as I know the daemon; to be tested), so it can sit beside another engine without touching it. The one command that needs root runs through `sudo`, so the system asks for the password in its own way. Where there is no `sudo`, or the person may not use it, the kit prints the exact command, says it needs root and changes nothing. The static binaries need more than they carry: Docker's page lists `iptables` 1.4, git 1.7, `ps`, XZ Utils 4.9 and a mounted cgroup hierarchy. `host check` tests each and names the one that is missing, and whether the kit can carry any of them is question 14.
3. Rootless, later. Docker's rootless page lists `newuidmap` and `newgidmap` (the `uidmap` package) and at least 65,536 sub-IDs for the user. It says nothing about running Kubernetes nodes as containers, JDUB's nodes are privileged containers, and I know of no evidence that k3s runs in them under a rootless engine, so this is an experiment and not a promise.

Python on Linux is the host's when it is 3.10 or newer, the kit's standalone build when not. Decision 15's toolbox image would make host Python unnecessary wherever an engine exists, and when that ships this row shrinks to the engine alone.

**What the person sees at the end.** The kit starts no terminal and no window of its own, because it already runs in one: Windows opens a console window for a double-clicked `.cmd` file, and a person who typed the command is in a terminal already. It ends there with the same lines on every system: what was done, what was left alone, and the next command to type. On a desktop the window stays open until a key is pressed (the files end with a guarded `pause`, as `jdub.cmd` does today). On a computer with no desktop the person is already in a terminal, so the kit prints the same lines and gives the prompt back. It offers to run the next command and does not run it unasked: the question defaults to "no" after twenty seconds, so a script that calls the kit never waits for ever. A refusal is the same everywhere: one sentence saying what it was, why it matters and what to do, and then the kit stops with the computer as it found it. When the JDUB Console exists (decision 19, milestone M1c), the next command is the one that opens it.

**What SAM's terminal cannot do.** SAM runs in a container and has a terminal built in, on a desktop and on a computer with no desktop alike. Once SAM is running, the later commands (`jdub up`, `jdub status`, `jdub host check`, `jdub accept`) can be typed into it, and the person never needs to leave. The first install cannot be, because SAM needs the engine and the engine comes with the kit. Some later steps cannot either, once SAM runs on the kit's engine (question 6), because what they act on is outside SAM or is what SAM runs on. The guides mark each of them "run this in the terminal you started SAM from", SAM offers none of them as a button, and when a command typed into SAM's terminal needs the host, SAM prints the exact command and waits. It never runs a thing on the host by itself.

| Step | Why SAM's terminal cannot run it |
| --- | --- |
| The first install and the first start of SAM | SAM is not running yet, so the first step is always in the host's terminal |
| Anything that needs an administrator or root: `install-wsl.cmd`, and `jdub host install` on Linux | The approval belongs to the host: its prompt on a desktop, or its `sudo`. A container has neither and should not have |
| Anything that restarts the engine, WSL or Windows: a kit upgrade, `wsl --shutdown`, the restart after WSL's package | It stops SAM and the terminal inside it, and the person watches the screen go blank |
| `jdub.cmd host remove` | It deletes the distribution that SAM's container lives in |
| Firmware and policy: virtualization, a site's block on `wsl.exe` or on scripts | They are outside the running system |
| The graphics driver | It is installed on the host, and SAM only uses it |
| Files on the host that SAM has no mount for | With the drives unmounted, SAM sees only what its wrapper hands it |

A test over SAM's and JDUB's guides finds every command on this list and fails when one lacks the mark. SAM's repository is not touched before the kit exists.

**The system requirements the READMEs will state.** Both products' READMEs get the same table, one column for each kind of computer, so that a person can tell before downloading whether the computer will do. Every figure comes from a place a test can read (the memory minimum from the settings file, the Windows build from the kit's own check, the sizes from the lock), and the test fails when a README and its source differ. These are the rows, with what I would put in them today. A cell that says "not measured" stays that way in the README until a run measures it.

| | Windows with a desktop | Windows with no desktop | Linux, with a desktop or without |
| --- | --- | --- | --- |
| System | Windows 10 version 2004 (build 19041) or later, or Windows 11; 64-bit Intel or AMD | Not measured | A kernel that runs the engine (3.10 or newer, Docker's page says) with cgroups mounted; 64-bit Intel or AMD |
| Firmware | Virtualization on, and on a virtual machine nested virtualization | The same | Nothing |
| Rights | An administrator's approval once per computer, and only where WSL 2 is missing; none for anything else | The same, from an administrator command prompt | Root once, through `sudo`, and only where no engine works |
| To install first | Nothing: not Docker, not Python | Nothing | Nothing where a Docker or Podman works. Otherwise the kit brings the engine and Python, and the host needs `iptables`, `ps`, git and XZ Utils until question 14 says otherwise |
| Memory for containers | 4 GB, 6 GB better | The same | The same |
| Disk | Not measured | Not measured | Not measured |
| Network | None | None | None |
| Not covered | ARM64, a Windows older than version 2004, macOS (Docker Desktop, as today) | The same | ARM64 |

The memory row is `JDUB_MIN_MEMORY_MB` (4096) with the 6 GB target of decision 12, and one idle node with its helpers used 554 MiB in the first real measurement. SAM's README gets the same rows with SAM's own figures, which come from its hardware check, and its graphics-card row stays as it is; I have not read SAM's figures again for this record.

**What no kit can do**

| Limit | What the kit does about it |
| --- | --- |
| WSL 2 is not installed | With the optional `wsl/` part, `setup.cmd` stops and names `install-wsl.cmd`. Without it, it quotes Microsoft's one step (administrator PowerShell, `wsl --install`, restart). It never installs anything by itself |
| The person is not an administrator, or does not approve | `install-wsl.cmd` stops at its second step with one sentence, has changed nothing and says who to ask. Nothing can be installed for the whole computer without that approval |
| Virtualization is off in the firmware, or the Windows is itself a virtual machine without nested virtualization | Passes on what `wsl.exe` reported and says the setting is in the firmware or the hypervisor, which no program can change. A batch file has no dependable way to read it first |
| A site's policy blocks `.cmd` files, `wsl.exe` or distribution import | Prints the command that failed and the system's own message. I cannot know your site's rules, and if they forbid WSL the Windows route is closed and JDUB needs a Linux machine |
| A security program asks or blocks | Says which step it was in, from its log, and what that step does. Allowing it is the site's act (see Security software) |
| The Windows is older than version 2004, or is ARM64 | Says so. The kit is amd64 only for now. Your PC is AMD64, and I have no ARM64 machine to measure on |
| The virtual machine has too little memory | JDUB's M1 warning, which names the `.wslconfig` setting. The kit never edits that file |
| The cgroup layout is v1 and Kubernetes drops the fallback | M1's warning and its way out. Kubernetes' enhancement proposal 5573, cited in M1's page, puts the removal no earlier than 1.38 (question 4). A WSL from the kit is v2 only (question 12) |
| A step that needs the host's terminal is typed into SAM's | SAM prints the command and waits (see What SAM's terminal cannot do) |
| A Linux host lacks what the private engine needs from the kernel or the host | `host check` names the one that is missing (question 14) |

**Open questions.** Each has a way to be answered, and each changes the design if it comes out the other way. The first four were answered by the probe, and I keep them here with their answers.

| # | Question | How it is answered | What changes with the answer |
| --- | --- | --- | --- |
| 1 | **Answered: yes.** Can a person who is not an administrator import a distribution and start it? Microsoft's import page does not say | Runs 2 and 3: a 3.7 MB root file system imported in about 0.8 s as an ordinary user, and the distribution starts as root | The Windows route needs no second administrator step on a PC where WSL 2 is on. It is shown for WSL 2.3.17 on your PC only. A site policy that switches WSL off would still stop it |
| 2 | **Answered: no.** Does the engine keep running when no window is open? | Runs 2 and 3: the distribution stopped within about 20 s of its last session closing (a 45 s wait was enough in run 2). `nohup`, `setsid` and both left nothing behind when a short session ended. Programs started by the boot command lived only while a session was held | The engine is the held session (How the engine stays up). The boot command is not needed and `.wslconfig` stays untouched. Still unmeasured: why the holder showed nothing on your screen, and the exact delay (question 10) |
| 3 | **Answered, with one oddity.** Does Windows reach a port opened inside the distribution? | Run 3: `localhost:18081` and `127.0.0.1:18082` answered, and `127.0.0.1:18081` did not. I suspect the first listener was IPv6 only and have not proved it | Whether `kubectl` and a browser on Windows reach the cluster in M3 is for the acceptance run. The kit tests the address the person will use, and tests ports before it uses them, since every distribution shares one network |
| 4 | **Answered for 2.3.17.** Which cgroup layout does a fresh distribution get, and can the kit choose? Microsoft's page lists `[automount] cgroups` (`v1` or `v2`, default `v2`) and `isolateDistroCgroup`, and the WSL 2.5.1 release notes, which TROUBLESHOOTING cites, say "Remove cgroupv1 support" | Run 2: cgroup v1 in the hybrid layout, as in your Ubuntu. Whether the kit can choose was not tried, because it needs a newer WSL | A WSL from the kit (3.0.3) is cgroup v2 only, which M1 has never run on (question 12) |
| 5 | Alpine (small, musl) or a glibc base for the distribution? | Size, idle memory and the acceptance run on both | The base in the lock, nothing above it |
| 6 | How does SAM reach the person's project folder when drives are not mounted: one chosen folder mounted with DrvFs, or a copy by stream? Does its GPU path work from a second distribution? | A trial with SAM's wrapper in the `jdub` distribution | Whether `sam.cmd` can be added to the kit, and what the hardening costs SAM |
| 7 | Can the nodes run under a rootless engine, and does a private engine coexist with another? | Trials on a throwaway Linux | Whether Linux needs root once or never. Decision 29 splits the trial by part (SAM's container, JDUB's helper containers and a node) and makes rootless Podman the default for each part that passes |
| 8 | **Answered by a rule.** What starts the cluster again after Windows restarts, with no administrator rights? | The kit adds no startup entry, so nothing does: the next `jdub.cmd` command starts the held session and the engine starts the nodes again. Whether the nodes come back correctly after an abrupt stop is for the acceptance run | On Windows "the nodes restart with the machine until `jdub down`", my answer to the sixth question at the top of this record, becomes "they come back with the next command", and the README says so |
| 9 | How does a newer kit replace an older one without losing the cluster's data: update the programs inside the distribution, or export, import and restore? | A trial on a distribution that holds a running cluster | Whether `setup.cmd` may ever import over an existing `jdub`, or must refuse and say how to update |
| 10 | **Partly answered.** What does the held session look like, and can it be held where there is no desktop? | On your PC you saw no window while either holder ran: the probe recorded "cannot tell", and your message afterwards said "no window". Still to do: look again with the real kit's `jdub.cmd up`, at the taskbar and also for a new tab in Windows Terminal, and try a remote shell on a Windows with no desktop | The holder is a minimized window, or `wslg.exe`, or on a machine with no desktop a job of the open terminal. Since a window cannot be counted on, `jdub.cmd up` says what it started, `jdub.cmd status` and `host stop` are the way to see and end it, and the README says so |
| 11 | Can `install-wsl.cmd` install WSL offline on a PC that has none, from an ordinary elevated command prompt, and does a distribution then import and start? | A Windows 11 virtual machine with no WSL, nested virtualization on and the network off: run it as administrator, restart, run `setup.cmd`. I cannot try it on your PC without removing what works | If it fails, the kit says Microsoft's online step and drops the optional `wsl/` part. If it works, the README's Windows rows can say so |
| 12 | Does the kit's own WSL (3.0.3, cgroup v2 only) pass the acceptance run? M1 passed on cgroup v1 and has never run on v2 | The same virtual machine after question 11, or your PC after `wsl --update`, which would change your Ubuntu too and is your choice | Whether JDUB's v1 fallback matters for any host the kit makes, and whether the engine's static build works on v2 |
| 13 | **Partly answered, for the probe.** What does a security program say about the kit? | The third probe run drew no prompt from Avast (your message), which fits the reading that it was where the second run wrote. The acceptance run: Avast on and Windows Security's controlled folder access on, every prompt written down, with the kit unzipped in a folder that Avast has not been asked about before, or on a second computer, because I do not know how you answered the first prompt | Which file or step changes, and how soon the signed installer package moves up |
| 14 | What does a private engine on Linux need from the host that the kit cannot carry? Docker's page lists `iptables` 1.4, git 1.7, `ps`, XZ Utils 4.9 and a mounted cgroup hierarchy for the static binaries | A throwaway Linux without each of them, to see which really matter for JDUB's nodes | What `host check` must test and what the README lists |

**Order of work, and how it is tested.** Each step ends with something you can run.

1. The probe on your PC. It changes nothing that stays. Done: three runs.
2. The kit builder inside `jdub seed build`: root file system, manifest and hash list, and the `host` section of the lock, with WSL's package for the optional part. Built on your connected WSL Ubuntu, which has an engine.
3. `setup.cmd`, `install-wsl.cmd` and the `jdub.cmd` forwarder, which passes the command's exit code through so SAM's helm button keeps working. Tested by you on your PC, and `install-wsl.cmd` on a virtual machine with no WSL.
4. `jdub host check`, `install`, `status`, `stop` and `remove`, in Python, for both routes, with the finish: what was done, what was left alone and the next command. On Windows `setup.cmd` is the batch front of `check` and `install`, because it must run before any Python exists, and after that `jdub.cmd host ...` forwards.
5. The Linux route: the order above, the private engine and the standalone Python.
6. SAM through the same kit, after question 6, with the list of steps its terminal cannot do marked in its guides.
7. The READMEs' requirement tables, each figure tied to its source by a test.
8. A generated `docs/VERSIONS.md` from the lock, the way SAM's is.
9. The one installer folder for SAM and JDUB, with `setup.sh` for Linux, the order in which an engine is chosen and the trial of rootless Podman by part (decision 29).

I cannot run Windows here. The scripts get text checks in the repository, like the probe's: only the kit's own distribution name, no `--shutdown`, exit codes kept as text, no hidden window, no PowerShell, no write outside `%LOCALAPPDATA%\jdub`, and every file named in the manifest present with the hash it names. `install-wsl.cmd` is the one file that may name `dism.exe`, `msiexec.exe` and the program that shows whether it is elevated. The steps that need a real Windows are run by you, and each script writes a report file that I read.

The acceptance of M1b: on a Windows 11 PC with WSL 2 on and with no Python, no Docker and no administrator rights, with the network off, `setup.cmd` and then `jdub.cmd accept` pass 13 of 13, as in M1. A second `setup.cmd` changes nothing. `jdub.cmd host status` agrees with the lock. `jdub.cmd host remove` leaves no folder and no distribution called `jdub`, and `wsl --list --verbose` shows your other distributions as they were, same names, states and versions. On a PC with WSL 2 off, `setup.cmd` stops, has changed nothing and names `install-wsl.cmd`. On a Windows 11 virtual machine with no WSL and the network off, `install-wsl.cmd` run as an administrator installs it, and after the restart `setup.cmd` and `jdub.cmd accept` pass, or the record says that part was not run. The run on your PC is made with Avast on and Windows Security's controlled folder access on, and every prompt is written down. `accept` is run on cgroup v2 as well as on v1. On Linux, a host with a working Docker has nothing installed and `./jdub accept` passes, a throwaway distribution with no engine gets the private engine and passes, and a throwaway RHEL-compatible distribution with Podman is tried and the result recorded, pass or fail. That last one is the nearest I can get to a Department of Defense host from your PC, and it is a stand-in and not the real thing.

| Question | Answer |
| --- | --- |
| Recommended | A kit that brings its own engine, base system and Python and, for a Windows with no WSL 2, Microsoft's offline package for it: on Windows a distribution of its own, hardened, behind a thin `jdub.cmd`; on Linux an existing engine first and a private one if none. It behaves like an installer: each step said first, approval asked only where rights are needed, every refusal one plain sentence, and it ends in the terminal it was started in. One lock, pinned and hashed. A `host check` that names the few steps no program can take. |
| Alternatives considered | Docker Desktop: its current Windows page says a per-user install needs no administrator rights, uses WSL 2 (2.1.5 or later, and yours is 2.3.17) and puts its files in `%LOCALAPPDATA%`, so it passes the no-administrator test and is a real alternative. It is a commercial product under Docker's Subscription Service Agreement, which I did not read, so I cannot say whether JDUB may carry its installer in a seed; I have not measured how it behaves with no network (the page mentions sign-in prompts and licence acceptance); and JDUB has never run on it. `host check` accepts it where it is already installed, and it is not what the kit brings. Docker's own binaries page recommends Docker Desktop on Windows and Mac, and that is the recommendation I am departing from. Podman for Windows: its installer needs no administrator rights in per-user scope, but WSL must be installed first by an administrator, the tutorial requires WSL 2.5.1 or later (your PC has 2.3.17) and Windows 11, and `podman machine init` pulls its image from quay.io; it stays the candidate for the Linux host with Podman. Your own Ubuntu, which is what M1 does: nothing to import, but the person installs Docker inside it, and JDUB then works in a distribution it does not own. A PowerShell installer: execution policy and constrained language are common controls, and a batch file is the plainest thing Windows runs (AppLocker can still block it). A signed installer package, the nearest thing to a real program: the best experience, but it needs a code-signing identity and a build for it, so it waits, and the kit's steps are written so an installer can wrap `setup.cmd` later without changing them. A Hyper-V virtual machine: Podman's tutorial says Hyper-V exists only on Windows Pro, Enterprise and Education and that its first machine needs administrator rights. WSL containers (`wslc`), which Microsoft announced as generally available on 29 Sep 2026: the announcement describes a command-line tool, an API for Windows programs and policy controls, and says Compose support is the next focus. It does not mention privileged containers, loading images with no network or a Docker-compatible socket, and JDUB's nodes, its seed and its engine driver depend on those, so it is not adopted and stays open until Microsoft's pages answer them. A terminal served as a web page for machines with no desktop: it would need a listening port, a login and a browser, and such a machine already has a terminal, so the kit runs in that. |
| For | Nothing to install on Windows beyond WSL itself, and on a PC like yours not even that. The same pinned bytes on every host, and an engine that is the one M1 passed on, so its acceptance carries over. It works with no network. Removal is one command and leaves your other distributions alone. What runs the platform has no drives mounted and no Windows path, which lowers what a mistake can reach, though root inside the distribution could still mount a drive by hand, and the interop switch had no visible effect, so I do not claim that it keeps Windows programs out. A Windows with no WSL at all can be set up with no internet and one approval, and says what it needs when it cannot be. |
| Against | JDUB now ships and maintains an operating system image and an engine, which need patching, scanning and releasing like anything else, and Docker's own page says static binaries do not update themselves. A second engine beside yours costs memory and disk. Windows' idle shutdown stops the distribution soon after its last session closes (measured), so a minimized window or a terminal has to hold a session open (your PC showed no window for either probe holder, so the kit says in its own terminal what it started), and closing a window by accident stops the cluster. An ordinary user could import a distribution on your PC, and a site policy that switches WSL off would still stop it. Windows 10, ARM64 and macOS are not covered. A hash list does not stop a forged kit; only a signature does. A WSL package from the kit is 367.6 MB, installs only with an administrator's approval, can replace a newer WSL if it is run on a PC that has one (so the script refuses there), and is cgroup v2 only, which M1 has not run on. Every WSL 2 distribution shares one network, so a port JDUB wants may already be in use by another. A security program may still question an unsigned batch file. |
| Cost and resources | Disk: the kit's size is unmeasured (the probe's Alpine file is 3.7 MB, and the engine and Python add to it); the optional WSL part adds 367.6 MB; and the distribution's disk file grows with the seed's images and the cluster's data. Memory: the idle engine and its helper come on top of the 554 MiB that M1 measured for one node and its helpers, and I have not measured them. |
| Operations and upkeep | A new kit with each release, through the lock and the gate. `jdub host status` compares what is installed with the lock. The backup is `wsl --export`. A kit upgrade should update the programs inside the distribution and leave the cluster's data where it is, but how is question 9 and is not decided. A newer WSL package replaces an older one only when the person runs `install-wsl.cmd` on a PC with none: the kit never updates the WSL of a PC that has one, and says so. |

## Decision 19: The JDUB Console, one place for k9s and the cluster list

*Accepted on 15 Nov 2026: you answered its three questions, and it is milestone M1c, after M1b. Nothing in it has been built or tried.*

*Amended on 16 Nov 2026, and you accepted the amendment: JDUB runs without any console, and the console is SAM's. The amendment at the end of this decision replaces the recommendation below, your answers to questions 1 and 3, and the order of work and the acceptance. The rest stands as the record of 15 Nov.*

**Recommendation: yes, and your answers accept it. Make the console a component of JDUB: k9s, kubectl and tmux pinned in JDUB's lock, the cluster list, the notes and the settings for k9s that SAM has today moved into JDUB's files and code, with SAM reading JDUB's files and linking to JDUB's guides instead of keeping copies, a window of its own when JDUB is alone, and a strip of buttons in tmux over k9s with a few views that k9s does not have. SAM's JDUB view stays in SAM and runs that same console in SAM's terminal, so there is one list of clusters and one set of rules for the environments that must not be changed by accident. It is milestone M1c, after M1b. Its first step needs no new decision and is not started: a trial of SAM's current k9s settings, on a real k9s, against your M1 cluster.**

**What you asked for.** You asked whether it is a good idea that the JDUB Console hold the k9s dependencies that SAM holds now; that it open in a window and use k9s with the overlay already built, to manage one cluster or several; that it have buttons for everything k9s can do, and add what k9s lacks, to make a very powerful Kubernetes tool; and that SAM always ship with JDUB, as its main console, with the console component being what SAM uses when JDUB is by itself. I read that as one console owned by JDUB and used by SAM's JDUB view (question 1), and you confirmed that reading.

**What exists today**, from SAM's repository on your PC. A helm bar of five buttons over a list of clusters, with stars, groups, tags and environments, where `prod` and `staging` are read-only or ask first. k9s runs in tmux windows, one cluster to a window and up to three side by side, from a one-cluster copy of the kubeconfig kept in a private folder that only you can read. There are notes for each cluster, and ways to bring clusters in from a file, from k3d and from cloud commands built word by word. By my count of the files I read, that is 13 files and about 2,300 lines under `core/jdub/`, and five more files of about 2,100 lines for the screens and flows, not counting the helm bar's files or the tests: about 4,400 lines in 18 files. k9s is a pluggable that SAM builds from source with its Go tools, and SAM's lock for them has no entry for it until a build with a network resolves one. SAM's own page says that its k9s and kubectl flags, the shape of k9s's configuration and skin files and its environment variables were written from documentation and have run only against stand-ins. So the view is built and has not been tried on the real program.

**Why yes.**

- JDUB on its own cannot show a person a cluster. After the host kit, JDUB is all a person on an empty computer has, and a cluster they cannot look at is not "just works".
- The record already says never two owners for one object. The list of clusters, and which of them is production, is JDUB's knowledge, since JDUB makes them. SAM is the best place to look at that list and not the place to keep it.
- Most of it exists. This is a move and a test, plus a few new views, and not a new design.
- SAM gets lighter. It no longer builds k9s from source: I expect it to mount JDUB's through its existing mount-based pluggables, and its view shrinks to a caller.

**What I would be careful about.**

1. **Prove the base before moving it.** Run SAM's current settings on a real k9s against your M1 cluster first. Everything else stands on that, and moving 4,400 lines around settings that have never run would move the doubt along with them.
2. **"Buttons for everything k9s can do" is a promise I can state and cannot keep by name.** k9s has a view for each kind of Kubernetes resource, commands of its own and hooks for plugins (as I know it, not checked today). A button is a name and the key or command that k9s already understands, kept in a table in JDUB's files and checked against the pinned version's own help on the acceptance run. The common ones sit on the strip and the rest under "More", grouped and searchable. I will say how many of k9s's actions the table covers, and I will not say "all".
3. **The strip is plain, on purpose.** You asked for whatever is simpler, so the strip is in tmux: its status line can hold clickable regions since tmux 3.2 (as far as I know, not checked), it adds no third-party dependency to JDUB, and SAM already runs k9s in tmux. Textual would give a richer strip and would be JDUB's first third-party dependency, which has to be pinned, scanned and carried air-gapped. It comes back to you as a question only if the strip proves too plain (question 2).
4. **JDUB's provider-neutral check forbids naming a cloud provider above the adapters,** and SAM's helper that builds cloud commands names them. It stays in SAM, or goes in a separate extension that the check does not cover (question 5).
5. **The console can delete things.** The environments keep their rules: `prod` and `staging` are read-only unless the person lifts that for the session, a delete asks for the name to be typed, a dry run is shown before an apply, and every change is written to an audit log.
6. **SAM must still say so when `jdub` is missing.** SAM ships with JDUB and still works without one (M9's test), so its view says in one sentence that the console is not there and how to get it.

**Options.**

| Option | What it is | My view |
| --- | --- | --- |
| A. Leave it in SAM | What exists today | Nothing to do. JDUB alone has no console, and the two lists will drift apart |
| B. One console in JDUB, used by SAM | The recommendation | One owner, the same on every host the kit makes, and SAM keeps what it is good at: the terminal and the view |
| C. A web console served by JDUB | A Core app in the cluster, opened in a browser | Richer to look at, and a server, a port, a login and a browser to secure and keep air-gapped. It could join the DSOP later as a Core app, beside the terminal and not instead of it |
| D. A desktop program | A program of its own | Heavy to build and to sign, and the opposite of light |

**What the overlay adds that k9s lacks.** From my knowledge of k9s, not checked today: it shows one cluster at a time, switched by context, and it has a read-only flag for a whole session. The overlay adds the rows below as separate screens that k9s's own hooks or the strip can open. Most need a milestone that does not exist yet, so the console grows as JDUB does, and the table says what each one waits for.

| Extra | What it shows or does | Waits for |
| --- | --- | --- |
| Fleet view | One table of every cluster the person has: reachable, version, nodes ready, pods not ready, memory pressure, certificate expiry, and a key that opens k9s on the one chosen | The console (M1c) |
| Find across clusters | Where this image, digest, label or name is running, in every cluster at once | The console |
| Guard rails | Rules by environment, a typed name to delete, a dry run shown before an apply, and an audit log of changes | The console |
| JDUB's own status | The seed and the kit against the lock, pinned and scanned or not, the accepted run and the memory table | M1b |
| Drift | What differs between what Flux wants and what runs, for each app | M2 |
| Certificates | Days to expiry, requests waiting for approval, and an approve key that calls `jdub pki approve` | M3 |
| Access | The Users screen: people, roles, apps and namespaces from the access file, what is live against it, and buttons for add, set, apply, revoke and audit (decision 21) | M3b |
| Backups | The last backup and its second copy, and the result of the restore drill | M4 |
| Core apps | Each app's version, its health, the date of its restore test and where it is in the update intake | M5 |
| Promotion | What is in dev, staging and prod by digest and what a promotion would change; a promotion that skips a stage is refused | M7 |
| Evidence | Each image's scan coverage, mitigations and waivers, from its body of evidence | M8 |
| SAM explain | Pick a failing workload, and SAM explains it and proposes a fix on a branch (decision 16) | M9 |

**Open questions.** Each had a default. You answered the first three on 15 Nov 2026, and the defaults stand for the other two.

| # | Question | My default | Your answer | What changes with the answer |
| --- | --- | --- | --- | --- |
| 1 | Is my reading right: SAM always ships with JDUB, the JDUB Console is the one component that SAM's JDUB view uses, and JDUB alone opens it in a window of its own? | Yes | **Yes.** | If SAM and JDUB were meant to keep separate consoles, option A returns and this decision ends |
| 2 | The strip in tmux (plain, nothing new) or in Textual (richer, a third-party dependency)? | tmux first, and Textual only if the strip proves too plain | **"Whatever makes it simpler."** I take that as tmux, which needs nothing new and which SAM already uses for k9s | Whether JDUB stays standard-library only: for now it does |
| 3 | Do the cluster list, tags, environments and notes move into JDUB, or stay in SAM until M9? | Move, with SAM reading JDUB's files, so that JDUB alone has them too | **Yes, move, "but SAM references those docs".** I take that as: JDUB owns the files, SAM reads them, and SAM's pages link to JDUB's console guide and keep no copy of it | Whether JDUB alone can mark a cluster as production: it can |
| 4 | Should the console manage clusters that JDUB did not make, as SAM's does for any kubeconfig? | Yes, with the rules by environment name | No answer, so the default stands | Whether a person with other clusters needs a second tool |
| 5 | Where does the helper that builds cloud commands live? | In SAM, where it is | No answer, so the default stands | Whether the neutral check needs an exception |

**Order of work.** Each step ends with something you can run.

1. The trial: SAM's current settings on a real k9s against your M1 cluster. The result goes into SAM's "what is not checked" and into this record, pass or fail.
2. JDUB's `console` command with the cluster list, the environments and the guard rails, in standard-library Python, moved with its tests from SAM's `core/jdub/`. The list, the tags, the environments and the notes become JDUB's files, which SAM reads.
3. k9s, kubectl and tmux pinned in the lock and carried by the kit: in the `jdub` distribution on Windows, and beside the private engine on Linux, where how tmux is carried is not yet decided. `jdub.cmd console` opens the console in the distribution, in a terminal window.
4. The strip, in tmux, and its table of actions, checked against the pinned k9s, with a guide that lists every button and a test that compares the guide with the table.
5. SAM's view calls JDUB's console and mounts k9s from it, and SAM's own copy of the logic is removed only after the same tests pass against the new one. SAM's pages then link to JDUB's console guide in place of a copy. SAM's repository is not touched before the console exists.
6. The rest of the table, one view at a time, as its milestone lands.

The acceptance of M1c: on your PC, `jdub.cmd console` opens a window with the list. It shows your M1 cluster as read-write and a planted `prod` entry as read-only. Enter opens k9s on the first, and the strip's buttons send k9s the keys they name. The fleet view shows both with the network off, and SAM's JDUB view shows the same list and opens the same k9s through the console. With JDUB removed, SAM's view says so in one sentence.

| Question | Answer |
| --- | --- |
| Recommended | One console owned by JDUB: k9s, kubectl and tmux pinned in its lock, SAM's cluster list, notes and settings moved in (SAM reads them there), a window of its own when JDUB is alone, a strip of buttons in tmux over k9s, a few views that k9s lacks, and SAM's JDUB view using it in SAM's terminal. Accepted, with a trial on a real k9s first |
| Alternatives considered | Leaving it in SAM (A). A web console as a Core app (C): richer, and a server, a port, a login and a browser to secure. It can come later in the DSOP beside the terminal. A desktop program (D): heavy to build and to sign. A console that re-draws k9s's screens instead of running k9s: more work for less, and it would have to follow every k9s release |
| For | One list of clusters and one set of rules, owned by the thing that makes the clusters. JDUB alone can look at a cluster, which the host kit would otherwise leave it unable to do. Most of the code exists. SAM gets lighter and keeps its terminal and its view |
| Against | A move of about 4,400 lines around settings that have never run on a real k9s. k9s's configuration formats change between its versions, so each bump of the pin needs the strip's acceptance again. The strip is in tmux, which is plain, and Textual, which would be JDUB's first third-party dependency, is the way out if it proves too plain. A console that can change production needs its guard rails right the first time. SAM and JDUB become one step more tied, since a change to the console's files touches both |
| Cost and resources | k9s and kubectl are Go programs, and their sizes are unmeasured here. tmux is small and nothing runs as a service. Memory for k9s on a laptop's cluster is unmeasured. The work is mostly a move of code and its tests, plus the strip and the views, each in its own milestone |
| Operations and upkeep | k9s and kubectl move with the lock like every other pin, with the release notes read. The table of actions is checked against each new k9s, SAM's mount follows the lock, and the audit log is kept with JDUB's other state |

**Amendment of 15 Nov 2026: what the Console must also be able to do.** You said you like the Console's design, as pictured on the JDUB site, as long as it can run full production as well as local, and can use the overlay and k9s to manage and look through the clusters, between the maintainers and the customers. I take that as five conditions that are added to the acceptance of M1c. Nothing below is built or tried.

1. **One list for every level.** The list holds the clusters JDUB made, with their profile (A to D) and their level (local, dev, staging, prod) from JDUB's own record, and any other cluster a person adds (question 4 stands). The rules by environment decide what each button may do, so the same screen shows a local cluster as read-write and a prod cluster as read-only.
2. **A cluster that JDUB makes appears in the list by itself.** Today it does not. `jdub up` writes the cluster's kubeconfig into JDUB's own state folder. SAM's list reads `KUBECONFIG`, `~/.kube/config` and the files a person adds, and I found nothing in SAM's code that reads JDUB's folder (read on 15 Nov 2026). The picture on the site shows the cluster appearing by itself, which is what the Console has to make true by reading JDUB's own records and kubeconfigs.
3. **Prod is the same screen with the rules on.** Read-only until the person lifts it for the session, a typed name to delete, a dry run shown before an apply, an audit log of every change, and promotion between levels and drift for each app as M7 and M2 land. The helm bar's buttons (run, pipeline, stop, tear down) are for the local cluster. A prod row offers the buttons its rules allow and no others.
4. **Maintainers and customers see what the cluster lets them see.** The Console does not decide who may see what, the cluster does. Each person opens k9s with their own kubeconfig, which carries their own identity (their SSO login, through kubelogin, as decision 21 sets out), so the cluster's RBAC bounds what k9s shows. A maintainer sees every cluster and namespace. A customer sees their own namespaces, plus the short read-only list of cluster-wide objects that decision 21 sets. The list may hide the rows a kubeconfig cannot reach, which is a convenience and never the control. Editing the Console's files cannot widen what a person sees, because the rights are in the kubeconfig and in the cluster and not in the Console.
5. **The acceptance run proves it.** On a real k3s cluster from M1, a planted maintainer kubeconfig shows everything. A planted customer kubeconfig (a Role and a RoleBinding for one namespace) opens k9s on that namespace and shows no other. A delete on a prod entry is refused until it is lifted, and then asks for the typed name. What I do not know is how the pinned k9s behaves when an account cannot list namespaces or nodes: as far as I know it may show errors or an empty view unless it is started on a namespace, and that is not checked. If it misbehaves, the Console starts k9s with the namespace and read-only flags, and where that is not enough a customer's screen is a smaller one of our own, over `kubectl`, for their namespaces. This record will say which.

**The pictures of it must be true.** You asked that whatever the Console becomes, its picture on the site show exactly how it will look and work, so that a person is prepared, and the same for SAM's site. The pictures on both sites today are hand-written HTML with a script, and they have drifted from the real screens: the real list has the columns Cluster, Env, Mode, Group, State, Version, Nodes, Namespace and Tags, and the pipeline opens in SAM's Browser tab, not beside the list. The rule from now on has four parts. Every picture of a screen is recorded from the real screen, with the real program run on its own and one frame for each real key press or click. A test fails when the program changes and the picture does not. The words of a chat in a picture come from a scripted stand-in for the model, and the page says so. A screen that is designed and not built is drawn in a visibly different style with the words "Design, not built yet" until it exists, and is replaced by a recording when it does. The Console's own picture is recorded from its tmux window in the same way once M1c is built.

**Amendment of 16 Nov 2026 (accepted): JDUB runs without any console, and the console is SAM's.** You wrote: "JDUB repo should be able to run without any console. So someone could clone that and follow the rules and run. SAM incorporates the console part for ease of cluster management. The console part could live as part of SAM or as JDUB but not sure what's best." I recommended the split below, and you answered "yes for decision 19". It replaces the recommendation above (option B), your answers to questions 1 and 3, and the order of work and the acceptance above. The five conditions of the 15 Nov amendment stand, divided between the two products as the paragraph headed "How the five conditions are divided" says. Nothing below is built or tried.

**Why the split.** A repository that someone must be able to clone and run by following its own rules cannot need a console to be complete. A console inside it is one more thing for JDUB to carry, pin, test and keep in step with k9s, with tmux and with a strip, for a person who may never open it. What JDUB knows and SAM does not is which clusters JDUB made and at what level. What a person marks on a list of clusters (a star, a group, a tag, a note) is the person's, and SAM has kept it, with the screens, since before JDUB existed. So each object has one owner: the facts are JDUB's and the marks are SAM's. The split also avoids the largest cost of the 15 Nov plan, which was moving about 4,400 lines around settings that have never run on a real k9s. And JDUB on its own can still look at a cluster, which was the first reason for a console: `jdub open k9s` does it, with k9s itself and no console.

| Part | Lives in | On 15 Nov |
| --- | --- | --- |
| The instance record of decision 10, which gains `level`: local, dev, staging or prod | JDUB | Not said. SAM's list read kubeconfigs and knew no level |
| `jdub clusters [--json]`: the clusters JDUB made, with profile, level, state and address | JDUB | A cluster list inside the console |
| `jdub open k9s [NAME]` and `jdub open pipeline`: k9s on a private one-cluster copy of the kubeconfig, read-only at staging and prod. `--write` there asks for the cluster's name to be typed back and writes an audit record | JDUB | `jdub console` and its guard rails |
| Guard rails inside `apply`, `destroy` and `promote`, which are JDUB's own commands | JDUB | The console's guard rails |
| k9s, kubectl and kubelogin, pinned in the lock and carried by the kit | JDUB | k9s, kubectl and tmux |
| tmux | Not a JDUB pin. SAM already runs k9s in it | A JDUB pin |
| Stars, groups, tags and notes | SAM | Moved into JDUB's files (your answer to question 3) |
| The screens: the list, the strip, windows side by side, the fleet view, find across clusters, the Users screen and SAM explain | SAM | JDUB's console |
| Other kubeconfigs, imports from a file or from k3d, and the helper that builds cloud commands | SAM | Questions 4 and 5, which stand |
| The roughly 4,400 lines that exist | Stay in SAM | Moved into JDUB |

**What changes in your answers.** To question 1: SAM ships with JDUB, JDUB is complete without SAM, and the console is SAM's JDUB view. To question 2: the strip is SAM's, so tmux or Textual is SAM's own choice, and JDUB stays standard-library only with no tmux to carry. To question 3: JDUB owns the facts (the instance record and its level) and SAM owns the person's marks, so "SAM references those docs" holds the other way round: SAM's pages link to JDUB's guide for `jdub clusters` and `jdub open` and keep no copy of it. Questions 4 and 5 stand.

**How the five conditions are divided.** (1) One list for every level: `jdub clusters` gives the clusters JDUB made with their level, SAM adds the other kubeconfigs, and the rules by level apply to both, from JDUB's level where JDUB made the cluster and from SAM's own rules by name elsewhere. (2) A cluster that `jdub up` makes appears by itself in SAM's list, because SAM reads `jdub clusters --json`, which it does not do today. (3) Prod is the same screen with the rules on: JDUB's commands carry their own rules, and SAM's screens carry the same rules for what they do. (4) A person's rights are the kubeconfig's and the cluster's, as before, so neither product can widen them. (5) The acceptance run is divided as the milestone's row says.

**What I would be careful about.**

1. **The contract between the two is a file format.** `jdub clusters --json` carries a version (`jdub.dev/clusters/v1`), and both repositories test it against one recorded output, as decision 10 already requires for the other commands. That brings this part of the contract forward from M9 to M1c.
2. **Without SAM there is no strip, no fleet view and no list of marks.** That is the choice: JDUB alone has `clusters` and `open`, and the SAM that ships with it adds the rest.
3. **k9s's read-only flag.** As I know it, k9s has a `--readonly` flag and a setting for it. I have not checked either on the pinned version, and the acceptance run is where that gets checked.
4. **SAM's trial still comes first:** SAM's current k9s settings, on a real k9s, against your M1 cluster. It is work in SAM's repository, and JDUB's part does not wait for it.
5. **Two audit trails.** JDUB writes its own for its commands, `open --write` included. SAM's screens write SAM's own, and neither writes into the other's files.

**Options after the amendment.**

| Option | What it is | My view |
| --- | --- | --- |
| A. The console in JDUB (the 15 Nov recommendation) | k9s, tmux and a strip carried by JDUB | Replaced. It makes the repository carry a console that its own rule says it must not need |
| B. The console in SAM, with JDUB giving the facts and `open` | The recommendation, accepted | One owner for each object, JDUB complete alone, and SAM keeps its 4,400 lines |
| C. A web console served by JDUB in the DSOP | A Core app, opened in a browser | As before: richer, and a server, a port, a login and a browser to secure. It can come later and does not change this split |
| D. A separate repository for the console | A third product | A third thing to build, pin, sign and keep in step, for a benefit that `jdub open k9s` already gives |
| E. An optional console folder inside JDUB's repository | The console, switched off by default | JDUB would still have to test and ship it, and "without any console" would be a setting and not a fact |

**Order of work** (this replaces the list above). Each step ends with something you can run.

1. SAM's trial, as before, in SAM's repository.
2. `level` in the instance record and `jdub clusters [--json]`, in standard-library Python, with a recorded output that both repositories test.
3. k9s, kubectl and kubelogin pinned in the lock and carried by the kit. `jdub open k9s` and `jdub open pipeline`, with the read-only rule by level, the typed name for `--write` and the audit record.
4. Guard rails inside `apply`, `destroy` and `promote`, as each of those commands is built (M2 and M7).
5. SAM's list reads `jdub clusters --json`, and its view says in one sentence that JDUB is missing when it is. This is work in SAM's repository, after step 2.
6. For each row of the table of extras above: the data comes from a `--json` command of the milestone that makes it, and the screen is SAM's. The table's "Waits for" column still names the milestone.

**The acceptance of M1c, rescoped.** The milestone keeps its ID, so the plan's tests still hold, and its name becomes "Looking at a cluster: the list and k9s". On your PC with the network off:

- `jdub.cmd clusters` lists your M1 cluster as local and read-write, and a planted `prod` instance record as read-only.
- `jdub.cmd open k9s` opens k9s on the first. On the planted `prod` entry it opens k9s read-only; `--write` asks for the cluster's name to be typed back, a wrong name changes nothing and the right one writes an audit record.
- `jdub.cmd accept` passes with SAM absent from the machine.
- k9s opened with a planted customer kubeconfig (a Role and a RoleBinding for one namespace) shows that namespace and no other, and with a maintainer's kubeconfig it shows all of them, or the record says what k9s did instead. The unchecked question in item 5 of the 15 Nov amendment stands.

SAM's side is tested in SAM's own plan: its list shows the same clusters, from the recorded output of `jdub clusters --json`, with the person's marks, and says in one sentence that JDUB is missing when it is.

**The pictures.** The four-part rule above stands and moves with the screens. The picture of the Console on the JDUB site becomes a picture of SAM's JDUB view, drawn in the "Design, not built yet" style for each part SAM has not built, and replaced by a recording when the part exists. The site is not in this repository, so I have not changed it.

## Decision 20: One provider contract, an empty account, and how isolated a segment is

*Amended by decision 33 on 4 Dec 2026, at your question of 19:08: the image of a machine is found by `image: auto` and checked at first boot, and nobody types an image ID unless they want to pin one. No node needs a container engine in its image. Which base system the account offers is still the open question that this decision asked, and decision 33 asks it again (question 1). Where this decision and decision 33 differ, decision 33 wins.*

*Amended by decision 34 on 4 Dec 2026, at your messages of 19:24 and 19:26: "no custom image by default" no longer holds for a production machine. A JDUB node image, built from a recipe and imported once by a person, is how it starts (`image: jdub`). A site's own image is `image: ID` and a stock image is `image: auto`. The import is a person's step, done with rights that the installer's identity does not have, in each account, region and partition. Where this decision and decision 34 differ, decision 34 wins.*

*Amended on 3 Dec 2026, at your yes to question 11 of the cluster map (draft 6, answer 21): the `isolation` setting is removed. There is one VPC for the fleet and a segment is a name for one cluster's machines (decision 2, as amended), so the provider does none of the separating and nothing is left for `isolation` to choose between: `network`, a VPC of its own for a segment, and `subnet` are gone, and so is the peering that `network` needed. What stays: the `nodes` contract, the preflight, the capability report, no custom image by default, the seed, and high availability from zones (a subnet is in exactly one zone, so the fleet's VPC has a subnet in each zone, and nothing about a segment depends on which subnet a machine is in). Not decided, and not part of this amendment: an `account` for each segment, so that a segment can live in another account. A VPC belongs to one account, so a segment in another account cannot sit in the fleet's one network, and I have not worked out what that case needs. The comparison of `subnet` and `network` below is kept as the record of the choice that was made, and where it and this amendment differ, the amendment wins.*

**Recommendation: keep the one `nodes` contract of decision 3, add four things to it, carry into the seed everything the account cannot give, and (amended on 3 Dec 2026) leave the separating of segments to JDUB's own rules in one VPC.** The four additions are a preflight that proves the installer's rights and the real zone count before anything is created; a capability report that each adapter fills in; an `account` for each segment, so that a segment can live in another account; and "no custom image by default", so a cluster starts from the stock operating system image the account already offers plus the kit. *(Removed on 3 Dec 2026: the setting `isolation`, which chose between `network`, a VPC of its own for a segment, and `subnet`, subnets in a VPC shared with other segments.)* Everything below is design. Nothing has been tested on any provider or partition.

*The question that led here, 15 Nov 2026:* an AWS account ID with nothing built in it, for IL4 or IL6, both air-gapped; only the EC2 endpoints, with simulated VPCs, security groups, subnets, load balancers, route paths and IAM; HA across zones; whether each environment needs a VPC of its own or whether one VPC with proper rules is enough; and how easily it ports to Google or Azure.

**Which AWS** (checked on 15 Nov 2026)

| Level | AWS partition | What it means for JDUB |
| --- | --- | --- |
| IL4 and IL5 | AWS GovCloud (US) | A connected partition, so "air-gapped" can only mean that your VPCs have no route out: no internet gateway, NAT gateway or VPC endpoint. HTTPS only. |
| IL6 | AWS Secret Region | A closed classified enclave; the SRG treats IL6 infrastructure as a SIPRNet enclave. Software enters through the enclave's own transfer process, which JDUB does not try to shortcut. |

In both, JDUB needs one connection: the operator's machine to the EC2 API address. No machine inside the account calls AWS, so no VPC endpoints and no proxies are needed. Load balancers are another API (ELB), and JDUB needs none: decision 6 puts a Gateway on every worker and lists them in DNS.

**What the account owner must supply** (JDUB cannot build these)

| # | What | Why it cannot be built from inside |
| --- | --- | --- |
| 1 | The account, the EC2 API reachable from the operator's machine, and a network path from the operator's network to the VPC addresses (SIPRNet for IL6) | I have not read the SRG's connection sections, so I cannot say more |
| 2 | One IAM identity for the installer | Every call to AWS is signed by a real identity (standard AWS behaviour, not fetched) |
| 3 | A base operating system image the account can already launch | AWS says AMI and snapshot copy do not work from other regions into GovCloud. Importing an image needs an S3 bucket, a `vmimport` service role and STS, so it is not EC2-only either |
| 4 | Quotas for the machine counts, and names and tags free of export-controlled data | A GovCloud rule covers instance names, AMI descriptions, tags and security-group names |

**What JDUB builds ahead and carries in:** the seed, grown to production size. RKE2's files and images, and the operating system packages the cluster needs as an offline repository for the chosen operating system. Every Core app image by digest, with its chart. OpenTofu with the AWS plugin in a filesystem mirror, and the `jdub` program. The signatures, SBOMs and scan evidence, and one manifest checked offline (`seed load` already does this for the laptop seed). For IL6 it all enters through the enclave's own transfer process.

**What JDUB then does in the account, with the EC2 API only**

1. A preflight: a dry run of every call it will make, the real zone count, and the quotas. The RunInstances reference defines `DryRunOperation` as "allowed" and `UnauthorizedOperation` as "not", so the policy is proved before anything changes.
2. The segments, then an ops host in each, with the kit pushed to it over SSH.
3. Nodes across the zones, then their disks, then the cluster (decision 3).
4. The nodes run the stock image plus the kit. A custom image is an optional speed-up and never required. Machines keep their own state apart from the cluster's (decision 7), so replacing a VM never edits the cluster.

**IAM cannot be simulated at AWS's API, so keep the one real identity small.** It gets EC2 and VPC actions only. Machines get no instance profile (RunInstances marks it optional) and require IMDSv2. Everything that normally uses IAM inside the cluster is JDUB's own: the identity provider with Kubernetes RBAC, SOPS with age, and step-ca, so a fully compromised node holds no cloud identity. One catch: if the account forces encrypted disks, EC2 uses KMS for you and the installer's policy needs matching KMS permissions.

**How isolated a segment is**

*Superseded on 3 Dec 2026 (see the note at the head of this decision): there is one VPC for the fleet and no `isolation` setting. The paragraph on high availability holds, read with that in mind: the fleet's one VPC has a subnet in each zone. The comparison below, and the paragraph on what to recommend after it, are kept as history.*

HA does not need separate VPCs. HA comes from zones: each subnet is in exactly one zone (AWS: "Each subnet must reside entirely within one Availability Zone and cannot span zones"), so a segment gets one subnet in each zone and its nodes are spread across them, in one VPC or in many. A VPC for each cluster adds isolation, which is a different goal.

| | `subnet`: subnets in one shared VPC | `network`: a VPC for each segment |
| --- | --- | --- |
| HA across zones | The same | The same |
| What can reach what by default | Every subnet reaches every other: the `local` route is "a default route for communication within the VPC", so only security groups and network ACLs stop traffic | Nothing, until a peering and routes on both sides exist |
| One wrong rule | Can open a path between segments | A path also needs a peering and its routes |
| Addresses | One plan | Ranges must not overlap to be peered, and a peering is not transitive, so a third segment is not reached through the second |
| Objects to keep right | Fewer | More: VPCs, peerings, routes on both sides |
| What the rules look like | A new security group allows nothing in, its allow-all outbound rule can be removed (with no outbound rule nothing goes out), and a group can name another group as the source. JDUB removes the default outbound rule and writes the exact flows | The same inside each VPC, and between VPCs a peering plus rules |

The first row rests on the subnet page, and rows 2, 4 and 6 on the route table, peering and security group pages of AWS; rows 3 and 5 are my reasoning. AWS lets you change the target of the local route (its page shows a network interface). I did not verify that this can force subnet-to-subnet traffic through a firewall VM, so I am not counting on it.

**What the DoD guides say.** I found no requirement that development, test and production sit in separate VPCs. The Cloud Computing Mission Owner Network SRG V1R2 has three separation items (V-259863, a security stack between the IaaS and the cloud access point for IL4 to IL5 dedicated infrastructure; V-259866, separate management and data traffic; V-259864, internet-facing applications traverse the access point and the VDSS) and never mentions a VPC, a VNet or a subnet. The SCCA requirements as AWS lists them for the VDSS say it must "inspect and filter traffic traversing between mission owner virtual private networks/enclaves" (2.1.2.8) and inspect traffic "entering and exiting each mission owner virtual private network" (2.1.2.18). So if an account hangs off a DoD security stack, expect the authorizing official to expect one network for each enclave. For a fully air-gapped account it is that official's call, against a control baseline I have not read yet (SC-7 and SC-32 are where I would look, from memory, to be checked in the FedRAMP mapping).

**What I recommend.** Make the segment the unit, and make how it is built a setting: `network` for production and the tools cluster, `subnet` allowed for dev, staging and local. `jdub segments check` probes the walls from inside each segment, so the same proof works for both and only the strength of the wall differs. One VPC for everything is the simplest and cheapest, and you can start there and move a segment out later without changing its rules. In order of strength the choices are: namespace policy only (the laptop), subnets and security groups in one VPC, one VPC for each cluster, and one account for each segment (the `account` addition). Peering rather than a transit gateway: the environments have no path to each other unless someone adds one. Both are EC2 API actions as far as I know, and I have not checked either in GovCloud or the Secret Region.

**HA and zones.** Spread across zones: three failure domains let etcd keep two of three when a zone is lost. AWS says each region has at least three zones. Its page gives no count for the GovCloud regions and does not list the Secret regions, so JDUB reads the real count at install; with fewer than three it says "survives a machine, not a zone", the same honesty rule as profile A3. Keep decision 6's entry: the Gateway on every worker, with DNS listing them. VRRP and ARP virtual addresses do not work in a VPC (my knowledge, not fetched), and the BGP Route Server is not available in GovCloud (checked). A fixed single address would be an optional provider feature outside the contract.

**Porting to Google and Azure.** The mapping is from general knowledge; I have not read the Google or Azure API references.

| JDUB needs | AWS (EC2 API) | Google | Azure |
| --- | --- | --- | --- |
| The fleet's network | VPC, a subnet for each zone | VPC network, a regional subnet | VNet, subnet |
| Allowed flows, default deny | Security groups, and network ACLs | Firewall rules | Network security groups |
| Link two segments | Not needed since 3 Dec 2026: one network (it was VPC peering) | Not needed (it was VPC peering) | Not needed (it was VNet peering) |
| A machine in zone Z with no cloud identity | An instance with no profile | An instance with no service account | A VM with no managed identity |
| A disk | A volume and an attach | A disk and an attach | A managed disk and an attach |
| The installer's identity | An IAM role | A service account | An Entra identity |

The differences the adapter must absorb: subnets are per zone on AWS but regional on the others, so the contract says "machine in zone", not "subnet in zone"; AWS has two firewall layers where the others have one list of rules; do not depend on custom images; nobody offers VRRP; and features differ by partition. Each adapter reports its capabilities and the contract test checks them. A new adapter is about the size of `nodes-aws` (my estimate, unmeasured), and nothing above layer 1 changes. **Azure:** Microsoft says Azure Government Secret holds an IL6 authorization and is built on the same architecture as Azure Commercial, so an Azure adapter should carry over. **Google:** its IL6 and Top Secret offering is Google Distributed Cloud air-gapped, a separate product whose API I have not read, so the Compute Engine mapping must not be assumed to hold there.

**Two answers I need from you** (neither blocks M1 to M6): which comes first, GovCloud or the Secret Region; and which base operating system image the account already offers. My defaults: design for the stricter of the two (no route out at all, a stock image, the zone count read at install), and treat any custom image as an optional speed-up.

| Question | Answer |
| --- | --- |
| Recommended | The `nodes` contract with a preflight, a capability report, an `account` for each segment and no custom image by default; the seed carries what the account cannot give; one VPC for the fleet, with its segments kept apart by JDUB's own rules (decision 2, as amended on 3 Dec 2026); zones read at install. |
| Alternatives considered | A VPC for every segment always (stronger, more to keep right, harder to start small). One VPC for everything with no setting (simplest, but a choice that belongs to the authorizing official gets hard-wired). A transit gateway (one more thing to build and to prove). A custom image for every node (faster to start, but an image has to enter the account and AWS cannot copy one into GovCloud). Simulating IAM (impossible at AWS's API). |
| For | One contract for every provider. The strength of a wall is a decision of the people who answer for the system, written in one reviewed file and proved by the same probe. Little to build ahead of the account. |
| Against | A preflight, a capability report and the setting are new work in every adapter. In `subnet` mode a wrong security group opens a path between segments. The account owner must still supply an image, an identity, quotas and the network path. |
| Cost and resources | No service beyond machines, disks and the network: no NAT gateway, no endpoint, no load balancer. Peerings between VPCs add objects to keep right; I have not checked what they cost. |
| Operations and upkeep | The AWS plugin and its mirror are pinned in the seed. The preflight runs before every apply. The probe runs after every apply and as a pipeline job. |

**Not checked.** Nothing here is tested on any AWS partition. The SRG copy I could read is version 1 release 3 (March 2017), so the current release must be confirmed on public.cyber.mil. The mission owner SRG items come from a page summary of a mirror of DISA's STIG, not from public.cyber.mil. The zone counts of the GovCloud and Secret regions. Whether replacing the local route's target forces subnet-to-subnet traffic through an appliance. OpenTofu's AWS plugin normally validates credentials through STS; it has settings to skip that and to override the endpoint of each service, which I would test first (my knowledge). Peering and the EC2 calls above in GovCloud and the Secret Region.

## Decision 21: Identity and access: one Keycloak, one access file, and who can see what

*Added on 16 Nov 2026 from the rules you gave on 15 Nov. Nothing in it is built or tried. Where a line says how a program behaves, it says whether I read that in the program's own documentation or source, or whether it is my knowledge or my design.*

*Amended by decision 25 on 16 Nov 2026: Gitea is for maintainers only, and a customer's Git account is a seeded GitLab account. The Gitea rows below describe the maintainers' side, the tenant's organisation in Gitea is dropped, and question 4 is answered there. Where this decision and decision 25 differ about Gitea or GitLab, decision 25 wins.*

*Amended by decision 26 on 17 Nov 2026: a customer's role called `admin` is called `owner` below, and Kubernetes' own role `admin` keeps its name. The DSOP's maintainers are the deployers, with the group `/platform/deployers`. Where the table of apps says what "a maintainer gets" as an app's administrator, it is the deployers who get it, and a maintainer who is not a deployer gets the app's ordinary roles that the file names. Only deployers add or remove people (question 3 of decision 26). A customer's top role never reaches an app's own administration. What an owner gets in GitLab is question 6 of decision 26, and in prod an owner, a developer and a viewer have `view` by hand and their changes go through their pipeline, as you answered (decision 26, question 1). Where this decision and decision 26 differ, decision 26 wins.*

*Amended by decision 27 on 18 Nov 2026: Keycloak runs in a small management cluster and not in the DSOP, in every shape, and the realm, its issuer and its database live there. Where this decision says the DSOP's Keycloak, or Keycloak in the DSOP, read the management cluster's. The reconciler's app half still runs as a job in the DSOP's runner, and reaches the admin APIs of Keycloak and Gitea through the `sign-in` opening. Whether a laptop runs Keycloak by default is question 1 of decision 27, which reopens question 1 below. The trial of Keycloak 26.8.2 on 18 Nov 2026 tried part of what this decision read (decision 26, "The trial of Keycloak 26.8.2"). Where this decision and decision 27 differ, decision 27 wins.*

**Recommendation: make Keycloak the one identity and permissions store from the DSOP down. Drive every cluster and every app from one reviewed access file with one command, `jdub access apply`. Give a customer the namespaces of their own tenant and nothing else, and protect the limits that are seeded there with a policy, because the customer's own `admin` role could otherwise remove some of them.** A maintainer adds a person, picks a role and ticks the apps and namespaces. Nobody signs themselves up. The file and the command are the same on a laptop, on a bastion and in production. What differs is only which services there are to drive: a laptop has one person, who is the administrator of their own cluster, so I had Keycloak off there unless asked for, and decision 27 asks again (its question 1) whether the management cluster on a laptop runs it by default. It costs 1,250 MB of RAM for a pod with its caches, by its own project's sizing page, which is a fifth of the 6 GB laptop target in decision 12. This decision replaces Dex, which I had chosen in decisions 2 and 4, in question 3 and in change 15, because the local accounts Dex keeps are only a name, an email and a password, set in its configuration or through its gRPC API, and its documentation names no groups, no roles and no admin screen.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What it becomes |
| --- | --- | --- |
| 1 | Keycloak is the central identity and permissions store, and the apps sign in through it | One realm in the DSOP, trusted by every cluster and app (this decision) |
| 2 | Only an environment maintainer creates people, for customers who will reach tools or clusters in prod. No self sign-up | Registration is off in the realm. The only writer is the reconciler, run by a maintainer |
| 3 | The maintainer picks the person, the role and, for each app, what it may do. JDUB seeds every app | The access file, `jdub access` and the Users screen |
| 4 | The same flow on a laptop, a bastion and production | One file and one command, in two halves (below) |
| 5 | A new person is seeded automatically. Smart-card (CAC) login later | `apply` does it all. CAC is Keycloak's X.509 sign-in, not built yet |
| 6 | A customer reaches only their own namespaces, as administrator there. The only extra is a short read-only list. Never anything in another tenant's namespace, logs and config maps included. No cluster-wide view | Role bindings, seeds and a guard policy (below) |
| 7 | Maintainers get the whole cluster and full Keycloak administration | `cluster-admin` by group, and realm admin for the DSOP's maintainers. Whether an environment's maintainers are realm admins too is open question 2 |
| 8 | GitLab: membership of the right group and everything in it. The logging app: a customer sees only their own namespaces' logs | The table of apps (below) |
| 9 | Everyone has full access to their own local workspace, `ws-<hash>` | The workspace's own namespace, with the same seeds (decision 5) |
| 10 | Best practice underneath and a simple path on top: customers sign in once and get a page of what they have and a button for each thing. Maintainers get a Users screen, and the same as `jdub access` on a bastion | 'My access' and the Users screen (below) |
| 11 | On a laptop or bastion SAM acts as the local person. Its web site stays as it is. The hosted customer site needs SSO and refuses to start without it | SAM section (below) |
| 12 | What the seeding does not cover, the maintainer does by hand in Keycloak | Stated as a limit, and `audit` reports what differs from the file |

**What it replaces, and what it costs.** Dex mainly connects to other identity sources. The local accounts it can keep are a name, an email and a password, set in its configuration or through its gRPC API, and its page on them (read on 16 Nov 2026) names no groups, no roles and no admin screen. A permissions store that a maintainer edits needs groups and roles, so Dex could only have sat in front of Keycloak, and two identity products are two things to test. Keycloak goes into decision 4 as the identity pick: BB core lists it too, and what I leave out is its Authservice, which goes with the mesh we do not run. Each app speaks OIDC itself, which M5 checks. Keycloak stores its people in its own PostgreSQL (CloudNativePG, as every Core app does). Its project's sizing page gives "1250 MB of RAM" as the base for a pod with the realm caches and 10,000 cached sessions, with about 300 MB outside the heap, and gives no smaller figure. I have not measured it with JDUB's own sizes.

| Where Keycloak runs | Profile A, a laptop | Production level (the DSOP and B to D sign in to it) |
| --- | --- | --- |
| Default | In the management cluster (decision 27). I had it off, because the one person is the administrator of their own cluster and has nobody to add, and decision 27 asks again (its question 1) | On, in the management cluster, with its own database, two replicas in the HA sizes |
| What `jdub access apply` does | With no Keycloak it says "one person, no identity service: nothing to apply" and changes nothing | The whole path below |
| Trying the customer path on a laptop | `jdub app install keycloak` turns it on, in the management cluster. The same file and the same command then run the same path, and that is how it is tested | Not needed |

### How it fits together

1. **People and groups live in Keycloak.** One realm, `jdub`, per DSOP. Registration is off. The realm template sets a password policy, a second factor and the token and session times below. Groups carry the environment in their path: `/env/prod/maintainers` and `/env/prod/tenants/acme/owners`, `.../developers` and `.../viewers`. The DSOP is an environment here too: its maintainers are the deployers of decision 26, in `/platform/deployers`, and they are the realm's administrators. A mapper puts the groups into the token with their full path (Keycloak's group-membership mapper has a `full.path` option for this; its help text says to switch it on when group names repeat in a hierarchy).
2. **The access file says who gets what.** It is one reviewed file for each environment, `live/<env>/access.yaml`, beside the rest of that environment's values, so every change is a commit with an author and a date. It holds no secret.
3. **The reconciler makes the world match the file, in two halves.** The cluster half is plain Kubernetes objects that Flux applies inside that environment: namespaces, quotas, limit ranges, network policies, the guard policy and the role bindings. So the bindings of a cluster do not depend on the DSOP being up (a new sign-in still does). The app half is calls to Keycloak's admin API (people, groups, membership), and to Gitea's and GitLab's APIs (organisations, teams, groups, members). It runs as a job in the DSOP's runner, which reads each environment's access file once the gate has approved it, and it calls the admin APIs of Keycloak and Gitea in the management cluster (decision 27) and GitLab's in the DSOP; in a local build it runs against the laptop's clusters. Nothing in an environment calls an admin API. Both halves can be run again: a second run changes nothing, and the reconciler only ever changes or removes objects it made, which carry the label `jdub.io/managed`. A customer's own bindings inside their namespace are theirs and are left alone; `audit` lists any that grant more than the file does.
4. **The approval is the environment's own.** Changing the access file goes through the same gate as any other change to that environment (decision 2): a merge for dev, a signed approval for staging, a signed approval in a change window for prod. Taking access away must not wait for a window, so `jdub access revoke PERSON --now` disables the person in Keycloak at once and records it as an emergency, and the file is corrected through the gate afterwards. It is run where the management cluster can be reached: a bastion, a workspace, or SAM's JDUB view connected to it. If the management cluster is down, nobody can sign in anyway, and an environment's maintainer removes a binding from its ops host by the break-glass way.

*The access file, with illustrative values:*

```yaml
schemaVersion: 1
environment: prod
tenants:
  acme:
    namespaces: [acme-web, acme-data]
    quota: {pods: 40, requests.cpu: "8", requests.memory: 16Gi, persistentvolumeclaims: 10, requests.storage: 200Gi}
    limits: {default: {cpu: 500m, memory: 512Mi}, defaultRequest: {cpu: 100m, memory: 128Mi}}
    pod-security: baseline        # enforced; restricted is audited and warned about
shared: [jdub-shared]             # namespaces that every customer may read
people:
  - {id: ana, name: Ana Ruiz, email: ana@acme.example, kind: customer, tenant: acme, role: owner, apps: {gitea: developer, gitlab: developer, logs: own}}
  - {id: raj, name: Raj Patel, email: raj@ops.example, kind: maintainer}
```

| Command | What it does |
| --- | --- |
| `jdub access add PERSON` | Writes the person into the file. They cannot sign in yet |
| `jdub access invite PERSON` | Once `apply` has made the account: sets a one-time password, prints it once and stores it nowhere. It runs only in a terminal, so the password cannot reach a pipeline's log. Keycloak makes the person change it, and set a second factor, at the first sign-in |
| `jdub access set PERSON ...` | Changes the role, the tenant, the namespaces or an app's role |
| `jdub access apply` | `--dry-run` lists the calls it would make. Without it, it makes them |
| `jdub access list`, `show PERSON` | What the file says, and what is live, side by side |
| `jdub access revoke PERSON` | Takes the person out of the file. `--now` also disables them in Keycloak at once |
| `jdub access token NAME` | Makes a short-lived token for a robot such as a pipeline, in an app that needs one. `--revoke` removes it |
| `jdub access audit` | The log of changes, and what exists in a cluster or an app that the file does not say |

On a bastion these are the maintainer's commands in a terminal. In SAM's JDUB view, which is the console since the amendment of decision 19, the same commands have a screen, the Users screen: a list of people, a role for each, ticks for apps and namespaces, and a button that applies. The screen is a design. The site shows it as one, and shows the screen that is built, the helm and its list of clusters, as it is.

### Kubernetes: who a person is, and what they get

**How the API server learns who a person is.** Each cluster has an authentication file (`--authentication-config`), which Kubernetes' page describes: several JWT issuers, each with its URL, the CA that signs its certificate, the audiences it accepts, rules on the claims, a mapping of claims to a user name and groups, and rules on the resulting user, written in CEL. It reloads the file when it changes. It cannot be used together with the `--oidc-*` flags: the API server then stops with an error. The values below are illustrative.

```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: AuthenticationConfiguration
jwt:
- issuer:
    url: https://id.mgmt.corp.example/realms/jdub
    certificateAuthority: <JDUB's root certificate, PEM>
    audiences: [kubernetes-prod]
  claimValidationRules:
  - expression: 'claims.exp - claims.iat <= 900'
    message: a token lives at most 15 minutes
  claimMappings:
    username: {claim: preferred_username, prefix: "oidc:"}
    groups: {claim: groups, prefix: "oidc:"}
  userValidationRules:
  - expression: "!user.username.startsWith('system:')"
    message: a user name may not start with system:
  - expression: "user.groups.all(g, !g.startsWith('system:'))"
    message: a group may not start with system:
```

- **One audience for each cluster.** Keycloak has a client for each cluster, `kubernetes-dsop`, `kubernetes-dev`, `kubernetes-staging` and `kubernetes-prod`, and a token made for one is refused by the others. Every binding below names only that environment's groups as well, so a token from dev cannot pass in prod twice over.
- **The prefix is a guard.** A Keycloak group called `system:masters` reaches Kubernetes as `oidc:system:masters`, which is bound to nothing. The user rules refuse any name that would still start with `system:`. Kubernetes' own example uses the same rule.
- **The issuer is the management cluster's Keycloak for every cluster.** An environment's API server fetches only the discovery document and the public keys, through the `sign-in` opening of decision 2, which decision 27 points at the management cluster and which also carries the sign-in of a person who works from that environment's bastion. The certificate is from JDUB's own CA (decision 6), whose root goes into `certificateAuthority`. The Keycloak address must be fixed, because the `iss` claim has to equal `issuer.url`. In the trial of 18 Nov, with no host name set, `iss` followed the address that the request used, so the fixed name has to be set in Keycloak itself; setting it was not tried.

**What the API server does when Keycloak is not there** (read in the source of its OIDC authenticator, not tried). The authenticator starts with the API server even if the issuer cannot be reached, retries every 10 seconds, and meanwhile rejects tokens with the message "authenticator for issuer ... is not initialized". Kubernetes' page says that everything needed to check a token is in the token, so the API server does not call the identity provider for each request. So: a person who holds a valid token keeps working until it ends, new sign-ins fail while Keycloak is down, and after an API server restart during an outage tokens are refused until Keycloak answers. Break-glass still works: each ops host keeps a credential for its own cluster (decision 2), which customers never have and whose every use is logged.

**What a person gets.**

| Keycloak group | Kubernetes sees | Binding |
| --- | --- | --- |
| `/platform/deployers` | `oidc:/platform/deployers` | A ClusterRoleBinding to `cluster-admin`, in every environment's own configuration (decision 26) |
| `/env/prod/maintainers` | `oidc:/env/prod/maintainers` | A ClusterRoleBinding to `cluster-admin` |
| `/env/prod/tenants/acme/owners` | `oidc:/env/prod/tenants/acme/owners` | A RoleBinding to `admin` in each of the tenant's namespaces (in prod, to `view`, as you answered in decision 26) |
| `.../developers` | the same shape | A RoleBinding to `edit` in each (in prod, to `view`, as for owners) |
| `.../viewers` | the same shape | A RoleBinding to `view` in each |
| `/env/prod/customers` (every customer) | `oidc:/env/prod/customers` | A ClusterRoleBinding to `jdub-shared-read` (below), and a RoleBinding to `view` in each shared namespace |
| A person's own workspace (decision 5) | `oidc:` and the user name | A RoleBinding to `admin` in `ws-<hash>`, made with the namespace |

The built-in roles are what Kubernetes' own page and bootstrap policy say they are (read on 16 Nov 2026):

- **`view`** reads most objects in a namespace, including pod logs, config maps, limit ranges and resource quotas, and not Secrets. It also reads `namespaces`, and the policy's own comment says what that means: "read access to namespaces at the namespace scope means you can read *this* namespace. This can be used as an indicator of which namespaces you have access to." So a role binding lets a person `get` their own namespace, and listing all namespaces needs a cluster-wide binding that a customer does not have. I read this off the rules and have not run it.
- **`edit`** adds Secrets, `pods/exec`, port forwarding, creating tokens for and impersonating the namespace's service accounts, and writing pods, workloads, services, ingresses and **NetworkPolicies**.
- **`admin`** adds the right to read and write Roles and RoleBindings in the namespace. Kubernetes' page says it does not allow write access to the resource quota or to the namespace itself, and the policy source gives none of the three roles any write access to quotas or limit ranges.
- **`jdub-shared-read`** is JDUB's own ClusterRole, and it is your short list: read access to `storageclasses`, `ingressclasses`, `priorityclasses` and `customresourcedefinitions`. A namespace that a maintainer marks as shared gets a `view` binding for every customer. Nodes, other namespaces and anything else cluster-wide are not on it.

**What the seeds are, and who can change them.** Every customer namespace gets these when the reconciler makes it. Pod Security Admission, quotas, limit ranges and network policies are Kubernetes' own features, and the combination is mine to prove.

| Seed | What it sets | Can the customer change it |
| --- | --- | --- |
| Namespace labels | `jdub.io/tenant`, `jdub.io/managed`, and the Pod Security labels: `enforce` at `baseline` (or `restricted`), with `audit` and `warn` at `restricted` and the version pinned | No. `admin` cannot write the namespace |
| ResourceQuota | The tenant's quota from the file | No. No role writes it |
| LimitRange | A default request and limit for every container, because a quota needs every container to state them (Kubernetes' resource quota page says so) | No |
| NetworkPolicy | Deny all ingress and egress, then allow DNS (a default-deny egress policy blocks it, and Kubernetes' page warns about that), traffic inside the namespace and traffic from the Gateway where the namespace has routes | **Yes, by RBAC alone**: `edit` and `admin` write NetworkPolicies. This is why the policy below exists |
| The guard policy | See below | Only maintainers |

**The guard policy** is a ValidatingAdmissionPolicy, which is built in and has been stable since Kubernetes 1.30, so it adds no app. Its CEL expressions can read the object, the old object (the object is null on delete), the request with the user's name and groups, and the namespace. It does two things, and I have not run either.

1. It refuses to change or delete any NetworkPolicy, Role or RoleBinding that carries `jdub.io/managed=true`, unless the request comes from the maintainers' group or from the reconciler's own account.
2. It refuses a RoleBinding in a tenant's namespace whose subjects are not that tenant's groups, a shared group or that namespace's own service accounts, so a customer cannot hand their namespace to someone else's group.

**What these seeds do not do.**

- A customer can still open their own namespace to others, because policies add up and they may add their own. They cannot open anyone else's.
- A customer's apps still need a route through the shared Gateway. Who may create one, and for which hostnames, is not designed here. Until it is, a customer gets no right to create routes: the pipeline makes them from the app's descriptor (decision 4).
- JDUB puts nothing secret in a customer namespace that the customer may not hold. `admin` reads every Secret there, so a pull credential for the registry is made for that tenant alone and can only pull their own images.
- Quotas stop one tenant using all the memory. They do not stop network traffic or noisy neighbours entirely, which Kubernetes' page says too.
- A namespace is not a hard wall. Kubernetes' multi-tenancy page says that "hard" multi-tenancy, where tenants do not trust each other, often needs extra attention to the data plane, that sandboxing is often recommended where workloads are assumed to be malicious because containers share a kernel, and that in more extreme cases it may be easier or necessary to give each tenant a cluster of their own. All tenants here share the nodes' kernel and the control plane. Where a customer must be kept from other customers as from an attacker, the answers are a sandboxed runtime for their pods (gVisor or Kata, the question left open in decision 5), a node pool of their own, or a cluster of their own. That choice belongs to the authorising official. A cluster for each customer is not designed here: decision 2 describes four clusters, and decision 20 how isolated each segment is.

### What each app gives each role

The vocabulary is small. A **maintainer** runs an environment, and a **deployer** is a maintainer of the DSOP, as decision 26 says. A **tenant owner**, **developer** and **viewer** are the customer's three roles (decision 26 renamed the first, which was admin), and a deployer picks one for each person (a customer's default is owner, as you said). The last column is what I verified and what I did not.

| App | Signs in with | A maintainer gets | A customer gets | How JDUB seeds it | What I verified |
| --- | --- | --- | --- | --- | --- |
| Kubernetes API, every cluster | OIDC through the authentication file, and kubelogin on the person's machine | `cluster-admin` through the group | `admin`, `edit` or `view` in the tenant's namespaces, the short read-only list and shared namespaces | The cluster half: objects that Flux applies | The file's fields, the roles and the namespace rule: read in Kubernetes' pages and source. Behaviour on a cluster: not tried |
| Keycloak | Its own login now, and X.509 later | Realm admin for the DSOP's maintainers | The account console only: their own password and second factor | A realm template, then the admin API. A realm that already exists is not overwritten at start, so after the first import only the API changes it | The import rule and the group mapper's option: read. Nothing run |
| Gitea (every profile with a forge) | An OIDC source | Site administrator, through an admin-group claim | Maintainers only (decision 25): the teams of each environment, filled from the group claim. A customer has no Gitea account, and no organisation is made for a tenant | The reconciler makes the source, the organisation and the teams through Gitea's API | The source's four group fields are in Gitea's page: the claim name, the claim value for administrators, the value for restricted users, and "Map claimed groups to Organization teams". The API calls and the command-line flags were not read when this was written. Decision 25 tried them on Gitea 1.27.3 |
| GitLab (a PaaS app in the DSOP) | OIDC | Owner of the environment's top group | A subgroup for the tenant. An owner becomes Maintainer here, and question 6 of decision 26 asks whether it should be Owner of that subgroup; a developer becomes Developer and a viewer Reporter, with every project in the subgroup | The reconciler adds and removes members through the group members API | The API is on GitLab's Free tier (its page says Free, Premium and Ultimate). Syncing members from SAML or OIDC groups is Premium or Ultimate only, so on the Free tier the reconciler does it. The sign-in setup was not read |
| Grafana (from Profile B) | Generic OAuth | Server admin | Viewer or editor in an organisation for the tenant | Role from a claim (`role_attribute_path`), organisation from `org_mapping`, and `role_attribute_strict` so that a person with no mapped role cannot sign in | The option names and what each does are in the source of Grafana's page (`org_mapping` is in its open-source text; the Team Sync that follows it is Enterprise only, and I do not use it). Limiting a tenant's data: below |
| VictoriaMetrics and VictoriaLogs | None of their own that I could confirm for the open-source proxy | All data | Only their own namespaces' data, if a trial shows it works. Until then none: they read their logs with `kubectl logs` and k9s, which RBAC already limits | A proxy in front adds a filter for each person | VictoriaLogs documents `extra_filters` and `extra_stream_filters`, which restrict what a query sees, and tenant headers that vmauth can set for each user. The page does not say whether the open-source vmauth checks an OIDC token, so a login in front of it is a design |
| Registry (Gitea's) | As Gitea | The same | The maintainers' packages. A customer has no account here, and where their images live is an open question of decision 25 | With Gitea | As Gitea |
| Workspace gateway and SAM workspaces (decisions 5 and 16) | OIDC at the gateway | Every workspace's namespace, because `cluster-admin` reaches every namespace of the DSOP's cluster. Whether they should read a person's files is open question 5 | Their own workspace, `ws-<hash>`, as administrator, and nobody else's | The workspace controller, with the same seeds | Design |
| The documentation site | Nothing: it is read only | The same | The same | None | Not applicable |
| The ops host's services (registry, Garage, CouchDB, DNS, step-ca) | Their own accounts and keys | Through the ops host | None | The kit | Design |

Two things in the table are a real constraint and not a gap. The central logging and metrics stores are shared, and a customer must never see another tenant's logs, so until a proxy has been tried against them they are for maintainers, and a customer's logs come from their own namespaces through RBAC. And a person who signs in to Gitea through Keycloak has no Gitea password, so a push over HTTPS needs an access token or an SSH key. The 'My access' page offers both. Whether Gitea tokens can expire I did not read, so I do not promise it.

### Signing in, tokens, and taking access away

**Signing in to a cluster.** A person runs `kubectl` or k9s, and kubelogin does the sign-in. It is a kubectl credential plugin, and its README says it keeps the ID token and the refresh token in a cache (on disk by default, in the operating system's keyring if you ask), renews the ID token with the refresh token when it ends, and signs the person in again when the refresh token has ended. It supports several ways to sign in, including the device code flow of RFC 8628 and a mode where the person pastes a code, which a bastion with no browser needs. The kubeconfig that goes to a customer holds the cluster's address, its CA and the plugin's command, and no token, so there is no long-lived secret in the file. kubelogin joins kubectl, k9s and tmux among the programs the kit carries (decision 19). It is one more Go program to pin, scan and carry, and its licence is Apache-2.0 (its LICENSE file, read on 16 Nov 2026).

| Token or credential | Made by | How long it lives (my settings, not Keycloak's defaults) | How it ends |
| --- | --- | --- | --- |
| The Kubernetes ID token | Keycloak, at sign-in | 5 minutes. The authentication file also refuses a token that lives over 15 minutes | It expires. Kubernetes' page says an ID token "can't be revoked" and "should be short-lived (only a few minutes)", so the life of the token is the honest limit on how long access can outlast a decision |
| The session behind it | Keycloak | Idle after 30 minutes, 8 hours at most, and no offline tokens | `revoke --now` ends it, so no new token is made |
| A person's first password | `jdub access invite` | One use | Keycloak makes the person change it at the first sign-in |
| A Git token for a person | The person, from 'My access' | Scoped, and with an end date where the app can set one | The person, or `jdub access revoke` |
| A robot token for a pipeline | `jdub access token` | An end date is always set | `jdub access token --revoke`, or the end date |
| The break-glass credential of a cluster | The cluster's own installer, on its ops host | RKE2's own certificates last 365 days (read earlier). Whether the administrator kubeconfig's is one of them I did not check | Not designed yet: `rke2 certificate rotate` renews RKE2's certificates, and whether that ends an old administrator credential is unchecked. Customers never hold it, and every use is logged |

**Taking access away, in the order it bites.**

1. `jdub access revoke PERSON --now` disables the person in Keycloak and ends their sessions. Their current ID token still works until it ends, within 5 minutes, and no new one is made.
2. `apply` after the file is corrected removes their group membership, role bindings, Gitea teams, GitLab membership and robot tokens.
3. If 5 minutes is too long, I have no faster lever that I can vouch for. Rotating the realm's signing key would end every token only once the API server stops trusting the old key, and I did not check how long it keeps a key it has cached. I will not offer it as immediate until the trial has measured it.

**Smart cards later.** Keycloak documents an X.509 sign-in: a browser flow step ("X509/Validate Username Form") that reads a client certificate and finds the person by an identity source, which can be the e-mail or the User Principal Name in the Subject Alternative Name, the common name, the serial number or the SHA-256 thumbprint. It checks revocation by CRL, a distribution point or OCSP, and it checks key usage. Its page warns that "it is the responsibility of the web container to validate certificate PKIX path", and that behind a reverse proxy the proxy has to do it. In JDUB the Gateway ends TLS, so how the certificate reaches Keycloak is not decided: passing TLS through to Keycloak for that host, or having the Gateway validate the chain and pass the certificate on. A DoD card carries the person's number in the User Principal Name, as far as I know, which I have not checked. CAC also needs the DoD's root and intermediate certificates as trust anchors, which I would ask your PKI office for, and a way to check revocation with no internet. None of that is evaluated, and it is its own task with its own trial.

**FIPS.** Keycloak documents a FIPS 140-2 mode. It needs the BouncyCastle FIPS jars, which Keycloak does not ship and, in its own words, "cannot provide official support of". The mode is officially supported only on a FIPS-enabled RHEL-compatible host. Its strict mode needs passwords of at least 14 characters and drops JKS and PKCS12 keystores, and a container needs a FIPS-enabled host and an image with those jars in it. JDUB's Keycloak image would have to be built that way, which I have not designed or tried.

### The simple path

Underneath is the table of roles and the guard policy. On top, a person sees as little as I can make them see.

| Who | What they do | What is behind it |
| --- | --- | --- |
| A customer | Signs in once, and opens 'My access': their namespaces, their apps and their role in each. Each thing has a button: open GitLab, get the cluster login, make a Git token, open my workspace | Keycloak's session, and the workspace gateway of decision 5, which shows the page. The page arrives with the gateway in M6. Until then the maintainer hands over the same facts, which `jdub access show PERSON` prints |
| A maintainer | Opens the Users screen, adds a person, picks a role, ticks apps and namespaces and presses apply | `jdub access` and the access file. On a bastion it is the same commands in a terminal |
| A person on a laptop | Nothing: they have full access to their own cluster and workspace, and no one to manage | The cluster's own administrator credential, and no Keycloak |

### SAM

| Where | Today (read in SAM's repository) | The design |
| --- | --- | --- |
| SAM in a terminal on a laptop or a bastion | No sign-in. It acts as the person who runs it, with the kubeconfig that person has | Unchanged. SAM adds no sign-in step. Where a kubeconfig needs one, kubelogin asks, not SAM |
| SAM's web terminal on a laptop or a bastion | The pluggable is on, and the port is published on 127.0.0.1 only (`WEB_BIND`). The page opens only with a token that `sam --web` prints (`WEB_TOKEN`), and the socket refuses pages that this server did not serve (`WEB_CHECK_ORIGIN`) | Unchanged. It is not for these users |
| SAM's web terminal behind the hosted customer site (the DSOP's workspaces) | Not built | Sign-in at the workspace gateway is required. The pod's web port accepts only the gateway (a network policy and a token). SAM's web server refuses to start on an address other than the machine's own unless a sign-in is configured |
| A non-loopback `WEB_BIND` | SAM prints a note ("put a TLS proxy in front, the token is not secret on plain http") and starts | A change to build in SAM: refuse unless a sign-in is set. This is the fail-closed rule you asked for, and today it is not true |

### Audit

Every access change leaves a record, and the four sources can be put side by side.

| Source | What it holds | Notes |
| --- | --- | --- |
| The access file's history | Who changed the file and when, by commit, and who approved it at the gate | Signed commits and approvals follow the environment's gate |
| The reconciler's log | Each call it made: the app, the object, the before and after, who ran it, and the result. Emergency revokes are marked | Kept with JDUB's own audit log (decision 19), on the ops host and copied to Garage |
| Keycloak's events | Sign-ins and admin changes, if they are switched on in the realm | Keycloak's export "does not include user and admin events", so they come from the database backup or are sent to the log store |
| The API server's audit log | Every request to a cluster, with the signed-in name, if it is switched on | Kubernetes' API server can write one, as far as I know. I did not read how RKE2 turns it on, or what it records for a name that comes from a token |

### The trial: the first step of M3b, and the acceptance test

It runs on your M1 cluster with Keycloak turned on, in the management cluster that milestone M1d makes (decision 27), so a laptop tests the whole path. Part of what it asks about Keycloak alone, outside Kubernetes, was tried on 18 Nov 2026 (decision 26, "The trial of Keycloak 26.8.2"). Every item that needs a cluster is still ahead. The result goes into this record and into the milestone's page, pass or fail, and it is also how the table of apps above is corrected.

1. Install Keycloak 26.8.2, the newest release on its releases page on 16 Nov 2026, by its operator, with the realm template, and write down what its pod and its database use idle. Compare it with the 1,250 MB of the sizing page.
2. Make a maintainer, a customer of tenant A, a customer of tenant B and a person who is both a viewer in A and an admin in B.
3. Put the authentication file on the cluster's API server and sign in through kubelogin with the device code flow. Check the audience: a token for another cluster is refused.
4. As the maintainer, see everything. As customer A: read and write in A's namespaces, and get `Forbidden` for another tenant's pods, logs, config maps and Secrets, for `kubectl get ns` (the list) and for listing nodes. `kubectl get ns acme-web` works.
5. As customer A, try to remove the default-deny policy, edit the quota, remove the Pod Security label, run a privileged pod, create a role binding for tenant B's group and create a role binding for a built-in group. Each must be refused, and the refusal must name the rule.
6. Start k9s as customer A, with and without `-n NAMESPACE`, and record what it shows when it cannot list namespaces and nodes. Its source asks Kubernetes whether the person may list all namespaces first and returns "user not authorized to list all namespaces" when not. What the screen then shows is not known.
7. Disable customer A in Keycloak and time how long a token that was already issued keeps working. It should be no more than 5 minutes. Rotate the signing key and time that too.
8. Stop Keycloak. A valid token keeps working until it ends, new sign-ins fail, and break-glass works. Then restart the API server while Keycloak is down: tokens are refused until it answers, as the source says. Restore it and time how long the sign-in takes to come back.
9. Create a Keycloak group called `system:masters` and put a person in it. It must give nothing.
10. Run `apply` twice: the second run changes nothing. Make a binding by hand in a tenant's namespace: it is left alone and `audit` lists it. Make a managed object by hand: `audit` lists it and `apply` puts it back.
11. Sign in to Gitea through Keycloak as a maintainer and, if it is installed, to GitLab as a customer, and check that a customer sees only their subgroup and has no account in Gitea, and that the person's role maps as the table says. Try a push over HTTPS with a token, and with an SSH key.
12. Try a read of one tenant's logs through the log store's proxy with another tenant's person. If it cannot be made to fail closed, customers stay on `kubectl logs` and the table says so.

M3b is accepted when 1 to 10 pass on the M1 cluster with the network off, and item 11 passes for Gitea, which M2 gives it. GitLab's half of item 11 and item 12 wait for the milestone that installs them, and until they have run the table says "not offered" for them, with the reason.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. Dex alone, with local accounts in each app | My earlier plan | The smallest. As its documentation reads, it has no place where a maintainer adds a person once and sets a role for each app, which your rules require, so it is ruled out |
| B. Keycloak in every profile, a laptop included | The most uniform | A fifth of the laptop target, for a laptop that has one person. It stays available with `jdub app install keycloak` |
| C. Keycloak from the DSOP down, off by default on a laptop, one file and one command everywhere | The recommendation | Your rule "identical flow" holds for the file and the command. The laptop saves the RAM |
| D. Keycloak with Authservice and a mesh, as BB core does | The BB core way | Needs the mesh we leave out. The apps in Core speak OIDC themselves, which M5 checks |
| E. A cluster for each customer | What Kubernetes' multi-tenancy page names for the most extreme case: no sharing of the cluster at all | Costs a cluster for each customer. It stays the answer if an authorising official does not accept a namespace as the wall (see "What these seeds do not do") |

### Open questions

Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Does Keycloak run on a laptop by default? | Reopened by decision 27 (its question 1), whose default is yes, in the management cluster. Before it: no. The person is the administrator of their own cluster, and `jdub app install keycloak` turns it on | Whether a laptop spends about 1.25 GB on an identity service for one person |
| 2 | Is every maintainer also a realm administrator of Keycloak? | The DSOP's maintainers are, and decision 26 calls them the deployers. It also makes them the only people who add or remove people (its question 3), where this decision let an environment's maintainers manage that environment's people through the access file and the Users screen. A maintainer becomes a realm admin only if the deployers make them so | Whether an environment's maintainer can change people of another environment. Keycloak has fine-grained admin permissions, and decision 26 records what I read of them in 26.8.2 on 17 Nov |
| 3 | What is the default Pod Security level of a customer's namespace? | `baseline` is enforced, and `restricted` is audited and warned about, and the file can raise a tenant to `restricted` | Which stock images run in a customer's namespace without a change |
| 4 | How does a person push over HTTPS or SSH to Gitea, when they have no Gitea password? | SSH keys first, and Git tokens from 'My access' with an end date where the app supports one | How much of Gitea's token handling M3b has to check. Decision 25 tried it: Gitea has no end date for a token, so JDUB supplies one by audit and rotation |
| 5 | May the DSOP's maintainers read a person's workspace? | They can, because `cluster-admin` reaches every namespace, and the rule on paper is that they do not read a person's files except to repair a fault. Only the API server's audit log would show a read | Whether a workspace needs a barrier that `cluster-admin` does not cross, which Kubernetes cannot give (an encrypted volume that only the owner unlocks, for example). That would be its own decision |

### Order of work

Each step ends with something you can run. M3b comes after M3, because the API server wants an issuer with an HTTPS certificate that chains to JDUB's own CA, and never a self-signed one. The trial installs Keycloak by hand with its own database, and M5 then wraps it as a Core app. M7 repeats the sign-in across segments on real machines.

1. The trial above, steps 1 to 4, to learn what Keycloak costs on your laptop and whether the API server accepts its groups.
2. The access file's schema and `jdub access` with `--dry-run`, and the cluster half: namespaces, seeds, bindings and the guard policy, in standard-library Python. The air-gap check lists the files that may use a network module, and only `src/jdub/seed.py` is on it, so the client for Keycloak's admin API is one more file on the list. It accepts only hosts in JDUB's own zone, and a test checks that it refuses any other.
3. The app half for Keycloak and Gitea, then GitLab where it is installed.
4. kubelogin pinned in the lock and carried by the kit, and the kubeconfig that the customer gets.
5. The audit log. The Users screen is SAM's, in its JDUB view.
6. 'My access' with the workspace gateway in M6, and the changes in SAM (the web server's refusal, and the Users screen in SAM's JDUB view) in M9.

| Question | Answer |
| --- | --- |
| Recommended | Keycloak as the one identity and permissions store from the DSOP down, off by default on a laptop. One reviewed access file for each environment and one command, in two halves: Kubernetes objects applied by Flux, and calls to Keycloak, Gitea and GitLab. A customer gets their own tenant's namespaces and a short read-only list, with seeds and a guard policy that protects them. Short-lived tokens through kubelogin, and an audit of every change |
| Alternatives considered | Dex alone (A). Keycloak on every laptop (B). Keycloak with a mesh (D). A cluster for each customer (E) |
| For | One place where a maintainer adds a person, with the same file and command on a laptop, a bastion and production. The customer's limits are in the cluster and not in any console, so editing a file of ours cannot widen them. The cluster half keeps working when the DSOP is down. It adds no app beyond Keycloak, because the policy engine is Kubernetes' own |
| Against | Keycloak is the heaviest identity pick, and a laptop pays for it when asked. Every customer is trusted to the extent that a namespace is a wall, which is a soft one. Group claims, the guard policy, the logging and metrics limits and k9s on a limited account are unproven. An ID token cannot be revoked, so removal takes up to its life. Every cluster depends on the management cluster's Keycloak for new sign-ins (decision 27) |
| Cost and resources | Keycloak: 1,250 MB for a pod with its caches, by its own page, and a PostgreSQL beside it. Two replicas in the HA sizes. kubelogin runs on the person's machine and a few CEL rules run inside the API server, which I expect to cost little and have not measured |
| Operations and upkeep | Keycloak's version moves with the lock. The realm template and the access schema are versioned files. Its database is backed up like every Core app's, because Keycloak's own export is not a backup (it leaves out events, sessions and revoked tokens, by its page). The guard policy and the seeds are checked by `jdub access audit` and by the trial's items 4 and 5 on every release |

**Not checked.** Nothing here is tried. I read Kubernetes' pages and the source of its bootstrap roles and of its OIDC authenticator, kubelogin's README and usage page, k9s's page and source, and the pages of Keycloak, Gitea, GitLab, Grafana and VictoriaLogs named in the table of sources. I did not run any of them. Open from this reading: how k9s looks for an account that cannot list namespaces or nodes; whether a role binding alone gives `get` on the person's own namespace and no listing, which I read off the rules; whether the guard policy can tell the reconciler from a customer by the request's user, which depends on the names that Keycloak puts in tokens; Keycloak's device code flow for a public client, which I know of and have not read; what Keycloak's first administrator is when it is installed by its operator, and what its fine-grained admin permissions are (both read on 17 Nov 2026, in decision 26, and not tried); the call that makes a subgroup; how long the API server keeps a key it has cached; the claims Keycloak puts in a token (`iat` and `exp` are assumed); Gitea's API for organisations and teams and whether its tokens expire; GitLab's sign-in setup; whether vmauth can check an OIDC token; the sizes of a quota that suits a tenant, which are settings and not measurements; and Keycloak's behaviour on a FIPS-enabled host, with the DoD's certificates, or through the Gateway.

## Decision 22: Standards: the apps by level, and how JDUB stands to FedRAMP

*Added on 16 Nov 2026 from two asks: a table of every app JDUB brings in at each level, mapped to NIST, ISO and the DoD DevSecOps guides with a link to each tool's documentation, and "Think of how it will satisfy FedRAMP as well and document it". What is built is data, a check and two generated pages. The mapping on them is design only: nothing in it has been tried, and nobody has assessed any of it. Where a line says what a standard says, it says that I read it on the standard's own page on 16 Nov 2026, or that I did not.*

**Recommendation: keep the mapping as data and not as prose. Six files in `docs/data` hold the apps, the FedRAMP reading, the links and three extracts of the standards. Two pages, [Apps by level](../APPS.md) and [Standards and FedRAMP](../STANDARDS.md), are made from them and are never edited by hand. A seventh lint check, `standards`, fails when a row has nothing to refer to, a control id is not in NIST's catalog, a link was never opened or is used by nothing, a count does not add up, or a page is not what the data makes.** State FedRAMP's position as far as it can be defended and no further. FedRAMP authorises a cloud service offering, and a tool is not one, so JDUB supplies controls and evidence. For each of the 18 control families the pages say whether JDUB provides it, partly provides it, or leaves it with the operator, and the top of each page says "designed, not tested".

**How I read your asks.** Each is a row, so each can be checked against what is built.

| # | Your ask | What it became |
| --- | --- | --- |
| 1 | A table of every app JDUB incorporates at each level (profiles A to D, the Core set, the ops host, the pipeline), with why and what | 63 rows in `apps.json`. Each has a mark for each place it runs: A, the DSOP, B, C, D, the ops host and the pipeline. Then the apps page |
| 2 | Mapped to NIST, ISO and the DoD DevSecOps guides | Each row names controls of NIST SP 800-53 Rev 5, controls of ISO/IEC 27002:2022 and activities of the DoD guidebook, and says how the program relates to them: it is the mechanism, it helps, or it is only used |
| 3 | A verified link to each tool's documentation | `links.json`: 102 links, 98 on the web and 4 to guides of this repository. Each web link was opened on 16 Nov 2026 and carries the title its page gave. A test fails on a link that nobody opened or that nothing uses |
| 4 | One data source for the docs page and the site | The pages are made from the six files. The site will read the same files; it does not yet |
| 5 | "Think of how it will satisfy FedRAMP as well and document it" | The standards page: the rules as read, the 18 families with a verdict each, what an assessor can be handed, and what changes with no internet |
| 6 | Honest where a mapping is partial or unvalidated | Each app has a state (built, in SAM's pipeline, partly built, designed) and each mapping a fit. Each page ends with what it does not say |

**What FedRAMP is, and what that makes JDUB.** Everything here was read on 16 Nov 2026 on FedRAMP's own 2026 pages, which are listed with the title each gave under "Sources" on the standards page.

- **FedRAMP authorises a cloud service offering**, which its rules define as a specific, packaged cloud computing product or service supplied by a cloud service provider for use by customers. A platform is not authorised by itself, and an offering built on it can be.
- **Two shapes follow, and the page keeps them apart.** A site that runs JDUB on its own machines is outside FedRAMP: the scope page says software delivered separately, for installation on an agency's own systems, is entirely outside its scope, so that site answers to its own authorising official, who wants evidence. A provider that sells a cloud service built on JDUB to agencies is in scope, and the boundary is every resource likely to handle federal customer data. JDUB's job is the same in both: to leave evidence. It is never to say a control is met.
- **The rules are moving.** The 2026 rules have two routes, Rev5 and 20x, with classes. FedRAMP gives 1 Jan 2027 for mandatory adoption and 11 Jun 2027 for the end of new Rev5 certifications, and calls the dates for 20x's later phases estimates. The pages repeat that and give no date of their own.
- **The baselines differ from NIST's.** NIST's three baselines hold 149, 287 and 370 controls, which the tests recount from NIST's own files. FedRAMP's Rev 5 baselines are larger: 156, 323 and 410, from its Rev 5 transition slides of 2023, which I did not re-check against the 2026 pages. FedRAMP's own lists, and the per-class lists of 2026, were not read, so a family may hold a control that FedRAMP asks for and that the page does not name.
- **Most of every control is not a file.** A tool supplies controls and evidence. Policy, people and process are what an assessor mostly reads, and no tool sees them. "DoD-grade, test-driven DevSecOps" says the same in other words, that an authorising official decides "from evidence like ours and from much that is not a file", and the standards page restates it.
- **The DoD levels build on FedRAMP.** IL2 and IL4 need FedRAMP Moderate (IL4 with the CNSSI 1253 overlays), and IL5 and IL6 need High plus overlays, by the cloud guide's first 100,000 characters, which I read on a copy that is not DISA's. JDUB holds no provisional authorisation at any level and claims none.

**The 18 families.** NIST's three baselines draw on 18 of the 20 families of SP 800-53. Program management and PII processing have no control in any baseline, so the page leaves them out and says so. For each of the 18 the data holds a verdict, the JDUB pieces, the controls JDUB helps with and the controls that stay, what JDUB brings, what stays with the operator, what an assessor can be handed and, where it changes, what is different with no internet. The verdicts are my reading of the design and say nothing of an assessment.

| Verdict | Families | What it says |
| --- | --- | --- |
| Provides | CM | Everything is a file in Git that a reviewed change alters, applied and kept by Flux and OpenTofu, with every version fixed by lock files and digests. The policy, the plan and who approves a change stay with the operator |
| Partly provides | AC, AU, CA, CP, IA, IR, PS, RA, SA, SC, SI, SR | JDUB brings a mechanism, an app or a record for part of the family, and the rest is the operator's policy, people or hardware |
| Stays with the operator | AT, MA, MP, PE, PL | JDUB brings nothing technical, or only a little that helps a record: the guides as training material, the break-glass log, signed and hashed files for carried media, and the inventory and data flows that a plan asks for |

The family lists name 61 controls that JDUB helps with and 47 that stay. Together with the apps table they name 103 of the 370 controls of NIST's High baseline, which holds the other two, and the page says that the rest are not mapped.

**What an assessor can be handed.** The page lists eleven things in three states. Two exist today: this record, and the two pages with the data they are made from. Four are what SAM's pipeline writes today, and they become JDUB's own only when its gate (M8) exists: a bill of materials for every image, the scan reports with the accepted findings, the map from each NIST control to what the checks left behind, and the signed manifest. Five are design only: the lock files and digests of a release, the access file's history, each cluster's profile as its configuration baseline, the segments file with the result of its check, and the backup schedules with the result of each restore test.

**What changes with no internet.** FedRAMP's rules assume a provider that can fetch fresh scan data, send a report and receive a message. The page names seven places where an air-gapped site differs: continuous monitoring, finding vulnerabilities, fixing them, known exploited vulnerabilities, changes, messages from FedRAMP, and time. The hardest is the days to fix: FedRAMP's table runs from 2 days for the worst rating to 192 for the mildest, and a fix here is the time to rebuild, scan, sign and carry, so a courier who comes weekly cannot meet 2 days. I did not turn that into a promise. The page says the design cannot meet the shortest times on a link that is down, and the site's own authorising official decides what that means.

**What this settles from earlier decisions.** Decision 20 said that SC-7 and SC-32 were where I would look for the separation of segments, "to be checked in the FedRAMP mapping". The mapping is now there: SC-7 (boundary protection, in NIST's Low baseline) is named in the SC family as one that JDUB helps with, through the segments and the default-deny policy. SC-32 (system partitioning) is in none of NIST's three baselines, and I did not read FedRAMP's own lists, so whether FedRAMP asks for it is unknown. The page does not claim it. The authorising official's call, which decision 20 left to them, stays theirs.

**What is not claimed.**

- Nothing has been assessed by anyone, and no part of JDUB has been run against FedRAMP's rules.
- No FIPS 140 claim. age and SOPS are not on NIST's list of approved security functions for module validation, Keycloak's FIPS mode needs jars that the operator adds, the TLS of Istio's gateway is not claimed, and RKE2's own status was not read. FedRAMP's rule is to document every cryptographic module and, for federal customer data, to use validated ones where it can, and the page says so.
- No feed for CISA's known-exploited list, which FedRAMP's vulnerability rules use for due dates, and no program for the ops host's time source.
- No path out of an air gap for FedRAMP's messages and quarterly report other than a courier or the site's ledger (decision 17).
- Not opened or not read in full: ISO's own text (paid; the list of 93 controls comes from a third-party page), the NSA and CISA Kubernetes hardening guide, OMB M-24-15 beyond its introduction, the text of the 46 key indicators, the per-class control lists, and a count for the Low Impact SaaS baseline.

**How the data is kept honest.** The check runs as `jdub lint standards` and as `scripts/gen_standards.py --check`.

| What it checks | Why |
| --- | --- |
| Each file has its schema name and uses only the places, marks, states and fits that the apps file defines | A new word is a new meaning, and a page cannot explain a word it does not know |
| Each app row has an id, a name, a group, a licence, a state, its levels, what and why as sentences, at least one NIST control, at least one link and a fit | A row with nothing to refer to is a claim with nothing under it |
| Each NIST id is in the extract of Rev 5.2.0's catalog (1,196 ids), none is withdrawn, and a family's controls start with its prefix. Each ISO control and each DoD activity is in its list | A made-up id cannot get onto a page |
| A row that names jobs names jobs of the pinned pipeline file, and a row in the state "in SAM's pipeline" must name them | "SAM runs it today" is then a line of a file that can be checked |
| Each web link is https, was opened on a day that is written down and has the title its page gave. Each link is used by something, and each one that is used is in the list. A guide link goes to a file | A list that grows stale, or a link nobody opened, is worse than none |
| The baseline sizes are recounted from the controls, and the families are exactly the 18 that the baselines draw on. A family that stays names no piece. One that is provided or partly provided names its pieces and the controls it helps with. The key indicators are 46 in 10 themes. Each standard's version agrees with its data file | The numbers on the page come from the files and not from a person's memory |
| Each page is exactly what the data makes | A page that was edited by hand, or not made again after the data changed, is found |

Sixty-six tests in three files (`tests/test_standards.py`, `test_standards_scripts.py` and `test_standards_pages.py`) read the real data without the program's own checker, plant each of those mistakes in a copy and check that it is found, work out the figures on the pages again by another route, and run the two scripts. I then broke the check and the page writers in 37 places, one at a time. Every break was caught but one: with the pages made again from the broken writer, a change to the words of a heading went through, because no test pins a heading. The tests prove the pages are what the data says. They prove nothing about whether the data is true, and for that the sources list is the only check.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. Prose pages written by hand | A page on FedRAMP and a table of apps, edited as text | The cheapest to start. Nothing stops an id that is not a control, a link that goes nowhere or a count that is out of date, and the site would need its own copy |
| B. Data, pages made from it, and a check | The recommendation: six files, two pages, one lint check and tests | The pages cannot drift from the data, and the site reads the same files. The cost is a small program of about 1,400 lines that has to be kept |
| C. The mapping in OSCAL | JDUB's controls, the apps' implementation statements and the evidence in NIST's OSCAL formats, for an assessor's tools to read | Not built. FedRAMP's 2026 package overview is human-readable plus JSON against its own schema, and the page that was read does not mention OSCAL. No rule I read asks for it. If an assessor does, the first step is a map from the evidence's control map to OSCAL, tried on a copy |
| D. A compliance or GRC product | A product that holds controls, evidence and a system security plan | Ruled out by "Open source only", and it needs the internet that JDUB does not have |
| E. Claim a baseline | Say "FedRAMP Moderate ready" or name an impact level | Ruled out. Nothing has been assessed, and a claim that rests on no assessment is the one thing an authorising official would hold against the project |

### Open questions

Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Is the audience a site that runs JDUB itself, a provider that sells a service built on JDUB, or both? | Both, as two shapes, and the page says which rule applies to each | Whether the page leads with the authorising official's view or with FedRAMP's. The provider's shape brings in the 2026 classes, the key indicators and the vulnerability rules |
| 2 | Do you want FedRAMP's own baseline lists read, and the family lists extended to them? | Yes, as the next pass, from GSA's published Rev 5 baselines, before anything else is added to the mapping | How much of FedRAMP's lists the pages name. Today they name 103 of NIST's 370 High controls, and FedRAMP's own lists are larger and were not read |
| 3 | Does any impact level matter to you? | None is claimed, and the page says how the levels relate to FedRAMP | Whether the page goes on to the SRG's own requirements, which I read only in part |
| 4 | Should a feed for CISA's known-exploited list be built? | No. It would be one more carried data pack, dated by the pack, and it is listed as a gap | Whether the scan jobs can sort what they find by that list, as FedRAMP's due dates do |
| 5 | Should the evidence leave as OSCAL? | No, until an assessor asks | Whether the evidence's own format (boe/1) gets a second output |
| 6 | Who reads the mapping before anyone relies on it? | You, and then an assessor if the site goes on to an authorisation. It is a reading of the design by its author | Whether the verdicts are changed. They are the weakest part: a family that "partly provides" is my judgement |

### Order of work

Each step ends with something you can run. The first is done.

1. **Done: the data, the check, the two pages and the tests.** `scripts/gen_standards.py` makes the pages, `jdub lint standards` checks them, and `scripts/build_nist_extract.py` makes NIST's extract from the catalog and the three profiles, which are carried in as files.
2. Read FedRAMP's own Rev 5 baselines and the 2026 per-class lists, add what they name to the family lists, and say on the page how many of each baseline's controls are now named.
3. Have the site read the same six files, so that its apps and FedRAMP sections cannot differ from the guides. The site's pictures come after it.
4. M8's release gate writes the evidence the page lists as "sam", and the control map says for each NIST control what the checks left behind. Each state `sam` on the page becomes `today` only after a real run, and a test fails when the page says `today` for something the repository cannot show.
5. Name a time source for the ops host, decide with you whether a known-exploited feed is worth a data pack, and write down what the site's own authorising official must decide about the days to fix on a link that is down.
6. An assessor reads the mapping. This one cannot be done by me, and the page says so.

| Question | Answer |
| --- | --- |
| Recommended | The mapping as six data files, two pages made from them, a seventh lint check and tests. FedRAMP's position stated as far as it can be defended: an offering is authorised and a tool is not, JDUB supplies controls and evidence, and each of the 18 families has a verdict. "Designed, not tested" on every page |
| Alternatives considered | Prose pages by hand (A). The mapping in OSCAL (C). A GRC product (D). A claimed baseline (E) |
| For | A page cannot say a control exists that does not, name a link nobody opened or disagree with the site. The numbers come from files that are recounted. Nothing is claimed that nobody checked, and the gaps are on the page where a reader will see them |
| Against | A mapping is an author's reading, and 12 of 18 families "partly provide" because the line between a mechanism and a control being met is a judgement. FedRAMP's own baseline lists are larger than NIST's and were not read. The pages say nothing of what an assessor would find. The program is about 1,400 lines to keep |
| Cost and resources | Nothing at run time: the pages are made when the data changes and checked in the lint, which takes under a second. The data files are about 180 KB |
| Operations and upkeep | When NIST publishes a new catalog, `scripts/build_nist_extract.py` makes a new extract from files carried in, and the check lists every row that cites a withdrawn or missing control. When FedRAMP changes its rules the facts are edited in `fedramp.json`, each with the day it was read, and links are opened again. [The maintainers' note](STANDARDS_DATA.md) says how |

**Not checked.** Nothing here has been assessed or tried against FedRAMP's rules, and no FedRAMP document was matched control by control. I read FedRAMP's 2026 pages on definitions, scope, dates, classes, the control reference, the key indicators, vulnerability detection and response, continuous monitoring, significant change notification, independent verification, cryptographic module use, the certification package overview and the rule on messages. I read NIST's catalog and its three baseline profiles in full and kept a hash of the catalog, the first 100,000 of the cloud guide's 327,435 characters, and CISA's bulletin on its directive 26-04. I did not read the 2026 per-class lists, the text of the 46 indicators, FedRAMP's own baselines beyond a count from slides of 2023, ISO's own text, or the part of the cloud guide that deals with FIPS 140. Whether the families' controls are the ones an assessor would map is not known. Whether the verdicts would survive an assessor is not known either.

## Decision 23: The release job: a seed and a kit that are signed, proved with no network and published only on a pass

*Added on 16 Nov 2026 from one ask, whose other half is SAM's own offline folder, which SAM's pipeline now makes: "after the first commit, a release job that runs seed build and the kit build, signs them, then runs seed load, up and accept with the network blocked and publishes only on pass; assurance flags computed from real gate results; nothing per-install baked in; fingerprint of the signing key published separately. Record both on the roadmap." This is design only. Nothing of the job is built or tried. What exists is each command it would run (`seed build`, `seed load`, `up` and `accept` have run by hand on real Docker on your PC, and `accept` passed 13 of 13 on 15 Nov) and a block of assurance flags in `SEED.json` that the code sets by hand.*

*Amended by decision 29 on 18 Nov 2026: a release also makes one installer folder, which holds the kit, the seed and SAM's offline folder with one list of hashes. Step 3 builds the folder, step 5 signs its list and step 6 proves it by running the installer. The SAM release it carries is named in the lock by tag and by the hash of its signed list. The page that holds the key's fingerprint also holds the hash of each release's signed list, because a fingerprint alone does not cover the program that checks the signature, which comes in the same folder. Where this decision and decision 29 differ, decision 29 wins.*

**Recommendation: one job, run on a release tag, that does seven things in a fixed order and stops at the first one that fails: judge the images with the shared gate, build the seed, build the kit, work the assurance flags out from what the gate found, sign, prove the signed files with the network blocked, and only then publish.** Nobody publishes by hand, and nothing that failed is published. Each of your conditions becomes a test that can fail: a planted bad report must turn a flag off, a planted machine name must be found in the seed, a seed signed by another key must be refused, and a release whose proof failed must not leave the draft.

**How I read your asks.** Each is a row, so each can be checked against what is built.

| # | Your ask | What it became |
| --- | --- | --- |
| 1 | After the first commit | None of JDUB's code is committed: the repository holds only its initial commit, a two-line README. So no forge has ever run a pipeline for JDUB, and the job needs a commit to build from, a tag to release and a runner. Until then a person runs the same steps by hand and the guides say so |
| 2 | Runs seed build and the kit build, signs them, then runs seed load, up and accept with the network blocked, and publishes only on pass | The seven steps below. The proof runs on the signed files as they will be published, not on a rebuild of them |
| 3 | Assurance flags computed from real gate results | The block `assurance` in `SEED.json` stops being typed in `seed.py`. `jdub release flags` writes it from the evidence of the run, flag by flag and image by image |
| 4 | Nothing per-install baked in | Two checks of the seed and the kit: a scan for what names a machine or a person, and a second build compared with the first |
| 5 | The fingerprint of the signing key published separately | The fingerprint goes on a page of its own and never with the release. `seed load` takes it from the person and refuses a seed signed by another key |
| 6 | Record both on the roadmap | SAM's roadmap has a row for its offline folder. Here the job is part of milestone M8, its first steps can run earlier, and the milestone table, the user roadmap and the status note say so |

*Figure: the release job · 7 steps; the network is used to fetch and to upload, and the proof uses none*

```mermaid
flowchart TB
  T["<b>A release tag</b><br/>on a commit that passed the shared checks"]
  S1["<b>1 Judge</b> · decision 13, milestone M8<br/>the shared gate over every image in the lock: signature, hardening, scans, workload checks, smoke test, evidence"]
  S2["<b>2 Build the seed</b><br/>jdub seed build: the images that passed, the k3s system images, SEED.json"]
  S3["<b>3 Build the kit</b> · decision 18, milestone M1b<br/>root file system, engine, Python, WSL's package, setup.cmd"]
  S4["<b>4 Work out the flags</b><br/>jdub release flags reads the results and writes the assurance block"]
  S5["<b>5 Sign</b><br/>SHA256SUMS of the seed and the kit, signed with the release key"]
  S6["<b>6 Prove with no network</b><br/>a clean runner with the way out blocked:<br/>seed load, up, accept, on the signed files"]
  S7["<b>7 Publish</b><br/>a draft that becomes public only after a pass"]
  F["<b>The fingerprint of the key</b><br/>published on a page of its own, not with the release"]
  T --> S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7
  F -.->|"given to seed load by the person"| S6
```

| Step | What happens | What it leaves | What stops the job |
| --- | --- | --- | --- |
| 1 Judge | The gate of decision 13 over every image in `bundles/lock.json`: fetch by digest and check the project's signature where it publishes one, harden, scan, mitigate, check the workload, smoke test, write the evidence. This is the first step that uses the network | The images that passed, and the body of evidence, `boe/1` | An image that fails the gate, as any image would. **Not built**: until M8 this step is absent, and step 2 pulls each image by digest from its project, as it does today |
| 2 Build the seed | `jdub seed build`: packs the images from step 1 into one archive, downloads the k3s system images and checks them against the hash list on their release page, and writes `SEED.json` | The seed folder, with every flag false except `pinned_by_digest` | A digest that moved, a hash that differs, a download that fails after its tries |
| 3 Build the kit | The kit part of the same command, which decision 18 gives it: the root file system of the `jdub` distribution, the engine, a standalone Python, WSL's package for the optional part, `setup.cmd`, `install-wsl.cmd` and `jdub.cmd`, each checked against the `host` section of the lock. I list it apart because it has other inputs and other ways to fail, and the job's log names which part failed | The kit folder and its list of hashes | A file whose hash is not the one in the lock |
| 4 Work out the flags | `jdub release flags` reads what step 1 left and writes the `assurance` block of `SEED.json`, for each image and for the seed as a whole | The final `SEED.json` | A result that cannot be read. A result that is missing makes its flag false and is not an error |
| 5 Sign | `SHA256SUMS` of the seed, the kit and `SEED.json`, signed with the release key by cosign in key mode with no transparency log, so that a computer with no network can check it | `SHA256SUMS.sig` and the public key | No key, or a signature that does not verify with the public key in the repository |
| 6 Prove with no network | The signed files are copied to a clean folder on a runner whose way out is blocked. `seed load` checks the hashes, the signature and the fingerprint it is given, `up` makes a cluster from nothing but the seed and `accept` runs its checks. A SKIP counts as a failure here: `accept` alone lists it and still reports "passed, but some checks were skipped" | The report of `accept` and the probe that showed the wall was up | A failure or a SKIP in any of them, or a probe that got out |
| 7 Publish | The files go to the release of the tag as a draft, which becomes public only when every file is up and the forge's own listing agrees with the folder. A file over the forge's limit is cut into parts, and `seed load` joins them and checks them against their list, as `sam` does for its image. This step uses the network to upload | The release | Anything above. A release that is public is never changed |

SAM's own job (`offline-folder`, in SAM's repository, built the same day and tried only against stand-ins) already does steps 5 and 7 for SAM's image: a draft release, a checksum list signed by cosign and the parts of a file that is too large. JDUB's pinned copy of the pipeline lists that job as not used, because it makes SAM's folder; this job is JDUB's own. JDUB takes SAM's job scripts at M2 (`docs/dev/PIPELINES.md`), and the release code behind the offline folder is a candidate to be taken with them and not written a second time. How is for M2 to settle. Decision 29 adds one more use of it: the installer folder carries SAM's offline folder as that job made it, taken from a SAM release that the lock names by tag and by the hash of its signed list, and checked against that hash before it is carried.

### The assurance flags

Today `seed.py` holds a constant. `pinned_by_digest` is worked out from the lock, and `signatures_checked`, `scanned`, `hardened` and `evidence` are false because nothing has been done, with `release_gate` set to "milestone M8". It is honest, and it is typed by a person. The job replaces it, so that a flag is true only when a result in the evidence says so.

| Flag | True only when | Read from |
| --- | --- | --- |
| `pinned_by_digest` | Every image has a digest in the lock and the image in the seed has that digest | The lock and `seed build`, as today |
| `signatures_checked` | Every image's signature verified in this run. An image whose project publishes none holds the flag false, and the words name it | The gate's fetch step (decision 13, step 1) |
| `scanned` | Every image has a vulnerability report, a bill of materials, a secrets result and a malware result, each made for the digest that is in the seed | The reports of `boe/1` |
| `hardened` | Every image reached the level `standard` or higher in its recipe. `pin` changes nothing and does not count | The recipe level the evidence records |
| `evidence` | `boe/1` was written for this run and the hash of its list is recorded in `SEED.json` | The evidence stage |
| `release_gate` | Not a flag: the identifier and commit of the run, in place of the name of a milestone. A seed built by hand has no run behind it, says "none", and keeps the four flags false | The run |

Five rules go with the table. A flag for the seed is true only when it is true for every image, and `SEED.json` also lists the answer per image so that the words can name the one that holds it back. A flag is false when its result is missing, was made for another digest, or belongs to a job that did not pass, and it is never left unset. Every true flag is written with the names and hashes of the results it was read from, and `jdub release flags` refuses to write a true flag it cannot point to a result for. The sentences that people read (`SAYING`, which `seed build` and `seed status` print, and `BRIEF`, which `up` prints) are made from the flags, so the words follow the facts and a person cannot be told "scanned" about a seed that was not; the constants go. Tests plant each missing, stale and failing result and check that its flag is false. The same results are what decision 22's pages need: an item on the standards page moves from `sam` to `today` only for a run that produced it.

### Nothing per-install is baked in

The seed and the kit are the same bytes for every person. What belongs to one install (the domain, the addresses, the names, the passwords, the keys, who may sign in, which profile) is made by `jdub init` and `jdub up` from the person's own files under `live/` and from nothing in the release (decision 15, first rung). The job makes that true in three ways.

1. The build runs with an empty `live/` and a fresh state folder, and reads nothing else of the machine.
2. A check reads every file of the seed and the kit for the builder's host name and user name, its addresses and the private ranges, the forge's address, e-mail addresses, the text of each secret the job holds and the header of a private key. A hit fails the job. Images and archives are read inside, not only by name.
3. The build is made a second time in a fresh folder and the two are compared file by file, apart from the `created` time in `SEED.json`. A difference means something of the machine got in, or that the build is not repeatable, and either fails the job.

A planted value of each kind is found in the tests. Whether `docker save` gives the same bytes twice is not known. If it does not, the comparison goes inside the archive and compares the digests of the images and of their layers, and the record says that it did.

### The key, and why its fingerprint is published apart

Today `seed load` checks each file against the hash in `SEED.json`, and that file travels with the seed. It shows that a copy is whole and shows nothing about who made it: whoever can replace the seed can replace `SEED.json` too. Decision 18 said the same of the kit's `SHA256SUMS`. A signature closes that gap only when the key is known by something that did not travel with the files, and the fingerprint is that something.

- **The key.** A cosign key pair, made with SAM's `keygen` script, which arrives with the other job scripts at M2. The private half is a secret of the forge and is never in the repository, a log or a report (the shared secret scans look for its header). The public half is in the repository and in the seed.
- **The fingerprint.** The SHA-256 of the public key file: all 64 digits for a program, and the first 16 for a person to read aloud, the way SAM prints it.
- **Where it is published.** On the project's own page and in the installation guide, which a person who prints can print. Not in the notes of the release: whoever replaces the files replaces the notes. Where the page lives is a decision for you (question 1).
- **How `seed load` uses it.** With the fingerprint given (as `--fingerprint`, or by a setting that I would add to `vars/jdub.env` when this is built), it checks the key's fingerprint and then the signature, and refuses a folder signed by another key, saying both fingerprints and loading nothing. Without it, it checks the signature against the key in the folder, which shows that the files and the key agree and not who made them, says so in one sentence and prints the fingerprint to compare. A folder with no signature is loaded only with `--unsigned`, and the flags say what that seed is. A seed that a person builds on their own machine with `seed build` is not signed and does not need to be.
- **Changing the key.** The new fingerprint is published before the first release that it signs. Without a network there is no revocation: a person who holds the old fingerprint refuses a seed signed with the new key until they take the new one. That is a gap, and it is listed as one.

### Proving with no network

`accept` already makes the cluster's network with no way out and shows that a node cannot reach an address on the internet. That blocks the cluster and does not block `seed load` or the toolbox. The job adds two layers: the toolbox runs with no network where the engine allows it, and the runner's other outbound traffic is dropped for the length of the step. Before the proof counts, the job tries to reach an address from the runner and from a node, and fails if either gets out, so a wall that was not there cannot give a pass. The proof uses the files as they will be published, in a new folder, with a new engine state and `--pull=never`, so that nothing left from the build can stand in for something that is missing.

Two things the job cannot prove. The Windows route of the kit needs a Windows PC and a runner is Linux, so M1b's acceptance stays a run by hand on a real PC before a release is called ready, and the notes of the release say whether that run was made for it, on what and with what prompts. The Linux route of the kit, where it makes its own engine, is tried in a throwaway container or virtual machine where the runner allows one, and the record says where it did not.

### What this does not mean

A pass is a floor and not a certificate. A signature says who made the files, not that they are good, and a flag says what was done to an image, not that the image is safe. Until M8 there is no gate and no evidence, so the first versions of the job have only the seed build, the proof and the publishing, every flag but `pinned_by_digest` stays false, and the sentences the tools print stay as they are. SAM's pipeline has so far run against stand-ins only (decision 13), and so has the release code that JDUB would take from it.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. By hand | A person runs the commands and uploads the files, as I did for the M1 run | The cheapest. A step can be forgotten, the flags are typed, and nothing stops a seed that failed `accept` from being published |
| B. One release job | The recommendation: seven steps in a fixed order, the flags computed, a signature, a proof with the way out blocked and a draft that goes public only on a pass | Every one of your conditions is a check that fails. The cost is a runner that can make containers that run k3s, and the work of the steps themselves |
| C. Publish, then test the published files | Make the release first and prove it afterwards | Ruled out. It publishes what fails |
| D. Block only the cluster's network | `accept`'s own way | Weaker: it does not stop `seed load` or the toolbox from reaching out. Kept as the second layer |
| E. Keyless signing | Sigstore's own certificates and log | Ruled out. Checking a keyless signature needs Sigstore's services, which an air gap does not have. SAM's offline folder refuses it for the same reason |
| F. The fingerprint in the notes of the release | The cheapest place to put it | Ruled out. It travels with the files it is meant to vouch for |

### Open questions

Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Where is the fingerprint published? | On the project's site and in the installation guide, with the 16 digits printed in the guide | The address a person is told to compare with, and the one thing about trust that no test can check |
| 2 | Which runner first? | A runner of your own on the WSL Ubuntu that has the Docker M1 used, until M2 gives JDUB a runner of its own. The node containers run privileged, so the runner must allow that | Whether a hosted runner can make the proof. I have not checked that one can run k3s in containers, or drop its own outbound traffic |
| 3 | Is a Windows run part of a release? | Yes, by hand, before a release is called ready. The notes of the release say whether it was run | Whether a release can be published before that run |
| 4 | Where is the release published? | The forge the repository is on, GitHub first, because SAM's job speaks its release API. Gitea and GitLab come later | How much of SAM's code is taken over |
| 5 | What happens to a seed signed with an old key? | It still loads for a person who holds the old fingerprint. The new fingerprint is published before the first release it signs. There is no offline revocation, and the record lists that | Whether a revocation list is carried as a file |
| 6 | Do we sign the images as well as the list? | No. Only the checksum list is signed. The images keep the signatures of their projects where they have them, and the gate checks those | Whether an image carries our signature when it leaves the seed for the cluster's registry (decision 13, step 8) |

### Order of work

Each step ends with something you can run. None is done.

1. After the first commit, the job's skeleton on a runner: the seed build, the proof and the publishing, with no signing, to see the proof run on a real runner with the way out blocked and a draft made and published on a pass. The flags stay as they are.
2. The flags computed: `jdub release flags` writes the block from what exists (today only `pinned_by_digest`), the constants go, and the tests plant each failure.
3. The two checks for what is per-install, with planted values of each kind.
4. The key, the signature and `seed load`'s check of the fingerprint, with the fingerprint published. A seed signed by another key is refused, and a folder with no signature is refused without `--unsigned`.
5. The kit (M1b) and the gate (M8) arrive, steps 3 and 1 are switched on, and the other four flags become computable.
6. The first real release, followed from scratch by someone new. I cannot do this one, and the guides say so.

| Question | Answer |
| --- | --- |
| Recommended | One release job on a tag: judge the images with the shared gate, build the seed and the kit, work the flags out from the results, sign, prove the signed files with the network blocked, publish only on a pass. The fingerprint of the key is published apart from the release |
| Alternatives considered | Doing it by hand (A). Publishing and then testing (C). Blocking only the cluster's network (D). Keyless signing (E). The fingerprint in the release notes (F) |
| For | A release cannot be published that failed its own proof. The words the tools print follow the flags, and the flags follow the evidence. A replaced release and its key are told apart by something that did not travel with them. The release code is taken from SAM and not written twice |
| Against | It needs a runner that can run k3s containers privileged and can drop its outbound traffic, and I have not checked that a hosted one can. The Windows route is outside the job. The seed is probably larger than a release file may be, so it is cut into parts, and that is more to carry. Nothing in it can revoke a key offline. The job's first real run is still ahead, and so is the first run of the code it would take from SAM |
| Cost and resources | Run time: a gate over each image, a seed build (the images and k3s files are several GB, not measured), a second build for the comparison and a cluster for the proof, so more than an hour on one runner is likely and I have not timed any of it. Disk: the runner holds the images, the archive, the parts and a second copy for the comparison |
| Operations and upkeep | Each release is one run. The fingerprint page changes only when the key does. A new image in the lock needs no change to the job. A new flag is a row in the table above, a reader and a test |

**Not checked.** Nothing here has run. GitHub's limits of 2 GiB a file and 1,000 files a release are from its documentation, as read for SAM's job, and have not been tried on a real release. I did not check whether a hosted runner allows privileged containers and a rule that drops its outbound traffic, whether `docker save` is repeatable, how large the seed is, or how long any step takes. `jdub release flags`, the scan for what is per-install, `seed load`'s fingerprint check and the job's definition do not exist, and nothing in this record has been shown to an assessor.

## Decision 24: Throwaway clusters and test machines, besides container nodes

*Added on 16 Nov 2026 from four short asks that morning. First: "Make a note to investigate using kubevirt or something or some way to provision local testing VMs ... besides container deploys". Then how that would work when SAM runs in a container on a DSOP cluster, a customer uses it as an IDE and needs quick throwaway clusters, or the work deploys itself to dev. Then "are we or have we incorporated vcluster?" (we have not: neither vCluster nor KubeVirt is in either repository) and "i like the idea of vclusters if that allows a dev to simulate a quick throwaway without needing some extra permissions or root access and setting up additional nodes. Any reason not to incorporate that as JDUB's main source?". This is design only. Nothing in it is built or tried, and the pages I read are listed under Sources.*

*You answered its six questions on the afternoon of 16 Nov 2026, and your words are in "The questions and your answers" below. Five are decided and one is open: for the sixth, how virtual machines would be made, you said we need to think about it before we decide, so nothing is built or scheduled for it. The sections in between were changed to fit your answers, and "Not checked" says what is still only my pick or my reading.*

**Recommendation: keep the ways of making a throwaway cluster side by side and choose by what the test needs, and make the open-source virtual cluster, vCluster, the first choice for a person who wants a cluster of their own to test an app in before they promote it.** A virtual cluster is a Kubernetes control plane that runs as a pod in one namespace of an existing cluster, and the pods it starts are ordinary pods on that cluster's nodes. That is the shape of your ask: no extra nodes, no root on a machine, and removal by removing the namespace. Your answers fix its place. It is for people, in dev, as a way to try an app in a cluster that mirrors dev as well as it can and is small (answers 1 and 2). It is not for maintainers on a laptop, who keep the regular quick cluster of container nodes (answer 2), and it is not JDUB's main source of clusters, for the reasons below. A person or SAM may also choose a virtual machine, Windows or Linux, as the test target for an app that is not containerised (answer 5). I have not tried any of it, so the recommendation stands only if a trial passes, and your first answer sets its test: it must be the least invasive and the most cost-effective way to give a person a cluster, however many people use it.

### Which way for which test

| What the test needs | The way | Why |
| --- | --- | --- |
| Pods, a chart or a small app come up | A disposable namespace, which is what `jdub test run` already is in the design (decisions 10 and 11) | The cheapest way: no second control plane |
| A cluster of one's own: custom resource definitions, an operator, cluster-scoped objects, namespaces of one's own, another Kubernetes version | A virtual cluster inside a disposable namespace in dev, made to mirror dev (its Kubernetes version, its classes and its limits) and kept small (answer 1) | Its own API server, so the person is administrator inside it and nothing outside it. No extra nodes, and removing the namespace removes it. A maintainer on a laptop uses the regular quick cluster instead (answer 2) |
| What nodes do: an upgrade or rollback rehearsal, a drain, a node that fails, Falco's driver, Longhorn's disks, a network plugin enforcing network policies | Container nodes (CaiN, decision 3), or virtual machines | A virtual cluster has no nodes of its own in the open-source edition: its pods run on the host's |
| Code that must not share a kernel with anything, such as code a model wrote | A virtual machine | Its own kernel. vCluster's own page says shared nodes are not a security boundary for untrusted tenants with cluster or scheduler access or arbitrary workload execution |
| An app that is not containerised and runs on Linux: a package, a service, a configuration role | A Linux virtual machine, made cheaply for the test and removed after it (answer 5) | The app needs a machine, not a cluster. How the machine is made is open (answer 6) |
| An app that is not containerised and runs on Windows: an installer or a service | A Windows virtual machine, made the same way, from an image that the customer supplies and is licensed to use | As above. JDUB cannot ship a Windows image, and I have not checked what its licence allows in a test |
| JDUB's own clusters: the one on a laptop, and the DSOP, dev, staging and prod | Container nodes on a laptop, real machines at production level (decision 3) | A virtual cluster needs a cluster to run in |

**Who chooses (answer 5).** The person chooses, or SAM does for them. SAM looks at the app (its chart or manifests, its installer, its package), picks the cheapest row above that fits, says which one it picked and why, makes the target, runs the test, takes the target down and gives the result. The person can override the pick. In short: a chart or manifests with nothing of cluster scope go to a disposable namespace; an operator, custom resources, cluster-scoped objects or another Kubernetes version go to a virtual cluster; a package, a service or a configuration role goes to a Linux machine; a Windows installer or service goes to a Windows machine; and anything that depends on the node itself goes to container nodes or machines. That is a design, and it needs a test of its own: how often SAM picks the row that a person would, for apps of each kind, is not known.

### Why a virtual cluster is not the main source

1. **It needs a host cluster.** JDUB's first cluster on a laptop, and each of the four clusters at production level, cannot be virtual. A virtual cluster sits on top of what JDUB makes.
2. **It shares the host's nodes and kernel.** vCluster's design page (read on 16 Nov 2026) says that with shared nodes "tenants share the same kernel and worker nodes" and that shared nodes "aren't a security boundary for untrusted tenants with cluster or scheduler access or arbitrary workload execution". A namespace shares them too, so a virtual cluster is no worse than the disposable namespace of decision 10, and no better: what decision 16 says about commands a model wrote still applies. The stronger mode, private nodes, gives each tenant its own worker nodes. The vendor's comparison page lists it under its Free tier, which needs an account on the vendor's platform and outbound HTTPS to the vendor for a licence, so it breaks the rules that JDUB asks for nothing first and works air-gapped. Its private-nodes page says the platform connection is needed for the VPN and for automatic provisioning and does not say whether nodes that are joined by hand need it. I treat private nodes as outside the open-source edition until a trial or the licence text says otherwise.
3. **What is outside the open-source edition.** The same comparison page lists embedded etcd, custom-resource syncing, sync patches and the host-path mapper under Free, and sleep mode, external databases, single sign-on, audit logging, FIPS builds and air-gapped deployments under the paid tiers. The open-source edition is Apache-2.0 and needs no licence and no connection to the platform. The page on air-gapped installs mirrors the images and the chart into a private registry (a list of images and two scripts in the release, and a registry setting in the values), but its guide installs vCluster together with the vendor's platform, which must be deployed in the same air-gapped environment, and needs an access key from it. It says: "A standalone air-gapped vCluster does not support any enterprise capabilities." I read that as: without the platform it runs with no paid feature, which is what the open-source edition is, and the comparison page's line about air-gapped deployments under the paid tiers then covers the platform's own part. The trial checks it, and uses the open-source image (the comparison page names `ghcr.io/loft-sh/vcluster-oss` and says it has the paid features compiled out). So JDUB would write its own timer to remove old ones (there is no sleep mode), would have to settle its own audit (the host's audit log sees what reaches the host, such as the synced pods, and I have not checked more), and does not know yet whether Keycloak sign-in reaches a virtual cluster's own API server.
4. **"No extra permissions" is not automatic.** What the chart makes in the namespace is a StatefulSet for the control plane, a service account and RBAC objects (a Role, and a ClusterRole when its settings need one; the docs say it decides that by itself). Under decision 21 a tenant's `developers` get `edit` in its namespaces, and `edit` cannot write Roles or RoleBindings; `admin` can. So the install would be allowed for `admin` of a namespace and refused for `edit`, unless a maintainer makes the service account and its role in advance, which the docs describe, with the chart's own role switched off. The seeds of decision 21 apply to its pods as well: Pod Security Admission, the quota, the limit range and the default-deny network policies. The control plane and its DNS pod must pass them, and need network rules between themselves and the host's API server. This is a reading of the docs and of decision 21, and only a trial shows it.
5. **It is no test of nodes.** The table above says which work needs real nodes or virtual machines, and a rehearsal of JDUB's own upgrade is the first of them.
6. **It adds an API server to keep patched.** Its control-plane image, the Kubernetes images it starts (it can run a Kubernetes version other than the host's, set in its values) and its DNS image join the seed and pass the gate of decision 13 like any other. Memory and start-up time are not measured.
7. **It costs a control plane for each person.** A disposable namespace has no second control plane, and a virtual cluster has one API server and one DNS pod each, so with twenty people it is twenty of each against twenty namespaces. Your first answer asks that it be the most cost-effective way however many people use it. I read that as the cheapest way to give each person a cluster, not the cheapest way to test an app that needs no cluster, which stays the disposable namespace. Only a measurement shows where the lines cross, so the trial measures it (trial question 9).

### When SAM is the IDE in the DSOP

At production level SAM runs as a workspace in the DSOP, in the person's own `ws-<hash>` namespace, with no cluster rights, and a test never runs in the DSOP, so a broken or hostile app cannot touch the factory (decision 16). A throwaway cluster is therefore made in dev and never in the DSOP, and never in the person's workspace namespace, which is in the DSOP. It works the way `jdub test run` already does: the DSOP pushes the build to dev, dev's own ops host makes a disposable `test-<hash>` namespace, with a virtual cluster in it where the test asks for one, and runs the test. A pipeline job with a service account that a maintainer made does the installing, so no customer needs `admin` of a namespace in dev for it.

Your fourth answer changes what I wrote before, which was that SAM would get only the result back. It says two things:

- **A person who sets one up has full access to their own cluster.** The person is administrator inside their virtual cluster and nowhere else: its API server sees only its own objects, and the host's policy and the quota of its namespace still bound what its pods can do. To work in it by hand, the person's SAM in the DSOP needs a kubeconfig for it and a way to reach its API from the DSOP. That is an opening between two segments, and the segments file of decision 2 would have to list it: the API of that one virtual cluster, with the person's own sign-in, and nothing else in dev. How it is made (a route through dev's ingress, a port that the pipeline forwards, something else) is not chosen, and whether sign-in works with a virtual cluster's API server at all is trial question 7. Because it is a new kind of opening, from a person's workspace to a cluster's API, I would list it on its own.
- **When SAM does it, it works in the background and fixes until it works.** SAM asks for the cluster, runs the test, reads the state, events and logs of the pods, changes the app and tries again without being asked each time, with a kubeconfig that reaches that virtual cluster and nothing else in dev. My addition, which you can change: the loop stops when the cluster's lifetime backstop or SAM's existing step limit is reached, and then SAM gives a report of what it tried and what failed, so that it cannot go on at a cost for ever. When it works, or stops, SAM takes the cluster down and keeps the result.

The other half of your ask, "it auto deploys to dev", is the pipeline's ordinary deployment to dev (decisions 6 and 10) and needs no throwaway cluster. On a laptop, SAM's own verify loop makes a k3d cluster today and needs the Docker socket; with JDUB present it would call `jdub test run` instead. A virtual cluster on a laptop is not planned: a maintainer, or a person on a laptop, keeps the regular quick cluster (answer 2).

### Virtual machines: KubeVirt, and a way to make local ones

Your fifth answer wants a way to test traditional virtual machines, Windows or Linux, at low cost, because not every app has been containerised: the person picks a machine or a local cluster for the app they are building, or SAM picks the best one from the app, tests, takes it down and gives the result. That is the aim, and it is decided. How machines are made, and whether they also run as part of dev, staging and later production, is your sixth question, which is open. What follows is what I know about the ways, so that the decision has something to rest on.

- **Low cost.** My idea, not researched: a master image for each kind (one Linux, one Windows), and each throwaway machine made as a linked clone of it. A linked clone shares the master's disk and keeps only what changes, so it is small and quick to make, and it is removed after the test. As far as I know hypervisors in general can do this, and the DoD guidebook's activity named below has it in its name. I have not read how any one of them does it, how much disk and time a clone takes, or how it would run on dev's real machines. Windows is the harder half: the image has to be one that the customer supplies and is licensed to use, JDUB cannot ship one, and I have not checked what a Windows licence allows in a test.
- **KubeVirt** runs virtual machines as Kubernetes objects on a cluster whose nodes can host them. Its install page (read on 16 Nov 2026) recommends hardware virtualisation on the nodes, has a setting for software emulation where there is none, and runs a privileged agent on each node, with a note about AppArmor. It says nothing I could find about nested virtualisation, which a laptop under WSL 2 or a virtual machine would need. A privileged agent sits badly with the seeds and with "no root", so it would be an app that a maintainer switches on, off by default, and in dev only at first. What it would give is nodes with their own kernel, for a test cluster made of virtual machines and for code that must not share a kernel. Not looked up: how its images reach a cluster with no network, its memory for each machine, and whether it passes the gate. It is also the way your sixth answer names for running a machine inside a cluster, in dev, staging and later production.
- **A way to make local virtual machines.** Decision 3 lists Multipass, Lima, WSL 2 and Hyper-V as local targets that JDUB reaches through `nodes-ssh`: you supply the machines and JDUB provisions none. The alternative is an adapter that makes them, so that `jdub up` can make a cluster of virtual machines the way it makes one of containers. Which hypervisor on which operating system, and what the person would have to install, is not researched beyond decision 3's list, and I have not looked at how it sits with the host kit of decision 18, which brings its own small Linux on Windows. VirtualBox is not on decision 3's list. Your Windows laptop has a `VirtualBox VMs` folder in its home folder (I saw that folder's name and no more), so it is probably installed there and is a hypervisor you already have; as far as I know it has a command-line tool, VBoxManage, that a program could drive. I have not looked at it, at how it lives next to Hyper-V and WSL 2 on one machine, or at what an adapter for it would cost.
- **One activity in JDUB's list of the DoD guidebook's activities has virtual machines in its name**, "Deploy: Create linked clone of VM master image", and no app is put against it. I read its name and nothing about it, so it tells me only that the guidebook names it.

**What would help you decide number 6.** I have changed nothing for it. Your first thoughts are in the table below: not necessary at the moment; a maintainer's machine for an app that is not containerised is a different project, or the app should be containerised, or the customer encouraged to do it; unless KubeVirt or something like it runs machines reliably in dev, staging and later production, when keeping it all easy to maintain, even as a machine in a cluster, would be useful; and you have seen cases where no containerised version exists. The things I would look at, none done:

- Whether KubeVirt runs machines reliably enough for dev, staging and later production. That needs a trial on real machines (milestone M7), and I do not know whether it works inside a virtual machine, which its install page does not mention.
- What a machine would be in the release process. The release gate of decision 13 is written for images; a machine's disk image would need its own scan, its own signature and its own place in the seed, and I have not designed any of them.
- Whether JDUB takes in apps that are not containerised at all, or stays containers-only for what it runs and uses machines only for tests. That is the question under your point about a different project.
- What a machine that stays up in an environment costs, against one that lives for a test.

### The trial

A trial turns the recommendation into a fact. It runs on your M1 cluster, so it needs your PC, because I cannot run a cluster here. It starts from the seed's registry with the network off, in a namespace seeded as decision 21 describes (made by hand until M3b exists), and it has to answer these:

1. The chart and the images of the open-source edition (the release's own list of images, `images.txt`, and its two scripts) are pushed to the registry on the ops host, the values point at that registry, and nothing is pulled from outside. The install works from there with no platform and no access key.
2. As a person with `admin` in the namespace the install works or fails with a message that names what is missing; as a person with `edit` it is refused; with a service account that a maintainer made in advance it works. The objects the chart makes are written down, with their verbs.
3. The seeds do not stop it: the control plane and its DNS pod pass Pod Security Admission and the quota and limit range, and the network policies, with the rules that are needed written down.
4. A pod inside the virtual cluster that asks for something the host's policy refuses (privileged, a host path) is refused, although the person is administrator inside. The quota of the host's namespace bounds what the virtual cluster can start.
5. Memory of an idle virtual cluster, and with one chart installed, and the time from the install command to a ready API, in seconds. A vendor case study I read earlier claimed about a minute; I did not keep the page and have not checked it.
6. Deleting the namespace leaves nothing behind in the host: the cluster-wide objects are listed before and after.
7. Whether a token from Keycloak is accepted by the virtual cluster's API server, or only the kubeconfig that it generates for itself works, and what the host's audit log shows of what happens inside.
8. Mirror dev, but small (answer 1). The virtual cluster is made with dev's Kubernetes version, dev's ingress and storage classes and dev's custom resource definitions and operators, within the quota and policies of its namespace, and an app that works in dev works in it and one that fails in dev fails in it. As far as I know the open-source edition can take the ingress and storage classes from the host; I have not checked that, and its comparison page puts custom-resource syncing and sync patches outside it, so what can be mirrored by syncing and what has to be installed inside the virtual cluster is written down. The smallest size that still runs the app is measured.
9. Cost against the number of people (answer 1). The memory and processor of 1, 5 and 20 idle virtual clusters (the counts are my choice, and the cluster may take fewer), against 1, 5 and 20 clusters of container nodes, which is the other way to give each person a cluster, and against 1, 5 and 20 disposable namespaces, which is enough for an app that needs no cluster of its own. "The most cost-effective however many people use it" then becomes a measurement.
10. The person's way in (answer 4). A person in the DSOP reaches the API of their own virtual cluster in dev with their own sign-in, has full rights inside it, and cannot reach anything else in dev through it. The route that does this, and the line it adds to the segments file, are written down.

The result is one of three: adopt, adopt with limits that are written down, or drop.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. Container nodes only | What exists today (CaiN) | Fine on a laptop and for the builder, and it stays the regular quick cluster that a maintainer uses on a laptop (answer 2). A throwaway cluster costs whole node containers, and a person at production level has only a namespace |
| B. Disposable namespaces only | `jdub test run` as designed | Enough for most app tests. No cluster-scoped objects, and no custom resources of one's own |
| C. A virtual cluster, open-source edition, as the first choice for a person who wants a cluster of their own to test an app in | The recommendation, after the trial | Decided as the direction, for people in dev (answers 1 and 2). It fits your ask: no extra nodes, no root on a machine, removal by removing the namespace. The cost is one control plane for each cluster, which grows with the number of people (trial question 9), and the limits above |
| D. A virtual cluster as the main source of all clusters | One tool for everything | Ruled out. It needs a host, it shares the kernel, and its stronger mode needs the vendor's platform |
| E. Virtual machines with KubeVirt | VMs as Kubernetes objects | Open with F (answer 6). It is the way I know to run machines inside a cluster, in dev, staging and later production, if it proves reliable, and a trial needs real machines. My first default was off by default, in dev only, switched on by a maintainer; your sixth answer asks about staging and later production too |
| F. An adapter that makes local virtual machines | `jdub up` making a cluster of VMs | Open (answer 6). You said it is not necessary at the moment. Today `nodes-ssh` reaches VMs that you make |
| G. kind or k3d inside a pod | A cluster of containers inside a pod of the cluster | Ruled out. As far as I know it needs a container engine and privileged containers in the pod, which the seeds refuse; I have not tried it |
| H. A throwaway machine, Windows or Linux, as a test target chosen by the kind of app | A linked clone of a master image, made for the test and removed after it | Decided as the aim (answer 5). How machines are made is E or F, which is open, so nothing is scheduled |

### The questions and your answers

You answered on the afternoon of 16 Nov 2026. The first three columns are what I asked and my default. The fourth is what I took from your answer, so that you can correct my reading, and your own words follow the table. Decided means the direction is fixed, not that anything is built.

| # | Question | My default | What I took from your answer | Status |
| --- | --- | --- | --- | --- |
| 1 | Is a virtual cluster JDUB's first choice for a cluster of one's own inside a cluster? | Yes, once the trial passes. Plain app tests stay on a disposable namespace | Yes, as long as it is the least invasive and the most cost-effective way, however many people use it, to give a person a cluster to test an app in. It should mirror dev as well as it can and stay light, so that it shows the app can run | Decided. The trial has to show the cost (trial questions 8 and 9) |
| 2 | Who may make one? | A pipeline job through `jdub test run`, with a service account that a maintainer made. A person with `admin` of their own namespace on a laptop or in dev may make one by hand. `edit` cannot | It is for people: a way to make ephemeral clusters that mimic the real ones before an app is promoted. A maintainer gains nothing from one on a laptop, and the regular quick cluster is enough there | Decided. A virtual cluster on a laptop is dropped |
| 3 | How long does one live? | A limit that a maintainer sets, enforced by JDUB's own timer removing the namespace; the vendor's sleep mode is a paid feature. I had no figure | You left the figure to me: the best that fits standards and lowers costs. The standards give no number, so my pick comes from the 72 hours that DoD STIG checks use for temporary accounts, and from cost: 8 hours from creation for one that a person makes, which they can extend 8 hours at a time up to a cap that a maintainer sets (72 hours to start with), and a backstop of 2 hours for one that SAM makes for a run, which SAM removes when the run ends | Decided as a setting. The figures are my pick and are not tested |
| 4 | Does SAM in the DSOP get a way into the cluster, or only the result? | The result only | A person who logs into SAM in the DSOP and sets one up has full access to their own cluster. When SAM does it, it does it in the background, checks the result, and iterates and fixes automatically until it works | Decided. The opening needs trial question 10 and a line in the segments file |
| 5 | KubeVirt? | After the virtual cluster. Off by default, dev only, switched on by a maintainer | A way to test traditional virtual machines at low cost, Windows or Linux, is useful, because not every app has been containerised. Depending on the app, the person picks a machine or a local cluster, or SAM picks the best option from the app, tests, and takes it down with the result | Decided as the aim. How machines are made is number 6 |
| 6 | An adapter that makes local virtual machines? | Not yet. Keep `nodes-ssh` with machines that you make | Not necessary at the moment. A maintainer's machine for an app that is not containerised would be a different project (infrastructure as code), or the app should be containerised, or the customer encouraged to do it. Unless KubeVirt or something like it is good enough to run machines reliably in dev, staging and later production: then keeping it all easy to maintain, even as a machine in a cluster, would be useful, and you have seen cases where no containerised version exists. In your next message you said: we need to think about it before we decide | **Open.** Nothing is built or scheduled. The trial question stays |

Your words, with the spelling and punctuation tidied and no word changed:

1. "As long as that is the least invasive most cost effective no matter how many users gives the user a cluster to test their app. The vcluster should mirror to the best of the ability the dev cluster but light weight for making sure it can run successfully."
2. "I'm not sure a maintainer would benefit from if this is on the host or laptop from a vcluster. I think this is a good way to provide people a way to create ephemeral clusters that mimic the real world ones before promoting it. A reg quick cluster for maintainers on their laptop is sufficient."
3. "pick best that would fit standards and lowering costs"
4. "If a user logging into SAM on dsop sets up a vcluster they should have full access to their own cluster. When SAM AI does it it should do it in background, check the result and then iterate and make fixes automatically until it works."
5. "I think it may be useful to have a way to test traditional vms at low cost, windows or linux, especially since not all apps have been containerized. So depending on the app they are building they can choose to spin up a vm or local cluster while SAM AI picks the best option based on the app to test and then tears down with result."
6. "I don't think this is necessary at the moment. If a maintainer sets up a VM in the environment for an app and it is not containerized that would be a different project, IAC, or they should containerize it or encourage the customer to do it. Unless kubevirt or something is good enough to spin up VMs for use successfully and reliably for from in dev, staging, and eventually prod. It would be useful to keep it all easily maintainable even if it's a VM in cluster. But I have seen usecases where the containerized version isn't available." And in the next message: "as far as number 6 goes for decision 24 we need to think about it before we decide".

**The lifetimes (number 3 above), and why they are my pick.** NIST SP 800-53 has no figure to copy. AC-2(2) removes or disables temporary accounts after a time period, AC-12 ends a session after conditions that the organisation sets, and SC-10 ends a network connection at the end of a session or after a period of inactivity; each leaves the value to the organisation. What I found is on the DoD side: Tenable's page for AC-2(2) lists STIG checks that say temporary accounts are removed or disabled after 72 hours or sooner, for AIX and macOS (I did not open the STIGs, and none is about Kubernetes). So I start the cap at 72 hours, and a maintainer can set another. Inside the cap I picked by cost. Eight hours is a working day: long enough that a person is not cut off in the middle of work, and short enough that a forgotten cluster costs one day and not three. The person can extend it 8 hours at a time up to the cap. Two hours is the backstop for a cluster that SAM makes, because SAM removes it as soon as its run ends. All three are settings and not code, and none has been tried. Whether a person's access to a throwaway cluster counts as a temporary account under these controls is a question for an assessor, and I have not asked one.

### Order of work

Each step ends with something you can run. None is done.

1. The trial above, with trial questions 8 to 10 added, on your M1 cluster.
2. If it passes: pin the chart and the images by digest, add them to the seed as an optional app that is off by default, pass the gate (M8), and add a kind of test to `jdub test run` that asks for a virtual cluster, made the way dev is (M9). The fetch happens on the builder, in `seed build`, and never when a cluster runs.
3. JDUB's own timer, with the lifetimes of number 3 above as settings, and the audit.
4. The person's way in from the DSOP, listed in the segments file and tested (answer 4).
5. SAM's side, which is in SAM's own roadmap: the chooser that picks the target from the app, and the background loop with a kubeconfig that reaches one virtual cluster only (answers 4 and 5).
6. Not scheduled until you decide number 6: low-cost test machines, a trial of KubeVirt on dev's real machines (M7), and a decision on an adapter for local virtual machines.

| Question | Answer |
| --- | --- |
| Recommended | Keep disposable namespaces, container nodes and virtual machines, and add the open-source virtual cluster as the first choice for a person who wants a cluster of their own to test an app in before promoting it, after a trial. It lives in dev, never in the DSOP, and a maintainer on a laptop keeps the regular quick cluster. A throwaway machine, Windows or Linux, is wanted as a test target, chosen by the kind of app |
| Your answers | Five are decided (1 to 5). The sixth, how machines are made and whether they run in dev, staging and later production, is open: you said we need to think about it before we decide, and nothing is built or scheduled for it |
| Alternatives considered | Container nodes only (A). Disposable namespaces only (B). A virtual cluster as the main source (D). KubeVirt (E). An adapter for local virtual machines (F). kind or k3d inside a pod (G). A throwaway machine as a test target (H) |
| For | A person gets a cluster of their own with no extra nodes and no root on a machine, and full access inside it. SAM can make one, test, fix and remove it in the background. It goes away with its namespace, and the host's policy and quota still bound it. It is Apache-2.0 in its open-source edition and has a documented install from a private registry |
| Against | It needs a host cluster, shares the host's kernel and cannot test nodes. Its stronger mode and several features need the vendor's platform, which needs an account and a connection. It adds images and an API server to patch, and a control plane for each person. The way in from the DSOP is a new kind of opening. Whether a person with an ordinary role may install it under our policies is not known |
| Cost and resources | One control plane and one DNS pod for each virtual cluster, so the cost grows with the number of people, and the trial measures that (trial question 9). Lifetimes, my pick: 8 hours for one that a person makes, extendable up to a cap of 72, and a 2-hour backstop for one that SAM makes. I have no figure for memory or time, and I have not guessed one |
| Operations and upkeep | Its chart and images are pinned and go through the gate on each release. JDUB's own timer removes the ones that expire. Its versions follow the vendor's releases; the latest stable one I saw was v0.37.6, published on 30 Oct 2026 |

**Not checked.** What I say about vCluster comes from its documentation pages and from GitHub's release data, read on 16 Nov 2026 through a page-reading tool that summarises, so a clause may have been dropped; nothing was run. I did not read the notes of v0.37.6. The air-gapped guide installs vCluster together with the vendor's platform, and I found no page that installs the open-source edition from a private registry with no platform: that this works is my reading (the comparison page says "OSS requires no license and no Platform connectivity"), and the trial has to show it. The page on its RBAC settings does not list the least permission an installer needs, and its design page does not say what the host must allow. I did not check whether its control plane runs as non-root under the restricted level of Pod Security Admission, which images it needs in full (the air-gapped page names a list in its release, `images.txt`, which GitHub's release data shows is there, and I did not open it), whether it works with default-deny network policies or with Kyverno, whether Keycloak sign-in can be set on its API server in the open-source edition, or what the host's audit log shows. Its docs also describe running a virtual cluster in Docker containers on one Docker host (called vind) and as a program on a machine or VM; I did not read those pages. KubeVirt is from its install page only, and VirtualBox from the name of one folder on your laptop. Nothing here has been shown to an assessor. **Added with your answers on 16 Nov 2026.** The lifetime figures (8 hours, 72 hours and 2 hours) are my pick, from cost and a working day. The text of the standard gives no value, and 72 hours is the figure that DoD STIG checks for temporary accounts use, as Tenable's page lists them for AIX and macOS; I did not open the STIGs, none of them is about Kubernetes, and I have not asked an assessor whether a person's access to a throwaway cluster counts as a temporary account. For the three controls I read Tenable's pages and UpGuard's, which quote or summarise the control, and not NIST's own publication, and UpGuard's page does not quote SC-10's text. That a virtual cluster can take dev's ingress and storage classes, and what has to be installed inside it instead of synced, is my general reading and unchecked; its comparison page puts custom-resource syncing and sync patches outside the open-source edition. Linked clones as the low-cost way to make machines is my own idea and I read no page for it, and what a Windows licence allows in a test is not checked. The step limit and the report in SAM's background loop are my addition, not your words, and the chooser's picks have not been compared with what people would pick. Nothing in your answers has been built or tried.

## Decision 25: Git access: maintainers in Gitea, customers in GitLab, and a sign-in that is already made

*Added on 16 Nov 2026 from your messages that evening. You decided two things in them: Gitea is for the maintainers of an environment only, and a customer's Git account is a seeded GitLab account, made when the customer's user is made. The rest is my recommendation, and its questions are open. I tried Gitea 1.27.3 for it in a throwaway on loopback (see [the trial note](GITEA_TRIAL.md)). Nothing of JDUB's is built for it, GitLab was never run, and the sign-in provider in the trial was a stand-in of mine and not Keycloak.*

*Amended by decision 26 on 17 Nov 2026: the DSOP's maintainers are called deployers, question 5 below is the default of question 2 in decision 26, and what a customer's owner gets in GitLab is question 6 of decision 26. Where this decision and decision 26 differ, decision 26 wins.*

*Amended by decision 27 on 18 Nov 2026: the maintainers' Gitea runs in the management cluster and not in the DSOP, and `jdub up` makes that cluster first, on a laptop too. The Gitea that a person works in is that cluster's, one for each DSOP and shared by its environments, as the DSOP's was. Where this decision and decision 27 differ, decision 27 wins.*

**Recommendation: make each maintainer's Gitea account, its teams and a Git credential before the person first signs in, and make each customer's GitLab account and group the same way when their user is made, all from the access file of decision 21. A maintainer's account is made by `jdub access apply` and is bound to their Keycloak identity, so that their first sign-in lands on it. Their credential is a token that `jdub access seed` makes. A maintainer runs `seed` at a terminal on the ops host, and on a laptop `jdub up` runs it for the one person. The token goes into one small folder, `~/.jdub/git/`, which plain `git` reads through a helper from JDUB's kit and which SAM reads, read-only, so that a person who opens SAM is already signed in to the Gitea they work in (the management cluster's, decision 27). A customer has no Gitea account at all: their pipelines run on GitLab, from an account that is made with their user. It adds `jdub access seed` to milestone M3b and the laptop's account to M2.**

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Maybe this has to have add an account so you can add the proper endpoint for the offline Gitea or if the environment already had a GitLab or something set up. Offline it won't be able to connect to regular GitHub or GitLab for instance." (This one was about SAM's sign-in screen.)
2. "All new users that are maintainers on bastion or laptop should git access and be seeded already logged into Gitea for local and other deployments and projects."
3. "So if I sign into SAM I should have a user account already created to Gitea and the deployment pipeline groups."
4. "Or however that should work best."
5. "That's where JDUB's preloaded code and deployment pipelines will live in Gitea."
6. "Even when a local cluster is deployed it will use the pipeline in Gitea so there is parity between local dev and prod dev. Should we make that the standard even for vcluster devs in dev cluster with users they just don't get access to the JDUB code used to deploy the environment?"
7. "I lied. Gitea is for the maintainers of the environment only. Customers will still have pipelines when they run a throwaway, but that will be a seeded GitLab account at user creation for the customer."

**What I read into it.**

1. A maintainer, on a laptop or on a bastion, gets a Gitea account, the teams that give them their environment's rights and a Git credential, all made before they first sign in. SAM, when they open it, already has that credential, so the sign-in is already done.
2. Gitea holds JDUB's own code, the configuration repository and the platform's deployment pipelines, for the maintainers of an environment and for nobody else.
3. A customer's pipelines, including a throwaway run, are on GitLab, from an account and a group that exist from the moment their user does.
4. The same pipeline path serves a laptop, dev, staging and prod. That is the amendment of decision 8, and it is a question to you.
5. Offline, the address of the forge is the environment's own. SAM cannot assume github.com, so its sign-in takes an address that the person types or that the environment provides.

### What I tried

The newest stable release that I could find on 16 Nov 2026 was Gitea 1.27.3. I found it by trying GitHub's release downloads, because the release list itself was not reachable from here. I downloaded its Linux binary, and its SHA-256 matched the one published beside it, which says the download is whole and not who made it. I also downloaded the signature file and did not check it. I ran it as an unprivileged user on 127.0.0.1 only, with SQLite, and deleted it afterwards. The sign-in provider was a small program of mine that stands in for Keycloak: a discovery document, a login redirect, a token signed with RS256 and a key list. So what is tried is Gitea's side with the claims that I made up, and not Keycloak's. Gitea's own words, one line for each thing, are in [the trial note](GITEA_TRIAL.md). What mattered:

| I did | Gitea 1.27.3 did |
| --- | --- |
| Made a local account with the person's name and email, then signed that person in through the OIDC source for the first time | Showed its "Link Account" page and left the account unchanged. An account made beforehand is not enough |
| Made the account with its login name set to the identity's `sub` claim and its source set to the OIDC source (`login_name` and `source_id` in the administrator API), then signed in for the first time | Landed on that same account (the same id), with no page between. The group claim put the person into the team that the group-to-team map names, and an SSH key carried in a claim was added to the account |
| Signed in with an identity that has no account, with registration switched off | The "Link Account" page again, which says that registration is disabled. No account was made |
| Named an administrators' group in the claim | `is_admin` became true at the first sign-in, and false again at the next sign-in without the claim |
| Took a group out of the claim, with team removal on | The person left that team at the next sign-in, a team they had been added to by hand included. A team that the map does not name was left alone |
| Made a token for an account with no password, with `gitea admin user generate-access-token --raw` | It printed the token and nothing else. The token worked for the API and for `git` over HTTP |
| Pushed with a token that has only `read:repository`; and pushed with a good token to a repository where the person's team has read only | The first: HTTP 403 with "remote: Forbidden". The second got past sign-in and was stopped by the hook: "User permission denied for writing." and "pre-receive hook declined" |
| Used a wrong token, or one that an administrator had deleted | HTTP 401: "remote: Failed to authenticate user", and from git "Authentication failed" |
| Set `prohibit_login` on an account, then used its token and its sign-in | The API said 403, "This account is prohibited from signing in, please contact your site administrator." Git said "...info/refs not valid: could not determine hash algorithm; is this a git repository?", which hides the cause. The sign-in ended on a page titled "Sign-In Prohibited" |
| Deleted a person's token as the administrator, and read the API's description of a token | 204, and the token was refused at once. A token is made from a name and scopes and has no expiry. An administrator can list a person's tokens |
| Made teams with their rights per unit, listed repositories for them, and put one person in several | The rights came from the teams for the repositories each team lists. A person in two teams has both. A private repository that none of their teams lists is "Repository not found" |
| Protected a branch so that only one team may push to it, and protected tags with an allow-list of one team | A person with write on the repository but outside the team: "Not allowed to push to protected branch" and "Tag ... is protected". A member of the team pushed |
| Added an SSH public key to a person as the administrator | 201 |

**What that gives the design.**

- The account has to be made with the identity's `sub` as its login name and the source's id. With Keycloak, `sub` is the id that Keycloak gives the person (as I know it, not tried), so `apply` makes the person in Keycloak first and the Gitea account second, from the id that came back. If a person is made again in Keycloak with a new id, the pairing breaks and they see the "Link Account" page.
- A person who is not in the access file cannot make an account by signing in, as long as registration is off.
- With the group claim on, Keycloak's groups keep a person's teams and administrator flag in line on every sign-in, against a hand edit too. So the access file's groups are the one source for the mapped teams.
- Gitea tokens never expire. The end date that decision 21's table promises "where the app can set one" does not exist in Gitea, and JDUB has to give it by audit and rotation.
- "May read, may not push" has two different refusals (a token's scope and a team's rights), a disabled account has a third whose words mislead, and a bad token has a fourth. SAM has to tell them apart: a rights refusal is not a bad token, and it is not fixed by signing in again.
- An administrator revokes a token with one call that takes effect at once, and disabling the account ends the token and the sign-in together.

### The design

**Two forges, two kinds of person.**

| | A maintainer of an environment (a laptop's one person included) | A customer |
| --- | --- | --- |
| Forge | Gitea. At production level it is the one in the DSOP | GitLab in the DSOP, as a PaaS app |
| What it holds for them | JDUB's code (read-only), the configuration repository with its `live/` folders, and the platform's pipelines | Their own group and projects, and their pipelines, a throwaway run included |
| Account made by | `jdub access apply`, from the access file | The same command, in its GitLab half |
| Made when | When the person is added, before they first sign in | When the customer's user is made |
| Git credential | An SSH key where they have one, otherwise a token that `jdub access seed` makes | A token made the same way. GitLab's tokens carry an end date, as I know it, and I did not read that page |
| Their pipelines run on | The platform runner on the ops host | A tenant runner, low-trust, in the DSOP |

On a laptop there is one person, who is a maintainer, and no customer, so there is no GitLab: their own apps use Gitea. A DSOP runs GitLab when the access file names a tenant (question 3).

**What is in Gitea and who can do what.** One organisation, `jdub` (the names are mine and are not fixed), with two repositories that the seed makes:

- `jdub` holds JDUB's own code and the definition of its pipelines. It changes only when a newer JDUB is installed, so a maintainer gets read and nobody writes by hand.
- `config` is the configuration repository of decision 11, with a folder under `live/` for each cluster, and the platform's pipelines for each environment. Decision 8's table says what triggers them for each profile: a merge to `main`, a merge to `staging` and a `release/` tag.

For each environment E (dev, staging, prod, and the DSOP) there are teams, made from the access file:

| Team | Who | Rights |
| --- | --- | --- |
| `E-maintainers` | Every maintainer of E | Write on `config`, so they propose and can re-run E's platform pipeline. Read on `jdub`. The branch that triggers E's pipeline is protected so that only the team the rule names may push to it |
| `E-approvers` | Only those whom the access file names as approvers, with one optional key that I add to it, `approves: [staging]`. Nobody is an approver by default | May create E's approval tags, through a protected-tag rule that allows this team and no other. It is a second lock: the `gate` job still checks the tag's signature (decision 8) |
| Site administrators | The DSOP's maintainers | Everything in Gitea, through the administrators' group claim, which I tried |

I tried rights per team and repository, a branch that one team alone may push to, and tags that one team alone may create. I did not try restricting merges to a team, or protecting a path inside a branch, so the rights stay at the repository, the branch and the tag.

**How a maintainer's account is made before they sign in.**

1. `jdub access add NAME` writes the person into the environment's access file, as a person of `kind: maintainer`. Two optional keys are mine and are new: `approves: [staging]` and `ssh-keys: [...]`. The change is reviewed, as in decision 21. A person who maintains two environments is in two files, and each `apply` adds the teams of its own environment.
2. `jdub access apply`, the app half of the reconciler that runs as a job in the DSOP's runner, makes the person in Keycloak and reads their id back. It makes the Gitea account with that id as its login name and Keycloak's source as its source, makes the teams that are missing, and adds the person to them. Any SSH key listed in the file is added to the account.
3. `jdub access invite NAME` sets the one-time Keycloak password, as decision 21 says, and `jdub access seed NAME` makes the Git token and writes the folder below. Both run at a terminal.
4. The person signs in. The account is theirs, their teams are filled from their groups, and nothing is asked of them.

**The Git credential.**

| Kind | How it is made | End |
| --- | --- | --- |
| An SSH key | The public key is in the access file and is added by `apply`, or it comes from a claim (the source has a setting for the claim's name, and I tried one key). The private key never leaves the person | The person removes it, or `revoke` disables the account |
| A seeded token | `jdub access seed NAME`: a maintainer runs it at a terminal on the ops host, like `invite`. It makes the token with Gitea's own command inside Gitea's container, writes the folder for the person with the right owner and mode, prints no token and writes an audit record (who, for whom, which host, which scopes, never the token) | Gitea has no end date, so JDUB records when it made each token, `jdub access audit` lists any older than `ACCESS_TOKEN_MAX_AGE_DAYS` (my pick, 90 days, a setting), and `seed --rotate NAME` makes a new one, writes it and deletes the old one through the API |
| A token the person makes themselves | In Gitea's page, and pasted into a tool | The person. JDUB does not see it |

I tried the scopes `write:repository`, `read:organization` and `read:user` for a maintainer. A scope for the package registry is not tried. Revoking a person is `jdub access revoke`, which disables the Gitea account, ending the token and the sign-in together, and deletes their tokens. Both calls were tried.

Two later options I have not designed further: a broker on the ops host that makes a token on request, which is a new service that holds an administrator's credential, and short-lived OAuth2 tokens, which need a browser.

**The folder that `git` and SAM both read.** It is JDUB's and is not specific to SAM, so anything that reads it needs no code from SAM.

| Part | What it is |
| --- | --- |
| `~/.jdub/git/` | The folder, mode 0700, in the home of the person it is for |
| `accounts.json` | Schema `jdub.dev/git-sign-ins/v1`. For each account: the forge's address, its kind (`gitea` or `gitlab`), the user name, the name of the token file, an optional certificate file, the instance record's name, the teams and scopes (for information), when it was made, who made it, and the name and email that commits use. No token is in it |
| `HOST.token` | The token and a newline, mode 0600 |
| `HOST.ca.pem` | The certificate that signs that forge's certificate, from JDUB's own CA, where the forge has one |
| `git-credential-jdub` | A small helper in the kit that answers git's `get` for a host that `accounts.json` lists and refuses `store` and `erase`. `seed` adds one `credential.<address>.helper` line for the host to the person's git configuration, and `jdub access unseed` removes it |

SAM reads the same folder and never writes to it. Its container has its own home, so its wrapper mounts the folder read-only, and a helper of its own, reading the container's paths, answers `get`. SAM shows such an account as "provided by this environment". A sign-in that the person made themselves in SAM takes precedence over it. When a provided token is refused, SAM says "ask a maintainer", and does not ask the person for a password that they do not have. This is SAM's own work, in its own plan, and is designed there for its next update. Where SAM finds the folder when JDUB runs in its own distribution on Windows is not decided.

**The laptop.** One person, and Keycloak off where decision 27's question 1 leaves it off. `jdub up` makes Gitea, in the management cluster, with registration off, makes the one person's account as a site administrator, prints a one-time password in the terminal and writes it nowhere, and seeds their token into the folder. A new password is made with Gitea's own command, which I tried. Whether Gitea's command can make that password itself and show it once is as I know it (it has a flag for a random password) and is not tried.

**Customers on GitLab.** All of this is read, not tried. As I know it, GitLab's administrator API makes a user, a group and a membership, and can make a personal access token for a user, and a user can be linked to an external identity when it is made. Decision 21's table maps the roles: an owner (called admin there until decision 26) becomes Maintainer, a developer Developer and a viewer Reporter, and question 6 of decision 26 asks whether an owner should be Owner of their own subgroup. The tenant's group and project template are made by the same `apply`, and the seed writes the same folder, with GitLab's address and kind. Until GitLab is installed, a customer has no Git account, `apply` says "not offered" for it with the reason, and a customer's own pipeline job runs by hand with `jdub ci job NAME`.

**What changes elsewhere.** The lines of decisions 4, 8, 13 and 21 that put a customer in Gitea are reworded in this pass. Decision 24 says that a person's own cluster is made from the DSOP: how a customer's GitLab pipeline reaches only their own virtual cluster is the way in of decision 24, and is not changed here. The Gitea and GitLab rows of the apps page are changed, and the page is made again. Question 4 of decision 21 is answered here: SSH keys first, and tokens without an end date in Gitea, so JDUB supplies it.

**Open questions.** Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Is the Gitea pipeline the standard on a laptop too, with `jdub ci job NAME` by hand as the fallback (the amendment of decision 8)? | Yes | Whether a laptop runs a forge and a runner to run one job |
| 2 | Where do a customer's images and dependency mirrors live, when they have no Gitea account? | In GitLab's registries, in their group, for what they build and test. A promotion copies an image by digest to the registry on the ops host, which the clusters pull from | Whether GitLab's registries are enabled, and whether the dependency bundle of M6 fills GitLab's package registries or another place |
| 3 | May GitLab be installed whenever the access file names a tenant, and not otherwise? | Yes. A DSOP with no customers does not run it | The memory and upkeep of a DSOP. GitLab's weight is unmeasured, and M5 measures it |
| 4 | How old may a seeded token be, since Gitea cannot end one? | 90 days, enforced by audit and rotation | How often a maintainer's token is replaced |
| 5 | Are approvers a team of their own, apart from maintainers? | Yes, and nobody is one unless the access file names them | Whether a maintainer can approve their own change |
| 6 | SSH before token (the default of decision 21's question 4)? | Yes where the person has a key, and a token for the rest and for SAM | Which of the two the guide shows first |
| 7 | May a maintainer of one environment see that another environment's repositories exist? | No: they are private, and Gitea says "Repository not found" to a person whose teams do not list them | Whether a maintainer can tell where something lives without asking |

**Order of work.** Each step ends with something you can run. None is done.

1. M2: Gitea with registration off, the `jdub` organisation with its two repositories seeded, and on a laptop the one person's account and token.
2. M3b: the app half for Gitea, with the account bound to the identity, the teams, the protected branches and tags, then `seed`, `seed --rotate`, `unseed`, `revoke` and the age part of `audit`. The first run uses a stand-in provider, and then Keycloak from the trial of decision 21.
3. The folder and `git-credential-jdub` in the kit, tested with real `git` against a local server, as SAM's own tests do.
4. SAM's side, in SAM's repository: reading the folder through a read-only mount, and showing it as provided.
5. GitLab's half, when GitLab is installed.

The acceptance added to M3b: on the M1 cluster with the network off, a maintainer added to the access file has, before they sign in once, a Gitea account that their first Keycloak sign-in lands on, and a token in `~/.jdub/git/` with which `git ls-remote` passes for `config` and for `jdub`. A push to their environment's branch passes, and a push to `jdub` is refused. A person who is not in the file gets no account. `revoke` ends the token and the sign-in, and `audit` lists a planted old token.

| Question | Answer |
| --- | --- |
| Recommended | Gitea for maintainers and GitLab for customers. Accounts and teams made before the first sign-in and bound to the Keycloak identity. Seeded tokens in one folder that `git` and SAM both read, SSH keys first where a person has one, and the age of a token enforced by audit and rotation |
| Alternatives considered | Let people make their own account on first sign-in and their own token (A): anyone with a Keycloak login could make an account, and every tool would hold its own pasted secret. Automatic linking by email (B): not tried, and it trusts an email address. A token broker (C) and short-lived OAuth2 tokens (D): later, and each needs a new part. Customers in Gitea (E): ruled out by your correction |
| For | A maintainer is working on their first sign-in, and SAM, `git` and the browser agree on who they are. An unknown person cannot make an account. Revoking ends the token and the sign-in together. The credential's folder is plain files that nothing needs SAM to read |
| Against | A token on disk for each maintainer, which is a secret at rest, and Gitea cannot end it by itself. The seed needs a person at a terminal on the ops host. Two forges to patch and back up where there are customers. The pairing by `sub` breaks if a person is made again in Keycloak. Most of the behaviour comes from a stand-in provider and a single Gitea version |
| Cost and resources | The folder is a few small files for each person. Gitea's memory is not measured on a laptop, and one reading of a throwaway with SQLite and no runner was about 165 MiB resident. GitLab's is not measured at all |
| Operations and upkeep | Gitea's and GitLab's versions move with the lock, and the group and account behaviour is retried on each bump, because I tried it on one version only. Tokens are rotated on a schedule, and the audit lists the old ones |

**Not checked.** What I say about Gitea comes from running 1.27.3 once in a throwaway with SQLite, on loopback, with a provider of my own that stood in for Keycloak, and from reading its `--help` and its API description. The binary's signature file was downloaded and not checked.

- Keycloak itself: that its `sub` is the person's id, that its group claim carries full paths, and that Gitea reads both as the stand-in's claims were read. This is the first thing M3b's trial has to show.
- A push over SSH. The trial's Gitea had SSH switched off, so an SSH key was only added and listed.
- Gitea in a container: making a token with its command through `exec` into the container, and the flags of `gitea admin user create` on 1.27.3. Making a token through the API as the administrator with the `Sudo` header was not tried.
- Restricting a merge to a team, protecting a path inside a branch, who may re-run a pipeline (the trial had Gitea's Actions switched off), the reconciler's own token and the scopes it needs, a package scope for the registry, and what people outside a team can see beyond "Repository not found".
- PostgreSQL behind Gitea (the trial used SQLite), a Gitea behind TLS with JDUB's own CA, and Gitea's memory with a runner and real repositories.
- GitLab: everything. What I say of its API for users, groups, identities and tokens is my general knowledge, and I read none of its pages for this decision. Its weight in a DSOP is unmeasured.
- Whether a customer's pipeline on GitLab can reach a virtual cluster with an identity that sees only that cluster (decision 24's way in).
- The folder, `git-credential-jdub`, `seed`, `unseed` and the age check are designs. SAM's reading of the folder is designed for its next update and will be tested against SAM's own stand-in server.
- The 90 days and the names of the teams and repositories are my picks.

## Decision 26: Administrators and tenants: who runs the platform, who owns a tenant, and how the first administrator starts

*Added on 17 Nov 2026 from your messages that day. You agreed to the model in the recommendation below in your last one ("Yes, I believe so"), which answered my summary of it, and you answered its question 1 later that afternoon; the other six questions are open. Nothing in it is built. Part of it was tried on 18 Nov 2026, with Keycloak 26.8.2 alone and outside Kubernetes ("The trial of Keycloak 26.8.2", below), and the rest is not tried. What I say about Keycloak's first start, the 15-character password, the 72-hour rule and the NIST controls comes from pages that I read on 17 Nov 2026 and name under "Sources". A second reading the same day went to Keycloak 26.8.2's own documentation source and its operator guide, to the files and pages of eight apps about their first administrator, and to Kubernetes' page on RBAC; it is marked "read" where it is used, and none of it is tried either. Every other line about how a program behaves is my own knowledge or my design, and says so. It amends decisions 21 and 25, and where it differs from them it wins.*

*Amended by decision 27 on 18 Nov 2026: Keycloak and Gitea run in the management cluster and not in the DSOP. `cluster-admin` there is the deployers' alone and comes by the break-glass way of its ops host, a maintainer who is not a deployer has none in it, and the first administrator of Keycloak starts there, before the DSOP. Where this decision and decision 27 differ, decision 27 wins.*

**Recommendation: three rings and one file. On a laptop or a bastion the machine's own accounts are the people, SAM keeps no list and no password, and whoever installs is the first administrator. In a DSOP and the environments it serves, the deployers, who are named people, are the only administrators of the platform's apps, through one Keycloak group, `/platform/deployers`, that JDUB maps to each app's own administrator role when it deploys the app. A customer's tenant has three roles, owner, developer and viewer. An owner has full control of the tenant's own space, in prod through their pipeline and not by hand, and no administrator right in any platform app, ever. One access file says who is who, and the reconciler of decision 21 makes it so in every app, through a service identity of its own for each app that people never sign in with. No default password survives the first start: the first administrator starts from a random one-time credential that is shown once and is removed within 72 hours, and each app's built-in administrator is given a random sealed password before the app can be reached.**

A person is added, from SAM's Users screen or with `jdub access`, only by a deployer, and in that deployer's name. The change passes the environment's gate: a merge in dev, a signed approval in staging and prod. Then the reconciler makes the person in Keycloak and a space in each app that the file lists, reads both back, and logs who asked, who signed and what it applied. Removing a person is at once. SAM never holds an administrator token. Adding an app later means one more small adapter in the reconciler and no new rules. Nothing in this adds a running service: it is a group, a rule for the first start, a check after each deploy and a rename. In prod an owner can see and the pipeline writes: an owner, or SAM acting as them, changes what the tenant's repository holds, and the change reaches prod through their pipeline and the gate. That is your answer to question 1 (13). The other six questions keep their defaults until you answer them.

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Should we have a service account that's automatically seeded for Gitea instead of automatically seeding each user? What do you think is best?"
2. "Each user should be able to run a local pipeline through Gitea and that's part of SAM. But does it make sense to seed each user or have a main admin account that then you change the default pass when logging in that controls those users in SAM?"
3. "Each user's workspace will be tied to their individual Gitea when they are logged in."
4. "I'm thinking we need an initial admin login service account when first starting the app. That admin account sets up the users and those users are seeded. That service account then can be given a default password for initial login that gets changed, 15 char, whatever standard. Then the maintainers get different roles from that service account. When a prod environment is up, either a user with admin privileges creates the user accounts, which goes through Keycloak and seeds all the customers' accounts with all the apps, and Keycloak becomes the central user management for all that. The service account for the maintainers and admin gets the special admin functions that allow fine-grain permissions. So maintainers of the system can be granted certain permissions and seeds all the accounts they need to deploy and manage everything in SAM through JDUB etc. What do you think is the most efficient way to manage this like a professional DoD secured app would? It needs to be simple and easy to maintain with as much automation as possible."
5. "Users when logging in on a host still get access to all the necessary apps, and then admin accounts for anything in prod environments as well, when that's deployed, automatically seeded. Users never get admin access but have fine-grain controls when a system maintainer adds them. With roles, etc. RBAC/ABAC stuff."
6. "The only people who have admin in Keycloak for all the apps that will be in the regular and prod environments would be whoever the deployers of the system is. For instance, I log in very first time to SAM using default creds. I create the users or have the ability to come in and add or remove users and their roles later. When a prod environment DSOP is deployed, those admin devs of SAM get full admin access to manage all the apps deployed in the cluster like GitLab, Keycloak itself, maybe matter most, Jira and so forth, whatever the stack will be. They can create "users" through Keycloak for those DSOP apps only. The users never get admin access to those apps."
7. "If they deploy their own app in prod they only get full access to their namespaces, apps, projects and groups they create in GitLab and the namespaces for the logging tools etc. and full admin access to their vclusters or throwaways."
8. "It's two separate paths. SAM has its own fine-grain controls and users when put on a bastion or laptop. The container of SAM run in DSOP for providing a development environment only gets access to that and the apps in the environment. So they can checkout their scan results, tune things for their projects or groups only."
9. "Determine the best way to handle all of this and then make it simple and easy. I suspect if I got a blank AWS account and installed SAM for the system maintainers, they get admin to all scanners, logging, for their personal clusters, and then if DSOP is ever added and they deploy all dev, staging and prod in, say, an AWS account, they get access to all of that. The automatic seeding of those apps and permissions through SAM and SAM/Keycloak is the key that changes it from every other deployment."
10. "When an admin creates customer users of the software factory they would create it through SAM, which then does the things in Keycloak (since they would be admins), and it seeds all the apps from there. I think."
11. "All default service account passwords are prompted to change, and maybe all admins of SAM use a single service account to be admin for all the other apps like Keycloak etc., so they don't have to have individual accounts created in those."
12. "Yes, I believe so." (Your answer to my summary of the model below.)
13. "They or SAM can make edits, but it should go through a pipeline." (Your answer to question 1 below, sent after I had delivered the decision.)

**What I read into it.**

1. There are two separate paths, and they do not mix. On a laptop or a bastion SAM and JDUB have their own people and their own controls. In a DSOP the people come from Keycloak, and SAM there gets only that environment. SAM's identity note (`docs/dev/IDENTITY_MODES.md` in SAM's repository) says the same of its two modes, `os` and `sso`, and says that they never mix in one process.
2. The deployers are the people who bring the platform up and keep it running. They are the only administrators of the platform's apps, in every environment that platform serves. That is your "dev, staging and prod in an AWS account".
3. A customer in prod has full control of what they make and none of the platform. Your words are "full access to their namespaces, apps, projects and groups", and I read them as full control of their own space. For prod that met two things in the record, and it was question 1: an app reaches staging and prod only by `jdub promote`, forward only and with a signed approval (decisions 2 and 9), and decision 21 also gave a customer `admin` in their namespaces in every environment. You settled it in 13: an owner or SAM can make edits, and they go through a pipeline. So in prod an owner has `view` by hand, and what they change reaches prod through their pipeline and the gate.
4. "Default creds" I read as: the first person can start with nothing set up, and no password is the same on every install. On a laptop that is the person's own login to the machine, and in a DSOP it is a credential made at random for that install.
5. "Matter most" I read as Mattermost. Neither it nor Jira is in JDUB's list of apps now. The design only makes room for them: each would be one more adapter.
6. Your idea of one service account for the administrators, so that they do not need accounts of their own in each app, I read as the aim "nobody makes accounts by hand in each app". The reconciler meets that aim. A login that people share does not, and the reasons are under "The service identity".
7. "Admin" is used for two different things: Kubernetes' role `admin` in a namespace, and an app's own administrator. A customer has the first and never the second. So I rename the customer's top role from `admin` to `owner` and leave Kubernetes' role alone.
8. Your answer to question 1 was given about prod, and I read it as being about prod. In dev and staging an owner keeps `admin` by hand (decision 21), and their own virtual clusters and throwaways stay theirs (decision 24). If you meant a pipeline there too, an owner's role becomes `view` in those environments as well. Decision 9 has an app reach staging only by promotion, and an owner's `admin` by hand in staging sits uneasily beside that. I kept it, because your answer was about prod, and it is the one thing the answer leaves open. By "SAM" I read SAM acting as the person, with their own token (the rule "SAM in a DSOP acts as the person", below): its edit goes into the tenant's repository as a branch and a merge request in the person's name (a customer's GitLab account is decision 25's, and the scan floor in their pipeline is decision 16's), and it reaches prod by the same pipeline and gate as an edit that the person makes themselves. That is my design, and I tried none of it.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | An initial admin login when the app is first started, with a default password that is changed, 15 characters or whatever the standard is (4, 6) | The first start, below: no password on a laptop, and in a DSOP a random one-time credential, shown once and removed. Passwords are at least 15 characters and have a second factor |
| 2 | That admin sets up the users and they are seeded in every app (4, 10) | `jdub access` and the Users screen write the access file, and the reconciler seeds each app from it |
| 3 | Keycloak is the central user management (4) | As decision 21, and the file stays the source: Keycloak is made from it |
| 4 | Only the deployers are admin in the platform's apps, and the users never are (6) | One group, `/platform/deployers`, mapped to each app's administrator role. A customer's role never reaches one |
| 5 | A customer has full access to their own space only, vclusters and throwaways included (7) | The role owner, in the table "A tenant's space in each app" |
| 6 | Two separate paths: SAM's own users on a bastion or laptop, and SAM in the DSOP with access to that environment only (8) | Ring 1, and "SAM in a DSOP acts as the person", below |
| 7 | An admin creates customer users through SAM, which does it in Keycloak and seeds the apps (10) | "Adding a person" below |
| 8 | All default service-account passwords are prompted to change (11) | None survives the first start, and a check proves it. A person's first password is changed at their first sign-in |
| 9 | One service account for the administrators in all the other apps, so they need no accounts of their own there (11) | One service identity for each app, held by the reconciler. People sign in as themselves |
| 10 | A tenant checks out its scan results and tunes for its own projects and groups only (8) | "Tuning and waivers", inside the floor of decision 16 |
| 11 | Simple and easy to maintain, with as much automation as possible, like a professional DoD secured app (4, 9) | One file, one command, one group for administrators. The rest is made from them |
| 12 | The owner or SAM can make edits, and it goes through a pipeline (13) | In prod an owner has `view` by hand and the pipeline writes. SAM acts as the person, so its edit goes into the tenant's repository in their name and reaches prod through the same pipeline and gate |

### The design

**Three rings, and a rule for SAM.**

| | 1. The machine | 2. The platform | 3. A tenant |
| --- | --- | --- | --- |
| Where | A laptop or a bastion, with SAM in `os` mode | A DSOP and the dev, staging and prod environments it serves | A customer's space in dev, staging and prod |
| Who the people are | The accounts of the machine. SAM keeps no list and no password | The deployers and the environments' maintainers, named in the access file | A tenant's owners, developers and viewers, named in the access file |
| How they sign in | The operating system | Keycloak, with a second factor | Keycloak, with a second factor |
| Administrator of | That machine's SAM and JDUB. Whoever installs is the first, and `jdub up` seeds their Gitea account and token (decision 25) | Every app of the platform: Keycloak's realm, GitLab, Gitea, the logging, metrics and findings stores and, later, chat and ticket apps | Nothing of the platform. Everything in their own tenant |
| Made by | The installer, and the machine's own tools for other accounts | The first `apply`, from the DSOP's own access file | A deployer's request, through the gate, and then the reconciler |

**SAM in a DSOP acts as the person.** Its session pod carries the person's own token, reaches only their tenant, and Kubernetes decides what it may do (SAM's access note, `docs/dev/ACCESS.md`, and decisions 16 and 24). It holds no administrator token and no list of people of its own. For a tenant's people it has no more than `view` in prod, so an edit by SAM goes where the person's own edit goes: into the tenant's repository, and through the pipeline and the gate (question 1, answered). On a laptop or a bastion SAM adds no accounts either, and its identity note says it never uses a shared administrator account.

**Who is who.**

| Person | Written as | Kubernetes | Platform apps | May add or remove people |
| --- | --- | --- | --- | --- |
| A deployer | `kind: maintainer` in the DSOP's own access file. Group `/platform/deployers` | `cluster-admin` in every environment of that DSOP, the DSOP's own cluster included, and in the management cluster by its break-glass way alone (decision 27) | Administrator of every app, through the app's own administrator role | Yes, and only they do (question 3) |
| A maintainer | `kind: maintainer` in an environment's file (decision 21) | `cluster-admin` in that environment, and not in the DSOP's cluster or the management cluster | The ordinary roles that the file names for each app, never an administrator role | No |
| A tenant's owner | `kind: customer`, `role: owner` | In dev and staging, `admin` in the tenant's namespaces and full control of their own virtual clusters (decision 24). In prod, `view`, and their changes go through their pipeline (question 1, answered) | Full control of their own space in each app, and none of the platform | No |
| A tenant's developer | `role: developer` | `edit` in the tenant's namespaces in dev and staging, and `view` in prod | Developer in the tenant's GitLab subgroup, and their own logs and scan results | No |
| A tenant's viewer | `role: viewer` | `view` in the tenant's namespaces | Reporter in the subgroup, and read access to their own logs and scan results | No |

Decision 21 called a deployer one of "the DSOP's maintainers", with the group `/env/dsop/maintainers`, and it called an owner a tenant admin, with a group that ends in `/admins`. This pass renames them and rewords those lines of decision 21. The groups are `/platform/deployers`, `/env/E/maintainers` and, for each tenant T, `/env/E/tenants/T/owners`, `.../developers` and `.../viewers`. The deployers' binding to `cluster-admin` is part of each environment's own configuration, like the maintainers' in decision 21, so it does not depend on the DSOP being up. The guard policy's exemption of decision 21 names `/platform/deployers` beside the environment's maintainers. A deployer is a maintainer who is listed in the DSOP's own file, so the file needs no new key.

**What `cluster-admin` does to this.** On a cluster, `cluster-admin` outranks any app's own role. As I know Kubernetes, a person who has it where an app runs can read its Secrets and run a command in its pods; I have not tried it. So "only deployers administer the platform's apps" is true at each app's sign-in and in its own log. It is true in full only where the people with `cluster-admin` are the deployers, and that is why the DSOP's own cluster, which runs GitLab, and the management cluster, which runs Keycloak and Gitea, give it to deployers only. In dev, staging and prod an environment's maintainer keeps `cluster-admin`, as decision 21 says, and can reach what runs in that environment. That is a limit that this decision states and does not close.

**Adding a person: the request, the gate and the work.**

1. A deployer opens the Users screen in SAM's JDUB view, or runs `jdub access add` at a terminal, and gives the person's name, email, kind, tenant, role and apps. SAM acts as that deployer, with their own token. It looks for `/platform/deployers` in the token's groups and, if it is not there, refuses and writes nothing. It holds no token of an administrator.
2. The request becomes a change to the environment's access file, committed under the deployer's own name with their Git credential (decision 25). Nothing else changes yet.
3. The change passes the environment's gate (decision 2): a merge in dev, and in staging and prod a signed approval from someone named as an approver for that environment (question 5 of decision 25) and, by my default in question 2, not the person who asked. NIST's CM-5(4) is titled "Dual authorization"; I read its title and not its text.
4. The reconciler's app half, a job in the DSOP's runner (decision 21), reads the approved file. It makes the person and their groups and attributes in Keycloak, then a space in each app that the file lists through that app's adapter, then reads each back and compares it with the file. A person's one-time password stays with a person: a deployer runs `jdub access invite` at a terminal with their own token, which prints it once and stores it nowhere (decision 21).
5. Every change leaves one record that `jdub access audit` shows: who asked, who signed and what the reconciler applied, with the time. The first two come from the commit and the approval, the third from the job. It holds no secret.

Taking a person away does not wait for a window: `jdub access revoke PERSON --now` disables them in Keycloak and ends their sessions at once, and the file is corrected through the gate afterwards (decision 21). An adapter is small: what to make in the app for a person, a group and a role, and how to read it back. Adding Mattermost or Jira later is one adapter and one row in the table below, not a new set of rules.

**Attributes.** Roles say what a person may do, and attributes say where. The attributes are the person's tenant, their namespaces and the environment. They go into the token as claims, the way decision 21 puts the groups in (a Keycloak mapper from the person's attributes; my knowledge, not tried), and the environment is already the audience of decision 21, so a token for dev is refused by prod. An app that can read a claim uses it: decision 21's table has Grafana's role and organisation coming from claims. Where an app cannot, its adapter makes the same limit in the app's own terms when it makes the account. A policy engine is not added, and I would add one only for a rule that cannot be said as a role and an attribute. I know of none.

**The first start.**

| Where | The first credential | How it ends |
| --- | --- | --- |
| A laptop or a bastion, `os` mode | None. The operating-system account that installs is the first administrator, and other people are other accounts of the machine | Not applicable. On a laptop `jdub up` prints Gitea's one-time password at the terminal and writes it nowhere, as decision 25 says. Question 2 of decision 27 asks whether a laptop's Keycloak starts as a DSOP's does |
| A DSOP, `sso` mode (Keycloak starts in the management cluster, which is made first) | Keycloak starts with a temporary administrator that its own bootstrap options make. JDUB makes the password at random, shows it once at the terminal where the person brings the DSOP up, and passes it in for that first start only, through a Secret that JDUB makes and deletes with the account, because Keycloak's operator reads its first administrator from a Secret | The first `apply` makes the named deployers. The temporary administrator and its Secret are deleted as soon as a deployer shows a second factor, and at the latest 72 hours after they were made, by JDUB's own timer (the one decision 24 uses for throwaway clusters), since the page that I read names no expiry of Keycloak's own. If nobody signed in, Keycloak's `bootstrap-admin` command makes a new one, and it needs every Keycloak node stopped |

What I read on Keycloak's first start on 17 Nov 2026, in the documentation source of 26.8.2, the version JDUB pins, and in its operator guide. The trial of 18 Nov tried part of it, without the operator ("The trial of Keycloak 26.8.2", below), and the operator's part is not tried:

- The options are `--bootstrap-admin-username` and `--bootstrap-admin-password`, with `--bootstrap-admin-client-id` and `--bootstrap-admin-client-secret` for a service account, and the page on the first administrator names the environment variables `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD`. The account is made only at the first start, "when the master realm doesn't exist yet", always in the master realm, and it "needs to be removed manually". The console's warning banner, its labels and its log messages mark it as temporary. The page names no expiry, so the 72 hours are JDUB's timer.
- The same page on the first administrator describes a welcome page on `localhost` where whoever opens it first supplies a username and password. That is a first-come default. JDUB always passes a bootstrap account, so that the page has nothing to offer, and whether it stays closed then is not on the page.
- `bootstrap-admin user` and `bootstrap-admin service` need all the nodes stopped, can run before the first start (they make the master realm, and the start options are ignored afterwards) and take the password from an environment variable (`--password:env VAR`). The default name is `temp-admin`.
- The operator "generates an arbitrary initial admin `username` and `password` and stores those credentials as a basic-auth Secret object in the same namespace as the CR", named after the Keycloak resource with `-initial-admin` added, and its page says to change them and to enable MFA before production. Its `spec.bootstrapAdmin` can name a Secret with `username` and `password` (or `client-id` and `client-secret` for a service account), and it is "effectively ignored" once the master realm exists. For a recovery account the page says to run the command in a pod. What happens to a running or restarting pod when that Secret is deleted is not on the pages that I read.
- The operator guide warns that whoever can create or edit its resources "should be a namespace-level admin" and that setting the image "requires a high degree of trust". Only deployers can, in ring 2.
- To regain access to a realm that requires a stronger method, the page makes a temporary service account, lists a person's credentials with `get users/{userId}/credentials`, where the example finds the one whose `type` is `otp`, and removes it with `delete users/{userId}/credentials/{credentialId}`. That is also how I expect to see that a deployer has a second factor.

What this changes in my design: with the operator the password is in a Secret for as long as the account lives, so my earlier "writes it nowhere" was too strong. JDUB generates the password, shows it once, makes the Secret that `spec.bootstrapAdmin` names, and deletes the Secret together with the account. Whether the cluster's store encrypts it at rest I did not read for this decision. The other way is `bootstrap-admin` run before the first start with the password in an environment variable; which of the two is simpler with the operator is for the trial.

The 72 hours are the figure of DISA's Application Security and Development STIG, item V-222409, which asks that temporary accounts be removed or disabled 72 hours after they are made, and decision 24 used the same figure for throwaway clusters.

Passwords are at least 15 characters (V-222536), and everyone with a role in a platform app has a second factor. The realm template of decision 21 sets both. Two things I read about that. The page on password policies in 26.8.2's documentation source lists the hash algorithm and its iterations, digits, lower case, upper case, special characters, not username, not email, a regular expression, expiry, not recently used, a password blacklist and the maximum authentication age, and no minimum length. But the program file of 26.8.2 that I unpacked, and did not run, holds a policy named "Minimum Length" with the id `length` and another named "Maximum Length", so I expect `length(15)` to work, and that is not tried. The page also says that a new realm has no password policy until one is set, that a policy is enforced "for new users", and that for existing users it takes "Update password" or "Expire password" to make it apply, so the realm template sets it from the start, as decision 21 has it. If a minimum of 15 does not work, that is the first gap that M3b's trial has to close. The trial of 18 Nov closed it for the realm and the admin API: `length(15)` was stored, refused 14 characters and took 15.

A second factor for everyone is not Keycloak's default. In its default sign-in flow the second-factor step runs only for a person who already has a one-time-password credential, and "If the OTP credential is not set up, the user does not see an OTP form". The page says that with that step set to required, a person who has none sets one up during that sign-in, and that the first factor must then be something else, such as a password. So the realm template makes a copy of the flow with the step required, or gives each new person the `Configure OTP` required action, which the page lets an administrator set as a default for all new users. A person who loses their device has the credential deleted by an administrator, in the Credentials tab or through the admin API. The page's other way, "Credential Reset", sends the person an email, which needs a mail server that a DSOP may not have; that last part is my inference, not the page's. The trial of 18 Nov found that the default action does not do what it is for: it missed a person made before it was set, and it did not come back when an administrator deleted a credential. The copy of the flow with the step required did both, so the realm template uses the copy ("The trial of Keycloak 26.8.2", below).

**Default credentials.**

1. No default credential survives the first start.
2. Each app's built-in administrator is given a random password, sealed as the rest of JDUB's secrets are (SOPS and age, decrypted into that app's namespace only), and its own local sign-in is switched off where the app lets it be. I read the settings for that in Gitea's and Grafana's files and in none of the others (the table below).
3. After every deploy a check tries each app's known vendor default and fails the deploy if one works. The list of defaults is read from each app's own pages when its adapter is written, and it covers keys and tokens as well as passwords. For this decision I read eight apps' first start, in the table below, which is a start of that list and not the list.
4. A person's first password, from `invite`, is changed at their first sign-in, with a second factor (decision 21).

What the apps' own files and pages say about their first administrator. I read them on 17 Nov 2026, from the vendors' own files, pages and scripts, on the branch or version that the first column names. None of it is tried.

| App and what I read | What it does at its first start | What follows for the rule |
| --- | --- | --- |
| Keycloak 26.8.2, its operator guide | Makes `temp-admin` with a generated password, in a Secret named after its resource with `-initial-admin` added, unless `spec.bootstrapAdmin` names a Secret that is ours | JDUB makes the Secret and deletes it with the account (above) |
| GitLab, the chart's page on secrets and the Linux package's page on installing, in the current documentation | The chart's Secret `<release>-gitlab-initial-root-password`, key `password`, can be made before the install and is otherwise generated at random, and the page says "at least 6 characters". The Linux package writes the password to `/etc/gitlab/initial_root_password`, keeps it "for at least 24 hours" and removes it at the first reconfigure after that, or takes `GITLAB_ROOT_PASSWORD`, and only at the first database seeding | JDUB would make the Secret with its own long password before the install. The 6 is below the 15, so the rule has to be a GitLab setting that I did not read. The page names no rotation of this Secret |
| Gitea 1.27.3, its example configuration and its command-line page | `INSTALL_LOCK` is `false` until set, `MIN_PASSWORD_LENGTH` is 8 and `PASSWORD_COMPLEXITY` is off. `SECRET_KEY` and `INTERNAL_TOKEN` can be given as files. `ENABLE_PASSWORD_SIGNIN_FORM` is `true`, and the file's own note says that "maybe it also needs to set ENABLE_BASIC_AUTHENTICATION to false to completely disable password-based authentication". `admin user create --admin` has `--random-password`, whose length defaults to 12, and `--must-change-password`, which defaults to true. Its `--password` is an argument | JDUB would lock the installer, set the minimum to 15 and the random length above it, and switch off the password form and basic authentication for people. That a long password reaches the command without being in the process list is not on the page |
| Grafana, `conf/defaults.ini` on its main branch | `admin_user = admin` and `admin_password = admin` ("can be changed before first start of grafana"), with `disable_initial_admin_creation`. The same public default key sits in the file twice, once "used for signing" and once "Used to encrypt data keys". `[auth]` has `disable_login_form` and `disable_login` | The vendor-default check starts with `admin` and `admin` and that key. The key is a credential that nobody signs in with, so the check must not stop at passwords |
| DefectDojo, its first-start command on the master branch | Needs `DD_ADMIN_USER`. With no `DD_ADMIN_PASSWORD` it makes 22 letters and digits and writes them to its output, and it does the same for a webhook secret. The account is a superuser | JDUB always gives both, from sealed secrets, so that no password lands in a log that the log pipeline keeps |
| CouchDB, `default.ini` and `vm.args` on its main branch and the container's script for 3.5.1 | No administrator by default, and the container stops with "CouchDB 3.0+ will no longer run in 'Admin Party' mode" unless one is given. `COUCHDB_USER` and `COUCHDB_PASSWORD` are appended in plain text to a file inside the container. `COUCHDB_ERLANG_COOKIE` is written to a file with mode 600, and the cookie line in `vm.args` is commented out, with "append a securely generated random value". `bind_address` is `127.0.0.1` | JDUB gives all three from sealed secrets. Whether the plain-text file inside the container matters depends on where the container's disk lives, and I did not read that |
| Garage, its page on the configuration file | No accounts: a `rpc_secret`, an `admin_token` and a `metrics_token`, each as a value, a file or an environment variable. Before 2.0 an unset admin token switches the admin endpoint off. The metrics endpoint is open when its token is not set, unless `metrics_require_token` is `true` (from 2.0.0) | JDUB would make all three and set `metrics_require_token`. There is no sign-in to switch off |
| step-ca, its page on production | The root and the intermediate keys are first encrypted with the same password, and the page says to change the intermediate's at once and to keep the root's out of daily use. A default provisioner is made, and the page says to delete it or give it another password | Fits JDUB's offline root. JDUB would make the intermediate's password at random and remove the default provisioner |

**The service identity.** The reconciler is what acts in each app. For each app it has one identity and one secret, made by JDUB when the app is installed and replaced on a schedule (90 days by default, a setting; question 5), never shown to anyone and never given to SAM. People do not sign in with it, for three reasons:

- Each app's own log would show one account for everything a deployer did there, and nobody could say who did what.
- When a deployer leaves, one disable in Keycloak ends their access everywhere, where a shared secret would have to be changed in every app.
- If a shared administrator secret leaks, it opens every app at once. A service identity per app that no person holds is limited to what one app lets it do.

For a Keycloak client, its own page says that up to two secrets can be live at once, with an expiry for the new one and a shorter one for the old one, and that a rotation happens only when something calls an update on the client or its regenerate-secret action ("Rotations do not occur automatically or through a background process"). So the replacement every 90 days is JDUB's timer, and, as I read it, a replaced secret need not break its caller at once. The admin API also wants a token that was issued for it: the reconciler's client has to carry the `kc-admin-api` client scope, and the realm needs a stable host name, because that audience is derived from it. I read this for Keycloak's clients only. The trial of 18 Nov tried it for one confidential client in development mode: the `kc-admin-api` scope was needed, a plain regenerate ended the old secret at once, and a client policy with the executor `secret-rotation` kept two secrets live for the two periods that I set for the trial (600 and 30 seconds). Rotation at real periods, and by an update alone, was not tried.

NIST's AC-2(9) reads "Only permit the use of shared and group accounts that meet" conditions that the organisation defines, and IA-2(5) says to "require users to be individually authenticated before granting access to the shared accounts or resources". SAM's own identity note says that SAM never uses a shared administrator account. What gives you what you asked for is the reconciler, which makes each person's account in each app from the file, so that nobody does it by hand.

For what people do in an app, the app's own log names the person. For what the reconciler seeds, it names the service identity, and the person who asked is in JDUB's own audit record.

An app with no Keycloak sign-in gets a sealed local administrator. A deployer who needs it asks through SAM or `jdub` with their own sign-in, sees the password once, and it is logged with their name and replaced at once after the use. That last part is my pick, and it is a design. A broker that gives short-lived sessions, so that nobody sees the password, is a later option, and decision 25 has one too.

**A tenant's space in each app.** What a deployer gets is what decision 21's table called "a maintainer gets" for the app's administrator role. What an owner gets is below.

| App | A deployer | A tenant's owner | A developer, and a viewer |
| --- | --- | --- | --- |
| Kubernetes, each cluster | `cluster-admin` | In dev and staging `admin` in the tenant's namespaces and full control of their virtual clusters (decision 24). In prod `view`, and their changes go through their pipeline | `edit` and `view` in dev and staging, and `view` for both in prod |
| Keycloak | Administrator of the realm | The account page only: their own password and second factor | The same |
| Gitea | Site administrator | No account (decision 25) | No account |
| GitLab | Administrator of the instance | Owner of the tenant's own subgroup and of nothing above it, so they can make groups and projects in it (question 6) | Developer, and Reporter, in the subgroup |
| Logs and metrics | All data | Their own namespaces' data, through RBAC now and a proxy later (the constraint of decision 21 stays) | The same, read only |
| Scan results and their tuning | The floor and the waivers | The results of their own projects and groups, and tuning inside the floor | A developer reads and proposes a change in the repository, which is reviewed like code (decision 16). A viewer reads |
| SAM's workspace | Every workspace's namespace, through `cluster-admin`, with the rule on paper that they do not read a person's files except to repair a fault (question 5 of decision 21) | Their own `ws-<hash>` | The same |

**Tuning and waivers.** This is decision 16's rule with one addition. The deployers set the floor for what counts as a failure. A tenant may make it stricter for its own projects and groups, may tune a scanner's own rules in its repository, and may accept a finding with a reason and an end date in its accepted-findings file, as decision 16 says. What is new is a waiver of a finding that the floor would block: an owner asks for it, and it counts only when a deployer other than the person who asked signs it, with a reason and an end date (question 4). A waiver whose end date has passed waives nothing. The floor itself is M5's work, as decision 16 says.

**What changes elsewhere.**

- Decision 21: its customer role `admin` is `owner` in the access-file example, in the group table and in the vocabulary line, its "DSOP's maintainers" are the deployers, and its GitLab mapping for an owner is question 6 of this decision. Each of those lines is reworded in this pass, and a note at the top of decision 21 says so.
- Decision 25: a note at the top says that its question 5 stays the default of question 2 here and that a deployer is the DSOP's maintainer, and the line that maps a customer's role in GitLab is reworded.
- SAM's access note (`docs/dev/ACCESS.md`) assumes a tenant sees prod, and your answer to question 1 is what it assumed, so nothing of substance changes in it. It still says that the owner's words left that row open. That sentence is marked answered in SAM's next update, in a new copy of SAM's tree and not in this record.
- Milestones: M3b gets the first start, the groups and the roles, the service identities and the check for defaults. M5 gets each app's adapter as the app is installed. M9 gets the Users screen's request flow. The roadmap is changed to match.

**Open questions.** Question 1 is answered. Each of the other six has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | In prod, may a tenant's owner write to their own namespaces by hand, or only through their pipeline? | **Answered on 17 Nov 2026:** "They or SAM can make edits, but it should go through a pipeline." In prod an owner has `view` in their namespaces, sees status, events and logs, and the promotion of decisions 2 and 9 writes. An owner, or SAM acting as them, changes the tenant's repository, and the change reaches prod through their pipeline and the gate. In dev and staging they keep `admin`, which is my reading, because your answer was about prod | `kubectl apply` by hand does not work in prod for a tenant. Your words said "full access to their namespaces", decision 21 gave `admin` in every environment, and SAM's note kept prod to view. Still open inside it: whether staging goes the same way, since decision 9 has an app reach staging only by promotion. CM-3 asks that configuration-controlled changes be reviewed and approved, CM-5 asks for access restrictions on making them, and CM-5(5) is titled "Privilege limitation for production and operation" (I read its title only) |
| 2 | Who signs an access change in staging and prod? | A named approver for that environment who is not the person who asked (question 5 of decision 25). A deployer is an approver only if the file names them | Whether two deployers are enough. With one deployer, the gate for access changes in staging and prod waits for a second named person |
| 3 | Who may add and remove people? | Only deployers | Whether a maintainer may add people for their own environment. I read 26.8.2's page on fine-grained admin permissions on 17 Nov (version 2 is supported and version 1 is deprecated): a delegated administrator gets permissions on users, groups, clients, roles or organisations through policies, with scopes such as `view-members` and `manage-members` that run down a group's subgroups, and a person who holds a built-in admin role skips those permissions. The page says that a delegated administrator cannot give an admin role to another administrator. So an environment's maintainer could be a delegated administrator over that environment's groups, as I read it, and not tried (question 2 of decision 21) |
| 4 | Who signs a waiver of a finding that the floor would block? | A deployer other than the owner who asked | Whether the approvers of question 2 sign waivers too |
| 5 | How often are the service secrets replaced? | Every 90 days, a setting | How often the apps' secrets change, and how many timers there are. The 90 days are my pick, as for Gitea's tokens in decision 25 |
| 6 | What does an owner get in GitLab? | Owner of the tenant's own subgroup, and never above it. Decision 21 said Maintainer | An Owner can manage the subgroup's members, which the file also manages, so `audit` lists a member that the file does not name, as it does for a customer's own role bindings in decision 21. I read GitLab's permissions page (19.6) on 17 Nov: a Maintainer and an Owner can both make subgroups, and managing a group's members, its settings, its CI/CD variables and its runners is for an Owner, so a Maintainer could not add people to the subgroup and an Owner could. The page does not say what an Owner of a subgroup can do in the group above it, and I found no setting on it that caps an Owner. Not tried |
| 7 | Smart-card (CAC or PIV) sign-in in the first version? | No. It is Keycloak's X.509 sign-in, later, with your PKI office (decision 21) | Whether the second factor in a DSOP is a smart card and not a one-time code |

### The trial of Keycloak 26.8.2

You approved the trial on 18 Nov 2026. The newest stable release that I could find was Keycloak 26.8.2, from its GitHub release (a Linux archive of 173,550,645 bytes). Its SHA-1 matched the one published beside it, which says the download is whole and not who made it. I ran it as an unprivileged user on 127.0.0.1 only, in development mode (`start-dev`, which prints that it is not for production) with its embedded database, with no Kubernetes, no operator, no TLS and no PostgreSQL, and deleted the copy it ran from afterwards. Scripts of mine drove the admin API, the token endpoint and the sign-in pages. So what is tried is Keycloak 26.8.2 alone, in a mode that its own start-up line says not to use in production, and not JDUB's configuration of it. Keycloak's own words and every figure are in [the trial note](KEYCLOAK_TRIAL.md). What mattered:

| I did | Keycloak 26.8.2 did |
| --- | --- |
| Started it with `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD` on an empty data folder | Made one account, `temp-admin`, in the master realm, with an attribute `is_temporary_admin` set to `true`. It took a four-character password. Eight vendor-default pairs were refused (400). A second start with other values ignored them |
| Deleted the first account, and then the last administrator | Both gave 204. Keycloak did not refuse to delete the last administrator |
| Ran `bootstrap-admin user` against a running server, against a stopped one and before the first start | The running one failed on the database's lock ("Database may be already in use"). The stopped one made the account. Before the first start it made the master realm and the account, with the password taken from an environment variable |
| Opened the welcome page with no account and no bootstrap command | "Create an administrative user", first come, first served, and it took a four-character password from 127.0.0.1. From another address, not tried |
| Set the realm's password policy to `length(15)` | Stored. A new person, an administrator's reset and a person's first password were refused at 14 characters and taken at 15. A password made before a stricter rule was left alone |
| Made `Configure OTP` a default action | A person made before it was set was not given the action, and a person whose credential an administrator deleted was not asked again. The password grant gave a token with the password alone to a person with no second factor |
| Copied the browser flow, set its one-time-password step to required and bound the copy | A new person, and a person whose credential was deleted, were shown the set-up page after the password, and the next sign-in asked for the code |
| Closed the password grant with a client policy (`reject-ropc-grant`, with `auto-configure` set) | The grant was refused for every client, and a client made later was stored with the grant off. With the executor's configuration empty, the next update of any client failed with HTTP 500 |
| Asked for tokens of a person in two groups from two clients | `aud` was the asking client, `groups` held the full paths of all of the person's groups for every client, `iss` followed the address of the request, and a token lived 300 seconds |
| Gave `realm-admin` of `realm-management` to `/platform/deployers` | The admin API took a deployer's token only with the `kc-admin-api` scope on the client. It said 200 for `jdub`, 403 for `master` and for a new realm, 403 to a maintainer with no such role, 403 at once for a deployer taken out of the group, and 401 after their sessions were ended |
| Made a confidential client for the reconciler with four roles of `realm-management`, then replaced its secret in two ways | A plain regenerate ended the old secret at once. With a client policy that has the executor `secret-rotation`, both secrets worked until the old one's period (30 seconds, as set for the trial) ran out |
| Invited a person with a temporary password | The pages were the password, the second-factor set-up and then the new password. 14 characters were refused and 15 taken. Failed attempts of my own test put the person under a lock-out (brute-force protection), shown under the words for a wrong password |
| Watched the process | One Java process at about 490 to 560 MiB resident with the embedded database and no load, an unpacked archive of 183 MiB and a start of 8 to 14 seconds in my sandbox. That is not JDUB's configuration, and not a laptop's figure |

**What that gives the design.**

- The first account is `temp-admin`, and its attribute `is_temporary_admin` lets JDUB's timer and its check for a deployer's second factor find it. Keycloak does not remove it and does not refuse to delete the last administrator, so JDUB checks that a deployer who is in the realm has a second factor before it deletes the account.
- `bootstrap-admin` could not run against a running server with the embedded database. The recovery steps stay as read, and with PostgreSQL they are not tried.
- The welcome page offers a first-come administrator only when there is no account. JDUB always passes a bootstrap account, so there is no such moment. From another address it was not tried.
- `length(15)` works for all three kinds of new password and is not retroactive, so the realm template sets it before the first person is made, as decision 21 has it.
- The realm template makes the copy of the browser flow, with the step required, and binds it. It does not rely on `Configure OTP`. Keycloak names the sub-flows of a copy after it, so a script finds them by the end of the name. A one-time code is accepted once, and the codes of the step before and after are taken, so a test that signs in twice in 30 seconds with one secret needs the next step's code.
- The password grant is closed for every client with the client policy, or a person with no second factor can get a token with the password alone. The policy's `auto-configure` is set, or a later update of any client fails with a server error.
- A token's audience is its asking client, and its groups are all of the person's groups, so a cluster's API server has to take its clients by audience, and decision 21's file for it has to cope with groups that are not for that cluster. There was no API server in the trial, so none of that is tried. A token lived 300 seconds, which is how long a removed person's token for a cluster works (decision 21's trial, item 7, still to be timed there).
- A deployer's `realm-admin` and the `kc-admin-api` scope give the admin API for `jdub` and not for `master`. Taking a person out of the group works at once for the admin API, and ending their sessions ends their token's use of it. The audience names the address of the request, so the scope has to match the fixed host name of production, which was not tried.
- The reconciler's secret is replaced with the policy's rotation and not with a plain regenerate, or a job that is running fails when the old secret stops at once.
- A person who is locked out is shown the words for a wrong password and is not told so. `audit` and a deployer's help page have to say so, and show how a deployer clears it (a call of the admin API's attack-detection).
- The log warns that `Full scope allowed` is deprecated, and every client of the trial had it on. JDUB's clients are made with it off, and whether a token then still carries what JDUB needs was not tried.

**What the trial did not cover.** The operator and its Secret, production mode with a fixed host name and TLS, PostgreSQL, two nodes, a Kubernetes API server reading the tokens, fine-grained admin permissions, smart cards, mail and recovery codes, the password grant carrying a code, a restore, an upgrade, FIPS mode, a Gateway in front, the console in a browser, rotation at real periods, and any load. [The trial note](KEYCLOAK_TRIAL.md) lists them and says what to repeat when the pin for Keycloak moves.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. One shared administrator login for all the deployers in every app | Your thought in 11 | The fewest accounts, and no name in any app's log. One leak opens everything, and NIST's AC-2(9) and IA-2(5) and SAM's own note go against it. What I keep from it is that nobody makes accounts by hand |
| B. Accounts made by hand in each app by each administrator | What most small teams do | No code. People drift from the file, a leaver is forgotten in some apps, and nothing is audited. It is the opposite of "simple and automatic" |
| C. Keycloak edited in its own console as the source of truth | Decision 21 turned it down | Fewer parts. A change has no gate and no second signer, the only record is Keycloak's admin events, and a rebuilt DSOP loses its people |
| D. SAM calls the apps with the administrator's own token and no gate | The shortest path | The fastest. It skips the approval and the second signer that CM-3 and CM-5(4) point to, and puts an administrator's token in a web app. Not recommended |
| E. A broker that gives short-lived sessions to apps, so nobody sees a local administrator's password | The best on paper for apps with no sign-in of their own | A new service that holds administrator credentials, to be built and tried. Later |
| F. A default password for the first start, changed at the first sign-in | Your thought in 4 | The simplest to explain. It is the same on every install, so anyone who has read the documentation can sign in to a new DSOP before its owner does. A published password is a known one |

**Order of work.** Each step ends with something you can run. None is done.

1. M3b: the first start. Keycloak with a random one-time administrator, shown once and deleted with its Secret, the removal when a deployer has a second factor and at 72 hours, and the recovery with `bootstrap-admin`. 26.8.2's pages are read (17 Nov) and its first start was tried alone on 18 Nov (above), so what is left is the first start with the operator, in the management cluster that M1d makes, with the network off.
2. M3b: the realm template with `/platform/deployers` and the tenant groups, the minimum password length, the copy of the browser flow with the second factor required, the closed password grant and `Full scope allowed` off, and in each environment the deployers' binding, the owner, developer and viewer bindings (`view` only in prod) and the guard policy's exemption.
3. M3b: a service identity and secret for each app that is installed, its replacement, and the check that no vendor default works, for Keycloak and Gitea first.
4. M5: each app's adapter as the app is installed (GitLab, the logging and metrics stores, the findings store), with the floor and the waiver check in the gate.
5. M9: the Users screen's request flow in SAM's JDUB view, as the person, in their name and through the gate.

The acceptance added to M3b: on the M1 cluster with the network off, the first start prints a credential once, and a search of the cluster's Secrets, the logs and the repository does not find it after the start. The first `apply` makes the named deployers. When a deployer has a second factor the temporary administrator is gone, and one that nobody used is gone at the timer's limit, which the test shortens. A deployer reaches the administrator pages of Keycloak and Gitea and a tenant's owner reaches neither. The check of vendor defaults is refused for each app installed. A request from a person who is not a deployer is refused and writes nothing. A person added through the gate has an account in each app that the file lists, and the record names who asked and who signed. `revoke --now` ends the person's sessions. In the prod environment the bindings give an owner, a developer and a viewer `view` and nothing more, and in dev and staging they give `admin`, `edit` and `view`. The part that needs a real prod, that an owner's change arrives only through the pipeline and the gate and that a `kubectl apply` by them is refused, is tested in M7. Replacing a service secret leaves the apps working.

| Question | Answer |
| --- | --- |
| Recommended | Three rings and one file. The machine's accounts on a laptop or a bastion. The deployers as the only administrators of the platform's apps, by one group. Owner, developer and viewer for a tenant, with an owner limited to their own space. People added by a deployer, through the gate, and made in each app by the reconciler with a service identity that nobody signs in with. A random one-time first credential, no surviving default, and a check for it |
| Alternatives considered | A shared administrator login (A). Accounts by hand (B). Keycloak as the source (C). SAM calling the apps with no gate (D). A broker (E). A fixed default password (F) |
| For | One group says who administers the platform, and one file says who everyone else is. Nobody makes accounts by hand and no password is the same on two installs. Each person is named in each app's own log for what they do there. A customer cannot mistake their own role for a platform one. A change to who may do what passes the same gate as any other change, with who asked and who signed on the record. It reuses decisions 21 and 25 and adds no running service |
| Against | A deployer is very powerful: `cluster-admin` everywhere and every app's administrator, so the few people matter, and the second signer is the only brake in staging and prod. `cluster-admin` outranks the apps' own roles where they run. A sealed local administrator is a shared account at rest, and the way to ask for it is a procedure and not a lock. The temporary administrator is a weakness for up to 72 hours. Every default and every check depends on each app's own behaviour, and I read none of it. In prod a tenant's owner cannot fix something by hand: an urgent change waits for the pipeline and the gate, because the break-glass credential of decision 2 is never a customer's |
| Cost and resources | Nothing new runs. The groups, the rename and the password rule cost nothing to run. The check after a deploy is a short job for each app, and its time is not measured. The reconciler grows by one adapter for each app, which is code to write and test, and its size is not estimated |
| Operations and upkeep | An app's version bump re-runs its adapter and its default check, because a new version may bring a new default or a new role. The 90-day replacement and the 72-hour removal are timers that log what they do. `audit` lists accounts and bindings that the file does not name, and any administrator who is not a deployer |

**Not checked.** Most of this is not tried: the trial of 18 Nov covers Keycloak alone. What I read at first is Keycloak's 26.6 page on the first administrator and its recovery, Keycloak's 26.2 release notes, a mirror of its page on password policies, two items of DISA's Application Security and Development STIG, and the text of NIST's AC-2(9), IA-2(5), CM-3 and CM-5, from Cloudaware's copy of Rev 5, and the titles of CM-5(4) and CM-5(5). The NIST pages are a third party's copy and the STIG pages are STIG Viewer's. Later the same day I read Keycloak 26.8.2's own documentation source and its operator guide, the files and pages of Gitea, Grafana, DefectDojo, CouchDB, Garage, step-ca and GitLab, and Kubernetes' page on RBAC, and I listed the files of the 26.8.2 release and read some of the text inside its program files, without running anything. On 17 Nov I tried to start that release in my sandbox, with the SHA-1 of the file checked against the one published beside it. The sandbox's safety check refused to let the downloaded program run, and I did not work round it. You approved the trial on 18 Nov and I ran it then, alone and outside Kubernetes ("The trial of Keycloak 26.8.2", above). Open from this decision:

- Keycloak 26.8.2 as it behaves with its operator. Its bootstrap options and its recovery command are tried alone (the trial), and its operator's Secret is read in its documentation source and not tried. What the operator does at a restart after that Secret is gone is not on the pages, and I did not try it. A realm's password policy does reach a person's first password (the trial).
- Whether the realm enforces a minimum password length of 15: the page lists no such policy and the program file has one named "Minimum Length", so I expect it to work. And whether a second factor can be required of everyone with a role in an app: the default flow does not do it, and the page says that a flow with the step set to required, or the `Configure OTP` required action, does. Both are tried (the trial): `length(15)` is enforced, and the copy of the flow makes everyone set up a second factor. A smart card or WebAuthn as the second factor is not tried, and the copy has them off.
- How the deployers administer the `jdub` realm while the temporary administrator lives in the master realm: read. The roles of the realm's own `realm-management` client, given to a group, make its members administrators of that realm only, through the realm's dedicated console, and the page says to make people in a realm other than master. That they can do all of it with no account in master, and that a person with no such role gets nothing there, were tried through the admin API only (the trial): a deployer has the API for `jdub` and 403 for `master`, and a maintainer with no such role has 403. The console was not opened.
- That Keycloak's admin API shows a person's second factor (the recovery page lists credentials by type) and that a mapper puts a person's attributes into the token (the page on mappers says that mappers pull user metadata into a token, and I did not read which mapper types do it for groups and attributes) are read. The first is tried (the trial: the admin API lists a person's credentials by type, `password` and `otp`), and so is the groups claim of a mapper. A mapper for a person's attributes is not tried. That the first password can be passed in for one start without being left in a Secret is answered by the operator's page: as I read it, with the operator it cannot, and JDUB deletes the Secret.
- Each app's own default administrator and its switch for local sign-in: read for the eight apps of the table, and the switch only for Gitea and Grafana. The rest of the 63 apps in the list are not read, and the list that the check tries is a start.
- GitLab's Owner role in a subgroup against Maintainer: read on its permissions page (question 6), not tried.
- Mattermost and Jira: not in JDUB's list, and I read nothing about them.
- How a replaced secret is sealed and stored: SOPS in Git, which has a gate, or in the cluster only. For a Keycloak client, its own rotation is read, above, and was tried at short periods (the trial).
- That asking for a sealed local administrator's password with a person's own sign-in, seeing it once and having it replaced after, can be built as I describe. It is a design.
- `cluster-admin` and an app's Secrets and pods: Kubernetes' page on RBAC says that `cluster-admin` "allows super-user access to perform any action on any resource", that `edit` "allows accessing Secrets and running Pods as any ServiceAccount in the namespace", that `view` does not allow viewing Secrets, and that a role or a binding can be made only by someone who already holds what it gives or has the `escalate` or `bind` verb. That a JDUB cluster behaves so with decision 21's bindings is not tried.
- That SAM, acting as the person, can push a branch and open a merge request in the tenant's GitLab with the person's own credential, and that the tenant's pipeline then carries the change to prod through the gate. It rests on decisions 16 and 25, and none of it was tried.
- What the trial of 18 Nov did not cover: the operator and its Secret, production mode with a fixed host name and TLS, PostgreSQL, two nodes, a Kubernetes API server reading the tokens, fine-grained admin permissions, smart cards, mail, the password grant carrying a code, a restore, an upgrade, FIPS mode, a Gateway in front, the console in a browser, rotation at real periods and `Full scope allowed` switched off ([the trial note](KEYCLOAK_TRIAL.md)).
- The 15 characters and the 72 hours are the STIG's figures. The 90 days, the names of the groups and the roles, and the defaults of the questions are my picks.

## Decision 27: A small management cluster: JDUB makes it first, it holds the sign-in and the maintainers' Git, and SAM may start it after asking

*Added on 18 Nov 2026 from your messages that morning. You confirmed the design in the recommendation below by answering "yes identical shape everywhere" and "and lets do the small management cluster" to my summary of it. Its five questions are open. Nothing of it is built, and nothing about the cluster itself is tried: the Keycloak that it holds was tried alone, outside Kubernetes, on 18 Nov 2026 ([the trial note](KEYCLOAK_TRIAL.md)). It amends decisions 2, 21, 25 and 26, and where it differs from them it wins.*

*Amended by decision 28 on 18 Nov 2026: the management cluster also holds, at production level, a service mesh (Istio's ambient mode) and the SIEM (Wazuh), and its metrics, logs and runtime security, which every cluster has, are named as part of it. Its machine count of four stays, and the size of its three nodes is for M5b to set once the memory table has rows for both. Where this decision and decision 28 differ, decision 28 wins.*

*Amended by decision 32 on 4 Dec 2026: `jdub init` makes the management cluster, with a choice of provider (this computer, or a named provider that makes machines, or joining one that already runs) and of shape (light or HA). The cluster also holds the secrets store and the center of every cluster's metrics, logs and traces. SAM asks one question when it creates the cluster and starts it by itself after that, so the sentence that SAM never makes it becomes: SAM never contains the logic that makes it. Where this decision and decision 32 differ, decision 32 wins.*

**Recommendation: make a small management cluster the first thing JDUB makes, in every shape. It holds Keycloak, with one realm and one issuer for every cluster and app, and Gitea, the maintainers' forge, and nothing that runs a customer's code. It has the same shape on a laptop, where it is one node beside the working cluster, and in production, where there is one for each DSOP, never shared between networks or impact levels. JDUB makes it and runs it, and works fully without SAM. SAM is an optional client of it: it finds the address in the instance record, signs in through it and uses its Git with no step of the person's, and, after asking one question, may start a management cluster that exists and is stopped. SAM never makes one and never starts anything else this way.**

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Thinking about this, traditionally I've seen the DSOP, dev, staging, prod, Keycloak living in DSOP. Since Keycloak is meant to be the gatekeeper for all users, should there be a small management cluster? Not just for Keycloak but to start. Keycloak and some other apps can then possibly live outside of DSOP. All users including system maintainer devs can be controlled using it. With SSO not needed only for customers? So maybe when SAM starts up a small management cluster, Keycloak, Gitea, maybe runs there and can communicate with all future clusters and federate it out?"
2. "JDUB starts the management cluster, SAM uses it."
3. "Again, all this code would not need SAM and can run without it on its own, but SAM incorporates it automatically."
4. "JDUB's design would always start with that management cluster, SAM may need to autostart that part when running, possibly?"
5. "Yes, identical shape everywhere." (Your answer to my question whether a laptop gets it too.)
6. "And let's do the small management cluster." (Your answer to my summary of the design.)

**What I read into it.**

1. Keycloak and Gitea have sat in the DSOP in decisions 2, 21 and 25. Your question is whether the gatekeeper for everyone should live in a small cluster of its own, with Gitea beside it, so that a laptop, the DSOP and every environment sign in to one place. I read "SSO not needed only for customers" as: everyone signs in through it, maintainers and developers too, which decision 21 already says.
2. "Communicate with all future clusters and federate it out" is one realm and one issuer, trusted by each cluster's API server and each app (decision 21), with a client for each cluster. The trial saw what such clients' tokens carry: the audience is the asking client, the group claim holds full paths, and a token lives 300 seconds. It had no API server to read them.
3. "JDUB starts the management cluster, SAM uses it" and "would not need SAM": it is JDUB's, `jdub up` makes it, and `jdub` does all of it with SAM absent. SAM uses what is there.
4. "Always start with that management cluster" is the first thing `jdub up` makes, in every profile. Your answer to my question about a laptop was identical shape, so a laptop has two clusters, and what that costs there is not measured (question 1).
5. "SAM may need to autostart that part when running, possibly" I read as a wish and not as a firm rule, and I made it the smallest thing that answers it: one question, for one cluster. The description of SAM's helm module says that nothing is run until a person presses a button, and the answer to question 6 under "Decisions I need from you" says that SAM starts JDUB only when you press its button.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | Keycloak is the gatekeeper for all users, and some apps can live outside the DSOP (1) | A management cluster of its own, with Keycloak and Gitea in it |
| 2 | It talks to every cluster and federates out (1) | One realm and one issuer for all, with a client for each cluster (decision 21) |
| 3 | JDUB starts it and SAM uses it (2) | `jdub up` makes it. SAM finds it in the instance record |
| 4 | The code needs no SAM, and SAM incorporates it automatically (3) | `jdub` alone does all of it. SAM's side is a read of the instance record and one question |
| 5 | JDUB's design always starts with it (4, 5) | It is made first in every profile, laptop included |
| 6 | SAM may autostart it when running (4) | After one question, and only a management cluster that exists and is stopped |

### The design

**What it holds, and what stays out.**

| In it | Why | Left out | Why |
| --- | --- | --- | --- |
| Keycloak with its own PostgreSQL: the realm `jdub`, the group `/platform/deployers` and the other groups (decisions 21 and 26) | One issuer for every cluster and app, and what nobody can sign in without | GitLab, the tenant runners and anything that builds or runs a customer's code | Customer code never runs in the cluster that holds the sign-in. These stay in the DSOP (decision 25) |
| Gitea with its own PostgreSQL: the `jdub` and `config` repositories and the maintainers' teams (decision 25) | The maintainers' forge, for whoever changes JDUB's own work | Flux's source | Flux keeps reading the OCI artifact on the ops host (row 8 of the table of changes), so no cluster waits for this one to repair itself |
| The cluster's own Gateway, its names, its certificate from an intermediate of its own (decision 6), and the backups of both databases | What these two need to be reached and to be kept | SAM and its workspaces, the release gate, the findings store | These are the factory and stay in the DSOP |
| | | Anything that makes clusters, such as a Cluster API hub | This cluster makes none. JDUB's own `up` makes every cluster |

The Gitea runner stays on an ops host (decision 8), because a runner executes code. It fetches its jobs from Gitea through the `git` opening below.

**Its shape.**

| | A laptop | Production level |
| --- | --- | --- |
| How many | One, beside the working cluster | One for each DSOP. Never one for two DSOPs, and never one across networks or impact levels |
| Nodes | One node container, through the same adapter as the working cluster (CaiN) | Three nodes with combined roles, in three failure domains, and an ops host of its own: four machines, a design count |
| Network | A container network of its own | A segment of its own, `mgmt` |
| Made by | `jdub up`, before the working cluster | `jdub up` for the site, before the DSOP |
| Sizes | The light preset | Production sizes for what it holds, which is two apps and their databases |

I count production level as five clusters from here on: the four of decision 2 and this one. Decision 2 keeps its four, and its rows that this changes are reworded in this pass. A smaller shape never drops it: Profile A is two clusters, and the management cluster is never merged into another, because the point of it is to be the one cluster that holds no customer code and can be up when the others are down.

Never shared across networks or impact levels, because Keycloak is the one issuer: a management cluster that two networks, or two impact levels, share would be a way across a segment that decision 2 denies by default, and a breach of it would be a breach of both. Each DSOP has its own realm and its own people. Question 5 asks about two DSOPs on one network at one impact level.

**Who administers it.** Its own API server does not take Keycloak's tokens, because it holds Keycloak and must not be locked out by its own sign-in being down. `cluster-admin` there is the deployers' alone, and they come in by the break-glass way of its ops host, which a person unseals with keys held outside JDUB and every use of which is logged (decision 2). That is stricter than an environment, where a maintainer has `cluster-admin` (decision 21). A maintainer who is not a deployer has no access to this cluster itself, only the ordinary roles that the access file gives in its apps, such as their Gitea teams. Question 3 asks whether Keycloak sign-in may be added as a second way.

**The openings.** One new segment, `mgmt`, in the file of decision 2. The `sign-in` opening now goes to it, from the DSOP as well as from the environments, because the DSOP's own apps sign in there. A new opening, `git`, lets the runners on the ops hosts fetch jobs from Gitea and clone the `jdub` and `config` repositories. Nothing else crosses, and the management cluster starts no connection of its own into another segment. The admin paths of Keycloak and Gitea are for the DSOP's runner and the maintainers' bastions only, which a rule of the cluster's Gateway makes. That rule is a design and is not tried.

**When it is down.** New sign-ins stop everywhere, in the DSOP, in every environment and on a laptop, and so does the maintainers' Git. What keeps working: the clusters and their apps, a token or a session that was issued until it ends (a token lives 300 seconds in the trial), Flux reading its artifact on each ops host, and each ops host's break-glass way. Decision 2 had new sign-ins depend on the DSOP, and now they depend on this cluster. It is the one cluster that every sign-in waits for, so it gets three nodes in production, backups and a restore drill from the start.

**What it costs.** At production sizes it adds four machines (three nodes and an ops host), a design count and nothing measured: 27 or more became 31 or more, and the smallest honest shape of 12 machines became 16. On a laptop it adds one node container. The memory of a second control plane on a laptop is not measured, and I promise no laptop figure until M1's memory table has rows for it (RKE2 and k3s, with and without Keycloak and Gitea running in it). Keycloak's database needs backups: the access file rebuilds people, groups and roles, and not what a person set for themselves, which is their password and their second factor, so a rebuilt person starts again with a temporary password and a new second factor (decision 21, and the trial). So the backups of decision 9 hold both databases, and the restore drill restores them (M4).

**SAM's part.** All of this is SAM's own plan and none of it is built.

1. **It finds it.** The instance record names the management cluster and its address (M1d gives it a `kind` of its own), and `jdub clusters --json` (decision 19) lists it. SAM reads that like any other cluster.
2. **It uses it.** On a laptop or a bastion, SAM in `os` mode reads the Git credential from the folder of decision 25 and uses the Gitea in the management cluster, and the person types nothing. SAM's own identity stays the machine's accounts (ring 1 of decision 26). In a DSOP, SAM's session pod signs in through Keycloak as the person (decision 26).
3. **It may start it, after asking.** When SAM in `os` mode needs it and finds that it exists and is stopped, it asks one line: "The management cluster (sign-in and Git) is stopped. Start it?" with Yes, Always and Not now. Yes starts it once. Always remembers `auto`. Not now leaves it stopped, and SAM works without it and says what is missing. The setting is `ask` (the default), `auto` or `off`, and is remembered in the person's own SAM settings (`~/.config/sam/env`). The words SAM passes to `jdub` for this are a setting, like the helm's others (SAM's `vars/jdub.env`).
4. **What it never does.** It never makes a management cluster: `jdub up` does, and the helm's button, which a person presses, runs it. It never starts another cluster this way, the working cluster included. It never starts it in `sam run` or in any unattended job, because there is no person to ask. It never starts it in a DSOP, where SAM runs in a cluster that depends on it.
5. **What it needs.** `jdub` has to be reachable from where SAM runs. When it is not, SAM says so in one line and starts nothing.

This loosens a sentence in the description of SAM's helm module (`core/jdub/helm.py` in SAM's tree), "Nothing is run until a person presses a button (or an app is tested)", and one of `WITH_SAM.md`, "only when you press a button or an app is tested". Neither text changes until SAM's part is built. With `ask` as the default a person still answers before anything runs, which keeps it in spirit, and `auto` is the person's own choice, made by pressing Always.

**What changes elsewhere.**

- Decision 2: a note at its top, and its rows for identity and forge, what runs in the DSOP, what happens when the other side is down, "Fewer clusters", the segment file with `mgmt`, the `sign-in` opening and a new `git` opening, the machine counts and the Cluster API alternative are reworded in this pass.
- Decision 21: a note at its top, the issuer, the line that said a laptop leaves Keycloak off, and the table of where Keycloak runs are reworded. Whether Keycloak runs by default on a laptop is question 1 here.
- Decision 25: a note at its top, and the laptop paragraph, which said Keycloak off and Gitea in the one cluster.
- Decision 26: a note at its top, and the lines on which cluster holds `cluster-admin` and runs which app. The trial of Keycloak that it lacked is its new subsection.
- Milestones: M1d is added after M1c, and makes the management cluster. M2 installs Gitea into it, M3b installs Keycloak into it, M4 backs up both, M7 makes it in a segment of its own with three nodes, and M9 gets SAM's question and start.
- The people's pages: `ROADMAP.md` and `README.md` say fourteen milestones and name M1d, and the page on production level in the documentation plan says five clusters, with a new page on the management cluster. The apps page and the standards page are made from data. Their places are Profile A, the DSOP, the three environments, the ops host and the pipeline, and have none for the management cluster, so a new line under "What this page does not say" says that Keycloak and Gitea belong in the management cluster, and M1d adds the place and makes the pages again. Their counts of clusters and the line on what stops when a cluster is down are corrected in the data now.
- SAM's roadmap gets a row for the question, in SAM's next update, in SAM's tree and not in this record.

**Open questions.** Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Does a laptop's management cluster run Keycloak by default? | Yes, which is identical shape. If M1d's memory rows say that the 6 GB target does not fit, Keycloak is off until it is turned on, which was decision 21's default, and the cluster stays | How much of a laptop's memory `jdub up` takes. Keycloak's own sizing page gives 1,250 MB of RAM for a pod with the realm caches and 10,000 cached sessions (decision 21). The trial's process in development mode, with the embedded database and no load, was about 490 to 560 MiB resident, which is not JDUB's configuration and says little about it |
| 2 | How does the first person sign in on a laptop? | As in a DSOP: a one-time credential that `jdub up` prints once, at least 15 characters and a second factor at the first sign-in. Decision 26's row for a laptop is about SAM's own identity, and Keycloak still needs a first administrator | A laptop that keeps the machine's account and Gitea's one-time password, as decisions 25 and 26 had it, is lighter and is not the same shape |
| 3 | May the management cluster's API server also take Keycloak sign-in, as a second way for deployers? | No: break-glass only | Whether a deployer can use `kubectl` there with their own token. A second way that depends on Keycloak does not work when Keycloak is what is broken |
| 4 | Is `auto` a setting that SAM offers at all? | Yes, set only by Always or in the person's own file | Whether SAM may start the cluster with no question, which is the widest loosening of the helm module's sentence. `off` and `ask` stay either way |
| 5 | May two DSOPs on one network at one impact level share one management cluster? | No: one for each DSOP | A shared one would hold two realms and need your word that the two sit together. Decision 2's rule against shared clusters does not allow it by default |

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. Keycloak and Gitea in the DSOP, as decisions 2, 21 and 25 had it | No second cluster, and Keycloak off on a laptop | Four machines fewer. The sign-in lives inside a cluster that it gates, so when the DSOP is rebuilt nobody signs in anywhere, and a laptop's shape differs from production's |
| B. A management cluster that also makes the others (a Cluster API hub) | One place that holds every cluster's definition | A bootstrap problem on a laptop, which is why decision 3 left it out. Here the cluster makes nothing |
| C. One management cluster for every network and impact level | One sign-in for all | A way across segments that decision 2 denies by default, and a breach of it is a breach of all |
| D. Keycloak and Gitea as containers on each ops host, with no cluster | No second cluster, and light | No high availability and no operators for their databases, and the ops host is built to be small (decision 2) |
| E. SAM makes and owns it | SAM brings it up when it runs | You said JDUB starts it and the code runs without SAM, and a SAM that makes clusters is option B again |
| F. SAM starts any stopped cluster of JDUB's | Handy | It runs things that the person did not ask for. Not recommended |

**Order of work.** Each step ends with something you can run. None is done.

1. M1d: `jdub up` makes the management cluster first and the working cluster after it, the instance record names it, `jdub clusters` lists it, and it can be stopped and started alone. How two clusters share a laptop's host ports for the Gateway is settled here.
2. M2: Gitea installs into it, with its own PostgreSQL, and the runner on the ops host reads it through the `git` opening.
3. M3b: Keycloak installs into it by its operator with its own database, with the realm template that the trial found (the 15-character rule, the copy of the sign-in flow with the second factor required, the password grant closed for every client, `kc-admin-api` on each client that calls the admin API, brute-force protection, `Full scope allowed` off), and the other clusters' API servers trust it.
4. M4: the backups of both databases and the restore drill.
5. M7: three nodes, a segment of its own, the openings and the break-glass way, tried.
6. SAM's plan: the read of the instance record, the one question, and `ask`, `auto` and `off`, with the list of what it never does.

The acceptance of M1d is in the roadmap table.

| Question | Answer |
| --- | --- |
| Recommended | A small management cluster, made first by `jdub up` in every shape, with Keycloak and Gitea in it and no customer code. One for each DSOP. Its administration by the ops host's break-glass way alone. SAM as an optional client that may start it once asked |
| Alternatives considered | Keycloak and Gitea in the DSOP (A). A Cluster API hub (B). One cluster for every network (C). Containers on the ops hosts (D). SAM makes it (E). SAM starts any cluster (F) |
| For | The sign-in is up when the DSOP is down or being rebuilt. Customer code never runs beside it. A laptop has the same shape as production, so what is tried on a laptop is what runs. JDUB needs nothing of SAM. Nobody has to remember to start the sign-in before the Git |
| Against | Another cluster to run on every shape: four more machines at production sizes, and a second control plane on a laptop that has not been measured. It is one cluster that every sign-in waits for. Its only way in for an administrator is break-glass, which is slower for the deployers than a token and rests on keys that are held outside JDUB. SAM's start loosens a line that the description of SAM's helm module made firm |
| Cost and resources | Four machines at production sizes, a design count. On a laptop, one more node container, with Keycloak and Gitea and their two databases in it, unmeasured. The cost of building it is a milestone of its own, M1d |
| Operations and upkeep | One more cluster to upgrade, and it goes first at an upgrade, because the others sign in to it. Keycloak's database and Gitea's are backed up and restored in the drill. The deployers are the only people who administer it |

**Not checked.** Nothing about the cluster is built or tried. What I tried is Keycloak 26.8.2 alone, outside Kubernetes ([the trial note](KEYCLOAK_TRIAL.md)). Open from this decision:

- That a second control plane fits on a laptop with the working cluster, and what it costs: its memory, whether CaiN can run two clusters on one engine (M1 ran one), and whether Keycloak and Gitea and their databases fit the 6 GB target at the same time.
- How two clusters share a laptop's host ports for the Gateway. Decision 2 has the laptop's Gateway on host ports, and two clusters cannot both take port 443. M1d settles it, and I have not designed it beyond that.
- The segment, the two openings and the Gateway's rule on admin paths, which are design.
- Whether SAM's repair agent and the dashboards read the management cluster: the `read` opening goes to the environments only, and a management cluster that nobody can see from outside is a cost of keeping it apart. I have not decided it.
- That the other clusters' API servers take tokens from a Keycloak in another cluster, with the audience of each cluster's client, the prefix and the user rules. The trial saw the claims and had no API server.
- That the break-glass way alone is workable for a deployer, and what a deployer does while it is the only way.
- The machine count of four, which is a design count.
- SAM's side: how it knows that the cluster exists and is stopped, the question, the three settings and the list of what it never does. It is SAM's own plan, and it is not built.
- Everything that the trial left open about Keycloak: the operator and its Secret, production mode with a fixed host name and TLS, PostgreSQL, two replicas, a restore of its database, and fine-grained admin permissions.

## Decision 28: Watching the management cluster: its logs and metrics, a mesh and a SIEM, all of them JDUB's and none of them SAM's

*Added on 18 Nov 2026 from your messages that morning, and from your answer to a question of mine about images. You asked for logging and monitoring, a security mesh and an open-source SIEM in the management cluster, and confirmed that they belong to the JDUB deployment that starts with that cluster, apart from SAM. Its six questions are open. Nothing of it is built, and nothing of it is tried: what I did is read the projects' own pages, which "What I checked and what I did not" lists. It amends decisions 2, 4, 12 and 27, and where it differs from them it wins.*

*Amended on 3 Dec 2026, at your yes to question 11 of the cluster map (draft 6, answer 23): Wazuh itself still runs no active response, and that is unchanged. A SOAR, Shuffle (AGPL-3.0, with an OpenSearch of its own), is added to the management cluster beside the SIEM, and it may respond to what Wazuh reports, within a setting, `soar.response`: `notify` (messages and tickets only), `approve` (the default: it proposes, and a person approves anything that changes a cluster or a machine) or `automatic` (it makes the change itself, and the checker prints a note for it). It starts no connection into another cluster (decision 2): what it proposes is a pull request to the fleet files or a ticket, and the usual release path applies it. Nothing of it is built or tried, and nothing I read shows that Shuffle runs with no internet. Where this decision says that nothing responds on its own, this amendment wins; where it says that Wazuh runs no active response, that still holds.*

*Amended on 4 Dec 2026: the entry is Istio's gateway in every cluster (decision 4, amended the same day), so the sentence below that said Traefik stays the entry is replaced, and M5b no longer asks how Traefik's traffic meets a mesh pod. Question 2, whether the other four clusters take the mesh, is also moved: the sample of the fleet file sets the mesh to `ambient` in all five clusters, which the cluster map of 3 Dec treated as accepted unless you said otherwise, and M5b still measures what it costs on a node before the gate passes the images.*

*Amended by decision 32 on 4 Dec 2026: the metrics, logs and traces of every cluster are collected in the management cluster as well, over a one-way opening beside `events`, and each cluster keeps a short store of its own. Row 44 of the table of changes said to keep each cluster's own metrics and logs, and decision 32 gives its reasons for reversing the part about collecting them. Where this decision and decision 32 differ, decision 32 wins.*

**Recommendation: give the management cluster the same watching as every cluster, a service mesh of its own, and a SIEM that collects the security events of every cluster in one place. Its metrics, logs and runtime security are already there, because the platform layer is built once for each cluster. Decision 27 left them out of its list of what the cluster holds, and this decision says they are in. The mesh is Istio's ambient mode and the SIEM is Wazuh. Both are Core apps of JDUB, made by `jdub up` in the management cluster at production level and off on a laptop unless it asks. Neither is in SAM, whose image and memory do not change. Every image goes through the one gate of decision 13 whatever its source, and no image has to come from Iron Bank.**

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Also a note to add, even in the management cluster, logging and monitoring tools and a security mesh, since it is still a cluster. This could be a good time to add an open-source SIEM tool like Wazuh or something similar to Splunk that's free and open source."
2. "All that stuff can be part of JDUB deployment that starts with the management cluster, which, if I'm not mistaken, will be a separate container from SAM that is independent, correct? So that still keeps SAM lighter weight, as long as it all works air-gapped."
3. "Hence a full SAM deployment would be all the separate packages, images, plugins, etc., and SAM container and the JDUB container."
4. "It doesn't need to come from Iron Bank as long as our release pipelines scans all images, patches, STIGs, hardens and mitigates CVEs before a release, unless it's best to do it, since Iron Bank already does that partly." (Your answer when you asked whether the images for Keycloak, Istio and the rest still come from Iron Bank.)

**What I read into it.**

1. "even in the management cluster, logging and monitoring tools": every cluster's platform layer already has VictoriaMetrics with its alert component, VictoriaLogs with Fluent Bit, and Falco (decision 4 and the target architecture, where the stack is built once for each cluster). The management cluster has them with stores of its own, and Grafana from Profile B up. Nothing is added for this part, and I say it here because decision 27's list of what the cluster holds named only what is particular to it.
2. "A security mesh, since it is still a cluster": decision 4 left the mesh out of the base (row 14 of the table of changes). I read your reason as the one you gave for the other tools: this is a cluster, and the one that holds the sign-in and the maintainers' Git, so a connection between two of its pods deserves an identity on each end and a rule that names who may call whom. I made it Istio's ambient mode and put it in this cluster first. Whether the others follow is question 2.
3. "an open-source SIEM tool like Wazuh or something similar to Splunk that's free and open source": one place that collects security events from every node, applies rules to them, keeps them searchable and shows alerts, as the paid products do. Below I compare seven ways of getting that.
4. "A separate container from SAM that is independent": yes, with one precision. It is a separate cluster, made by JDUB's own container (the toolbox with `jdub`, the seed and the kit, decisions 15, 18 and 23). SAM's image and memory do not change. The weight lands in JDUB's seed, which carries more images and charts, and on the machines that run the cluster.
5. "A full SAM deployment": I read it as three things that ship apart: SAM's container; the separate packages, images and plugins that are installed beside it from signed bundles; and JDUB's container. What SAM's own plugins are is SAM's plan and not this record's.
6. "As long as it all works air-gapped": it is the rule for everything here. Every image goes through the gate and into the seed, and the SIEM's content that changes, its vulnerability data, arrives as a bundle through the intake (decision 9).
7. Images: decision 13 already says what you said. The default is the upstream project's own image, pinned by digest and taken through the whole gate, and Iron Bank is chosen per image where it is the better start. This decision changes none of it.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | Logging and monitoring in the management cluster too (1) | Already so: its platform layer is every cluster's, with stores of its own |
| 2 | A security mesh there too (1) | Istio's ambient mode in the management cluster at production level, with certificates from JDUB's own CA |
| 3 | A free, open-source SIEM (1) | Wazuh in the management cluster, fed one way by an agent on every node and ops host |
| 4 | Part of the JDUB deployment that starts with the management cluster (2) | Core apps of the management cluster, installed by `jdub up`, with nothing of them in SAM |
| 5 | SAM stays lighter (2) | SAM's image and memory unchanged. The weight is JDUB's seed and the cluster's machines |
| 6 | All of it works air-gapped (2) | Every image through the gate into the seed. The SIEM's vulnerability data comes through the intake |
| 7 | A full deployment is SAM's container, the separate packages, images and plugins, and JDUB's container (3) | Written down below as the shape of a deployment |
| 8 | An image need not come from Iron Bank if the pipeline does the work, and may where that is best (4) | Decision 13 as it stands: upstream by digest through the gate by default, Iron Bank per image |

### The design

**What watches what.**

| What | Where | Which program | State |
| --- | --- | --- | --- |
| Metrics and alerts | Every cluster, with its own store | VictoriaMetrics with its alert component, and Grafana from Profile B (decision 4) | Designed already. The management cluster has them as the others do |
| Logs | Every cluster, with its own store | Fluent Bit and VictoriaLogs (decision 4) | The same |
| Runtime security | Every cluster whose kernel can load it | Falco (decision 4) | The same. Its alerts also go to the SIEM |
| Service mesh | The management cluster at production level. The other clusters by question 2 | Istio's ambient mode: istiod, the Istio CNI node agent, a ztunnel on each node, and a waypoint proxy only where a rule needs layer 7 | New |
| SIEM | The management cluster | Wazuh: the server (a master and workers), the indexer and the dashboard | New |
| Agent | Every node of every cluster and every ops host | The Wazuh agent | New |

**Where the images come from.** Decision 13 says it, and this adds only the new apps. Every image below is taken through the gate's steps, which are fetch, harden, scan, mitigate, workload checks, smoke test, evidence and signature, and the record shows where each came from.

| App | Default source | Iron Bank | What I read |
| --- | --- | --- | --- |
| Istio | The project's own images, by digest | Search listings show Istio projects there. I opened none and read no versions | Istio's page of patched versions lists 1.32.0 and later, 1.31.4 and later and 1.30.8 and later as having no known CVEs. The gate scans and mitigates for itself all the same |
| Wazuh | The project's own images, `wazuh/wazuh-manager`, `wazuh/wazuh-indexer` and `wazuh/wazuh-dashboard`, which its Kubernetes page names, by digest | I found no Wazuh image there | Nothing about its signatures. Step 1 verifies one where there is one |
| Keycloak, Gitea and the rest | As decision 13 says | The same | |

**The mesh.**

*What it gives.* Mutual TLS between pods with an identity for each workload, and rules that say who may call whom. In the management cluster that means Keycloak's pods reach their own database and the Gateway's route and nothing else, Gitea's the same, the SIEM's pieces reach each other and nothing else, and nothing talks in plain text where a rule says strict. The default-deny network policy of decision 4 stays on. The mesh adds identity to what a network policy can say with addresses and ports.

*Why ambient.* Istio's overview says ztunnel is a per-node proxy, written in Rust, that does mutual TLS and layer 4 only, and that waypoints are optional Envoy proxies that run outside application pods and are heavier than ztunnel alone, so no pod needs a sidecar. Its 1.24 announcement marked ambient's core features (ztunnel, waypoints and the APIs) stable. BB core already runs Istio with the ambient node proxy (decision 1), so this is not a combination I invented. What it costs on a node I have not measured.

*Which release.* The newest minor is 1.32, announced on 9 Nov 2026, which supports Kubernetes 1.33 to 1.37, so RKE2 1.36 is inside it. 1.31 added a FIPS 140-3 policy, which its announcement describes as TLS 1.2 or later with FIPS-compliant cipher suites and the P-256 and P-384 curves. That is a policy and a build setting and not a validated module (decision 22). 1.32.0 is nine days old and has no patch release yet, so M5b takes the newest patch of 1.32 on the day it starts and records which it took.

*Certificates.* By default Istio makes a self-signed root, which decision 6 does not allow. Its page on plugging in a certificate authority describes an intermediate from your own root, put in a secret called `cacerts` in `istio-system`, and calls its own instructions demonstration only. So the management cluster's Istio authority is an intermediate that step-ca issues under JDUB's own root, renewed with the other certificates (decision 6). Not tried.

*Where it meets the rest.* Istio's gateway is the entry (decision 4, amended on 4 Dec 2026, which replaced Traefik). Its traffic does not use a service's waypoint unless the service carries `istio.io/ingress-use-waypoint` set to `true` and istiod's `ENABLE_INGRESS_WAYPOINT_ROUTING` is on, which defaults to off (Istio's page on waypoint proxies, read on 4 Dec 2026), so a rule that must hold for people coming in is set on the gateway as well, and M5b tries that. Istio's prerequisites page has notes for k3s and for Cilium, where Cilium must not be exclusive, and none for RKE2 or its default plugin, Canal. So whether Istio's CNI agent chains with Canal on RKE2 is not read anywhere I looked, and it is the first thing M5b tries.

**The SIEM.**

*What it is.* Wazuh is a server that analyses events with rules, an indexer that stores the alerts, a dashboard, and an agent on each endpoint. The newest 4.14 release in its release notes is 4.14.10, of 5 Nov 2026. The GitHub release list I could read was older than the notes and showed 5.0.0 Beta 5 as a pre-release. I did not confirm that no stable 5.x exists, so M5b reads both again before it pins. The main repository is the GNU GPL version 2 with an exception for linking OpenSSL, its quickstart page says its components are under GPLv2 and Apache-2.0, and its Kubernetes repository says GPLv2. JDUB's licence rule denies SSPL, BUSL, the Elastic licence, Commons Clause and proprietary licences, and none of those is here. JDUB runs it as a separate service and does not link to it, as it runs Garage, which is AGPL (decision 4).

*What it reads.* An agent on each node reads the node's authentication and system logs, watches files that must not change, reads Falco's alerts, reads the Kubernetes API server's audit log on a control-plane node, and reads the container logs of the apps that matter, so Keycloak's sign-in events and Gitea's reach one place. The server also checks packages against vulnerability data. Wazuh documents an offline update of that data: a snapshot zip that comes from its CTI API, which a connected builder downloads and the intake carries in (decision 9), and an `offline-url` entry in the server's configuration. The page I read stops after that first step, so the rest is unread.

*How its events arrive.* The agent opens a TCP connection to the server on 1514, which the architecture page says it does, and enrols with a service that the server offers on 1515. The messages use Wazuh's own protocol, encrypted with AES by default with 256-bit keys, and not TLS. So the manager has no need to open a connection into a node. The page does not say in so many words who opens the enrolment, and M5b's probe checks that nothing does from the manager's side. Decision 2 gets a new opening for it, `events`: the nodes and ops hosts of the DSOP and of each environment, to the management cluster, on 1514 and 1515. How those two TCP ports are put on the management cluster's entry, as a TCP route on the Gateway or as a node port, is not settled. M5b settles it and the segments probe tests it.

*Who sees it.* The SIEM holds the events of every tenant's nodes, so a customer sees none of it. Its dashboard signs in through Keycloak. Wazuh documents that by SAML, with a realm role called `wazuh-admins` sent in a Role list mapper as the attribute `Roles` for administrators, and a read-only variant. Decision 21 chose OpenID Connect for the apps, so M5b tries the documented way first and records what it found. Deployers administer it (decision 26). Whether a maintainer who is not a deployer reads it is the access file's say (decision 21).

*What it must not do.* Wazuh can run a script on an agent when a rule fires. Its reference says the option `location` can be the agent that saw the event, one named agent or all agents, with a caution against `all`, and that `disabled` is mandatory in every block, and the pages I read give no default. A manager that can run a script on every node of every cluster, with the agent's rights, which I expect to be root's, is a way across every segment and a wide one. So JDUB's configuration defines no active response, and a check in M5b fails a configuration that has one. Question 3 asked whether it may ever be on, and for Wazuh the answer is still no. (Amended on 3 Dec 2026: a SOAR may respond within `soar.response`, as the note at the head of this decision says. It does not run a script on a node through Wazuh.)

*The agent's own rights.* To read a node's files the agent needs read-only host paths and runs as root, and the workload step of the gate and Kyverno refuse both in an app namespace (decision 13). The agent's namespace is the one standing exception. It goes in the exceptions file with its reason, and it ends at each release and a person renews it. That is also why the manager is not allowed to give the agent commands.

*What it needs from a node.* Wazuh's Docker page asks the host to set `vm.max_map_count` to 262144 and names 65530 as the Linux default. The node image (layer 2) sets it on every management node. On a laptop the value belongs to the machine's kernel and not to a container, so the host kit sets it in JDUB's own WSL distribution (decision 18). Not tried.

*What it weighs.* For the three parts on one host and 90 days of alerts, Wazuh's quickstart gives 4 vCPU and 8 GiB of RAM for up to 25 agents (50 GB of disk), 8 vCPU and 8 GiB for 26 to 50 (100 GB), and the same for 51 to 100 (200 GB), and says larger sites should distribute. Production level is 31 machines or more and each is an agent, so it sits in the 26-to-50 row, and in the next once workers are added. A highly available indexer across three nodes takes more in total than one host's figure. Its Kubernetes page says the cluster must have at least 2 CPU units, 3 Gi of memory and 2 Gi of storage available, which is far under its own sizing table, so I read it as a floor for trying it and not a size to run. Its Docker page asks 8 GB of RAM, 4 cores and 50 GB for the host. That is more than the whole 6 GB laptop target of decision 12, so a laptop leaves it off (question 1).

**The cluster that every sign-in waits for.** Putting a heavy indexer on the three nodes that carry Keycloak and Gitea is the risk decision 12 names for combined roles: a busy workload can starve the rest. So Keycloak and Gitea get a higher priority class than the SIEM, the indexer runs on nodes with a label of its own and has limits, and the management cluster is never allowed to wait for the SIEM. If M5b's table shows that the three nodes cannot carry both with room to spare, I give the nodes more memory first, and the SIEM goes to a small cluster of its own (option C below) only if that is not enough.

**When a part is down.** If the SIEM is down, nothing else stops: the clusters, their own metrics and logs, sign-in and Git all work, and what an agent keeps while it cannot send I have not read, so M5b tests it. If the mesh is down it is another matter, because it sits between Keycloak and its database. A failed mesh is a failed sign-in, and that is the real cost of a mesh in this cluster. M5b tests sign-in and a Git push with istiod stopped, with one ztunnel stopped and with the mesh turned off by its one profile value, which is also the way back.

**Keeping events.** How long events stay is a profile value (question 5). The indexer keeps them searchable for a set number of days. An archive of the raw events goes to Garage with the backups of decision 9, so that a node that is lost or wiped has its security events kept elsewhere, which is what a central collector is for.

**What a full deployment is.** This is the shape you described, written so that it can be checked.

| Piece | What it is | Where it runs | Changed by this decision |
| --- | --- | --- | --- |
| SAM's container | The assistant, light and offline, as it is today | The person's machine, or the DSOP | No |
| The separate packages, images and plugins | What is installed beside SAM and the platform, from signed bundles: the hardened images and charts of the Core apps, now with Istio's and Wazuh's, and the content that changes, such as the vulnerability snapshot (decisions 9 and 23) | Carried in through the intake. The apps run in the clusters | Yes: more images and charts in the seed, and one more kind of content in the intake |
| JDUB's container | The toolbox with `jdub`, the seed and the kit. It makes the management cluster first and the others after it (decisions 15, 18, 23 and 27) | The ops host, or the laptop | Yes: it knows the mesh and the SIEM |

None of the three is inside another. SAM works with the other two absent (decision 16), and JDUB works with SAM absent (decision 27).

**What changes elsewhere.**

- Decision 2: a note at its top, the `events` opening in the segments file and in its table of openings, and the figure, which shows the SIEM in the management cluster and `events` on the arrows.
- Decision 4: the row for the mesh, and a paragraph after what leaving the mesh costs. Row 14 of the table of changes is amended, and rows 43 to 45 are new.
- Decision 12: its fourth rule.
- Decision 27: a note at its top. Its machine count of four stays, and the sizes of the nodes are for M5b to set.
- The target architecture: layer 4 names the mesh where a profile has one.
- Milestones: M5b is added after M5. M1d's memory table gets a clause, M7 puts agents and `events` on every cluster, and the order paragraph says what M5b needs.
- The people's pages: `ROADMAP.md` and `README.md` say fifteen milestones and name M5b, and the documentation plan gets a page on watching the platform. The apps page and the standards page are made from data. Their gap text for the management cluster now says that the mesh and the SIEM have no row yet, and M5b adds them and makes the pages again.
- SAM's plan: nothing now. Question 6 is the only place SAM could grow, and it is SAM's own plan.

**Open questions.** Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Do the mesh and the SIEM run by default in a laptop's management cluster? | No. Both are off on a laptop and on at production level. The same apps and charts are there, and `jdub app install` turns each on | How much of a laptop's memory `jdub up` takes. Wazuh's Docker page asks 8 GB of RAM for the host, which is more than the whole 6 GB target (decision 12), and I have no figure for the mesh. A laptop that runs both needs more than the target |
| 2 | Do the DSOP and the three environments get the mesh by default at production level, or only the management cluster? | All five at production level, once M5b has measured a node with it on and the gate has passed its images. Until then the management cluster only | Whether row 14, "Leave the service mesh out of the base", stays for four of the five clusters. A mesh is a proxy on every node of every cluster that has it, which M5b measures, and a layer of failures to test in each |
| 3 | May the SIEM ever run active response, which makes an agent run a script on a node when a rule fires? | No, not Wazuh's own: none is defined, and a check fails a configuration that has one. (Amended on 3 Dec 2026: a SOAR may respond within `soar.response`, `approve` by default.) | Whether a rule can block an address or disable an account by itself. The cost of yes is a manager that can act on every node of every cluster, which crosses every segment |
| 4 | Does each cluster keep its own metrics and logs, with the SIEM as the one central collector, and of security events only? | Yes. The SIEM takes sign-in, audit, file-integrity, runtime and app security events, and not every pod's log | A central store of all logs would hold every tenant's data in one cluster, send it across segments through an opening of its own, and be one more large thing to size |
| 5 | How long are security events kept? | Production: 90 days searchable and one year in an archive on Garage. A laptop: 3 days. All are profile values | Disk. Wazuh's sizing table is for 90 days. The year is my figure and not from a rule I have read, and your authorising official's rule wins |
| 6 | May SAM show the SIEM's open alerts? | Later, and only read-only, through `jdub` as a list in the style of `jdub clusters`. SAM never writes to the SIEM | Whether `jdub` grows an alerts command and SAM's JDUB view a list. SAM's image and memory do not change either way, and SAM works without it |

### Options

**Which SIEM.**

| Option | What it is | My view |
| --- | --- | --- |
| A. Wazuh | An agent, a server, an indexer and a dashboard. Its pages document an install with no internet, an offline update of its vulnerability data, a Kubernetes deployment and a sign-in through Keycloak | Recommended. It is the one you named, it passes the licence rule, and what air-gapped operation needs is documented. I have tried none of it |
| B. OpenSearch and Fluent Bit, with rules of our own | Apache-2.0, which its repository states, as a store, with a collector and detection rules that we write | A store and a collector and little else, which I expect to be lighter and have not measured. Everything that Wazuh already is, the agent, the decoders, the rules and the dashboards, we would build and prove ourselves |
| C. Elastic Security | Elastic's SIEM | Not under JDUB's rule as shipped. Elasticsearch and Kibana source is offered under SSPL 1.0, AGPLv3 and the Elastic License v2, and the default distribution is under the Elastic License 2.0. Only the AGPL choice would pass, and the page I read says nothing about the licence of the security app |
| D. Graylog | Log management with security features | Not under the rule: its README says it is released under version 1 of the SSPL |
| E. Security Onion | A distribution with sensors | An appliance and not an app for a cluster. Its hardware page asks at least 24 GB of RAM, 4 cores and 200 GB for a standalone installation, and 16 GB and 4 cores for a manager |
| F. Splunk | The paid reference you named | Not open source, and you asked for the free kind |
| G. No SIEM: Falco and the logs of decision 4 only | What there is now | No central place, no correlation across clusters, and an attacker on a node can clear that node's local logs |

**Which mesh.**

| Option | What it is | My view |
| --- | --- | --- |
| A. Istio's ambient mode | A proxy on each node, with sidecars not needed. Stable since 1.24 | Recommended. It is BB core's own, it needs no sidecar in each pod, and it takes certificates from an authority that we plug in |
| B. Istio with a sidecar in each pod | Istio's older mode | A proxy in every pod, which is the weight that row 14 gave as its reason for leaving the mesh out |
| C. Cilium's mutual authentication | Mutual TLS in the network plugin | Marked beta in the documentation of Cilium 1.20.5, and it needs SPIFFE through SPIRE. It would also make Cilium the plugin, which RKE2 wants chosen before its first start (decision 4) |
| D. Linkerd | A lighter mesh | Its source is Apache 2.0, but the open-source project has published no stable builds since 2.15 in Feb 2024. Buoyant's stable builds are free for individuals and for companies under 50 employees and paid above that. We could build from source and keep it ourselves, which is more than I want to own |
| E. No mesh: network policy and WireGuard between nodes | Decision 4's position | Node links are encrypted, and a pod has no identity and no rule by identity. Still the position for a cluster that does not take the mesh |

**Where the SIEM lives.**

| Option | What it is | My view |
| --- | --- | --- |
| A. In the management cluster | With Keycloak and Gitea | Recommended. It is what you asked for, it is up while the DSOP is rebuilt, and no customer code runs beside it |
| B. In the DSOP | With the pipelines and SAM | It goes down when the DSOP is rebuilt, and customer code runs beside a store of every cluster's events |
| C. In a sixth cluster of its own | A small cluster for the SIEM alone | The strongest separation, and four more machines at production sizes, a design count. The fall-back if the management nodes cannot carry both |
| D. On each ops host as containers | No cluster | No high availability and not one place |
| E. One SIEM for each cluster | Five of them | No correlation across clusters and five to feed |

| Question | Answer |
| --- | --- |
| Recommended | The management cluster gets the same watching as every cluster, Istio's ambient mode at production level, and Wazuh as the one central collector of security events, fed one way by an agent on every node and ops host through an `events` opening, with no active response of Wazuh's own (amended on 3 Dec 2026: a SOAR, Shuffle, may respond within `soar.response`). Both are JDUB's, off on a laptop unless asked, and none of it is in SAM |
| Alternatives considered | Other SIEMs (B to G) and meshes (B to E) in the tables above, the SIEM in the DSOP, in a sixth cluster, on the ops hosts or one for each cluster, and a central store for all logs |
| For | One place for the security events of every cluster, which survives a lost or wiped node. Identity and rules between the pods of the cluster that holds the sign-in. Nothing added to SAM. Every image through the one gate, with no account needed. Everything documented to work with no internet, to the extent that I read |
| Against | The management cluster is the one that every sign-in waits for, and now it carries a heavy indexer and a mesh between Keycloak and its database. A mesh failure is a sign-in failure. The agent needs root and host paths on every node, which is a standing exception. Wazuh's footprint is above the laptop target. The row that left the mesh out is reversed for one cluster, and perhaps for five |
| Cost and resources | Bigger nodes for the three management machines by a figure that M5b measures, and four more machines only if the SIEM needs a cluster of its own. A larger seed. A proxy on each node of each cluster that has the mesh. Nothing on a laptop unless it asks |
| Operations and upkeep | Two more things to upgrade, the mesh with the cluster and the SIEM with its rules, and one more kind of content to carry in. A person renews the agent's exception at each release. Istio's page lists three supported minors, 1.32, 1.31 and 1.30, released on 9 Nov, 27 Aug and 14 May 2026. Wazuh's 4.14 line had eleven releases between 23 Oct 2025 and 5 Nov 2026 by its release notes. The intake takes each through the gate |

**Order of work.** Each step ends with something you can run. None is done.

1. Trial each alone, in a throwaway, as Gitea and Keycloak were. Wazuh: the three images with the network cut, one agent, `vm.max_map_count`, the dashboard's sign-in through Keycloak, the vulnerability snapshot loaded offline, and its memory. Istio: ambient on an RKE2 cluster with Canal, whether the CNI agent chains, how the gateway's traffic meets a mesh pod, the intermediate from step-ca, and its memory.
2. M5b: both as ABLE apps in the management cluster of M1d, through the gate's steps that exist by then, with the allow rules by identity for Keycloak, Gitea and the SIEM, Falco's alerts, the audit log and the apps' events read by the agent, and the memory table with each on and off.
3. M7: agents and the `events` opening on every cluster, the segments probe, the three management nodes at production sizes, and the SIEM's backups in the drill of M4.
4. M8: both sets of images through the whole gate, their STIG profile and evidence, and the two apps added to the data of decision 22, so that the apps page and the standards page are made again.
5. SAM's plan, only if question 6 is answered yes: `jdub` lists open alerts, and SAM's JDUB view reads that.

The acceptance of M5b is in the roadmap table.

**Not checked.** Nothing is built or tried. What I read is the pages in the list of sources. Open from this decision:

- That Istio's ambient mode runs on RKE2 with Canal, on a CaiN node and on a laptop kernel, that its CNI agent chains, and what istiod, the agent and ztunnel weigh on a node.
- That Istio's authority can be an intermediate from step-ca, and that the gateway's traffic reaches mesh pods, and which of a waypoint's rules it meets.
- That Wazuh's three parts run from the seed with no network, at JDUB's replica counts, that `vm.max_map_count` is set where it must be, and what they weigh beside Keycloak and Gitea on the three management nodes.
- That a stable Wazuh 5.x does not exist, and what it would change.
- How ports 1514 and 1515 reach the manager through the entry, the `events` opening and its probe, and what an agent keeps while it cannot send.
- That Wazuh's dashboard signs in through Keycloak, by SAML as it documents or by OpenID Connect, with roles from the access file.
- That the vulnerability snapshot loads and detection works in a JDUB cluster. The page I read stops after its first step.
- Which of Wazuh's rules carry a NIST mapping, and how the two apps would sit on the standards page. I read no control text for them.
- Whether Iron Bank carries Istio's and Keycloak's images at the versions JDUB pins, and that it carries no Wazuh image. I saw search listings only, and opened none.
- FIPS: whether any of these images meets a validated module (decision 22).
- The retention figures of question 5, which are mine, and whether the three management nodes can carry the SIEM.

## Decision 29: One installer for SAM and JDUB: one release, one offline folder, and an engine that is the site's own where there is one

*Added on 18 Nov 2026 from your messages that morning, and from your "ok lets do it for decision 29" after them. You asked whether the installer that decision 18 designs for JDUB could do both products, and then described it: one release makes one offline installer, you carry it to the environment and run it, and it unpacks everything in the right places with nothing to configure, as long as the system meets the requirements. You also asked whether rootless Podman could be the default, with Docker where nothing is installed. Its seven questions are open. Nothing of it is built, and nothing of it is tried: what I did is read the pages that "What I checked and what I did not" lists. It amends decisions 18 and 23, and where it differs from them it wins.*

**Recommendation: one release makes one installer folder that holds everything for both products: the kit of decision 18, JDUB, JDUB's seed, SAM's offline folder carried as SAM's pipeline made it, and one list of hashes with its signature. A person carries the folder to the machine and runs one thing, `setup.cmd` on Windows or `setup.sh` on Linux. Each is a thin front for one program, `jdub host`, which checks the folder, checks the system against the requirements, uses a Docker or Podman that already works, brings an engine only where there is none, installs the parts that the folder holds, proves with the network off that a container runs, and prints the next commands. An engine that the site chose is never replaced. On a Red Hat family host with no engine the installer stops and prints the one command that installs the site's own Podman, because Red Hat does not support Docker from upstream on RHEL 9. Rootless Podman is the aim and not yet the default: a part takes it when a trial of that part has passed, and until then the kit brings a Docker wherever it brings an engine at all. The person configures nothing, and where the system does not meet a requirement the installer says which one in a sentence and changes nothing.**

**What you said.** Your words, with the spelling and punctuation tidied and one stray "the" left out (in item 3):

1. "Can there be an installer like we will eventually have with JDUB for SAM that would do both JDUB and SAM when using it? So if Docker or Podman doesn't exist it provides it or sets up WSL on a Windows box, etc. JDUB installer when built only does it for JDUB? I want it to be as easy as possible for the user. Like it checks if Docker or Podman or WSL 2 is set up, if not it installs them (already bundled in for offline), and runs. Maybe we default for rootless Podman to keep it more secure or Docker if they have nothing already installed?"
2. "The idea: the build and everything releases the offline installer. Then I take that installer to the environment, run it, and it works."
3. "The installer unpacks everything for the user in the right locations without having to configure anything."
4. "As long as the system meets the requirements."
5. "Like Windows does .exes and whatever Linux does, or one that has logic that can determine what to do when run on Windows or a Linux box, how to proceed."

**What I read into it.**

1. "an installer like we will eventually have with JDUB for SAM that would do both JDUB and SAM when using it": until now the answer to your question whether the JDUB installer only does it for JDUB was yes. Decision 18 designs the kit for JDUB alone and says SAM's half follows it (question 6 there), and SAM has its own offline folder, made by its own pipeline, with its own signed list. So two things would be carried and checked. This decision makes one folder that holds both and installs each part that it holds. Neither product needs the other (decisions 16 and 27), and the folder keeps that: a folder without SAM's part installs JDUB alone, and the reverse.
2. "If Docker or Podman doesn't exist it provides it, or sets up WSL": decision 18's routes, with the order of the engine sharpened below. WSL 2 and a Docker come from the folder. Podman does not: the kit carries none, and on a Red Hat family host Podman is the site's own, which its administrator installs from the site's own repository.
3. "we default for rootless Podman to keep it more secure or Docker if they have nothing already installed": rootless Podman is the direction, and the pages I read say that it is not yet safe as the default for everything. The rule is below, part by part.
4. "the build and everything releases the offline installer. Then I take that installer to the environment, run it, and it works": the release job of decision 23 gets one more output, the folder, with one list of hashes over all of it.
5. "unpacks everything for the user in the right locations without having to configure anything" and "as long as the system meets the requirements": a fixed place for each thing, per person and with no questions, and a check of the requirements before anything changes. The requirement tables of decision 18 are that check.
6. "like Windows does .exes and whatever Linux does, or one that has logic that can determine what to do when run on Windows or a Linux box": both. Each system gets the least that it can run with nothing else on it, a batch file on Windows and a shell script on Linux, and one program holds the logic. A signed `.exe` waits for a code-signing identity (decision 18), and the steps are written so that one can wrap them later.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | One installer for SAM and JDUB (1) | One folder with both parts and one entry for each system. Each part installs alone, and the folder's list says which parts it holds |
| 2 | Bring what is missing, with nothing fetched (1) | WSL 2, an engine and Python from the folder where the kit carries them. A Red Hat family host with no engine gets one printed command for its administrator |
| 3 | Rootless Podman by default, Docker where nothing is installed (1) | The site's engine first. Rootless Podman as the default for a part only once that part's trial has passed. Until then the Docker that the kit carries, where it carries one |
| 4 | As easy as possible (1) | One command, no questions beyond the system's own approval prompts, and every stop one sentence |
| 5 | One release makes one installer that is carried and run (2) | The release job makes the folder, signs one list over it and proves it with the network blocked |
| 6 | Unpacks everything in the right places with no configuration (3) | A fixed place for each thing, below, with nothing asked of the person |
| 7 | As long as the system meets the requirements (4) | `jdub host check` runs before anything changes and names the requirement that fails |
| 8 | A program for each system, or one with logic (5) | A thin front for each system and one program with the logic |

### The design

**What one release holds.**

| Part | What it is | Made by | Pinned by |
| --- | --- | --- | --- |
| The kit | Decision 18's: the root file system, the engine, Python, WSL's package for the optional part, `setup.cmd`, `install-wsl.cmd` and `jdub.cmd`, and, new here, `setup.sh` for Linux | The kit part of the release job (decision 23, step 3) | The `host` section of the lock |
| JDUB | This repository as one release | The release job | The release's hash |
| The seed | The images of the platform and `SEED.json`, as decision 23 builds it | The release job | The digests in the lock |
| SAM's offline folder | SAM's image and what goes with it, with SAM's own signed list, carried unchanged so that SAM's own tools still check it | SAM's `offline-folder` job (decision 23) | A new entry in the lock: the SAM release, by its tag and by the hash of its signed list |
| The list | One `SHA256SUMS` over every file of the folder, its signature and the public key | Step 5 of the release job | The key's fingerprint and the list's hash, published apart from the release |

A new SAM release is a reviewed change of one line of the lock, and a new installer, as a new image is. SAM's repository is not touched: its job is the input. How large the folder is I do not know. The seed is several GB (decision 23) and SAM's image comes on top, so the folder is cut into parts that the installer joins and checks, as `sam` does for its own image, because a forge release allows 2 GiB a file (decision 23).

**The two entries and the one program.** On Windows the entries are decision 18's, `setup.cmd` and `install-wsl.cmd`. On Linux the entry is `setup.sh`, a shell script that does only what has to happen before any Python exists: it checks the folder against its list with `sha256sum`, finds a Python 3.10 or newer on the host or unpacks the kit's own, and hands over to `jdub host install`. Neither entry decides anything that the program can decide, so the logic is written once, in Python, and tested wherever the tests run, and a signed `.exe` or a package can later be put in front of the same steps. The program reads the folder's list and installs each part that is listed. `--only jdub` or `--only sam` limits it, and a folder made without a part behaves the same way. It ends as decision 18 says: in the terminal it was started in, with the next commands printed (`jdub up`, and `sam`), and it runs none of them unasked.

**Trusting the folder first.** Before anything is installed, in this order, and a stop at any of these changes nothing:

1. Every file of the folder against the list, with `certutil` on Windows and `sha256sum` on Linux. A file that differs is named, and the install stops.
2. The hash of the list itself, when the person gives it (`--list-hash`), against the number that the project publishes for the release, apart from the files.
3. The signature on the list, which `jdub host` checks with the verifier from the folder, and the fingerprint of the key, when the person gives it (`--fingerprint`), as `seed load` does (decision 23).

Without the numbers the installer says in one sentence that the files are whole and that it cannot say who made them, and prints the two numbers to compare. The second number is new, and the reason is a gap in decision 23. A fingerprint shows that a signature came from a key. The program that checks the signature came in the same folder, so someone who replaced the folder could replace the checker with one that always says yes. The hash of the list covers the checker too, because the checker is one of the files in the list. A batch file has only `certutil`, which hashes and does not verify a signature, so on Windows the hash of the list is the one check that the first step can make by itself against something that did not travel with the folder. For the signature the folder carries cosign, the verifier of decision 23, until a test shows that something already on the host (OpenSSL, say) verifies a cosign signature made with a key and no log. I have not tried that.

*Figure: the one installer · what happens when it is run, and where each stop is*

```mermaid
flowchart TB
  F["<b>The installer folder</b><br/>the kit, JDUB, the seed and SAM's offline folder;<br/>one SHA256SUMS, signed"] --> E["<b>setup.cmd</b> on Windows, <b>setup.sh</b> on Linux<br/>thin: nothing else needs to be installed to start"]
  E --> T["<b>1 Trust the folder</b><br/>every file against the list;<br/>the list's hash and the key's fingerprint, if the person gives them"]
  T -->|"a file differs"| X1["<b>Stop, change nothing</b><br/>the file is named"]
  T -->|"all match"| C["<b>2 Check the system</b><br/>jdub host check: the requirement tables"]
  C -->|"a requirement fails"| X2["<b>Stop, change nothing</b><br/>one sentence: what it was, why, what to do"]
  C -->|"all met"| G{"<b>3 Does an engine answer?</b><br/>docker info or podman info"}
  G -->|"yes"| U["<b>Use it</b><br/>install no engine"]
  G -->|"no, Windows"| W["<b>The kit's Docker</b><br/>inside the jdub distribution;<br/>install-wsl.cmd first, once, if WSL 2 is missing"]
  G -->|"no, Red Hat family"| R["<b>Stop, change nothing</b><br/>print the one command that installs the site's Podman"]
  G -->|"no, other Linux"| L["<b>The kit's private Docker</b><br/>root once, through sudo"]
  L -->|"no root and no sudo"| X3["<b>Stop, change nothing</b><br/>say what to ask for"]
  U --> I["<b>4 Install the parts the folder holds</b><br/>JDUB, its seed, SAM's image; --only picks one"]
  W --> I
  L --> I
  I --> P["<b>5 Prove it</b><br/>a container runs and is removed, with the network off"]
  P --> Z["<b>Ready, and the next commands are printed</b><br/>jdub up and sam; none is run unasked"]
```

**Where things go.** Per person, with no root, and nothing asked. All of this is my proposal, and none of it is built.

| What | Windows | Linux |
| --- | --- | --- |
| The kit and the platform's own files | `%LOCALAPPDATA%\jdub`, which holds the `jdub` distribution's disk file and the logs (decision 18) | The person's data folder, `${XDG_DATA_HOME:-$HOME/.local/share}/jdub`, the variable that SAM's own build already uses for its data |
| The commands | `jdub.cmd` stays in the folder that the person unzipped, because the kit adds no path entry (decision 18). `sam.cmd` joins it once question 6 of decision 18 is answered | `jdub` and `sam` in `~/.local/bin`, which SAM's own build uses when `/usr/local/bin` is not writable, with the same note about the path |
| The engine, where the kit brings one | Inside the `jdub` distribution | A private Docker with its own folder, socket and data directory, set up with root once (decision 18) |
| SAM's image and JDUB's seed | Loaded into the engine inside the distribution | Loaded into the engine that answers |

The one thing outside the person's own folders is the private engine's root step, and the installer says so before it asks. The folder that the person unzipped stays as it was: the installer treats its own folder as read-only (decision 18).

**The engine, in order.** It stops at the first that works.

1. An engine that already answers, `docker info` or `podman info`. It is used and nothing is installed, because a site that chose an engine should keep it (decision 18). On Windows the kit's route is a distribution of its own, for the reasons decision 18 gives, and an engine on the Windows side, Docker Desktop or Podman for Windows, is accepted by `host check` and is not what the kit brings. How `jdub.cmd` would use one is not designed here.
2. Windows with none: the kit's Docker inside the `jdub` distribution, after `install-wsl.cmd` has installed WSL 2, once, if it was missing.
3. A Red Hat family Linux with none: the installer stops, changes nothing and prints the one command that an administrator runs to install the site's own Podman from the site's own repository, and says to run `setup.sh` again afterwards. Red Hat's guide for RHEL 9 says that Red Hat removed the Docker engine and the `docker` command in RHEL 8 and that Docker from upstream projects is "unsupported in RHEL 9". It installs the container tools with `dnf install container-tools`, or `podman`, `buildah` and `skopeo` one by one, and it has a `podman-docker` package that makes each `docker` command run the matching `podman` command. The kit carries none of Red Hat's packages, because the site's own repository is the source that the site already trusts. The installer would tell such a host from `/etc/os-release`, which names RHEL and, as I expect and have not read, its rebuilds. JDUB has never run on Podman: M1 left it out and M1b tries it (decision 18).
4. Another Linux with none: the private Docker from the kit, with root once through `sudo` (decision 18).
5. No root and no `sudo`: the installer stops, changes nothing and says exactly what to ask the administrator for.

**Rootless, and what the pages say.** Rootless means that the engine and its containers run as the person, with no root. It is the right direction for the reason you gave, and what I read says that it is not yet safe to make it the default for everything.

- Podman's own page lists what rootless gives up. It cannot bind ports below 1024. `/etc/subuid` and `/etc/subgid` must be set for the person, or its commands "can easily fail", and many identity providers have no support for them. A standard configuration gives containers 65,536 UIDs and GIDs. It does not work on NFS or parallel-filesystem home directories, there are no resource limits on cgroups v1, and a process without root cannot create device nodes. Red Hat's guide says the same of ports, and says that rootless containers have been generally available since RHEL 8.1.
- A Kubernetes node in a rootless container is a further step. kind's page asks for cgroup v2, delegated controllers (only cpu by default on systemd 252 or later, and `Delegate=yes` for the rest) and the `iptables` kernel modules, and warns that without them "most networking components, such as Ingress and Gateway controllers" break. k3s marks its rootless mode experimental, needs cgroup v2 delegation, supports no multi-node rootless cluster and gives port 6443 and the ports below 1024 an offset of 10,000. RKE2's quick start says that its installation must be run as root or through `sudo`, and says nothing of rootless. Kubernetes 1.37 made the kubelet-in-a-user-namespace feature beta and turned its gate on by default, and its post says that this does not put the kubelet into a user namespace by itself, that the namespace "has to be created outside of Kubernetes", with rootless Docker for example, and that it may break compatibility with specific CNI and CSI drivers.
- JDUB's nodes are privileged containers (decision 18), and I know of no evidence that they run under a rootless engine. If JDUB's entry is to answer on the ordinary web ports of a laptop, a rootless engine cannot publish them unless the host lowers a sysctl that kind's page names, `net.ipv4.ip_unprivileged_port_start`. Which ports the Gateway uses on a laptop is for M1d to settle (decision 27), so this is a constraint to carry into the trial and not a finding.
- On Windows the kit's engine runs as root inside a distribution that belongs to the person and has no drives mounted (decision 18). That distribution is the wall there, with the limits decision 18 gives it, and it is not rootless.

So rootless is a trial for each of three parts: SAM's container, JDUB's helper containers (the registry, Garage and the DNS server), which I expect to be ordinary containers and have not tried, and a JDUB node, which I expect to be the hard one. The rule is this. A part takes rootless Podman as its default on a host when the host has what rootless needs for that part (user namespaces, sub-IDs for the person, and cgroup v2 with delegation where the part needs it) and the part's trial has passed. Otherwise the part runs on the engine that the host has, with root where it must, and `host check` says which and why. The kit carries no Podman, so on a host with no engine the rule does nothing yet. It works where the site has installed Podman, which is the Red Hat family route.

**Both products at once.** One idle JDUB node with its helpers used 554 MiB (decision 18), and the 6 GB target of decision 12 is for JDUB alone. SAM's container comes on top, and I have not measured the two together. A laptop that runs both may need more than the target, and M1b's acceptance run records the number.

**What the release job does differently (decision 23).** Its seven steps stay. Step 3 builds the kit and then the installer folder from the kit, the seed and the SAM release that the lock names, after checking that release against the hash in the lock. Step 5 signs one `SHA256SUMS` over the whole folder, with SAM's own signed list inside it untouched. Step 6 proves the signed files by running the installer as a person would, `setup.sh` on a runner with the way out blocked and then `up` and `accept`, and by starting SAM's backend as SAM's own build does with `sam --start`, and not only by `seed load`. The page that holds the key's fingerprint also holds, for each release, the hash of its signed list.

**What each kind of computer gets.**

| Computer | What the person does | What the installer does | What it cannot do |
| --- | --- | --- | --- |
| Windows 11 with WSL 2 working and no engine (yours) | Unzip the folder, run `setup.cmd`, then `jdub.cmd up` | Checks the folder and the system, makes the `jdub` distribution with the kit's Docker, loads JDUB's seed, and loads SAM's image once question 6 of decision 18 is answered | SAM's half on Windows waits for that question. Nothing of this is built |
| Windows with no WSL 2 | Once per computer, `install-wsl.cmd` as an administrator and a restart if asked, then `setup.cmd` | As decision 18 says, with the folder in place of the kit | Virtualization in the firmware, and the administrator's approval. Not tried |
| Linux with a Docker or Podman that answers | Run `./setup.sh` | Installs no engine, installs JDUB, and loads SAM's image and JDUB's seed into that engine | JDUB has not run on Podman. SAM's image on Podman has not been tried |
| Linux of the Red Hat family, no engine | Run `./setup.sh`, give the printed command to an administrator, run `./setup.sh` again | The first run changes nothing and says what to do. The second goes by the first row | The administrator's act, and the site's own repository. The kit carries none of it |
| Another Linux, no engine | Run `./setup.sh` and give the `sudo` password once | The private Docker of decision 18, then the same | What the host must already have: `iptables`, `ps`, git and XZ Utils, until question 14 of decision 18 says otherwise |
| Linux with no engine, no root and no `sudo` | Run `./setup.sh` | Stops, changes nothing and says what to ask for | Rootless needs a Podman or a rootless Docker that someone has installed. Question 2 is the trial |
| macOS | As decision 18: Docker Desktop or any engine | Nothing | Not covered, and I have none to measure on |

**What changes elsewhere.**

- Decision 18: a note at its top, the Red Hat fact in the first step of its Linux route and an exception in the second, question 7 split by part, and a ninth step in its order of work.
- Decision 23: a note at its top, and one more use of SAM's job. Its seven steps are the same, with step 3 building the folder and step 6 running the installer.
- The table of changes: rows 27 and 31 say what this decision adds, and rows 46 and 47 are new.
- Milestones: no new one. M1b gets `setup.sh` and the folder, M8 gets the folder in the release job, and the counts stay at fifteen.
- The people's pages: `README.md`, `INSTALLATION.md` and `ROADMAP.md` say that one installer is designed and not built, and the documentation plan gets a page, "The one installer".
- SAM's plan: nothing now, and SAM's repository is not touched. Question 3 is the one place where SAM's own pipeline could grow, and that is SAM's own plan.

**Open questions.** Each has a default, and I use it if you say nothing.

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Does every release carry both products? | Yes: one folder with both parts. The installer installs the parts that are present, so `--only jdub`, `--only sam` or a folder made without a part does one | The size of what is carried. A site that wants only JDUB takes a smaller folder, which the release job makes on request |
| 2 | Is rootless Podman the default? | Not yet, and by part: SAM's container, then JDUB's helpers, then a node, each when its own trial has passed on a host that has what rootless needs. Until then, the site's engine, and the kit's Docker where there is none | Whether a Linux host needs root at all, and how much trial there is to run. A node under RKE2 may never pass, since its quick start says that it needs root |
| 3 | Which job makes the folder, and how does it name SAM's release? | JDUB's release job, in JDUB's repository, taking SAM's release by tag and by the hash of its signed list, from a new entry in the lock. SAM's repository is not touched | Whether SAM's pipeline should make the joint folder as well, which needs it to know JDUB's |
| 4 | One signing key for the installer and SAM's folder, or two? | Two. The installer's list is signed by the release key of decision 23, SAM's signed list inside keeps SAM's own key, and the page publishes both fingerprints and, for each release, the hash of each signed list | How many numbers a person compares, and whether the two keys are looked after in one way |
| 5 | Where do the files go? | Per person with no root, as in the table above: `%LOCALAPPDATA%\jdub` on Windows, the person's data folder on Linux, and the commands in `~/.local/bin`. A system-wide install for a shared ops host is later | Where a site's shared ops host keeps JDUB, a service account's home or a system folder |
| 6 | Does this installer put SAM on Windows? | Not until question 6 of decision 18 is answered. Until then the Windows route installs JDUB's half and carries SAM's folder unchanged, and says that SAM's own page tells how it runs on Windows | Whether the Windows half of the one installer is complete |
| 7 | Is there, or will there be, a code-signing identity for Windows? | None, so batch files and a hash list, and a signed program or package waits | When the installer can be an `.exe` or an `.msi` |

### Options

**How it is shipped.**

| Option | What it is | My view |
| --- | --- | --- |
| A. One folder, thin entries and one program | The recommendation | The same files on both systems, a person can check them, each part installs alone, and each entry is the least that its system can run with nothing else on it |
| B. One self-extracting file for each system | A signed `.exe` on Windows and a self-extracting script on Linux | The nearest to what you described, "like Windows does .exes". It needs a code-signing identity on Windows, which waits (decision 18), and the folder is several GB while a forge release allows 2 GiB a file (decision 23), so it would be cut into parts to join before it ran. It would unpack into the folder of A, so it can wrap A later without changing it |
| C. Native packages | An `.msi` on Windows, an `.rpm` and a `.deb` on Linux | The system's own tools, and a site may prefer them. They install for the whole computer as an administrator or root, which the per-person install avoids. For a site that asks, later |
| D. Two installers, one for each product | SAM's offline folder and the kit, as they stand | The least work, and what you asked to avoid: two things to carry, two trust checks, and two engines to agree on |
| E. A bootstrap container | An image that installs the rest | It needs an engine to run, which is what the installer is there to find or bring |

**Which engine, where none works.**

| Option | What it is | My view |
| --- | --- | --- |
| A. Docker on Windows and on other Linux, the site's Podman on a Red Hat family host | The recommendation | Docker is what M1 passed on and what the kit carries. On RHEL 9 Red Hat does not support upstream Docker, so the site's Podman is the engine there |
| B. Rootless Podman for everything now | Your suggestion as the default | I read that it gives up ports below 1024, needs sub-IDs and cgroup v2 delegation, and that k3s calls rootless experimental and RKE2 says nothing of it. Nothing of JDUB has run on it. A trial by part comes first |
| C. Rootless Docker from the kit | A rootless engine that the kit carries | The same needs as B (decision 18 lists `newuidmap`, `newgidmap` and 65,536 sub-IDs), and it carries the weight of an engine again. It would let a person with no root install one, if the host has the helpers. A candidate for question 2's trial, not a promise |
| D. Always the kit's Docker, even beside a site's engine | One engine for every host | The same bytes everywhere, and a second engine beside the site's own, which costs memory and disk and ignores what the site approved |

| Question | Answer |
| --- | --- |
| Recommended | One release makes one installer folder for SAM and JDUB, with a thin front for each system and one program behind them, which checks the folder, uses an engine that works, brings one only where there is none, and installs the parts that are present. A Red Hat family host with no engine is told the one command for the site's own Podman. Rootless Podman becomes the default for a part when its trial passes |
| Alternatives considered | A self-extracting file for each system, native packages, two installers, a bootstrap container, rootless Podman for everything now, rootless Docker from the kit, and the kit's Docker beside every site engine |
| For | One thing to carry and one command to run, with the same files on both systems. An engine that a site chose is never replaced. A check that covers the program that makes the check, which decision 23 alone did not. Nothing is added to SAM or to JDUB's memory, and each product still installs alone. One program for every system, so it is tested once |
| Against | The folder is larger than either part alone, by a size I have not measured, and a new SAM release means a new installer because the lock names it. The kit's engine runs as root, inside a private distribution on Windows and with root once on Linux, because rootless is shown for no part yet. On a Red Hat family host the installer stops once and asks an administrator, which is the price of not installing an engine that Red Hat does not support. A batch file cannot be signed, and a list of hashes does not stop a forged folder unless the person compares the list's hash with the published one. Five routes, three on Linux and two on Windows, are more to test than one, and none has run. SAM on Windows waits for question 6 of decision 18 |
| Cost and resources | Disk: the folder holds the kit, the seed and SAM's image, and the person's disk then holds the loaded images and the engine's data as well, so more than the folder. I have measured none of it. Time: a release run is longer by the build of the folder and a proof that runs the installer, and I have timed none of it. Memory: both products at once, unmeasured |
| Operations and upkeep | A new installer with each release, because the lock names the SAM release and the kit's pins. The page of numbers gains a row for each release, the hash of each signed list. `jdub host status` compares what is installed with the folder's list. A new Linux family that must be told apart is a new line in `host check`. Putting a newer installer on a machine that has an older one is question 9 of decision 18 and is not decided here: until it is, the installer refuses over an existing install and says how to remove it and install again |

**Order of work.** Each step ends with something you can run. None is done.

1. The trial of rootless Podman by part, on a throwaway Linux with cgroup v2 and Podman: SAM's container alone, JDUB's helpers, then one node. A RHEL-compatible one is the nearest I can get to a Department of Defense host, and it is a stand-in and not the real thing. Your WSL Ubuntu is on cgroup v1 and would say little about nodes. Each result is recorded, pass or fail. This is question 7 of decision 18, split by part.
2. `setup.sh` and `jdub host` on Linux, with the trust steps and the engine order, in M1b, built on your connected WSL Ubuntu.
3. The folder, made by hand first: one folder from SAM's current offline folder, the seed and the kit, with the new entry in the lock, checked by `setup.sh` on a throwaway machine with the network off.
4. The release job's steps 3, 5 and 6 for the folder (M8; its first steps can run once there is a first commit and a runner).
5. Windows: `setup.cmd` from the folder, as decision 18 has it, and SAM's half after question 6 of decision 18.
6. The page of numbers: the key's fingerprint, and the hash of each release's signed list.
7. The first real release, followed from scratch by someone new. I cannot do this one, and the guides say so.

The acceptance of the new parts is in the roadmap rows of M1b and M8.

**Not checked.** Nothing is built or tried. What I read is the pages in the list of sources, and I read them through a tool that returns a summary and quotations, so a quotation above is that summary's quotation of the page. The body of one Kubernetes page came back cut off, and the table of what I read says what I did not see. Open from this decision:

- That rootless Podman or rootless Docker runs SAM's container, its graphics-card path, JDUB's helper containers or a JDUB node, on cgroup v1 or v2, and that RKE2 can run in one at all.
- That JDUB runs on Podman, and that `podman-docker` is enough for its `docker` calls.
- How the installer tells a Red Hat family host, and that the one printed command installs a working Podman from a site's own repository with no internet.
- That `setup.sh` can do its first steps in a plain shell with no Python on the hosts that matter.
- That cosign, or something already on a host, verifies the list's signature with no network, and that the hash of each release's list can be published where a person can reach it.
- That SAM's offline folder works carried unchanged inside the installer folder, and that its signed list can be named in the lock by tag and by hash. SAM's job has run against stand-ins only.
- The size of the folder and how long the proof takes.
- That SAM and a JDUB node run together on one machine in the memory it has.
- That SAM runs from the `jdub` distribution on Windows, with its graphics-card path (decision 18, question 6).
- How a newer installer replaces an older install (decision 18, question 9).

## Decision 30: Post-quantum cryptography on all traffic and every way in, for SAM and JDUB, with SOPS left as it is

*Added on 3 Dec 2026 from your messages that evening. You asked for post-quantum encryption on all traffic and anywhere there is a way in, for both products; whether SOPS could be changed to cover the secrets that go into a vault or elsewhere; that both products' pages say that they use it; and then whether the name ABLE had been used, and whether to make a separate tool from SOPS with a public repository of its own, "unless a tool already exists". Its five questions are open. What is built: a fleet setting, notes in the check, the meaning of the setting written into each cluster's file and each tunnel's file, tests, and a page for people in each repository. What is not built and not tried: any of it on a machine, a cluster or a network. Nothing here says that a system is quantum safe, and nothing here has been assessed.*

*Amended by decision 32 on 4 Dec 2026: the job of SOPS shrinks to the bootstrap and recovery bundle of the management cluster, because the secrets of the apps are made and kept in OpenBao. The rule that a `.sops.yaml` lists only `age1pq1` recipients then covers one file, and OpenBao's own TLS and storage carry the rest, as the row on secrets in OpenBao says. Nothing of it is built. Where this decision and decision 32 differ, decision 32 wins.*

**Recommendation: one setting, `crypto.quantum`, in `fleet.yaml`, with two values. `hybrid` is the sample's value: each channel that has a tool for it today offers a post-quantum key exchange beside the classical one, and where a channel has no tool yet the page for people says so, so that no gap is hidden. `classical` stays, because the Department of War asks for its own approval before any post-quantum technology is tested or used, and a site that has not got it has to be able to say no. Secrets need nothing built: SOPS 3.13.0 takes age's post-quantum recipients itself, so SOPS is neither modified nor forked, no new tool is made, and ABLE is not used for one (it already means App Bundle, Lifecycle and Evidence). Certificates and signatures stay classical, and the page for people says so.**

**What you said.** Your words, with the spelling and punctuation tidied (you wrote "post AI quantum" twice, and I read it as post-quantum):

1. "We want to add, for all traffic and anywhere there is a way in, post-quantum encryption for both SAM and JDUB."
2. "Maybe even modify SOPS to handle that for secrets that get into Vault or wherever."
3. "Make sure that is documented, that they both use it, in each of their documentation."
4. "Have we used the acronym ABLE for anything? Maybe we make a separate tool based on SOPS to provide post-quantum encryption to secrets, called ABLE with a cool acronym, and we incorporate that. We can set up a new public repo just for that tool."
5. "Unless a tool already exists."

**What I read into it.**

1. "All traffic and anywhere there is a way in": every channel between machines, and every place that a person or a program can enter. The table below lists them for JDUB, and SAM's ways in follow it.
2. "Modify SOPS to handle that for secrets": the aim is that a secret recorded today cannot be read later by a quantum computer. SOPS keeps each value with AES-256-GCM and keeps the key to the values wrapped once for each recipient. Only the wrapping depends on a public-key scheme, and from 3.13.0 SOPS wraps with age's hybrid recipients, so the aim is met with no change to SOPS. What is left is who the recipients are, below.
3. "Documented in each of their documentation": a page for people in each repository, linked from its index, that says what is set, what is not, and what has not been run.
4. "ABLE" and "unless a tool already exists": a tool exists, so none is made, and the name stays what it is.

**What the rules say.** Each row is a document that I opened, and the last column is what I made of it.

| Rule | What it says | What I made of it |
| --- | --- | --- |
| CNSA 2.0, in NSA's FAQ | AES-256, ML-KEM-1024 for key establishment, ML-DSA-87 for signatures, SHA-384 or SHA-512, and LMS or XMSS for firmware and software signing. Hybrid is not needed, and is allowed only where NSA recommends it, such as an IKEv2 exchange that adds ML-KEM-1024. New national security systems must comply from 1 Jan 2027, and the algorithms are mandatory by 31 Dec 2031 | For a national security system `hybrid` is not what NSA asks for: it uses ML-KEM-768, and the check says so at IL6. Question 2 asks what you want |
| The Department of War CIO's memo of 18 Nov 2025 | Approval from the Director, DoW CIO PQC, before any post-quantum technology is tested, evaluated, piloted, bought or used. No new commercial pre-shared-key or symmetric-key "quantum resistance", and the existing ones end by 31 Dec 2030. No quantum key distribution. An inventory of all cryptography. The memo does not mention hybrid | `classical` exists, and the sample's `hybrid` needs that approval wherever the memo binds. No pre-shared key is used as a quantum defence. The inventory is a gap: the table below is only a start on it |
| OMB M-26-15, June 2026 | For civilian agencies and not national security systems: hybrid is allowed and not required, key establishment moves in 2028 to 2030 and signatures in 2031, and an inventory with a cryptographic bill of materials and crypto agility are required | A setting and not code is what crypto agility asks for, and key exchange first is the order of the memo |

**Why key exchange first.** A recording made today can be opened later by a computer that does not exist yet, so the key exchange that protects it has to be post-quantum now. A signature has to be forged while it still counts, so signatures can wait for the tools, and both memos put them later. That is why the table below has a post-quantum key exchange on each channel and no post-quantum certificate.

### The design

**The setting.** In `fleet.yaml`:

```yaml
crypto:
  quantum: hybrid                 # hybrid or classical
```

`jdub fleet render` writes what the value means into each cluster's `cluster.yaml`, under `crypto`, and into each tunnel's file, under `additional-key-exchange`. A program that ends TLS, or wraps a secret, reads `crypto` there, and the program files do not repeat it. The words that the value stands for, and the oldest release of each tool that has them, are data in `modules/rules.yaml` under `quantum`, so a change of group or of release is a change of one line.

**The channels.** Each row is a way in, or a path that traffic takes. "Offered by" is the oldest release that I read about, and nothing in the last column has run in JDUB.

| Way in or path | What carries it | The post-quantum part, and who offers it | What I do not know |
| --- | --- | --- | --- |
| A person's browser, or a tool, at the front door: the apps, tools and sign-in gateways | TLS 1.3 at Envoy, under Istio | The group X25519MLKEM768, set with `meshConfig.tlsDefaults.ecdhCurves` from Istio 1.27 on (Red Hat's page for Service Mesh 3.3) | Whether the client offers the group: if it does not, the connection stays classical. The sign-in gateway passes TLS through to Keycloak, so Keycloak's Java decides there, and I did not check it |
| Between pods in the mesh | Istio's mutual TLS | `COMPLIANCE_POLICY: pqc` on the control plane, and on ztunnel in ambient mode (Red Hat's page) | The same setting holds Istio's FIPS policy as another value, as I read the two announcements, so the two cannot be asked for together. Red Hat says post-quantum algorithms are not available on its clusters in FIPS mode |
| A person or a program to the Kubernetes API | TLS of the API server and its clients | Programs built with Go 1.24 or newer offer X25519MLKEM768 by default (Go's notes), and Kubernetes says its 1.33 does | RKE2's FIPS builds, and what they do with it, were not checked |
| Between clusters, ops host to ops host | IPsec through libreswan, in FIPS mode | ML-KEM-768 as an additional key exchange after the classical one (RFC 9370), in libreswan 5.4 of 13 Aug 2026 with NSS 3.118.1 or newer | Only 768, and CNSA 2.0 asks for 1024. Whether the ML-KEM in NSS is in a validated module. libreswan's own words for the setting, which I did not guess, so the tunnel file says what is wanted and writes no `ipsec.conf` line |
| A person's shell on an ops host | SSH | The key exchange mlkem768x25519-sha256, in OpenSSH from 9.9, the default from 10.0, and 10.1 warns when a connection does not use one | What the node image carries: a Red Hat family system ships an older OpenSSH, or has the choice behind a crypto policy. Not checked |
| Secrets in Git | SOPS files | Hybrid recipients of age (`age1pq1`), ML-KEM-768 with X25519, in SOPS 3.13.0 and age 1.3 or newer. The values stay AES-256-GCM | The cipher that age wraps the key with is ChaCha20-Poly1305, which is not a FIPS-approved cipher as far as I know, and decision 21 already says that age and SOPS carry no FIPS claim. 768 again, and not 1024 |
| Secrets in OpenBao, and what External Secrets reads from it | OpenBao's own TLS and its storage | TLS key-exchange preferences on its listeners, including X25519MLKEM768 and MLKEM1024, from 2.7 (its notes). Its storage is AES-256-GCM, and its unseal key is split with Shamir's scheme, which does not rest on a public-key problem | Its notes say nothing about auto-unseal, and JDUB never unseals with a cloud service |
| Names | DNS | Nothing to protect: the zones are not secret, and DNSSEC is not used | |
| Git over SSH, registry pulls, a runner to Gitea | The gateway, or Gitea's own SSH | The gateway row covers the web paths | Gitea's SSH server. Not checked |
| Certificates, signatures and what is signed: step-ca, cosign, the node image, the installer's list | ECDSA, RSA and SHA-256 | None yet. OpenBao 2.7 can make ML-DSA certificates, and its notes warn that Go's OCSP cannot check them. As far as I found, step-ca, cert-manager and cosign have no ML-DSA, and I did not read each one's notes | The installer's list of decision 29 is SHA-256, and CNSA 2.0 names SHA-384 or SHA-512 |

**SAM's ways in.** SAM ends no TLS itself, and it has two ways in from a network, both plain HTTP: its web terminal and its model server. The web port (8000) is published on its own computer unless the person opens it (`SAM_WEB_BIND`), and SAM's own page tells them to put a TLS proxy in front when they do, so the proxy decides: Caddy 2.10 and later offers X25519MLKEM768 by default (its release notes), and nginx and Traefik take the choice from the library that they were built with, which I did not check. The model port (8080) is published on every address, as before, and the model server is started on `0.0.0.0` with no key (`publish_address` in the launcher and the entrypoint, which I read), so a hosted model server can be reached from other computers. There is no TLS there for a group to join, nothing in that traffic is protected against a recording today, and SAM has no setting for that port's address. I did not change that: SAM's Security page and its web page now say so, and tell the person to close the port with the computer's firewall or to put a proxy in front. Hosted in a JDUB cluster, SAM is reached through the gateway of the first row, and the sign-in is the cluster's (decision 21). What SAM sends out goes through the tools it carries: its Go tools (kubectl, k9s, cosign, grype and the rest of `vars/gotools.lock`, whose toolchain row is go1.27.3 as I write) are built with a Go that is newer than 1.24, so they offer the group unless they set their own list, which I did not look for, and for those built on OpenSSL the image's OpenSSL decides, which I did not check. SAM's Browser is Carbonyl on Chromium 111, from before Chrome offered a hybrid group by default (Chrome 124, April 2024), so it is likely to offer none; I did not try it. SAM's image is built on Red Hat's UBI 9. What SAM releases is signed with cosign, so it is classical, as in the last row. SAM's own page says all of this in its own words.

**What I tried.** One thing, and it is about Go and not about JDUB. On 3 Dec 2026 a short program of Go's standard library, run with Go 1.24.7 on a loopback, offered X25519MLKEM768 by default and finished a handshake with it when both ends were pinned to it. A server pinned to it refused a client that offered X25519 only, and with `GODEBUG=tlsmlkem=0` neither side offered the group. Two things follow. The group works between two Go programs, which is all that this shows. And `classical` cannot be made by JDUB's setting alone: a Go program offers the group unless it is told not to, and Istio needs a classical list of curves, so `classical` means that JDUB switches nothing on and asks for the classical groups alone, and each program that offers the group by itself has to be told, which is the work of the module folders and of the trial in M5b. The container's age is 1.1.1, which has no post-quantum keys, and it has no SOPS, so I did not try the secrets.

**Why SOPS is not changed.** SOPS 3.13.0 hands a recipient that starts `age1pq1`, and an identity that starts `AGE-SECRET-KEY-PQ-1`, to age's `ParseHybridRecipient` and `ParseHybridIdentity`, and builds on age 1.3.1 with Go 1.25 (I read `age/keysource.go` and `go.mod` at that tag; its release page says nothing of it). `age-keygen -pq` makes the keys. So the work is not in SOPS. It is in three rules:

1. *A secret is as strong as its weakest recipient.* SOPS wraps the key to the values once for each recipient in the file, and any one of them opens it. A classical age recipient, a PGP key or a cloud key service in the same rule undoes the rest. So the rule is that a `.sops.yaml` of a JDUB fleet lists only `age1pq1` recipients. A lint that reads `.sops.yaml` for that is the one small thing worth building, and it belongs in `jdub lint`, not in a tool of its own (question 4). It is not built.
2. *Whatever decrypts SOPS files must carry 3.13.0 or newer.* SOPS decrypts in the program that reads the file. Flux's controller has its own copy, and I did not check which version, so M2 checks it when Flux is pinned.
3. *Secrets that go into OpenBao* travel over its TLS, which offers the hybrid group from 2.7, and rest under AES-256-GCM, so they need no wrapper of ours either.

A fork, or a tool made from SOPS, would be a SOPS of our own to patch and keep current, for a result that 3.13.0 gives already, and it would leave you with a public project to maintain. If a real gap shows up, for example a wrapper of ML-KEM-1024 with AES-256-GCM for IL6, or for FIPS mode where age's cipher is not approved, the way in is an age plugin that SOPS can use, and not a fork. It would be cryptography of our own, so it needs a reviewer who knows the field, and it is a decision for that day.

**The name.** ABLE is taken. It is App Bundle, Lifecycle and Evidence, the name of an app in JDUB: decision 4 defines it, row 24 of the table of changes names it, `schemas/app.schema.json` says it, and SAM's `docs/jdub/OVERVIEW.md` repeats it. A tool with that name would put two meanings on a word that every Core app carries. A search for the name also turns up an unrelated public project called Able, a developer application, which I did not open. A tool that is made later gets another name.

**What the check says.** Three notes, and no error, because a site may choose each of these. With `hybrid` and `nodes.fips: true` it says that the FIPS build of a program may not offer the group, and that Istio's FIPS policy and its post-quantum policy are separate values. With `hybrid` at IL6 it says that CNSA 2.0 asks for ML-KEM-1024 and that NSA allows hybrid only where it recommends it. With `classical` it says that nothing is set against a future quantum computer, that traffic recorded now can be read later, and that the Department of War asks for approval before use, which is the usual reason to choose it.

**What I did not measure.** The hybrid key share is about 1.2 KB bigger than a classical one, so the first message of a handshake is larger. Google's post on Chrome's rollout (a hybrid group on by default from Chrome 124, April 2024) says that it exposed bugs in some TLS middlebox products that mishandled the larger first message, which TechRadar also reported, so the risk is real. I know of no way to tell from here whether the network gear of a site does. M5b measures it.

### The questions

| # | Question | My default | Why I ask |
| --- | --- | --- | --- |
| 1 | Does your site have the approval that the Department of War's memo asks for before post-quantum technology is tested or used? | The sample says `hybrid`, and a site without the approval writes `classical` | The memo binds every Component, and I cannot see which rules bind you. `classical` turns nothing on, and a program that offers the group by itself still needs to be told (what I tried) |
| 2 | Is any system a national security system, at IL6 or at IL5? | No third value for CNSA 2.0 is offered | CNSA 2.0 asks for ML-KEM-1024 and allows hybrid only where NSA recommends it. OpenBao's notes list MLKEM1024 and SecP384r1MLKEM1024 as TLS choices, but libreswan 5.4 and OpenSSH have 768 only, so no one setting could be true on every channel |
| 3 | When FIPS mode and post-quantum meet in a program, which wins? | Neither is switched off in the files, the check says so, and the trial of M5b decides | Istio's FIPS policy limits the curves to P-256 and P-384 and its post-quantum policy is another value of one setting, and Red Hat says post-quantum is not available on its clusters in FIPS mode. The hybrids on NIST curves that OpenBao's notes list (SecP256r1MLKEM768, SecP384r1MLKEM1024) may be the FIPS-friendly choice, and I did not check which programs offer them |
| 4 | Do you want a lint in `jdub lint` that every `.sops.yaml` lists only `age1pq1` recipients? | Yes, after the module folders, and no new tool | It is the one place where the secrets can go wrong without anyone noticing |
| 5 | Certificates and signatures: wait for the tools to have ML-DSA, or use OpenBao 2.7 for the CA now? | Wait. They stay classical, and LMS or XMSS for release signing, as CNSA 2.0 asks, is planned and not built | The tools that JDUB uses for the CA and for signing have no ML-DSA as far as I found, and OpenBao's OCSP cannot check it. The Department of War's memo also says that moving the key exchange alone is not the end |

## Decision 31: The `iac` folder: one place for everything you change, JDUB's files beside it, and OpenTofu, Terragrunt and Helm under the commands

*Added on 4 Dec 2026 from your messages that morning, 09:21 to 11:44. You asked where the infrastructure as code of a cluster is, "incase i want to change anything manually", and then: "that config should be upfront somewhere for me to modify abstracted from everything else"; "i should be able to modify up front every single piece of config per cluster and never have to or very rarely change the core of any setup all the way through the apps deployed on it. We can keep each app cluster profile etc have different configs if that makes sense"; "as well as turn on off each thing and swap them if needed"; "completely modular with little to no interdependencies"; "it should be all terraform/terragrunt under the hood not scripts"; "and that is abstracted for easy configuration for any environment set up"; "and then helm charts for apps with same concepts"; "an IAC folder or something to easily identify and make changes"; "separate from the other jdub minutia"; and "since it all likely runs out of a container when its mounted and on someones filesystem running independent from SAM they should be able to easily update configs". What is built: the folder, the layers, the commands (`jdub config show`, `check`, `init` and `path`), the OpenTofu module for container nodes, the Terragrunt unit that reads the same files, the tests and the guides. What is not built or not tried is under "What I did not do". It amends decisions 7, 11 and 15, and where they differ this decision wins.*

**Recommendation: one folder, `iac/`, in two halves that never mix. `iac/config` is yours: every number, name and switch of every cluster, in plain files that are layered from "every cluster" down to "this program in this cluster". `iac/shipped` is JDUB's: the defaults, the catalogue, the OpenTofu modules, the Terragrunt units and the Helm charts, which an update replaces and nobody edits. The commands read your half over the shipped half. Terragrunt reads the same files and gets the same answer, so the infrastructure is code in the open and not a script behind the commands. Nothing of how a cluster is made is in your files, and nothing of yours is in JDUB's.**

**How I read your asks.** Each is a row, so each can be checked against what is built.

| # | Your ask | What it became |
| --- | --- | --- |
| 1 | Config upfront, abstracted from everything else | `iac/config`. It is the only folder a person edits, and every line in it is optional. `./jdub config init NAME` writes a commented template, `./jdub config show NAME` prints every value with the file it came from, and `./jdub config check` reads every file and lists every mistake |
| 2 | Every piece of config per cluster, and different configs for each app, cluster and profile | Five layers of your own, lowest first: `all.yaml`, `profiles/PROFILE.yaml`, `clusters/NAME/cluster.yaml` and `clusters/NAME/apps/PROGRAM.yaml`, with `jdub.env` below them and a variable and a flag above. A block merges line by line, a list replaces the list, and a program's settings merge as Helm merges values |
| 3 | Turn each thing on and off, and swap them | `programs.NAME.enabled` for each program, and `capabilities: {job: program}` to say which program does a job. A swap needs a second program that gives the same job, and the catalogue has one for each of its 28 jobs today, so the line is checked and has nothing to choose between yet. Your own program in place of one of JDUB's is the overlay of milestone M5 |
| 4 | Never or rarely change the core | The core, `iac/shipped`, is read-only for a person. What a person may want to change is a line in `iac/config`: the nodes, the domain, the port, the network, any setting of `jdub.env` for one cluster, and the values of each program. The one thing that needs more is a change to what a program is, and that is an overlay |
| 5 | Completely modular, with little or no interdependency | Each OpenTofu module knows its inputs and nothing of the others. Each Terragrunt unit gets its values from one reader (`config.hcl`) and from no other unit. A program depends on another only through a job it needs, which the catalogue names (`requires` and `uses`). `jdub fleet check` holds a fleet file to those; `jdub config check` does not check one cluster's programs against them yet |
| 6 | All Terraform and Terragrunt under the hood, not scripts | The modules and the units are written, and the same-meaning test passes. They are not what `jdub up` runs yet. See "What I did not do" |
| 7 | Helm charts for the apps, with the same ideas | `iac/shipped/charts`: `lib` (one library chart that every app chart uses), `apps` and `platform`. Each program's `settings` are Helm values, merged in the order of the layers and kept apart for Helm. No chart is written yet, because no program is installed before milestones M2 to M5 |
| 8 | An IAC folder, apart from the other JDUB minutia | `iac/`, with a README at each level that says whose it is, and nothing else of JDUB's in it. The program, its tests and its guides are elsewhere |
| 9 | It runs out of a container, on someone's file system, apart from SAM | `JDUB_CONFIG_DIR` puts the folder anywhere, for example a folder that is mounted into the container or kept in Git. A name that is not absolute starts in the JDUB folder. `./jdub config path` prints the folder JDUB reads. SAM reads the same files through the same commands and owns none of them |

### The design

```text
iac/
  config/                    YOURS: an update never touches it
    all.yaml                 every cluster on this computer
    profiles/NAME.yaml       every cluster of a profile; a file here is also a profile of your own
    clusters/NAME/
      cluster.yaml           the cluster NAME
      apps/PROGRAM.yaml      one program in the cluster NAME (the file holds that program's entry)
    overlays/                changes that nothing above offers (milestone M5)
  shipped/                   JDUB'S: an update replaces it
    defaults/                base.yaml, and one file for each profile
    catalogue/               catalogue.yaml (the 58 programs, what each gives and needs) and rules.yaml
    modules/                 OpenTofu: nodes-container is built, the rest are milestone M7
    terragrunt/              root.hcl, config.hcl (the reader of the layers) and units/nodes
    charts/                  Helm: lib, apps, platform
    workspaces/              milestone M6
```

**The order.** Lowest first, and a later layer wins: the lines of `jdub.env` that have a line of their own here (the API port, the k3s parts that stay off, the extra k3s arguments, the cgroup namespace, how long to wait, whether the network is isolated and its subnet), then the shipped base, the shipped profile, `all.yaml`, your profile file, `cluster.yaml`, `apps/PROGRAM.yaml`, an environment variable of the same name as a setting for one run, and a flag for one command. The profile is chosen by the flag, then `JDUB_PROFILE` when it was set on purpose, then `cluster.profile` in your files, then `JDUB_PROFILE` in `jdub.env`. A cluster that exists keeps the profile it was made with, for the commands that follow a cluster.

**One meaning, two readers.** `src/jdub/config.py` reads the layers for `jdub up`, and `iac/shipped/terragrunt/config.hcl` reads them for Terragrunt. Two readers of one thing drift apart, so `tests/test_iac.py` runs both on the same files and compares the cluster, the network, the settings, the capabilities and every program, and it was checked by breaking one reader and watching the test fail. A comment-only file, an empty block and a program with nothing under it mean the same in both.

**What is checked before anything is made.** The files are YAML and have only the lines the schema allows, with a message that names the file and the line and, where it can, the line you meant. Every program, capability and setting you name exists. A capability line names a program that gives it. A setting that is read before a cluster is known (`JDUB_PROFILE`, `JDUB_CONFIG_DIR`, `JDUB_RUNTIME`, `JDUB_ARCH`, `JDUB_STATE_DIR`, `JDUB_SEED_DIR`, `JDUB_FAKE_STATE`, `JDUB_DEBUG`) cannot be set for one cluster, and the message says so. A file that cannot be read stops the command and is never skipped. What is not checked is the values inside a program's `settings`: they are Helm values, and the chart knows them.

### What I did not do, and why

- **`jdub up` does not run OpenTofu yet.** The Python adapter that makes the nodes is the path that has run on your Docker, one node and three nodes, and `jdub accept` passed on it. The OpenTofu module passes seven tests against stand-in providers and has made no cluster. Switching the default to it would replace the one path that has run with one that has not run anywhere. The order is: your first release, you try it, and then an experimental setting that chooses the engine (it does not exist yet, and gets its name when it is built) that you run on your laptop beside the Python path and compare. I flip the default only after you say it works.
- **The isolated network.** The Python adapter sets a default route that has no way out on an isolated network. The module has no equivalent that I know of.
- **State holds secrets.** An OpenTofu state of a cluster holds the cluster's token and kubeconfig. State encryption is OpenTofu's own feature and is not set up, so the engine switch waits for it.
- **The ops host and the Helm unit.** The registry, the object store and the DNS server are still made by Python. The unit that installs a program with Helm, the library chart and the first program charts come with milestones M2 to M5.
- **Swapping.** A second provider for a job needs a way to add a program to the catalogue and a chart for it: a catalogue and a charts folder of your own, beside the shipped ones. I did not build it, because nothing could use it before a chart exists. It is part of the overlay work of milestone M5.
- **Rendered fleet files.** The cluster file that `jdub fleet render` writes is not the `config` kind of this folder. They meet at milestone M7, when a rendered cluster is applied.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. Two halves in one folder | The recommendation | One folder to look in, one folder to edit, and an update that cannot overwrite a choice |
| B. Your files beside the code, as decision 7 had it (`live/`) | A folder for each cluster at the top of the repository, among the modules and charts | Ruled out. You would edit the same tree that an update replaces, and the first update would ask you to merge by hand |
| C. One big file for the whole fleet | Everything in `fleet.yaml` | The fleet file stays, for many clusters and the rules between them (`docs/dev/FLEET.md`). For one cluster it is too much, and it cannot say "this program in this cluster" without becoming the thing it replaces |
| D. Helm values only | Every setting is a value of a chart | Most things are, in the end. But the nodes and the network are not Helm, and the order of the layers is the part you asked for |
| E. Switch `jdub up` to OpenTofu now | Do what you said, all at once | Ruled out for now, for the reason above. It is the next step, not a refusal |
| F. Kustomize overlays for everything | Patches over the shipped files | Overlays stay for what no line offers (decision 15, rung 2). As the only way to change a cluster they ask a person to know the shape of every object |

| Question | Answer |
| --- | --- |
| Recommended | `iac/config` for you, `iac/shipped` for JDUB, layered files read the same way by the commands and by Terragrunt, OpenTofu for the nodes, Helm for the programs, and the Python adapter as the engine until the OpenTofu one has run on your computer |
| Alternatives considered | Your files among the code (B), one fleet file (C), Helm values only (D), the OpenTofu engine now (E), Kustomize only (F) |
| For | Every change to a cluster is one line in one file, and `config show` says which file wins. An update cannot overwrite a choice. Two readers are tested against each other, so the OpenTofu path can replace the Python path without a change of meaning. The folder can live outside the JDUB folder, which is what a container and a shared drive need |
| Against | Two readers of the layers are two things to keep alike, and one test is what keeps them alike. The OpenTofu path exists and is not the one that runs, so for now an edit to a module changes nothing a person can see. Five layers of your own are more than one file, and the guide has to say which wins. Swapping a program for another is not possible yet |
| Cost and resources | None at run time: the files are read when a command starts. The second reader is one short file of HCL, and its test runs both readers on the same files |
| Operations and upkeep | A new line in the schema is a line in `schemas/config.schema.json`, a row in the guide and a test, and a new program is a line in the catalogue. `jdub lint schemas` reads the shipped defaults and the examples with the same reader, so a shipped default that breaks the schema fails the build |

**Not checked.** I ran no real cluster through OpenTofu: no k3s was started by the docker provider, the isolated network and Podman are untried, `helm lint` and `helm template` were not run because no `helm` was installed where I worked, the Helm, local and random providers were checked against their schemas only, and nothing of state encryption was tried. Five nodes were tried on the stand-in runtime only. The code that reads the new files has not run on your real Docker; the earlier code did, with one and three nodes, before this change. HCL layering was checked with Terragrunt 1.2.4 and OpenTofu 1.13.11 here, with a local mirror for the providers and no network.

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | After you have tried the first release, do you want `jdub up` to make the nodes with OpenTofu by default? | Yes, after one run on your laptop beside the Python path gives the same cluster | The Python adapter becomes the fallback and then goes |
| 2 | Do you want a catalogue and a charts folder of your own, so that you can add a program or put a second provider next to one of JDUB's? | Yes, with the overlays of milestone M5 | What a swap can mean beyond a switch |
| 3 | Do you want the settings you write under a program checked against the catalogue's list of the settings that are curated? | Yes for the names the catalogue declares, and no for any others | Whether a mistyped setting stops the command |
| 4 | Do you want `jdub config check` to hold one cluster's programs to the catalogue's `requires`, as `jdub fleet check` does for a fleet? | Yes, once more than the three ops programs can be installed (milestone M2) | Whether switching off a program that another needs is an error or only a note |
| 5 | Where do shared files live when a team keeps them? | In Git, in a folder that `JDUB_CONFIG_DIR` points at | Whether `jdub` pulls it before it reads it |

**Order of work.** Each step ends with something you can run.

1. The folder, the layers, `jdub config`, the module and the unit, the same-meaning test and the guides: done on 4 Dec 2026, and what the first release carries.
2. You run `jdub up`, `jdub accept` and `jdub config show` on your laptop from the release, and the lost-node tests that were waiting.
3. An experimental setting that chooses OpenTofu as the engine (not built yet): the unit runs the module through Terragrunt, with state encryption on, and is compared with the Python path on your laptop.
4. The ops host as a module, and the Helm unit with the library chart and one example chart.
5. The default flips when you say so.
6. Your own catalogue and charts, with milestone M5.

## Decision 32: The management cluster as the global control plane: one `jdub init`, one identity, one secrets store, one place that collects

*Added on 4 Dec 2026 from your two messages at 18:48 and 18:49 (Pacific), sent while I was building the release. You asked for the management cluster to be responsible for the users, their access and the propagation of both, for the secrets, and for all logging, metrics and monitoring, as the global control plane; for an init that makes it, light on a laptop and highly available in production, and that has to be told where to put it; for one such cluster and not two; for SAM to bring it up by itself; and whether SOPS is still needed if the secrets start in a vault. Its ten questions are open. Nothing of it is built or tried. What I did is read this record, the catalogue, the code and SAM's pages. The one thing that exists is `secrets.json`, the random values that `jdub up` makes once for a cluster and keeps in your state folder. It amends decisions 4, 27, 28 and 30, and where it differs from them it wins. Decisions 21, 25 and 26, on who may do what, stand as they are. It was amended the same evening at your messages of 18:59 and 19:06: the choice of where becomes a named provider that picks the adapter and the default shape, and what the bastion keeps is limited ("A provider, and what stays off the bastion", and questions 8 to 10).*

**Recommendation: the management cluster is the one control plane of everything JDUB makes. It holds the sign-in (Keycloak), the people and roles that every cluster is given from the access file, the maintainers' Git (Gitea), the one secrets store (OpenBao, with External Secrets reading it in each cluster), the place where every cluster's metrics, logs, traces and security events arrive and are looked at, and the watching of itself (decision 28). `jdub init` makes it, with two independent choices: where (this computer, the machines of a fleet, or one that already runs) and what shape (light, one node, or HA, three). A bare `jdub up` on a laptop does the init with the local, light defaults and says so. There is one for each DSOP, and one for each computer that has none to join. SAM runs `jdub init` once, after one question, and starts the cluster by itself afterwards. SOPS stays in a much smaller job: the bootstrap secrets and the recovery of the cluster that holds the store, in one sealed file kept outside it.**

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "I was thinking the management cluster is responsible for the users and propagation down to the apps, hence why Keycloak will be there. It should also be where all the metrics are pulled in, etc., from all the other clusters."
2. "When SAM runs, and since it comes with JDUB automatically, how do we have JDUB have like an init that sets up the management cluster, either local, which is lightweight, or HA, which is the full-blown?"
3. "At the same time I'd rather not have two different management clusters with two Keycloaks, etc."
4. "I think that SAM automatically runs a small lightweight management cluster. JDUB by itself starts with this, and it needs to be told where to put it."
5. "So when SAM runs, it automatically comes up with the management cluster to store the users in Keycloak. Secrets get stored in Vault, and all that should be global."
6. "As a matter of fact, speaking of Vault, do we need SOPS if everything starts off and gets stored in Vault? How does it work now?"
7. "I want JDUB to handle the users and access so it can easily propagate to SAM, if it's used in SAM, or the built clusters. What do you think?"
8. "Management cluster should be responsible for all logging, metrics, monitoring, user access, RBAC, etc., in the global control plane."

**What I read into it.**

1. "Responsible for the users and propagation": this is decisions 21, 26 and 27 as written. Keycloak in the management cluster is the one issuer, and `jdub access apply` makes the people, groups, role bindings and app roles in every cluster from one reviewed file. What the word "global" adds is a rule for when it is down: a cluster enforces the last bindings it was given, so only new sign-ins and new changes wait.
2. "Where all the metrics are pulled in": decision 28 and row 44 kept each cluster's own metrics and logs and collected only the security events centrally, because a central log store holds every tenant's data in one cluster. You now ask for the center. I read it as the place that collects and the place to look, with each cluster still keeping a short store and its own alerts (question 2).
3. "An init that sets up the management cluster, local or HA, told where to put it": two independent choices, the provider and the shape, and a default only for the one case that has a safe one, a laptop.
4. "Not two management clusters with two Keycloaks": decision 27 already says one for each DSOP and never one across networks or impact levels. On a laptop it means one for the computer, used by every cluster that JDUB makes there, SAM's included, and a way to join one that already runs instead of making a second.
5. "SAM automatically runs it": SAM runs `jdub`, and `jdub` has the logic. Decision 27 had SAM ask one question before it started a stopped cluster and never make one. I read your words as wanting it to come up by itself, and I answer with one question at creation and none after (question 3).
6. "Secrets get stored in Vault, and all that should be global": HashiCorp moved Vault to a source-available licence in 2023, as I know, so under the open-source rule it is OpenBao, the open-source fork, which the catalogue and decision 30 already name as an add-on. Global means one store in the management cluster that every cluster reads.
7. "Do we need SOPS, and how does it work now": below, in "How it works now" and "Secrets".
8. "Responsible for all logging, metrics, monitoring, user access, RBAC": the first table of the design.

**How I read your rules.** Each is a row, so each can be checked against what is built.

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | The management cluster is the global control plane for users, access and their propagation (1, 7, 8) | Keycloak, and the access file applied from it to every cluster and app (decisions 21, 26 and 27, unchanged) |
| 2 | It collects the metrics, logs and monitoring of every cluster (1, 8) | Every cluster pushes metrics, logs, traces and security events to it over one-way openings, and one dashboard there shows them. Each cluster keeps a short store and its own alerts |
| 3 | JDUB has an init that sets it up, light or HA, and is told where to put it (2, 4) | `jdub init`, with a choice of provider and of shape |
| 4 | Never two management clusters or two Keycloaks (3) | One for each DSOP, one for each computer that has none to join, and a way to join |
| 5 | SAM brings it up by itself (4, 5) | One question at creation, then automatic |
| 6 | Secrets are kept in the vault, and globally (5) | OpenBao in the management cluster, External Secrets in every cluster |
| 7 | SOPS only if it is still needed (6) | Kept for the bootstrap and recovery bundle, and not for every secret |
| 8 | JDUB handles users and access, and SAM and the built clusters follow (7) | SAM reads who a person is from their kubeconfig's token and keeps no list. The clusters take the bindings |

### The design

**How it works now.**

- **In JDUB's code.** `jdub up` makes the cluster's random secrets once and keeps them in `~/.jdub/NAME/secrets.json`, readable by you only where the system has modes. There is no SOPS, no OpenBao and no Keycloak in the code, and no management cluster (M1d).
- **In the design.** Decisions 4, 7, 26 and 30 say SOPS with age, decrypted into one app's namespace, and no secrets server. Decision 21 puts the people in Keycloak and gives every cluster its bindings from one file. Decision 27 puts Keycloak and Gitea in the management cluster. OpenBao and External Secrets are in the catalogue as add-ons, and decision 30 only says what protects them.
- **In SAM.** SAM keeps no users and no secrets of its own. In a terminal it acts as whoever runs it, with that person's kubeconfig, and a Git token is kept in memory or in a file only that person can read. Where SAM runs inside JDUB, JDUB keeps the secrets.

**What the management cluster is responsible for.**

| Job | Done by | What each cluster keeps | State |
| --- | --- | --- | --- |
| Sign-in | Keycloak: one realm and one issuer (decisions 21 and 27) | Its API server and apps trust the issuer | Designed |
| People, groups, roles and RBAC | The access file and `jdub access apply` (decision 21) | The bindings, the guard policy and the app roles it was given, which stay when this cluster is down | Designed |
| Secrets | OpenBao, one store, with a path and a policy for each environment and tenant. External Secrets in each cluster reads its own environment's path | The Kubernetes Secrets that External Secrets made, which stay when this cluster is down | The program is in the catalogue as an add-on. This decision makes it the store |
| Git | Gitea (decision 25) | Nothing | Designed |
| Metrics, logs and traces | The management cluster's stores and one dashboard, fed by each cluster's collectors | A short store and its own alerts | Each cluster's own stores are designed (decision 4). The center is new |
| Security events | Wazuh (decision 28) | The agent | Designed |
| Watching itself | Its own mesh and SIEM (decision 28) | | Designed |

What stays out is as in decision 27: GitLab, the tenant runners, SAM's workspaces and anything that runs a customer's code, and the source that Flux reads, which stays an OCI artifact on each ops host so that no cluster waits for this one to repair itself. The cluster makes no other cluster: `jdub up` does.

**`jdub init`: the provider, and the shape.**

| Choice | Value | What it does |
| --- | --- | --- |
| Provider | `local`, the default on a laptop | A container network of its own on this computer, through the same adapter as the working cluster (CaiN). The light shape is one node container and the HA shape is three |
| | a name from your configuration, such as `aws` | The machines that the provider's adapter makes in its account and region (decision 3: `nodes-ssh` for machines you supply, `nodes-aws` for EC2): an ops host and the nodes. "A provider, and what stays off the bastion", below, says what is kept where |
| Shape | `light`, the default for `local` | One node and one replica of each app |
| | `ha`, the default for every other provider | Three nodes with combined roles and two replicas where an app supports it. On a laptop that is three containers, as in the `local-dev` profile. At a provider it is the ops host and three machines |

The words are `jdub init --provider local` or `--provider NAME`, `--shape light` or `--shape ha`, and `jdub init --join ADDRESS` for a management cluster that already runs. The rules:

- **A laptop needs no telling.** `local` and `light` are what `jdub up` uses when no management cluster is known, and it says so in one line.
- **Nothing else has a safe default.** A named provider, and a cluster to join, must be named, and `jdub up` stops and says which choice is missing rather than guess where to put machines.
- **Joining makes nothing.** `jdub init --join ADDRESS` joins a management cluster that already runs. It needs the address of its sign-in and a credential that its owner gives (question 7), and it is not a provider, which is why it is a flag of its own.
- **What `init` writes.** The choice goes into a `management` block of `iac/config/all.yaml` (decision 31), so that it is a line a person reads and changes. It then makes the cluster, makes its first secrets, prints a one-time administrator credential once (decision 26, and question 2 of decision 27), and records the cluster in the instance record with a kind of its own (M1d).
- **A second `init` changes nothing.** The shape of a cluster that exists is not changed in place: `destroy --purge` first, the rule `up` already has for profiles.
- **Who finds it.** JDUB and SAM find the management cluster the same way, in the instance record, and every working cluster that JDUB makes on that computer signs in to it, whoever asked for it.
- **A limit.** Between two computers people do not follow. A laptop with no way to a site's management cluster has a realm of its own. What the two share is the access file, which is the same file and the same command.

*Amended on 4 Dec 2026, at your messages of 18:59 and 19:06 (Pacific), which answered the first draft of this decision: "so maybe we select environment and based on environment determines the type of initial management cluster. so if I say local it just does it on a laptop or bastion's machine. If I say aws then it propagates the EC2s and the initial management cluster so the stuff is never stored on the bastion but in the cloud?" and "instead of place maybe provider?" (spelling and punctuation tidied, no word changed). The table above and the questions below are changed to match. The word is "provider", which decision 20 already uses for what makes machines, and not "environment", which decision 2 uses for dev, staging and prod (question 8). OpenTofu calls its own plugins providers too; in this record a provider is the hosting provider, and a plugin stays "the OpenTofu plugin", as decision 3 has it.*

**A provider, and what stays off the bastion.**

A provider is one adapter of decision 3 with its account and region, under a name you choose (`aws` is a fine name when there is one account). `local` is built in: it is the container adapter, on the computer that runs `jdub`. Any other provider is an entry in your configuration that you write once. It names an adapter, `nodes-ssh` for machines you supply or `nodes-aws` for EC2, and gives what that adapter needs: the account, the region, the image the account can launch, the network and the sizes of the machines (decision 20). `jdub init --provider NAME` reads it. The program's own code names no vendor: it knows `local`, it looks every other name up in the configuration, and the vendor's words stay in the adapter, as the lint of provider words already requires.

| Provider | What `init` makes | Default shape | Where the data lives |
| --- | --- | --- | --- |
| `local` | The node containers and the ops host containers, on the computer that runs `init`: a laptop, or a bastion | `light`, one node | On that computer. `init` says so when it ends, because a computer that is lost takes the users, the secrets and the history with it |
| A named provider | The management cluster's ops host, then its nodes, in that account (decisions 20 and 27) | `ha`: the ops host and three nodes, four machines. `--shape light` makes the ops host and one node, two | In the account, on the cluster's own machines and ops host. Nothing of it stays on the computer that ran `init`, apart from what the next table lists |

- **A provider that costs money is always named.** Only `local` is ever chosen for you, by `jdub up` on a laptop. A named provider needs `--provider NAME`, and `init` first runs the preflight of decision 20 (a dry run of every call, the real zone count and the quotas), prints the machines it would make and their shape, and makes nothing until a person confirms. SAM never starts one.
- **The two choices still come apart.** `--shape` overrides the provider's default, so that a first trial in an account can be the cheap one.

**What the bastion holds.** A bastion here is whatever computer runs `jdub init` and later `jdub`. It cannot hold nothing, because something outside a cluster has to make the cluster. The rule is that it holds only what starts the cluster, only until the cluster can hold it, and nothing that cannot be had again from the cluster.

| When | The bastion holds | The cluster's own machines hold |
| --- | --- | --- |
| During `init` | The credential for the account (an instance role where the bastion is itself a machine of that account, and a short-lived key where it is not), the bootstrap copy of the OpenTofu state, and the seed, which it sends to the machines because nothing in the account reaches out | The ops host first, then the nodes, as they are made |
| When `init` ends | The first administrator's credential, printed once for a person to keep, and a pointer: the provider's name, the cluster's address and its root CA | The state, moved to the ops host, and the cluster's data. The bastion's copy of the state is removed |
| Later | The same pointer. A replacement bastion finds the cluster from it and signs in through Keycloak, and carries no state | Everything else, and the first copy of the backups on the ops host |

Outside both, always: the sealed recovery bundle and the second copy of the backups, which decision 9 already keeps outside the place that failed, with the keys and the configuration's Git bundle.

- **`init` can stop half way.** The bootstrap state stays on the bastion until the handover, and every machine `init` makes carries the cluster's name as a tag. A second `jdub init --provider NAME` goes on from what exists, and `jdub destroy --purge` removes what the tags name, from another bastion too.
- **The credential is the most powerful thing the bastion holds.** It can make machines in the account. It is short-lived and it is not written into the state folder. The preflight of decision 20 proves the rights that `init` needs, so the account's owner can grant those and no more.

**From `local` to a named provider.** Not a migration. A management cluster is made at the provider, `jdub access apply` makes the people again from the same access file, the secrets are restored from OpenBao's snapshot, and every working cluster is pointed at the new issuer and the new store, which is a change to each API server's sign-in setting and a restart of it. None of that is designed, so a test that is meant to become the real thing starts at its provider (question 10).

**Access and RBAC, from here.** As decisions 21, 26 and 27 say. `jdub access apply` reads one reviewed file, makes the people, groups and roles in Keycloak, and gives each cluster the bindings, the guard policy and the app roles for its people. When this cluster is down nobody new signs in and no change is applied, and everything already issued works until it ends. OpenBao takes the same groups: a person or a pipeline signs in to it through Keycloak, and a policy for each group says which paths it reads, so that giving a person access is still one line in one file and reaches the secrets too. As I know OpenBao has an OIDC and a JWT sign-in for that, and I have not tried either.

**Secrets: what OpenBao does, and what SOPS keeps.**

Decision 4 chose SOPS with age and no secrets server because a server is "one more stateful app to run, back up and unseal". Three things have changed since. The management cluster is always there and is backed up and restored in a drill (M4). It already holds the sign-in that a store would trust for people. And the store gives what a sealed file in Git cannot: one place to rotate a secret, a record of every read, short-lived credentials where an app supports them, and a policy for each group. So at run time OpenBao is the store. The passwords and client secrets of the apps and the secrets of the tenants are made and kept there, External Secrets in each cluster reads the path of its own environment, and what it makes is an ordinary Kubernetes Secret in the app's own namespace, which keeps decision 4's rule that a secret is decrypted into that namespace only.

OpenBao must not call into the other clusters, because the management cluster starts no connection into another segment (decisions 27 and 28). So a cluster's External Secrets signs in with a token that OpenBao checks against that cluster's public key, held in OpenBao (the JWT method), and not by asking the cluster's API server, which the Kubernetes method does. That is how I read the two, and the trial checks it.

Something has to hold the first secrets before any store runs: the keys that unseal it, its storage key, its certificate's key, the database passwords of Keycloak and Gitea, and the credential that lets External Secrets read it. On a laptop `jdub init` makes them in the state folder, as `secrets.json` does now. In production they cannot live only there. That is the job that stays with SOPS: one small file of bootstrap secrets, sealed to age's hybrid recipients (decision 30), kept outside the cluster it rebuilds, and the recovery path of the management cluster. Nothing else has to be in it, and it cuts decision 30's work for SOPS down to that one file.

You can drop SOPS entirely. The bootstrap secrets would then live only in the state folder and in keys that people hold, and a management cluster that is lost together with its snapshots and unseal keys takes every secret with it. I would not do that in a product that is air-gapped and has nobody to ask. The sealed file in Git is the copy that can be reviewed, signed and kept in a safe.

Unsealing is the real operating cost. Decision 30 notes that OpenBao's own notes say nothing of auto-unseal and that JDUB never unseals with a cloud service. On a laptop I would keep the unseal key in the state folder so that `up` unseals by itself. In production the shares are held by people, with Shamir's scheme. Whether the pinned OpenBao can unseal from a key in a file, and what a restart costs, is for the trial to say (question 5).

Until OpenBao is installed nothing changes: decisions 25 and 26 seal the first secrets with SOPS and decrypt them into each app's namespace. The move is one app at a time, after M5.

**Metrics, logs and monitoring, collected here.** Each cluster keeps its own stores (decision 4) with a short retention and its own alerts, so that it still alerts when this cluster, or the link to it, is down (decision 17). Each cluster's collectors also push metrics, logs and traces to the management cluster over one more one-way opening, `telemetry`, beside `events` (decision 28): the cluster opens the connection and the management cluster opens none into it. One dashboard there, which signs in through Keycloak, shows each person what they may see: a deployer everything, and a customer only the metrics and logs of their own namespaces (rule 8 of decision 21), by a tenant label that the collectors add and the stores enforce. A collector that cannot reach the management cluster keeps a bounded queue on disk and sends it later. A long cut loses the oldest data, not the newest, and the collector says so.

This reverses a reason in row 44, that a central log store holds every tenant's data in one cluster and carries it across segments. The management cluster is one for each DSOP and never crosses networks or impact levels (decision 27), the opening is one-way, and the tenant label is enforced by the store. What remains is the point the row made: a breach of this cluster is a breach of every tenant's logs. Its API is break-glass only and no customer code runs in it. Logs are the signal that may carry secrets, so a setting for each signal, `telemetry.central` with `metrics`, `logs`, `traces` and `events`, can leave one out. The default is all four on at production level, and on a laptop the memory table decides (question 2).

Disk is the big cost. The center stores what every cluster sends for the retention it is given, so its machines have to be sized for the fleet, and "small" now means that it runs no customer code and not that it is cheap. Decision 27's four machines are a design count, and the size of its nodes is for M5b to set.

**Two more openings.** Decision 27 added `sign-in` and `git`, and decision 28 `events`. This adds `secrets`, from each cluster's External Secrets to OpenBao, and `telemetry`, from each cluster's collectors to the stores. Both are opened by the cluster, both carry no connection back, and each cluster's identity reaches its own path and its own tenant label and nothing else. They are design, as the others are.

**SAM.** SAM contains none of this and runs `jdub`. What changes is the question. When SAM's JDUB view is on and no management cluster is known, SAM asks one line, once: "Make the local management cluster (sign-in, secrets and monitoring)? It uses memory beside SAM's model." Yes runs `jdub init` with the local defaults and remembers `auto`, and from then on SAM starts the cluster when it starts, with no question. A setting can make even the first run automatic. SAM still starts no other cluster, does not start the management cluster in an unattended job, does not do it in a DSOP, and says in one line when `jdub` is not reachable and starts nothing. SAM keeps no user list and no secret: on a laptop it acts as the person with their kubeconfig, and kubelogin gets the token from Keycloak. SAM's own sign-in is unchanged outside a DSOP (decision 21). Decision 27's rule that SAM never makes the management cluster becomes: SAM never contains the logic that makes it.

**What it costs.** Nothing here is measured. The management cluster now also runs OpenBao, the center's stores and a dashboard, beside Keycloak, Gitea and their databases, and at production level the mesh and the SIEM. Whether that fits next to a working cluster on a laptop is the question that M1d's memory table has to answer first, and the light shape must be able to leave the heavy parts off (the settings above and decision 28's). I promise no laptop figure.

**What changes elsewhere.**

- Decisions 4, 27, 28 and 30 get a note at their top. Decision 4's secrets row and decisions 27 and 28's lists of what the cluster holds are read with this one.
- The catalogue: `openbao` gets `scope: [management]` and leaves the add-ons, and `external-secrets` stays on every cluster. The fleet file and the configuration folder get a `management` block (`provider`, `shape`), a `providers` block that names each provider other than `local`, and `telemetry.central`. None of that is changed in this pass.
- The roadmap: M1d gets `jdub init`. M5 gets OpenBao and External Secrets as Core apps and the move of each app's secrets. M5b gets the central collection and the `telemetry` opening. M9's question of SAM becomes the one at creation. Those rows are changed in this pass, and so are the people's roadmap and readme.
- SAM's own roadmap has a row for its part of decision 27. It changes in SAM's next update, in SAM's tree and not here.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. The recommendation | `jdub init`, OpenBao as the one runtime store with SOPS for the bootstrap and recovery bundle, every signal collected here with a local buffer, SAM asking once | Meets what you asked for and keeps the one thing that has to exist outside the cluster. It is the largest management cluster of the options |
| B. SOPS only, no secrets server | Decisions 4 and 30 as they are, with OpenBao left as an add-on | Least to run. No rotation in one place, no record of reads, no short-lived credentials, and a password change is a commit and a sync. It is what you asked me to reconsider |
| C. OpenBao only, no SOPS | One mechanism | The bootstrap secrets live only in the state folder and in held keys, and a lost cluster with lost keys loses every secret. Possible. I would not |
| D. One OpenBao for each environment | Matches the segments | Not global, as you asked, and three more stateful apps to unseal and back up. Prod's secrets would never share a server with dev's. It is the answer if question 4 goes the other way |
| E. Everything stays per cluster (row 44) | No center | Safest for the tenants' logs and no place to look at the whole fleet, which you asked for |
| F. Two management clusters, one for sign-in and one for telemetry | Splits the risk | Ruled out: you said not two |
| G. A hosted secrets or telemetry service | No cluster to run | Ruled out: air-gapped only |

| Question | Answer |
| --- | --- |
| Recommended | The management cluster as the one control plane: `jdub init` with a choice of provider and shape, Keycloak and the access file, OpenBao as the store with SOPS for bootstrap and recovery only, every cluster's metrics, logs, traces and events collected here with a local buffer, and SAM asking one question when it creates the cluster |
| Alternatives considered | SOPS only (B), OpenBao only (C), one OpenBao for each environment (D), everything per cluster (E), two management clusters (F), hosted services (G) |
| For | One place to add a person, grant a role, rotate a secret and look at every cluster. The same shape on a laptop and in production. A secret store whose reads are recorded and whose access follows the groups of the access file. A cluster keeps working when this one is down. One management cluster and one Keycloak, as you asked |
| Against | The most valuable target in the product: identity, secrets, telemetry and Git in one cluster, so a breach there reaches every tenant. A bigger cluster than decision 27 sized, with a disk that grows with the fleet. One more stateful app to unseal and back up. A laptop may not fit it beside a working cluster and SAM's model. Two realms still exist when a laptop and a site are not connected |
| Cost and resources | Unmeasured. OpenBao and the center's stores and dashboard are added to a cluster that already holds Keycloak, Gitea and two databases. The laptop's answer comes from M1d's memory table |
| Operations and upkeep | OpenBao is unsealed at each restart and its snapshots are part of the restore drill. The bootstrap bundle is kept outside the cluster and renewed when a recipient changes. The center's retention is a setting. One more cluster to upgrade first, as decision 27 says |

**Not checked.** Nothing of this is built, and I tried none of it. Open from this decision:

- That OpenBao, pinned at 2.7 in the catalogue, runs in the management cluster with no internet, unseals from a key in a file, and signs people in through Keycloak's OIDC with a policy for each group.
- That External Secrets reads OpenBao, and that a second cluster's service-account token is accepted by the JWT method against a public key held in OpenBao, with no call back into that cluster.
- That the center's stores enforce a tenant label as the one thing a customer's view is cut by, and that a collector's bounded queue on disk loses the oldest data first when a link is cut.
- Whether a laptop fits the management cluster, the working cluster and SAM's model together, which is M1d's memory table.
- What credential lets a laptop join a site's management cluster (`--join`), who issues it and how it ends. I have not designed it.
- That the two new openings, `secrets` and `telemetry`, and the rule that each cluster reaches only its own path, can be written in the fleet file's segments and checked as the others are.
- Everything that decisions 27 and 28 left open about the management cluster.
- That the OpenTofu state made on the bastion moves to a backend on the management cluster's ops host, that the bastion's copy can then be removed, and that no later step needs the bastion again.
- That an `init` stopped half way can be taken up again, or removed, from the tags on the machines it made, from a second bastion.
- That a replacement bastion can find the cluster and sign in with the provider's name, its address and its root CA, and no other file.
- That `init` can be run from a machine of the account with an instance role, and from outside it with a short-lived key, with the same preflight. `nodes-aws` is not built (M7), and nothing here was tried on AWS or on any other provider.

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | OpenBao as the one runtime store, with SOPS kept only for the bootstrap and recovery bundle? | Yes, after a trial of OpenBao in the management cluster like the ones for Keycloak and Gitea | Whether decisions 4 and 30 stand as they are (option B), or SOPS goes (option C) |
| 2 | Every cluster's metrics, logs and traces collected in the management cluster, with a short store kept in each cluster and a setting for each signal? | Yes. All four on at production level, and on a laptop the memory table decides | Whether row 44 stands. Logs are the signal that may carry secrets |
| 3 | SAM asks one question when it creates the management cluster and starts it by itself after that? | Yes, with a setting that makes the first run automatic too | Whether the first start also needs no question, and how far decision 27's loosening of the helm module's line goes |
| 4 | One OpenBao for a DSOP, with a path and a policy for each environment, or one for each environment? | One, because you said global. Prod can get its own later if a site asks | How much one server may hold, and the number of stateful apps to unseal |
| 5 | Where does the unseal key live? | In the state folder on a laptop, so that `up` unseals by itself. In production, shares held by people | Whether a restart on a laptop waits for a person, and what a loss of the folder costs |
| 6 | Does `jdub up` make the light local management cluster by itself when none is known? | Yes, and it says so in one line | Whether a first `up` stops and asks for `jdub init` instead |
| 7 | May a laptop join a site's management cluster, and with what credential? | Yes, by an invitation that a deployer issues, and never silently. It is not designed | Whether a person who is connected to a site has one realm and not two |
| 8 | Is "provider" the word for what you called the environment, with "environment" kept for dev, staging and prod? | Answered on 4 Dec at 19:06: yes, "provider", which you chose over my "place". Decision 20 already says provider | The words of the flags and of the configuration file, and nothing else |
| 9 | Is HA the default for every provider but `local`, with `--shape light` for a cheap trial? | Yes. A named provider is the one that others rely on for sign-in and secrets, and one node has no second copy | The first trial in an account: two machines with `light`, four with `ha` |
| 10 | Should there be a move from a local management cluster to a named provider? | No, not now. A test that is to become the real one starts at its provider | Whether a laptop's trial can later become a site's. If yes, it is designed with M7 |

**Order of work.** Each step ends with something you can run. None is done.

1. M1d: `jdub init` with `--provider local` and `--shape light` or `ha`, the management cluster made first, the instance record, and the first secrets in the state folder, as `secrets.json` does now. The memory table gets its rows.
2. M2 and M3b: Gitea and Keycloak install into it with SOPS-sealed secrets, as decisions 25 and 26 say.
3. M4: the backups and the restore drill for both databases.
4. A trial of OpenBao in the management cluster: unseal, the OIDC sign-in with groups, the JWT method from a second cluster, External Secrets, and its memory.
5. M5: OpenBao and External Secrets as Core apps, and each app's secrets moved from SOPS into the store one app at a time. The bootstrap bundle stays on SOPS.
6. M5b: the central collection of metrics, logs and traces, the `telemetry` opening and the tenant views, with the dashboard behind Keycloak.
7. M7: `--provider NAME` for a provider of `nodes-ssh` or `nodes-aws`, with the handover of the state to the ops host, and `--join`; three nodes, the `secrets` and `telemetry` openings in their segments.
8. M9: SAM's question at creation and its start with no question after.

## Decision 33: The machines of a cluster at a provider: any launchable image of a supported system, control planes that stay in their cluster, and a host that is hardened too

*Added on 4 Dec 2026 from your three questions of 19:08, 19:10 and 19:13 (Pacific), sent while I was building the release. You asked whether a provider such as AWS needs an AMI with a container engine in it, and whether any available AMI of the system we need could be enough; whether the management cluster could be the control plane of the other clusters, which would then be worker nodes only, to save cost; and whether the hosts of clusters that run as CaiN on EC2 need hardening too. Its five questions are open. Nothing of it is built or tried, and nothing for AWS exists yet (M7). What I did is read this record, the RKE2 architecture page, and the pages of Kamaji, k0smotron, HyperShift and Kubernetes about hosted control planes and Konnectivity, on 4 Dec 2026. It amends decisions 3, 13 and 20, and corrects two rows about the node image, one in the air-gapped section and one in decision 9. Where it differs from them it wins.*

*Amended by decision 34 on 4 Dec 2026, at your messages of 19:24 and 19:26: option B (an image that JDUB builds and imports) becomes the production path as `image: jdub`, with `image: ID` and `image: auto` kept, so question 2 is widened. Option E, hosted control planes for throwaway and dev clusters, stays a later trial, and it does not work with RKE2 as far as I could read. Where this decision and decision 34 differ, decision 34 wins.*

**Recommendation: find a machine's base image by what it is and check it at first boot, keep each cluster's own control plane, use CaiN on EC2 only for throwaway clusters, and harden the operating system of every machine whatever runs on it.** A node at a provider is a real machine that starts from a stock image the account can already launch, with no container engine in it and no custom image, and takes JDUB's kit. The image is not typed: `image: auto` lists what the account can launch, keeps the images of a supported system, release and architecture, and shows the one it would use. The first boot reads the machine before it starts RKE2 and either goes on or stops with one reason. The control planes of the production-level clusters stay in their clusters, three nodes each or combined roles, because hosting them in the management cluster would turn a cluster that holds sign-in and secrets into the one that every API server waits for. The operating system of a machine is a fourth scope of the STIG checks, because with a stock image nobody else hardens it.

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Right now, if we picked provider, say AWS, it would expect an AMI to launch the EC2 that exists with Docker or something installed, correct? Is there a way to completely get rid of that, so as long as any available AMI exists from the one we need then it works, or is this something we can't get away from?"
2. "Also, in the management cluster, the global control plane, is it possible to make those the control planes for all the subsequent clusters, and they just consist of the worker nodes, to save on costs?"
3. "So management cluster with n amount of control planes needed to support all four clusters with HA."
4. "If we run the main clusters as CaiN on the EC2s, and those are hardened, do we need to harden the nodes they exist on?"

**How I read your rules.**

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | Any available image of the system we need should work, with nothing installed first (1) | A machine needs a base image the account can launch and a system the kit has packages for. `image: auto` finds it and the first boot checks it. No engine and no custom image are needed on a node |
| 2 | Save the cost of control planes (2) | The savings that the record already has come first. Hosted control planes are evaluated and not made the default |
| 3 | One management cluster with as many control planes as four clusters need for HA (3) | Its own control plane stays at three nodes. What hosted control planes would add is pods on its workers, in three failure domains |
| 4 | Know whether the hosts of CaiN on EC2 need hardening (4) | Yes. CaiN stays for laptops, builders and throwaway clusters, and a fourth scope of the STIG covers a machine's operating system |

### The design

**1. The image: what is needed and what is not.**

- **What the record said.** Decision 20 already says that nodes run the stock image plus the kit and that a custom image is an optional speed-up and never required. It lists "a base operating system image the account can already launch" as the third thing that the account owner must supply, because AWS does not copy an AMI into GovCloud and importing one needs an S3 bucket, a `vmimport` role and STS. The kit carries "the operating system packages the cluster needs as an offline repository for the chosen operating system". Earlier text was written first: the air-gapped section says that the operating-system packages are baked into the node image, and decision 9 says that AWS imports the node image as an AMI. Those two rows are corrected in this pass. The name of layer 2 stays, because a container node still has a node image, and decision 15's node image bundle is read as the image of a container and the kit of a machine.
- **No container engine on a node.** RKE2 brings its own containerd, so a node needs no Docker or Podman in its image. An engine is needed on the computer that runs `jdub`, to load the seed. The one open point is the ops host (decision 2), which runs a registry, an object store, DNS and a time source. The record does not say whether they run as containers under an engine that the kit puts there, or as plain services, and M7 settles it. Either way the engine would come from the kit's offline repository and not from the image.
- **What cannot go away.** A base image has to exist that the account can launch: nothing boots from nothing. It has to be of a system that the kit has packages for, because the cluster needs host packages that no image can be assumed to have: the iSCSI and NFS clients that Longhorn uses, SELinux policy where it is enforced, time sync, and kernel settings such as `vm.max_map_count` (decision 28). So the rule is any image of a supported system, release and CPU architecture, and not any image. Whether a machine is in FIPS mode is a state of its image and of its kernel: JDUB reads it and reports it, and cannot make an arbitrary system validated afterwards (decision 21 and `docs/STANDARDS.md`).
- **`image: auto`.** The default of a provider's `image` setting (decision 32). `init` lists the images the account can launch with an EC2 call, which the installer's identity of decision 20 (EC2 and VPC actions only) already has the right to make. It keeps those that are available and of a supported system, release and architecture, prints them with the one it would use in the dry run, and takes the newest. `image: ID` pins one. Nobody types an image ID unless they want a particular one.
- **A check before RKE2.** The first-boot step of the kit reads the system's name and release, the CPU architecture, the cgroup version, SELinux's mode, the kernel's FIPS flag, systemd, the free disk and the clock. It then installs the offline packages for that release, or stops with the one reason ("this image is Ubuntu 24.04 and the kit carries packages for the Red Hat family, release 9") and changes nothing else. It is the capability report of decision 20, run on the machine itself.
- **Which systems.** The record fixes no list, and decision 20 asked you which base image the account offers (question 1 below). My default is the Red Hat family, release 9, on x86_64 first, and a second system only with a test on it. A new system is a package set and a test and changes no design. The release workflow builds the amd64 seed only, and the arm64 hash in `bundles/lock.json` is empty.
- **A custom image stays an optional speed-up.** An optional step could write what the first boot made as an image of the account's own, so that later boots skip the install. It is never required.
- **Not chosen: replacing a stock system with our own.** A stock machine could be booted into JDUB's own system image from its first-boot data (kexec), so that any image would do. I have not designed or tried it, it puts the validated-modules question on an image of ours, and it needs more of the account's rights than the rest. It stays an alternative (option C).

**2. Control planes: hosted in the management cluster, or in their own cluster.**

A hosted control plane runs a cluster's API server, controller manager, scheduler and datastore as pods in another cluster, and the cluster itself has worker nodes only. What I read, on 4 Dec 2026:

| Project | What it hosts | Workers | What I read about the connection |
| --- | --- | --- | --- |
| Kamaji (Apache-2.0, CLASTIX) | Upstream Kubernetes control planes as pods, made with kubeadm | Machines that join the hosted control plane | Each control plane pod has a Konnectivity server on port 8132, and the agents on the workers open the connection to it. The datastore is etcd, or MySQL, PostgreSQL or NATS through kine, and one datastore can serve several control planes |
| k0smotron (Apache-2.0) | k0s control planes as pods | k0s workers | RKE2 is not mentioned |
| HyperShift | OpenShift control planes only | OpenShift workers | Not applicable |
| vCluster | A virtual cluster's control plane as pods. With "private nodes", dedicated workers | Private nodes join it | The page I read marks v0.38 as limited availability and does not say which tier holds private nodes |
| RKE2 itself | The control plane as static pods on its own server nodes | Agents, which register with a server | The page says nothing of hosting the control plane elsewhere |

Why I would not make it the default:

- **It would not be RKE2.** The hosting projects run upstream or k0s or OpenShift control planes. As far as I can tell an RKE2 agent registers with an RKE2 server, so an RKE2 worker would have no server to join. The workers would be plain kubeadm nodes, a second distribution in a product that chose one tool for each job, and the RKE2 STIG scope of decision 13 would not apply to the control plane.
- **Shared fate.** Decision 2 says that when the other side is down the environments keep running, and decision 17 builds on it. With hosted control planes the API servers and the etcd of the DSOP and the three environments sit in the management cluster. While it or the link is down, no cluster can schedule, heal, scale or rotate certificates, and as far as I know the pods of a node that reboots in that time do not come back. A breach there is administrator on prod, and decision 32 already names this cluster as the most valuable target.
- **The openings.** Decisions 27 and 28 say the management cluster starts no connection into another segment. That rule can survive: Kubernetes' own page on the service says that with Konnectivity the agents initiate the connections, so the control plane opens none into the nodes. But the opening would carry every API call of every cluster and not a trickle of events, and each hosted API server needs an address that nodes can reach with no cloud load balancer. Nothing of that is designed.
- **The saving is smaller than it looks.** In the full shape each cluster has three control-plane nodes, so 12 of the 31 or more machines of decision 12 are control-plane nodes. The management cluster would have to grow to hold them: a hosted control plane is three etcd members, two or more API servers, a controller manager, a scheduler and Konnectivity, in sizes that I did not find and did not measure. In the combined-role shape, where three nodes do both jobs, it saves no machine at all, because the workloads still want three nodes in three failure domains. So at most 12 machines in the full shape, less what the management cluster must add, and none in the small one.
- **One more tool to carry.** An operator in the management cluster with its own images, upgrade path and datastore, outside the catalogue, the seed and the gate. A datastore shared by several control planes is shared fate again.

**On your "n".** The management cluster's own control plane stays at three nodes, the quorum of decision 27. What hosted control planes would add is pods on its workers, spread over at least three failure domains so that each hosted etcd keeps its quorum. So n is a capacity of workers and not a number of control-plane nodes.

**What saves the money, from decision 12.** Combined roles, with no machines for control planes. The DSOP and dev sharing one cluster: three clusters and 12 machines, 16 with the management cluster. A `light` shape for non-production. Small control-plane machines, because every size is a setting.

**Where it could be right.** A throwaway or dev cluster, behind a setting, where shared fate costs little. I would try it after M7, with one hosted control plane, kubeadm workers, the management cluster stopped and started under it, and the memory and disk of the control plane written down. Until then nothing in the design depends on it (options D and E).

**3. CaiN on EC2s, and the host.**

- **The host is the boundary.** CaiN's node containers are privileged, which is root-equivalent on the host, and decision 3 says CaiN "is not a security boundary and not a production profile". Hardening inside the cluster does not protect the EC2: a breakout lands as root there, next to every other node container on it.
- **Some hardening can only happen on the host.** The kernel and its patches, the kernel's FIPS flag, the sysctls that RKE2's CIS setup wants (`protect-kernel-defaults` needs them set on the machine), and the modules that Longhorn and Falco need.
- **Two operating systems to keep.** The host and the node image inside it each need patching, scanning and a STIG check, and the container engine's socket is root.
- **High availability is logical.** Node containers on one EC2 share its disk, power and zone, which decision 2 calls logical HA, and `jdub status` prints "logical HA: one machine". Real HA needs one host in each zone, and then the host is the node and the container is a layer too many.
- **So.** At a provider, a cluster of the DSOP or of an environment uses `nodes-aws` or `nodes-ssh`, with the machine as the node and one operating system to harden. CaiN on EC2 is for a throwaway cluster (decision 24): the host gets the same baseline as a node, one cluster to a set of hosts, and the fleet check refuses CaiN for the DSOP and the three environments (question 5). CaiN would also shrink the need of an image to "a Linux that runs an engine, with cgroup v2 and the right modules", because the node image carries the userland. That moves the problem and does not remove it: the host's kernel, FIPS state and hardening are still ours.
- **A fourth scope for the STIG checks.** Decision 13 has three: the image's operating system, the workload and the cluster. None covers the operating system of a real machine, so with a stock image and the kit nobody hardens it. The first boot would run OpenSCAP with the SCAP Security Guide profile for that system, offline from the seed, record the result in the evidence, and apply fixes only from a tailoring that has been tested with RKE2, because some rules fight Kubernetes (the one about IP forwarding, as far as I know). Report first and fix later. Not designed or tried.

**What changes elsewhere.**

- Decisions 3, 13 and 20 get a note at their top or under their table. The operating-system row of the air-gapped section and the node-image row of decision 9 are corrected.
- The roadmap: M7 gets the image found by `image: auto`, the first-boot check and the fourth scope. The rows are changed in this pass.
- The configuration: a provider's entry gets `image` (`auto`, or an image ID) beside its account, region and sizes (decision 32). Nothing of that is changed in code in this pass.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. The recommendation | `image: auto` and a check at first boot, no engine in a node's image, each cluster keeps its control plane, CaiN on EC2 for throwaway clusters only, and a fourth scope of the STIG | Asks the account for one launchable image of a supported system and nothing else. Keeps the isolation and the independence that the earlier decisions built |
| B. A node image that JDUB builds and imports as an AMI | The early design of decisions 2, 4 and 9 | Gives a controlled system and a uniform one. It needs an S3 bucket, a `vmimport` role and STS, AMIs do not copy into GovCloud, and it is the first thing a locked account refuses. Kept as an optional speed-up |
| C. Boot a stock machine into JDUB's own system (kexec) | Any image would do | Not designed or tried. Puts the validated-modules question on an image of ours, and needs more rights. An alternative only |
| D. Hosted control planes in the management cluster for every cluster | Workers only in the other clusters | Saves at most 12 machines in the full shape and none in the small one. Not RKE2, shared fate, and one more operator. Not recommended |
| E. Hosted control planes for throwaway and dev clusters, as a later trial | A setting per cluster | Possible after M7 and a trial. A second distribution on the workers is its cost |
| F. CaiN on EC2 for the DSOP and the environments | Few images to ask for, cheap | Ruled out: privileged nodes, logical HA, two systems to harden |
| G. CaiN on EC2 for throwaway clusters | A host that runs an engine | Fine, with the host hardened like a node and one cluster to a set of hosts |

| Question | Answer |
| --- | --- |
| Recommended | Any launchable image of a supported system, found and checked and not typed; each cluster's own control plane; the machine's operating system as a fourth STIG scope; CaiN on EC2 only for throwaway clusters |
| Alternatives considered | An imported node image (B), kexec (C), hosted control planes everywhere (D) or for dev (E), CaiN for production (F) |
| For | A cluster needs from the account one image and nothing built ahead. A wrong image stops with one reason before anything is installed. A cluster keeps working when another is down. The machine is checked like the rest |
| Against | The kit carries a package set for each supported system and release, and the first boot does more. The control-plane machines stay, so the full shape stays at 31 or more. A fourth scope is more evidence to keep, and a STIG fix can break Kubernetes |
| Cost and resources | Nothing measured. A management cluster at a provider is four machines, or two with `light`; a hosted control plane's size is unknown |
| Operations and upkeep | A package set and a test for each supported system and release, the SCAP content renewed with the seed, and the first-boot results kept in the evidence |

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Which base system image does the account you will test in offer: the Red Hat family 9, Ubuntu 22.04 or 24.04, or Amazon Linux 2023? It has been open since decision 20 | The Red Hat family, release 9, on x86_64, because a Department of Defense host is expected to be RHEL (decision 18) and a FIPS-enabled RHEL-compatible host is what Keycloak's FIPS mode supports (decision 21) | The first package set and the first test of M7 |
| 2 | Is `image: auto` with a check at first boot the way, in place of an image ID that a person types? | Yes. A person can still pin an ID | Whether `init` asks for an ID |
| 3 | Does each cluster keep its own control plane, with hosted control planes only a later trial for throwaway and dev clusters? | Yes | Whether the machine counts of decision 12 stand |
| 4 | Does the first boot gain a fourth scope of the STIG, the operating system of the machine, report first and fix later from a tested tailoring? | Yes | Whether a stock image can be used where the site does not offer a hardened one |
| 5 | May a cluster run as CaiN on EC2s? | Only a throwaway one, one cluster to a set of hosts, and the fleet check refuses it for the DSOP and the three environments | Whether a test cluster can be made in an account whose image only has to run an engine |

**Not checked.** Nothing of this is built, and I tried none of it.

- That a stock image of the chosen system boots in an account, takes the offline repository and passes the first-boot check. Nothing for AWS exists (M7).
- That the installer's identity may list images in GovCloud and the Secret Region and sees what the account can launch there. `DescribeImages` is an EC2 action, so I expect it, and I read nothing of either partition's API for it.
- That SCAP Security Guide content exists for each supported system and release, runs offline from the seed, and which of its rules fight RKE2. The IP forwarding rule is the one I know of.
- That an RKE2 agent cannot join a hosted control plane. I read RKE2's architecture page, which describes servers as the place agents register, and none of the hosting projects' pages names RKE2. I tried none.
- That the pods of a node that reboots while the API server is down do not come back. That is how I know the kubelet to work, and I did not find it in a page and did not try it.
- The size of a hosted control plane, its etcd and API servers, in memory and disk. None of the pages I read gave one, and I measured nothing.
- Kamaji's use with no internet, its release state and which of its parts are enterprise features. Its GitHub page shows no release and does not mention either, and I did not open the rest of its documentation.
- vCluster's private nodes: the page I read says the open-source version needs no licence and that v0.38 is limited availability, and does not show whether private nodes are in the free tier.
- Whether a machine's kernel FIPS flag is what an authorising official will look at, and whether the node's operating system has a profile in the SCAP content at all.

**Sources.** [Kamaji concepts](https://kamaji.clastix.io/concepts/), [Kamaji and Konnectivity](https://kamaji.clastix.io/concepts/konnectivity/), [Kamaji on GitHub](https://github.com/clastix/kamaji), [k0smotron](https://github.com/k0sproject/k0smotron), [HyperShift](https://hypershift-docs.netlify.app/), [vCluster private nodes](https://vcluster.com/docs/vcluster/configure/vcluster-yaml/private-nodes), [RKE2 architecture](https://docs.rke2.io/architecture), and [Kubernetes: communication between nodes and the control plane](https://kubernetes.io/docs/concepts/architecture/control-plane-node-communication). All read on 4 Dec 2026.

## Decision 34: A node image that JDUB builds and a person imports once, an open tool to build it, and what a hosted control plane can be with RKE2

*Added on 4 Dec 2026 from your messages of 19:24, 19:26, 19:38 and 19:47 (Pacific), sent while I was writing the release page. You said that we may have to bring a hardened image that is imported by hand into each provider and is always up to date, built with Packer in the IaC. You said you like the idea of hosted control planes, because you mean to have backup and failover for quick recovery, and asked whether it can work with RKE2. And you said to use the RKE2 image-builder templates for Packer. At 19:38 you said that everything local and everything in production should start from the same base image, so that testing is representative, and you asked whether only the STIGs on the base image make RKE2 secure or whether other parts do, and whether we can STIG our own Rocky image and use whichever distribution we want. At 19:47 you sent three more: local and throwaway clusters can still be k3s but with the image built for the main clusters, ideally RKE2 runs in CaiN because that makes it easier for both, and a secure image still has to be built for providers. Its seven questions are open. Nothing of it is built or tried. What I did is read the pages listed under Sources on 4 Dec 2026 and answer in the chat the same evening. It amends decisions 3, 20 and 33, and where they differ this decision wins: option B of decision 33, an image that JDUB builds and a person imports, becomes the production path, its option E, hosted control planes for throwaway and dev clusters, stays a later trial, and a CaiN node in decision 3 is to start from the same image as every other cluster, with RKE2 as the aim and k3s as the fallback, once a trial has run (section 4).*

**Recommendation: a JDUB node image is how a production machine starts at a provider. It is built from a recipe in `iac` with an open tool and imported once by a person. A site's own image and a stock image stay possible. Each cluster keeps its RKE2 control plane, and failover, backup and quick recovery come from three servers in three zones, etcd snapshots in the management cluster's store, and a replacement machine from the image.** The image holds a hardened system, RKE2 with its air-gap images, and the first-boot check of decision 33, and nothing that belongs to one site. The tool that builds it must be open source, which rules out Packer from version 1.10 on. The RKE2 templates for Packer are a reference and a first trial and not something JDUB depends on. RKE2 cannot have a hosted control plane as far as I could read: its nodes join through the supervisor of an RKE2 server, and even SUSE's own hosted control plane is built on K3s. Every cluster starts from that one image, a CaiN node from its container form, so that a local result says something about a production machine. RKE2 is the aim for local clusters too, with k3s on the same image as the fallback for local and throwaway clusters. A container cannot test the kernel, which is why the secure disk image stays the production path, and a trial of RKE2 as a container comes first (section 4). A STIG on the base covers the operating system, one of six layers that make RKE2 secure, and Rocky Linux has no certified STIG content, so an image of it is scored and not certified (section 5).

**What you said.** Your words, with the spelling and punctuation tidied and no word changed:

1. "Maybe we have to bring a hardened image that can be installed like a VMDK or OVA that can be put in different providers like AWS, GCP, Azure and so on, and we import it as a manual steps for setup in whichever environment, and we always have an up to date JDUB image. Maybe it can be a Packer build in the IaC so we can always make updates manually, separate from everything else."
2. "I do like the hosted control plane idea because we intend to back up or have failover options for quick recovery, or will have. Is it possible to make it work with RKE2?"
3. "Using RKE2 image builder templates for Packer."
4. "I think all the local and prod stuff should use the same base image to be representative of the real thing for testing. Other than that we continue with the path. Quick question: is it only the STIGs to the base images on RKE2 that make RKE2 secure, or is there other parts of it? We can STIG our base image of Rocky and solve it and use whichever distribution we want?"
5. "Local and throwaways can still be k3s, but the image used should be the same as the image built for the main clusters."
6. "Ideally running RKE2 in CaiN does make it easier for both."
7. "Still need to have a secure image built for providers though."

**How I read your rules.**

| # | Your rule | What I made of it |
| --- | --- | --- |
| 1 | A hardened image, imported by hand into each environment, always up to date (1) | A JDUB node image: one recipe, one disk, converted to the format each provider takes, imported once for each account, region and version, with a new version when the system needs a patch |
| 2 | A Packer build in the IaC, with updates apart from everything else (1) | The recipe lives in `iac/shipped/images/` and has a command of its own, so an image can be rebuilt without touching a cluster. The tool must be open: Packer is not from 1.10 on |
| 3 | Hosted control planes for backup and failover, if RKE2 allows it (2) | It does not, as far as I could read. The same aims are met in other ways (section 3) |
| 4 | Use the RKE2 image-builder templates for Packer (3) | A reference and a first trial, on the last open release of Packer. Not a dependency |
| 5 | Local and production use the same base image, so that testing is representative (4). Local and throwaway clusters may still be k3s, but the image they use is the one built for the main clusters (5) | One recipe makes the image that every cluster starts from. A machine at a provider starts from its disk form and a CaiN node from its container form (section 4) |
| 6 | Ideally RKE2 runs in CaiN, which makes things easier for both (6) | RKE2 is the aim for every cluster, local ones too: one distribution, one set of settings. k3s is the fallback for local and throwaway clusters when RKE2 does not run in a container or does not fit a laptop. A trial comes first (section 4) |
| 7 | A secure image is still needed for providers (7) | It stays the production path: the disk form, scored at a STIG baseline and imported by a person (section 1). The container form is for local use and cannot prove the kernel layers (section 4) |
| 8 | Is it only the STIGs on the base that make RKE2 secure, and can we STIG our Rocky base and use any distribution? (4) | No: a STIG on the base is one layer of six. The recipe can change base, and a base with no certified STIG content gets a score and not a certification (section 5) |

### The design

**1. The image.**

- **What is in it.** A system at a STIG baseline, scored with OpenSCAP at build time with the report kept beside the image. RKE2 and its images tarball, placed where RKE2 looks for them. `rke2-selinux`: the air-gap page of RKE2 says that on an SELinux machine it has to be installed by hand, with offline copies of `container-selinux`, the SELinux policy packages and the tools, and the install-methods page says the tarball method does not install it. Cloud-init with the data sources of the providers. The kernel-settings file and the `etcd` user that RKE2's `cis` profile expects of the host (section 5). The first-boot check of decision 33. A file that says which image this is: its name, its version and the hash of its recipe. **Not in it:** a container engine, a key, a token, a cluster name or an address. Decision 23 says that nothing per install is baked in, and it holds here: one image is the same bytes for every site, and the cluster's identity arrives in the machine's first-boot data.
- **What it saves.** With a stock image the kit installs the packages and `rke2-selinux` at first boot from an offline repository, which is a mirror to build, carry in and keep. In the image they are already there, scanned and scored, so a replacement node has nothing to fetch and should join in minutes. I have not timed one.
- **Three ways to name an image.** `image: jdub` is the image of this release: JDUB finds it in the account by its tags, which a person puts on at import, and each machine checks at first boot that it really came from it. `image: ID` is an image the site has or must use, for example a golden image that its own pipeline makes, and it takes the kit at first boot as decision 33 says. `image: auto` is decision 33's: any launchable image of a supported system, which is how a first try in a new account starts. Nobody types an ID unless they mean to pin one.
- **The import is a person's step.** It needs rights that JDUB's installer identity does not have (EC2 and VPC actions only, decision 20), and it is done once for each account, region and version. In AWS it is done again in each partition, because an AMI does not copy across them (decision 20). A check before anything is created says whether the image is there with the right tags, and the first-boot check says whether the machine came from it. The steps for each provider are written up when the first one has been tried. A command that does them could come later, inside the provider's adapter, because provider words belong to adapters only.
- **One disk, several files.** The build makes one raw disk and converts it with `qemu-img`: a stream-optimized VMDK or an OVA for VMware and AWS, a fixed VHD for Azure, a `disk.raw` in a tarball for Google, and qcow2 for KVM. That one disk boots on every provider is not proved. I would try AWS first, and each other provider adds a test of its own.

| Provider | What its page says (read on 4 Dec 2026) |
| --- | --- |
| AWS (VM Import/Export) | Takes OVA, stream-optimized VMDK, VHD or VHDX, and raw. Does not take ARM64 or a physical-to-virtual image. Its list of tested Linux kernels has Rocky Linux 9 and 10, RHEL 9 and 10, Ubuntu 22.04 and 24.04, and Amazon Linux, and not AlmaLinux. It needs an S3 bucket in the Region, an IAM role named `vmimport` and a call to `import-image`, with `--boot-mode uefi` for a system that boots that way |
| Google | Takes a monolithic VMDK, or a raw disk named `disk.raw` in a `.tar.gz`, among other formats. It needs the VM Migration API on the project and its roles. A "skip OS adaptation" option exists |
| Azure | Takes a fixed VHD only, not VHDX, of at most 1,023 GB and a whole number of megabytes. The image needs cloud-init or the Azure Linux Agent. Generation 1 and 2 are both supported |

- **What JDUB may ship.** The recipe, always. A finished image only of a system that may be handed out. Rocky Linux and AlmaLinux are free software and I would expect to be able to pass an image of them on, and RHEL is licensed by subscription, so I would assume that whoever holds the subscription builds it from the same recipe. I read neither one's terms. Rancher Government Solutions' own offer in the AWS Marketplace is a CloudFormation template on SUSE Linux Enterprise Server 15 SP4 and not an image, so SUSE is a candidate base too, and I did not look at it. The image would be a download beside the release and signed with the release key. It is not part of the installer's folder, which a laptop does not need.
- **Two clocks.** The system's patches change the image: a new version when the system needs one, and the machines are replaced one by one. RKE2's version is pinned with the release. Whether RKE2 is upgraded in place or by a new image is the upgrade design of M7 and is not decided here.
- **The ops host.** It needs an engine for its registry and its other services, which decision 33 left open. One recipe could make two images, `node` and `ops`, so that a node still carries no engine. Open.
- **The air gap.** With no route out, the image arrives on media with the release, the account's owner imports it, and nothing is fetched. That is the case in which the stock path costs most (the stricter environment of decision 20), and a site's own golden image still serves it through `image: ID`.

**2. The tool that builds it.**

| Candidate | Licence, as I read it | What I found | My view |
| --- | --- | --- | --- |
| Packer 1.10 and later | Business Source License 1.1. The CNCF's governing board ruled on 21 Mar 2024, on a request from Kubernetes' image-builder, that it is not open source | The usual tool, and the one the templates you named are written for | Breaks the rule that every tool is free and open source, the rule that gave us OpenBao for Vault and OpenTofu for Terraform |
| Packer 1.9.5 | MPL-2.0, the last release under it. Kubernetes' image-builder pins it for that reason | The templates should run on it. I found no maintained open-source fork, and a discussion of Jan 2024 knew of none | Fine for a trial. Frozen: it gets no later fixes. The licences of its plugins are not read |
| osbuild (under RHEL's image builder) | Not read | The titles in Red Hat's documentation list AMI, VMDK, GCE, VHD, qcow2, raw, ISO and PXE outputs and "security-hardened and FIPS-compliant" images. The sources of bootc-image-builder moved into osbuild's image-builder, and a deprecation notice that I did not read is linked | The first to try if its licence is open. Centred on the Red Hat family |
| A script of our own | Ours | QEMU, a kickstart or cloud-init file, OpenSCAP and `qemu-img`, run by a JDUB command | Fewest dependencies, and it works on an air-gapped builder. The upkeep is ours |
| mkosi, diskimage-builder, kiwi | Not read | Not looked at | Not considered yet |

**The templates you named.** I take them to be Defense Unicorns' `uds-rke2-image-builder`, the only RKE2 Packer templates I found. GitHub would not load for me, so I read a copy of its README: Packer code that builds STIG'd RKE2 images, with RKE2 and its images pre-installed and "airgap ready". It names RHEL 8 and Ubuntu 20.04 as its systems "currently" and AWS and Nutanix as the places to build, and it says local-only development is not supported. I could not see its licence, its last change, its Packer version, where its STIG rules come from or its commands. RHEL 8 and Ubuntu 20.04 are older than the systems on AWS's tested list. So I would use it for what it shows, which is which STIG items are applied and how RKE2 and its images are put on a disk, and for a first trial in the AWS account on Packer 1.9.5, and I would not make JDUB depend on it. Rancher's Cluster API provider for RKE2 describes the same contract from the other side: cloud-init or Ignition, systemd, and the RKE2 files in a known folder, with `airGapped: true`.

**The trial.** One image from each of two recipes, the templates on Packer 1.9.5 and osbuild on Rocky Linux 9, imported into the AWS test account, with one node started from each. What gets written down: the licence, whether it builds with only a carried-in package mirror, the size of the recipe, the build time, the STIG score and the rules that were left out, and the time from the start to a node that has joined. The better one becomes the build. If neither passes, the script of our own is next.

**3. Hosted control planes, and RKE2.**

What I read, on 4 Dec 2026:

- **RKE2's own pages.** The API server, the controller manager, the scheduler and etcd run as static pods on the server nodes. Every node must reach the server nodes on port 6443 and on port 9345, which the requirements page calls the RKE2 supervisor API. So an RKE2 node joins through the supervisor of an RKE2 server, and a hosted API server has none.
- **Cluster API Provider RKE2.** The control plane is a set of machines, and registration goes through the control plane's endpoint, which must allow 9345. Its page does not mention hosted control planes.
- **Kamaji.** In a discussion of May 2024 called "Kamaji worker nodes on RKE2" its maintainer says Kamaji is pure upstream and joins nodes with kubeadm, and that RKE2 support would take effort and the backing of SUSE Rancher. It has no later reply, and I found nothing newer.
- **SUSE's own hosted control planes.** SUSE Virtual Clusters, from k3k (Apache-2.0), has an HCP mode, experimental in 1.2.0, in which the control plane runs as pods on the host cluster and workers join with the standard K3s installer. The maker of RKE2 built its hosted control plane on K3s.
- **What a different distribution costs.** DISA's STIG is the "Rancher Government Solutions RKE2" one, and SUSE says that RKE2's hardened images are made with a FIPS 140-3 compliant process, for Linux amd64 only. A hosted control plane of Kamaji or k3k is neither, so a cluster made that way has none of RKE2's scope and needs one of its own, which nobody has written.

So: not with RKE2. I found nothing that hosts an RKE2 control plane in another cluster, and nothing in RKE2's documentation that lets a node join without a server.

**What you want is met in other ways.** A control plane that survives a loss and comes back fast, with its backups in one place:

| Need | With RKE2 as it is | What JDUB has to do |
| --- | --- | --- |
| Failover when one server is lost | Three servers in three zones. The cluster carries on with the other two | The HA shape puts one in each zone, and the zones are read at install (decision 20) |
| Backups in one place | etcd snapshots are on by default, at 00:00 and 12:00, five kept on each server's disk, and they can go to an S3-compatible store with the `etcd-s3` settings | Point every cluster's snapshots at the management cluster's store, with the retention set for the whole cluster. A restore needs the S3 settings on its command line, because the secret that holds them cannot be used during a restore, so they are kept with the ops host |
| One server replaced | A new machine joins with the cluster's token | The same image, the token from the secrets store and the first-boot check |
| Everything lost | On a new machine, copy the snapshot or reach the store and run `rke2 server --cluster-reset --cluster-reset-restore-path=...` with the original token, remove the old node objects, and the other servers delete their database folder and rejoin. RKE2's page does not discuss losing every server directly | A drill with a recorded time (decision 14) |
| Quick | The image takes away the fetching. A boot to a joined node has not been timed | Time it in the drills of M7 |

The management cluster is the same: three servers, with its snapshots on the ops host, which is outside it (decision 27). What a hosted control plane would add is seconds in place of minutes, for a cluster that is not RKE2. A control plane that is down stops changes and scheduling, and the pods that already run keep running, as I know the kubelet to work (decision 33 says the same, and neither is tried). If you need seconds, only that route gives them (question 5).

**Where hosted control planes could still be right.** Where decision 33 put them: a throwaway or dev cluster, behind a setting, tried after M7 with Kamaji or k3k, accepting a second distribution on those clusters and none of RKE2's scope.

**4. One image for every cluster, RKE2 in CaiN if it can run there, and k3s as the fallback.** *(Added on 4 Dec 2026 at your messages of 19:38 and 19:47.)*

- **The rule.** One recipe makes the image that every cluster starts from: a machine at a provider, a throwaway cluster and a CaiN node on a laptop. The same base system, package set, settings files, RKE2 version and first-boot check. A result on a laptop then says something about a production machine, which is what you asked for. The provider image of section 1 stays the production path, as you said: a secure disk image that a person imports into each provider. Today the rule does not hold. A CaiN node is the k3s project's own image (`docker.io/rancher/k3s`, pinned in `bundles/lock.json`), which is not built from our base, and M1 and the release's proof run on it. Nothing is changed in code in this pass.
- **The aim: RKE2 in CaiN too.** You said it makes things easier for both, and I agree on what it saves: one distribution to document and test, one set of RKE2 settings and one `cis` profile, one set of air-gap files in the seed, and a release proof that runs on the distribution that production runs. It costs a trial, because decision 3 records the risk and I found nothing that settles it: RKE2 expects systemd and is not known to run inside a container. In a search I saw a router vendor's guide to an RKE2 single-node cluster as a container and community images, and I opened none of them. I saw no page of the RKE2 project that says a container is a supported way to run it. The trial (question 6) is RKE2 on the Rocky base as a container under Docker and under Podman, one node and then three, with a note of whether it starts, whether it starts with the `cis` profile, how much memory it takes and what has to be turned off.
- **The memory.** Decision 12 gives RKE2 a documented minimum of 4 GB and 2 CPUs a node, and k3s 2 GB for a server. Decision 2 says that three RKE2 nodes at that minimum do not fit a 12 GB budget, so the three-node local profile (`local-dev`, A3 in decision 2) may not fit a small laptop on RKE2, and one node is tight. The trial measures it.
- **k3s as the fallback.** Local and throwaway clusters may be k3s, as you said, on the same image. The image carries the files of both RKE2 and k3s, each in the folder its air-gap install reads, and a setting for each cluster says which one starts (it has no name yet). I expect k3s needs a policy package of its own for SELinux, as RKE2 needs `rke2-selinux`, and I did not read its page. Decision 12's cut of "k3s in place of RKE2" stays as written. A cluster on k3s has none of RKE2's scope: DISA's STIG is about RKE2, and I did not look for one about k3s. If the trial fails or the memory does not fit, local and throwaway clusters run k3s on this image, and this record lists what they cannot represent: RKE2's `cis` profile, its static-pod control plane, its supervisor port and its FIPS-built components.
- **Two forms, one recipe.** A machine starts from a disk and a CaiN node from a container image. The recipe applies the same package list, settings and files to both, and a test compares the two package lists and the hashes of the files. It is the same content and not the same bytes. A node in a container also needs systemd and whatever its distribution wants in order to run in a container. The current `rancher/k3s` image provides that for k3s, an image of ours has to provide it, and none of it is tried.
- **The kernel limit.** A container shares its host's kernel (decision 3). FIPS mode, SELinux enforcing, the kernel settings of the `cis` profile, auditing and the way the system boots can be proved only on a machine that started from the disk. The first-boot check gets a container mode that reports them as "not tested here: the kernel is the host's" and does not pass them. A local pass proves the layers above the kernel: the RKE2 or k3s settings, the images and JDUB's policies. The kernel layers are proved on a provider machine, in the AWS test account of M7, and that run is the one that counts for a release.
- **bootc.** It would make the two forms literally one image: an image that boots as a machine and runs as a container, and that bootc-image-builder turns into a disk (AMI, VMDK, qcow2 or raw). A container started from it has the caveats of a read-only root. For our base it is not ready as far as I found. Docker Hub's `rockylinux/bootc` shows no description and no tags, and a forum thread of 22 Oct 2026 asks whether Rocky will maintain bootc images for Rocky 9 and 10 and has no reply on the page. The community images it links are not official. AlmaLinux appears to publish bootc images, which I saw in a search result and did not open. So bootc is a trial in the same pass as the osbuild one, and not a dependency.

**5. What makes RKE2 secure, and what a STIG on the base covers.** *(Added on 4 Dec 2026 at your message of 19:38.)* A STIG on the base image is one of six layers. What I read, on 4 Dec 2026, is RKE2's home page, its hardening guide and its FIPS page, SUSE's page on hardened images and the StigViewer page for DISA's RKE2 STIG, and I tried none of it.

| # | Layer | What it holds, as the pages say | Who does it |
| --- | --- | --- | --- |
| 1 | RKE2 as built | Kubernetes, etcd, containerd and runc built with a FIPS-capable compiler (the home page says FIPS 140-2, and SUSE's page says a FIPS 140-3 compliant build process, for Linux amd64 only), the control plane as static pods, containerd and no Docker, images scanned for vulnerabilities by its maintainers, and the CIS Kubernetes Benchmark (v1.12 and v1.11 are named) met with little intervention | The RKE2 project and SUSE. We pin the version and carry the images |
| 2 | RKE2's `cis` profile | With `profile: cis` RKE2 turns on the kubelet's `protect-kernel-defaults`, which fails when the host's kernel settings differ, checks for an `etcd` user and group, adds network policies to `kube-system`, `kube-public` and `default`, sets file permissions, applies a pod security admission default and changes the default service accounts. Its audit policy stays at level None until someone changes it | RKE2 does these. The host half is ours: the CIS kernel-settings file in `/etc/sysctl.d/` and the `etcd` user go in the image recipe, and the audit policy goes in JDUB's configuration |
| 3 | The operating system | A STIG or CIS baseline, FIPS mode of the system's cryptography, SELinux with `rke2-selinux`, patches, auditing and remote access | The image recipe, scored with OpenSCAP at build. This is the layer that a STIG on the base covers |
| 4 | DISA's RKE2 STIG | "Rancher Government Solutions RKE2 STIG", release V2R7 of 13 May 2026 on StigViewer: 21 rules, 4 of category I and 17 of category II, about how RKE2 and Kubernetes are configured and not about the operating system | A check of ours that is not written: which of the 21 the `cis` profile and our settings already meet, and which need a rule of ours. I read the counts and not the rules |
| 5 | What JDUB puts on the workloads | The isolation, entry and identity rules of decisions 5, 6 and 21, and the standards of decision 22 | JDUB |
| 6 | The supply chain | What is in the images and who signed them: the lock, the seed, the gate and the signed release (decisions 13 and 23) | JDUB's pipeline |

**What a STIG on our base covers.** Layer 3 and nothing else. It does not make RKE2 start in its `cis` profile: the kernel settings and the `etcd` user are RKE2's asks of the host, and I did not check whether any operating system STIG sets them. It does not cover the 21 rules of DISA's RKE2 STIG, which are about RKE2's own configuration, and it says nothing about layers 5 and 6. A cluster on k3s has none of layers 1, 2 and 4 as RKE2 has them.

**Rocky Linux and any other base.**

- **No STIG for Rocky.** I found operating system STIGs from DISA for RHEL 9 and for Oracle Linux 9, and none for Rocky Linux. That comes from search results and the Rocky forum and not from DISA's list.
- **Rocky's scanner content is RHEL's.** Two threads on the Rocky forum, the later from early 2025 so this may have changed, say that there is no official Rocky content in ComplianceAsCode, the project behind the SCAP content. The `scap-security-guide` package has an `ssg-rl9-ds.xml`, which one reply says is RHEL's content with changes, not an official Rocky product and possibly out of date, and the platform checks of RHEL's benchmark had to be changed to run on Rocky. The same threads say that Oracle Linux, AlmaLinux (through TuxCare) and Canonical have certified content.
- **So on Rocky an image gets a score and not a certification.** The recipe scores it with that content and fixes what it finds, which is right for testing and for our reference path. A site that needs a certified result for its operating system starts from a base that has one: RHEL, Oracle Linux or Ubuntu, as far as I found.
- **A recipe that can change base.** Each base needs its package set and its offline repository, its STIG or SCAP content and profile, a check that RKE2 supports its release (question 3), a boot and import test on each provider, and a check of the licence for handing out an image. JDUB ships one reference base and the recipe. A site that needs another builds it from the recipe, or brings its own image with `image: ID`.
- **FIPS is two things.** RKE2's own components are built with a FIPS-capable compiler (layer 1), and the operating system's cryptography runs in FIPS mode (layer 3). RKE2's FIPS page, as I read it, does not say that the host must be in FIPS mode, so I do not know whether the first depends on the second, and I would switch the second on for the production image. FIPS mode can be switched on in Rocky Linux, but "validated" is a statement about a vendor's tested cryptographic modules, and I did not look up Rocky Linux's status. Whether a base is acceptable is for a site's authorizing official to say, so this record claims nothing about it.

**What changes elsewhere.**

- Decisions 20 and 33 get a note at their top, and decision 3 gets one for your messages of 19:38 and 19:47. The node-image row of decision 9 and the operating-system row of the air-gapped section are corrected again.
- The roadmap: M7 gets the image, found by its tags, and a drill that starts a node from it with nothing fetched. The row is changed in this pass, and it also holds the container form of the image for CaiN.
- The configuration: a provider's `image` takes `jdub`, `auto` or an ID (decisions 32 and 33). The recipe's settings and its command have no names yet, nor has the setting that says whether a cluster runs RKE2 or k3s. Nothing is changed in code in this pass.
- The release carries no image yet. When one exists, it is a download beside the release and not part of the installer's folder.
- The first-boot check of decision 33 gets a container mode, which reports the kernel items as not tested here.
- The seed carries the air-gap files of the distribution that a local cluster runs. With RKE2 in CaiN that is RKE2's tarball, and if the image carries both it is both. The size is not measured, and the release's parts of 1,900 MiB may grow in number.

**Order of work.** Your answers to the questions. The trial of two recipes in the AWS test account, written into this record. The trial of RKE2 as a container on the Rocky base, in the same pass: Docker and Podman, one node and then three, written into this record. The recipe in `iac/shipped/images/` and a command that builds the image and checks the result against the STIG profile and the first-boot check. The AWS import steps as a guide, the check before anything is created, and `image: jdub` found by its tags. The drills of M7 with the image: replace a control-plane node, restore a cluster from a snapshot in the management cluster's store, and record both times. A second provider only with an import test of its own. The container form of the image comes after the machine image, because M1 and the release's proof run on the k3s project's image until then.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. The recommendation | `image: jdub` as the production path, `ID` for a site's own image and `auto` for try-outs. An open tool builds the image. Each cluster keeps its RKE2 control plane, with snapshots in the management cluster's store. Every cluster, local ones too, starts from the same image, with RKE2 as the aim and k3s as the fallback for local and throwaway clusters | Fixes the air gap, the hardening and the replacement time. Costs an import by a person for each account, region and version |
| B. Stock image and the kit only | Decision 33's recommendation, with nothing imported | The first thing a locked account accepts. Needs an offline package mirror and `rke2-selinux` put in by hand at first boot, and the hardening happens on the machine. Kept as `auto` and `ID` |
| C. Build the image with Packer 1.10 or later | The templates exist | Breaks the rule that every tool is open source |
| D. Build the image with Packer 1.9.5 | The templates should run | Acceptable for the trial. Frozen, so not for the build that ships |
| E. Build in the account with the provider's own builder | No import step: the image is made in place | Needs the provider's API from the builder and rights to make machines there. Not for an air gap. A variant for a connected account |
| F. Hosted control planes for the RKE2 clusters | Workers only in the other clusters | Not possible as I could read. Not recommended |
| G. Hosted control planes (Kamaji or k3k) for throwaway and dev clusters | A setting for each cluster | A later trial, as in decision 33. A second distribution and none of RKE2's scope |
| H. Local and throwaway nodes keep the k3s project's own image | What a CaiN node is today | Works and is the lightest. A local pass proves less about a production machine: another base, other settings and another distribution |
| I. RKE2 on every cluster, local ones too, with no k3s | Your aim, without a fallback | Needs RKE2 to run as a container and to fit a laptop, at 4 GB a node by its documented minimum, and none of it is tried. Not recommended without the trial, and with k3s as the fallback it is the recommendation |

| Question | Answer |
| --- | --- |
| Recommended | A JDUB image that a person imports once, built by an open tool from a recipe in `iac`. Each cluster's own RKE2 control plane, with failover from three zones, backup to the management cluster's store and replacement from the image. The same image for every cluster, a CaiN node from its container form, RKE2 as the aim for local clusters and k3s as the fallback |
| Alternatives considered | The stock image and the kit alone (B), Packer from 1.10 (C) or 1.9.5 (D), a build in the account (E), hosted control planes for RKE2 clusters (F) or for dev (G), the k3s project's own image for local nodes (H), RKE2 on every cluster with no fallback (I) |
| For | The system and the hardening are known and scored before a machine starts. Nothing is fetched at first boot, which is what an air gap needs. A lost node is replaced from the same image. One image serves every provider that can import it. A local or throwaway cluster starts from the same system as a production machine |
| Against | A person imports a new version into each account and region. Each provider has its own import rules and none is tried. JDUB takes on the patching of an operating system image. A base such as RHEL may not be ours to hand out. That one disk boots everywhere is not proved. A container cannot test the kernel. RKE2 as a container is not proved and needs more memory than k3s. The image carries the files of two distributions |
| Cost and resources | Nothing measured. A builder with a package mirror, storage for a few gigabytes for each version, each account and each region, and the time of the person who imports |
| Operations and upkeep | A new image when the system needs a patch, an import for each account and region, and the first-boot check on every node |

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Is a JDUB image the production path at a provider, with `image: ID` for a site's own image and `image: auto` for try-outs? | Yes | Whether decision 33's stock image and kit stay the only path |
| 2 | Which builder do we try first: osbuild and the Defense Unicorns templates on Packer 1.9.5, one image each in the AWS test account, with nothing newer than Packer 1.9.5? | Yes. Both, then pick | The recipe's language and what `iac/shipped/images/` holds |
| 3 | Which base system is the reference image: Rocky Linux 9 (a base we may be able to hand out, on AWS's tested list), with whoever holds RHEL building the same recipe? RKE2's current requirements page, as I read it, names SLES 16, RHEL 10 and Ubuntu, so which release of the Red Hat family RKE2 supports for the version we pin is still to be checked | Rocky Linux 9, and a check of which release RKE2 supports | The first package set, decision 33's question 1, and whether the image is certified or only scored (section 5) |
| 4 | May a finished image of a base that can be handed out be a signed download beside the release, with the recipe always in it? | Yes, a separate download | The size of what a release publishes, and whether the account's owner can import without building |
| 5 | How fast must a control plane come back after a total loss: minutes, with the image and the snapshots, or seconds? | Minutes. Seconds would need hosted control planes and a second distribution | Whether option G is a trial or something to plan for |
| 6 | Is RKE2 in CaiN the aim for local clusters, with a trial of RKE2 as a container first (Docker and Podman, one node and then three), and k3s on the same image as the fallback for local and throwaway clusters when RKE2 does not run there or does not fit a laptop's memory? | Yes. Trial first, and k3s on the same image as the fallback | What a CaiN node is made from (decision 3), what the seed carries, the distribution that the release's proof runs on, and whether `local-dev` fits a small laptop |
| 7 | How does the one image carry both distributions: the files of RKE2 and of k3s both in it with a setting for each cluster, or RKE2 only in the image and k3s taken from the release's bundle by the cluster module on the nodes that need it? And is the container form made by the same recipe and tested for the same content? | Both in the image, and the container form from the same recipe with a test of equal content. I have not measured the added size | The size of the image and of its import, and what the cluster module does at install |

**Not checked.** Nothing of this is built, and I tried none of it.

- That the templates build today. Their licence, last change, Packer version, STIG source and commands were not visible to me, because GitHub would not load and I read a copy of the README.
- That one disk imports into AWS, Google and Azure and boots on each. I tried no import. AWS's page lists tested kernels, and I read nothing about what VM Import changes in an image, which has a page of its own.
- That VM Import/Export is available in GovCloud and the Secret Region, and that the Region's partition accepts the image. Decision 20 says an AMI does not copy across partitions, and I read nothing on import there.
- Whether ARM64 nodes can use the image: the page I read says VM Import does not take ARM64, and I did not look for another route. The seed is amd64 only for now.
- The licences of osbuild, mkosi, diskimage-builder and kiwi, and of Packer's plugins. Red Hat's output formats are read from titles in its documentation and not from the pages.
- Red Hat's, Rocky's and AlmaLinux's terms for handing out an image. Whether SUSE's system is a better base was not looked at.
- Which system and release the RKE2 versions that JDUB pins support. The requirements page I read names SLES 16, RHEL 10 and Ubuntu, and my reading did not show RHEL 9 or Rocky Linux. I saw that DISA's STIG for RKE2 exists, with versions v2r2 and v2r4 in search results, and I did not open it. Whether the STIG and the SCAP content cover RHEL 10 and Rocky Linux was not checked.
- That a cluster of three RKE2 servers keeps working with one of them lost. That is how etcd's quorum works, and I tried it on nothing.
- That an RKE2 restore on a new machine works here. It is RKE2's documented way and I tried nothing. Its page does not cover losing every server.
- How long a node takes from start to joined with the image. It is not timed, and "minutes" is my expectation.
- Whether Kamaji has added RKE2 workers since May 2024, and whether SUSE Virtual Clusters' HCP mode is out of experimental. I found nothing newer, and I did not look beyond the pages named.
- That a hosted control plane works in the air gap, in the images and with the rules of this design. I tried none.
- That RKE2 runs as a container under Docker or Podman, with or without the `cis` profile, and how much memory it takes. In a search I saw a router vendor's guide to an RKE2 single-node cluster as a container and community images of RKE2, and I opened none of them. I saw no page of the RKE2 project that says a container is a supported way to run it.
- That k3s runs on the hardened image. Its SELinux policy package, its needs under FIPS mode and the kernel settings were not read, and I did not look for a FIPS build or a STIG of k3s.
- That two builds of one recipe, a container and a disk, end with the same packages and files. The test that says so has to be written.
- That the `cis` profile does only what the list in section 5 says. The list is read from RKE2's hardening guide and not tried.
- That RKE2's FIPS claim holds with the host not in FIPS mode: its FIPS page, as I read it, does not say. Rocky Linux's FIPS validation status was not looked up.
- DISA's RKE2 STIG: I read its counts on StigViewer and not its 21 rules, and I did not check which of them our settings already meet. That DISA has no operating system STIG for Rocky Linux comes from search results and Rocky's forum and not from DISA's list.
- Rocky's compliance content: which profiles its `ssg-rl9-ds.xml` holds, whether one of them is a STIG profile, and how current it is. The threads I read are from 2025 and earlier.
- That Rocky Linux and AlmaLinux publish bootc images. The Docker Hub repository for Rocky's shows no tags, and I did not open AlmaLinux's.

**Sources.** [Kubernetes image-builder: Packer version](https://image-builder.sigs.k8s.io/capi/packer), [CNCF: licence exception request for Packer](https://github.com/cncf/foundation/issues/625), [OpenBao discussion: a fork of Packer](https://github.com/openbao/openbao/discussions/78), [uds-rke2-image-builder](https://github.com/defenseunicorns/uds-rke2-image-builder) (a copy of its README, read at github-redirect.dependabot.com), [RKE2 architecture](https://docs.rke2.io/architecture), [RKE2 requirements](https://docs.rke2.io/install/requirements), [RKE2 air-gap install](https://docs.rke2.io/install/airgap), [RKE2 install methods](https://docs.rke2.io/install/methods), [RKE2 backup and restore](https://docs.rke2.io/datastore/backup_restore), [SUSE: RKE2 hardened images](https://documentation.suse.com/cloudnative/rke2/latest/en/security/about_hardened_images.html), [Cluster API Provider RKE2](https://caprke2.docs.rancher.com/print.html), [Kamaji discussion 460](https://github.com/clastix/kamaji/discussions/460), [SUSE Virtual Clusters: architecture](https://documentation.suse.com/cloudnative/suse-virtual-clusters/latest/en/architecture.html), [k3k](https://github.com/rancher/k3k), [AWS VM Import/Export: requirements](https://docs.aws.amazon.com/vm-import/latest/userguide/prerequisites.html), [AWS: import your VM as an image](https://docs.aws.amazon.com/vm-import/latest/userguide/import-vm-image.html), [Google: import virtual disks](https://docs.cloud.google.com/compute/docs/import/importing-virtual-disks), [Azure: prepare a generic Linux VHD](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/create-upload-generic), [osbuild: bootc image builder](https://osbuild.org/docs/bootc/), [Red Hat: RHEL image builder output formats](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/composing_a_customized_rhel_system_image/image-builder-mage-builder-output-formats), [RKE2 home](https://docs.rke2.io/), [RKE2 hardening guide](https://docs.rke2.io/security/hardening_guide), [RKE2 FIPS support](https://docs.rke2.io/security/fips_support), [DISA's RKE2 STIG on StigViewer](https://www.stigviewer.com/stigs/rancher_government_solutions_rke2), [Rocky forum: compliance as code content](https://forums.rockylinux.org/t/compliance-as-code-content/17738), [Rocky forum: new SCAP benchmarks from DISA](https://forums.rockylinux.org/t/bringing-in-new-scap-benchmarks-from-disa-how-to-modify/13476), [Rocky forum: status of official bootc images](https://forums.rockylinux.org/t/status-of-official-bootc-image-support-in-rocky-linux-9-and-10/20867), [Docker Hub: rockylinux/bootc](https://hub.docker.com/r/rockylinux/bootc), [Red Hat: get started with bootable containers](https://developers.redhat.com/articles/2024/11/27/get-started-bootable-containers-and-image-mode-rhel) and [Rancher Government Solutions in the AWS Marketplace](https://aws.amazon.com/marketplace/pp/prodview-d3swalr4ubbwm). All read on 4 Dec 2026.

## Decision 35: The tools that scan, check and sign are JDUB's: one list, one lock and one installer for the runner and the customer, and SAM carries none of its own

*Added on 5 Dec 2026 from your messages that morning. At 07:54: "why is nuclei off didnt we determine what tools belong in all the pipelines already?" At 08:02: "all the scanning tools should be part of JDUB and extracted out of SAM if they exists. But the tools that are on the runner should be the same ones we provide to the customer. That will sam itself lighter when its also run inside a cluster as an agent. No need to duplicate them if its not already like this."*

**Recommendation: one list of the programs that scan, check and sign, and it is JDUB's. `vars/tools.env` says what is wanted, `jdub ci pin` writes two lock files with the tag, address and SHA-256 of every program, and one installer, which is in the program a release ships, puts them on a computer from those files: from the internet on a computer that builds JDUB, from a release folder on a computer that has none. A runner and a customer therefore have the same programs by the same hashes. SAM's runner takes the same files and SAM's image carries no scanner, so SAM is lighter inside a cluster as an agent. State on 9 Dec 2026: built, except that SAM's image still builds Grype, Syft and Cosign and downloads OPA (question 8), and the image itself was not rebuilt here.**

**Why Nuclei was off.** It was my doing. I had marked the job "nothing to check yet" because JDUB had no cluster to point it at, which is not what you decided on 3 Dec 2026 (Nuclei is in, with Opengrep, Gitleaks and Ruff's security rules). It is on now, as a report job of its own stage (`e2e`), and it scans what a JDUB cluster publishes on the computer: the API of each node and the image registry. Where nothing answers, as on the push pipeline of a forge, it ends as `did not run`.

**The scan of the images (9 Dec 2026).** At 18:49 you asked: "do we have something scanning our containers before release? if not keep neuvector in the pipelines for them and also as part of the pipelines in JDUB". I read SAM's pipeline before answering. SAM's image is scanned before it is released: Grype is a gate on it (high and critical findings, with a file of accepted findings), Syft writes its bill of materials (a gate), two more gates check that no unauthorised file is in the image and that it is hardened, ClamAV, OpenSCAP and Gitleaks report on it, Nuclei scans it running, and `publish` waits for the gate. So the "if not" does not hold for SAM, and I did not put NeuVector back into it then: its scanner gave up after twenty minutes on SAM's image of about 8 GB, a limit built into it, and exporting the image alone took fourteen, which is why SAM took the job out (I changed that at midday on 10 Dec 2026: see below). JDUB scanned no container at all: the four images of its seed and the system images of k3s were "not scanned (milestone M8)". So `neuvector` is a job of JDUB's own. It is not in the shared pipeline file, so SAM and the pin are untouched; `pipelines/definition.yaml` lists it under `own`. It pulls each image of `bundles/lock.json` (by digest where one is pinned), takes the system images from the k3s archive (checked against the hash in the lock), pushes them to a registry that lives for the scan and has NeuVector's scanner read them there. It runs when a run asks for images, which the release workflow does, and on a tag it is a gate job, so no tag is released unless every image was scanned. It does not judge what it found: decision 13 and milestone M8 decide what blocks. It was built and tried only against a Docker that is a script, so nobody has seen the real scanner read one of these images ([PIPELINES.md](PIPELINES.md) says what is unproven). If you want NeuVector in SAM as a second scanner anyway, its old job is in SAM's history, and it would fail again on an image of that size until the image is smaller.

**The scan of the images, shown as a job (10 Dec 2026).** After the first run on GitHub you wrote "same no neuvector in jdub pipeline", and you were right. I had made the job run only inside the `judge` job of the release workflow and left it out of the three files of the forges, so no list of jobs on a forge ever showed it. It is now a job in all three, between Grype and Nuclei: every run lists it, a push skips it, and a run started by hand with the box `image` ticked (GitLab: the variable `PIPELINE_IMAGES=true`) runs it in the mode `report`. The release workflow has a job `neuvector` of its own, beside `judge`; on a tag it is a gate job, and the seed and the tools wait for it. It was not run on every push at that point, because it pulls every image of the seed and needs Docker and a network; the next paragraph changes that. In the same run the `tests` job showed one failure that was only on the forge: the job hands its own `CI_OUT`, `CI_ROOT` and `CI_HOME` to the tests, and `test_ci_cli` wrote its reports into the folder of the run; the launcher of the tests now leaves those out. SAM's pipeline had no NeuVector job either at that point, which was the decision of 4 Dec above (it has one since midday, below): its image is scanned by the seven jobs of the `scan-image` stage (Grype, Syft, the two gates on unauthorised files and hardening, ClamAV, OpenSCAP and Gitleaks), which run on a tag, on a manual run that asks for the image and on a night that builds, and are skipped on an ordinary push.

**The scan of the images on every push to main (10 Dec 2026, later that morning).** You asked "isnt there an image supposed to be being built with jdub and scanned by neuvector so we can test it? I see the job for scan image but skipped". JDUB builds no image of its own: its release is a program, a seed of other projects' images, the tools and an installer (decision 23). The job scans the images that seed carries: the four that `bundles/lock.json` pins (k3s, the registry, the object store and CoreDNS) and the system images of k3s. It was skipped because I had made it run only when a run asks for images, and a push did not. It now runs on every push to `main` and in a run started by hand (the box `image` is ticked from the start), and a pull request skips it. The repository variable `CI_SCAN_IMAGES` set to `false` takes it off pushes, for a runner with no Docker or while the scan is being fixed. The `PIPELINE_IMAGES` of the workflow follows the same condition, so the gate expects the scan exactly when the job runs. The mode is still `report`: the findings are listed and not judged (milestone M8), but a scan that cannot run, or a gate that finds no report, turns the run red. **Not validated:** the job has never run against a real Docker or the real scanner (its tests use a Docker that is a script), and the three files were checked for syntax and by the tests, not run on a forge. The first push is the first real try; it may take up to two hours and may fail for a reason I could not see here, such as a pull limit, the disk of a runner or a flag of the scanner.

**The scan of the image that SAM builds (10 Dec 2026, midday).** You asked "i still am not seeing a neuvector for container scanning in the samaratin pipeline. Is that by design. The container should be scanned after being built correct?" and then "not just scanning incoming images." It was by design, and the design did not answer what you had asked. SAM took its NeuVector job out on 4 Dec 2026 because the scanner stops itself after twenty minutes and exporting SAM's image of about 8 GB through the engine used fourteen of them; I told you on 9 and 10 Dec that SAM scans its image with Grype and its other gates, and left it there. But your ask of 9 Dec was that the container that is built is scanned by NeuVector, and Grype is a different scanner. What failed in the run of 1 Dec was the route (the engine had to export the image to the scanner), not the scanner. JDUB's scan already reads images from a registry that lives for the scan, so the same code now takes the names of images that Docker has: `jdub ci scan IMAGE...`, with five new tests (Docker as a script) and one for the parser. SAM's job `neuvector-scan` (stage `scan-image`, a report, after `build-image`) loads the image into the engine when it is not there, calls that command, and keeps `ci-out/neuvector.json` and `ci-out/neuvector/`; it is the one place where two tools read the same image, on purpose, and Grype stays the gate. JDUB keeps its own job `neuvector` for its seed; the shared job was `use: false` in `pipelines/definition.yaml` at that point, because JDUB built no image (it is on since the afternoon, below). SAM finds JDUB at the commit `CI_JDUB_COMMIT` names, so the new job reports `did not run` (status 127, a warning) until that setting is raised to a commit that has the command, and the job says so. **Not validated:** nothing has run against a real Docker or the real scanner, here or in SAM. Whether the scanner reads SAM's image from the registry inside its twenty minutes is not known, and the scan needs disk for the image twice. The job stays a report until one real run shows it finishes; making it a gate on a tag, as `neuvector` is for the seed, is a decision for you after that run.

**One job for each image, and the same scan jobs on both sides (11 Dec 2026).** At 11:37 you wrote: "for both and each the sams github pipeline and jdubs should have the same scan jobs to scan its image but since jdub brings in the scanners it needs to also have a job to scan each image it will be using". I read it as two asks. **The same scan jobs.** JDUB's table of jobs is SAM's shared pipeline file with a choice of which jobs JDUB runs, so the jobs that scan an image of one's own (`image-secrets`, `grype`, `sbom`, `oscap`, `clamav-scan`, `image-unauthorized`, `image-hardening`, `build-image` and `neuvector-scan`) are in JDUB's table too. In the morning each was `use: false` with its reason, because JDUB had no image; five are on since the afternoon, for the toolbox image (the next paragraph), and four stay off with their reasons. **A job for each image JDUB uses.** This is built. `neuvector` is now one job for each image that JDUB's seed ships: `neuvector-k3s`, `neuvector-registry`, `neuvector-garage`, `neuvector-coredns` and `neuvector-system` (the system images of k3s). They are made from one entry of `pipelines/definition.yaml` (`each: images`) and the keys of `bundles/lock.json`, so an image added to the lock gets its job when the forge files are written again, and `./ci/run.sh check` fails until then. The three forge files list them as separate jobs, not as a matrix, because a matrix is written differently on each forge and nothing here can be run on a forge to see; the release workflow, which is for GitHub only, has a matrix over the same list, and a test fails when that list is not the lock's. Each job starts a registry, a network and a scanner that have its image in their names, so jobs on one computer never remove each other's containers, writes `ci-out/neuvector-IMAGE.json`, and leaves the reports of the other images where they are. The mode of all of them is `PIPELINE_MODE_NEUVECTOR` and the mode of one is `PIPELINE_MODE_NEUVECTOR_K3S` (its own name first). `./ci/run.sh job neuvector --image` still scans all of them in one go, with the files it always wrote. The gate waits for every one of them, and the release workflow makes each a gate job on a tag, so a tag is not released unless every image was scanned. Two faults found on the way were mended: a scan of one image would have had the engine pull the registry image by its tag, so it now pulls it by the digest of the lock as the scan of all of them does, and a job that is turned off now says that it is off, instead of saying that images must be asked for. **Not done, and why.** The other scanners (Grype, Syft, ClamAV and OpenSCAP) on the images of the seed (JDUB's own image has some of them, below), and the judging of what is found in them, are milestone M8: the gate needs JDUB's own copy of the reader of findings and the file of accepted findings that SAM has, and they are not ported. The side of this ask that is about SAM (a gate that reads NeuVector's report, fails a release on a high or a critical finding, and counts the mediums) is in SAM's records. **Not validated:** the tests run a Docker that is a script; nothing has run on a forge or against the real scanner.

**The image of JDUB, and the same jobs on both sides (11 Dec 2026, afternoon).** You sent the ask of 11:37 again at 13:11: "for both and each the sams github pipeline and jdubs should have the same scan jobs to scan its image but since jdub brings in the scanners it needs to also have a job to scan each image it will be using". The second half was built in the morning (one job for each image of the seed). The first half needed an image of JDUB's own to scan, which did not exist, although you had asked at 08:15 and at 08:44 for the image that is built with JDUB for people to use, with the dependencies of the scans in it. So I wrote the skeleton of the toolbox of decision 15 and turned SAM's jobs on for it.

*What it is.* `image/Containerfile` starts from Red Hat's UBI 9 minimal, installs the programs of `vars/host-programs.env` with `image/install-programs.sh`, copies the Docker client out of Docker's own `docker:cli` image, makes a user with no rights, copies the repository in and runs `jdub tools install`, so the image holds every scanner of the lock files, each checked against its hash. Its entry point is `jdub`. It carries nothing of the platform yet (OpenTofu, Terragrunt, Helm and Flux come with the milestones that need them) and no secret.

*The jobs.* `build-image` builds it, starts it once and saves it as a file; `image-secrets` (Gitleaks inside a container of the image, with no network), `grype`, `sbom` (Syft) and `neuvector-scan` (the scanner of the jobs for the seed's images) scan it. They are SAM's jobs under SAM's names, in the stages of the shared file, so a list of jobs on a forge reads alike for both pipelines. They run when a run asks for images, like the scans of the seed's images (a push to `main`, a run by hand with the box ticked, `--image`). `build-image`, `grype` and `sbom` are reports here and gates in the shared file, until the image has been built and scanned once on a runner. The two jobs that check what is in the image came in the evening: the next paragraph.

*What was weighed.*

| Question | Options | Chosen |
| --- | --- | --- |
| The base | A. UBI 9 minimal: the family of SAM's image, pulled with no account, and the STIG content of the lock file is for RHEL 9, so OpenSCAP can check it later. B. Debian or Ubuntu slim: smaller and more current packages, and the STIG content does not apply. C. Alpine: the smallest, with a different C library (musl), for which the wheels of the Python tools may not exist. D. A distroless image: no shell, and `jdub` starts `bash` and `git` | A. The script knows apt, dnf and apk, so another base is `CI_IMAGE_BASE` and not a rewrite; only the Red Hat way was written against its packages' names, from what I know of them |
| The Docker client | A. A package from Docker's own repository: a repository to add and to pin. B. Copy it from `docker:cli`: one image to name, which a digest can pin. C. A locked tool of `vars/tools.env` with a hash, the best pin | B now, and C is a step to take when the image builds: the lock file would hold the hash of the client |
| How the image reaches the scans on a forge | A. The artifact `bulk-build-image`, as SAM does for SAM's image. B. A registry of the forge: credentials and a registry that an air-gapped forge may not have. C. A build in each job: five builds, and the scans would judge five images. D. One job for all of it: no list of jobs that reads like SAM's | A. A runner that takes every job keeps the image in its engine and sets `CI_IMAGE_ARCHIVE=false`; GitLab assumes that by default |
| The mode of the new jobs | A. The shared file's (gates). B. Reports until a first real run | B: a first build that fails for a package name should show as a warning with its log, not turn every run red. The three that gate in SAM's file are named in the definition with `mode: report` |

*Not done, and why.* Four of SAM's jobs for an image were off when this was written, each with its reason in `pipelines/definition.yaml`: `oscap` (the job for JDUB's image is not written; the base is Red Hat's, so it can be), `image-unauthorized` and `image-hardening` (JDUB had no list of forbidden files and no hardening rules for images: it has both since the evening, in the next paragraph), and `clamav-scan` (the scanner as an image and its signatures). Two are still off. The job that lints the recipe with hadolint is not written either, and the scans of the seed's images other than NeuVector's are milestone M8. **The judging of findings is the largest difference left between the two pipelines for an image:** SAM's gate reads what its scanners found in SAM's image (a ceiling on highs and criticals, a list of accepted findings with an end date), and JDUB's gate judges how the jobs ended, so JDUB's pipeline lists what it finds in its image and promises no ceiling. Your ask of 11:36, that a release has no highs or criticals, is met for SAM's and not yet for JDUB's. The release workflow does not build or scan the image either: it scans the seed's images, and no tag waits for the toolbox yet.

**Not validated:** there is no Docker on the computer this was written on. The recipe, the install script (with package managers that are scripts), the five jobs and the hand-over of the image between jobs are tested against stand-ins, not run. The package names on UBI 9 (`python3.12`, `python3.12-pip`, `zstd`, `git`, `openssl`, `bash`, `ca-certificates`), that the Docker client starts on that base, how large the image is and how long the scans take are not known until `./ci/run.sh job build-image --image` has run once on a real engine, and nothing has run on a forge.

**The two checks of what is in the image, and seven of SAM's nine jobs for an image (11 Dec 2026, evening).** Your ask of 11:37, sent again at 13:11, is that both pipelines have the same scan jobs for their image. After the afternoon JDUB ran five of SAM's nine jobs for an image, and two of the four it did not run were off for a reason I could remove: `image-unauthorized` and `image-hardening` need no scanner, only rules and the image, and JDUB had no rules. So I wrote them for JDUB. They are on for the toolbox image, under SAM's names and with SAM's rule names.

*What they are.* Both read the image from its archive, in Python with the standard library only: `ci-out/image.tar`, which `build-image` leaves, or the file that `docker save` makes when there is none. No container is started, nothing is unpacked to disk, no link is followed, and no engine is needed when the archive is there. `src/jdub/ci/layers.py` stacks the layers the way an engine does (a file of a higher layer replaces the one below it, `.wh.NAME` deletes a name and `.wh..wh..opq` empties a folder) and reads both layouts that engines write; `globs.py` matches paths as a `.gitignore` does; `report.py` holds a finding (a rule, a severity, a place and a sentence, never a value from the image), the lines of the log and the SARIF file; `hardening.py` and `unauthorized.py` hold the rules. `image-hardening` has the nine rules of SAM's job (the user is not root, no file with a setuid or setgid bit, no file that everyone may write to, no secret in the environment or in a build step, the base named and pinned by a digest, the labels, a health check, which is off here because the toolbox is a command that ends, and no port below 1024) and `image-unauthorized` has two of SAM's three (a path that must not exist, such as a private key, `.netrc` or `.git/`, and a file that is too big). Each rule has a severity in `vars/ci.env`, `IMAGE_RULES_FAIL` is the mildest that fails a job (`high`), and a bad setting, or a job whose rules are all off, fails the job before it reads anything, so a check that checks nothing cannot pass. The reports are `ci-out/image-hardening.sarif` and `ci-out/image-unauthorized.sarif`, the files that SAM's pipeline declares for these jobs. For the rules to find the image's own answers, `build-image` now gives it the labels version, revision and created and names its base (the label `base.name` is `CI_IMAGE_BASE`, and `base.digest` is the digest in that name, or else the one the engine holds after `docker pull`), and the recipe takes the setuid and setgid bits off every file (`find` and `chmod a-s`), because the image runs as a user with no rights and needs none.

*What was weighed.*

| Question | Options | Chosen |
| --- | --- | --- |
| Where the rules come from | A. SAM's scripts, called from JDUB: JDUB would need SAM to scan its own image, against decision 16 (JDUB builds and runs without SAM), and the scripts read SAM's own files of rules. B. A scanner of images that the lock files do not carry: one more program to pin, to carry and to keep, for rules that are a few hundred lines. C. The rules written again in JDUB, with SAM's names | C. The names of the rules and the files of the reports are SAM's, so a report reads alike on both sides, and the code is JDUB's |
| How the image is read | A. Start a container of it and look inside: it needs an engine and runs what the image holds. B. Unpack it to disk: it needs room for all of it and meets whatever the image holds. C. Read the archive in memory, one layer at a time | C. No engine when the archive is there, nothing of the image is run and no file of it is written. A layer packed with zstd is not read and the job says so (an engine writes plain or gzip layers unless it is told to use zstd) |
| Accepted findings | A. SAM's file of accepted findings, with a reason and an end date. B. Allow lists in the settings | B for now: `IMAGE_HARDENING_SETID_ALLOW` and the other lists of `vars/ci.env`, which a person reads in the commit that changes them. They have no end date; a file with one comes with JDUB's own reader of findings (milestone M8) |
| The mode | A. A gate, as in SAM's shared file. B. A report until the first real build | B, as for the jobs of the afternoon: a first build that finds ten setuid files should show as a warning with its list, not turn every run red. `pipelines/definition.yaml` names the two with `mode: report` |

*Not done, and why.* SAM's third rule of `image-unauthorized`, a list of words that must not be found in the text of a file, is empty in SAM's settings and is not ported: it would read every file of every layer. `oscap` and `clamav-scan` stay off, because JDUB carries neither scanner; the two checks of this paragraph were the ones that needed none. The two new jobs fail on a finding at or above `IMAGE_RULES_FAIL`, but they are reports, and JDUB's gate judges how a job ended and not what it found (milestone M8), so no release waits for them yet. The release workflow does not build the image.

*Tried here.* 43 new tests in three files (`tests/test_ci_layers.py`, `tests/test_ci_image_rules.py` and `tests/test_ci_image_checks.py`), with a helper that writes image archives in both layouts (`tests/archives.py`), run the layers, each rule and the two jobs, with a Docker that is a script for the path through the engine. To see whether the tests would notice a fault, I changed the code in 17 places, one at a time (a comparison changed, a condition left out, a limit moved, a clean-up removed): the tests failed for 16 at the first try, and the one they missed (a limit of 1000 for the privileged ports, where it is 1024) has a test of its own now, so all 17 are caught. The whole suite passes, except one test of the release setup that does not pass in the sandbox I wrote this in.

**Not validated:** no archive that a real engine wrote has been read: the tests write the archives, so what the toolbox image holds that the rules find (the setuid files that the packages of the base bring, a world-writable folder, the labels) is not known until the first build. Whether the base has the `find` that the new step of the recipe uses is not known either; when it has none the step says so, the bits stay, and `image-hardening` lists them. The severities and the lists are the ones of SAM's image, chosen for that image and not for this one, and nothing has run on a forge.

**How I read your asks.** Each is a row, so each can be checked against what is built.

| # | Your ask | What it became | State |
| --- | --- | --- | --- |
| 1 | The tools chosen for the pipelines belong in all of them | The chosen set (Gitleaks, Opengrep, Ruff, ShellCheck, yamllint, Checkov, Syft, Grype, Nuclei, Cosign, and hadolint, Kubeconform, Conftest and the SCAP content for the jobs that are off) is one list. Every job that has a program for a chosen tool is on | Built and tried here |
| 2 | All the scanning tools are part of JDUB | `vars/tools.env`, `vars/tools.lock`, `vars/tools-python.lock` and `src/jdub/toolbox.py` are in JDUB's program and in a release. `jdub ci pin` is the one way to take a newer version | Built and tried here |
| 3 | Extracted out of SAM if they exist | SAM's list, its scanners and its readers of them go. The five tools you dropped (Semgrep, TruffleHog, Bandit, OSV-Scanner, kube-linter) are removed, not moved | **Done, except for four programs (9 Dec 2026)**: SAM's runner list, its pin and its installer are gone and the runner calls `jdub tools install`. The five dropped tools, ZAP and the NeuVector job, and everything that read their output, are out of SAM's pipeline, its workbench, its image lists and its settings. SAM's editor scan takes Gitleaks, Opengrep and Checkov from JDUB's tools folder and never downloads one. Grype, Syft, Cosign and OPA are still built or downloaded in SAM's image (question 8) |
| 4 | The tools on the runner are the ones the customer gets | The customer's command is `jdub tools install --from FOLDER`: the same installer, the same lock files, the downloads of a release folder in place of the internet | Built and tried (9 Dec 2026): the release carries the tools file, and `jdub tools install --from` of a real release folder put all 16 tools in place with every one started. Python 3.10 only; never run on a forge |
| 5 | SAM lighter inside a cluster as an agent | SAM's image drops the scanners. I have not measured the saving | **Partly done (9 Dec 2026)**: the lists of SAM's image no longer name Gitleaks, Checkov, Conftest, Nuclei, dockle or the five dropped tools. I did not build the image (this computer has no container engine and no Go toolchain), so the saving is not measured. Grype, Syft, Cosign and OPA stay in it |
| 6 | No duplicates | Two lists are one list and a test that they agree, which is what you asked not to have. The contract test between the two repositories changes direction: SAM's runner must match JDUB's lock files | Done for the runner and the scanners (9 Dec 2026): SAM keeps no list of the scanners it installs, for its pipeline or its editor, and a test in SAM compares every tool its scripts ask for with JDUB's list when JDUB is checked out beside it. Not done for Grype, Syft, Cosign and OPA, nor for the small checkers of the editor (question 1): SAM's image still builds or downloads those itself, so they are on two lists that a person keeps in step |
| 7 | Scan the containers before a release, with NeuVector (9 Dec 2026) | SAM already scans its image with Grype and its other gates, so it keeps that. JDUB gets the job `neuvector`, its own, which scans the images of its seed on every run that asks for images (it is listed in every run of the pipeline on a forge, a push to main and a run by hand ask for it, and it is a job of its own in the release workflow, since 10 Dec 2026) and gates a tag on the scan having finished. Since 11 Dec 2026 it is one job for each image (`neuvector-k3s` and the others), and `job neuvector --image` runs them all in one go | Built (9 Dec 2026): tested against a Docker that is a script. Never run on the images of the seed. What it finds is listed and kept, and not judged (milestone M8). On 10 Dec 2026 SAM's pipeline got the same scan for the image it builds, as its job `neuvector-scan`, which calls `jdub ci scan IMAGE...`. On 11 Dec 2026 `jdub ci scan alpine:3.20` ran for the first time with a real Docker and the real scanner, on the maintainer's computer: the scanner image was pulled, the registry of the scan started (its first push was retried while it came up), the scan took 54 seconds and found one high finding (a flaw of musl with a fix), and the report was written. Later that morning SAM's job `neuvector-scan` ran it on SAM's own image of about 12 GB: 1 of 1 images scanned in 718.6 seconds of the scanner's twenty minutes, 17 minutes 40 seconds for the whole job, and 0 critical, 1,237 high, 9,049 medium and 1,072 low findings listed and not judged. Not yet run: the images of the seed, and any run on the runner of a forge |
| 8 | The same scan jobs for an image in both pipelines, and a job for each image JDUB uses (11 Dec 2026, 11:37 and 13:11) | Seven of SAM's nine jobs for an image run on JDUB's toolbox image, under SAM's names: `build-image`, `image-secrets`, `grype`, `sbom`, `neuvector-scan`, `image-hardening` and `image-unauthorized`. `oscap` and `clamav-scan` stay off, because JDUB carries neither scanner. Each image of the seed has a NeuVector job of its own (`neuvector-k3s`, `neuvector-registry`, `neuvector-garage`, `neuvector-coredns` and `neuvector-system`) | Built and tried against stand-ins (a Docker that is a script, image archives that Python writes). The toolbox image has never been built with a real engine and nothing has run on a forge, so all of its jobs are reports. The other scanners on the seed's images are milestone M8 |
| 9 | A release has no highs or criticals, and few mediums (11 Dec 2026, 11:36) | In SAM's pipeline the gate judges what its scanners found in SAM's image (SAM's records say how). In JDUB's the gate judges how the jobs ended, and its jobs list what they find in its image and in the seed's images | Met in SAM's pipeline, untried until its image is rebuilt and scanned. **Not met in JDUB's** (milestone M8): it promises no ceiling |

### The design

**Three files and one installer.** The input is `vars/tools.env`: a name, `latest` or an exact tag, the address (with `{tag}` and `{version}` in it), the path inside the download, and the repository. `jdub ci pin` looks up the newest release of each tool that says `latest`, downloads it, records its SHA-256, and writes `vars/tools.lock` (programs) and `vars/tools-python.lock` (Python tools, pinned by version) in one step or not at all. An exact tag holds a tool where it is, which is how a bad version is rolled back. `src/jdub/toolbox.py` reads the two lock files and installs: it is given a function that gets a file, and it checks every download against its hash before it keeps it. On a computer that builds JDUB the function downloads (`src/jdub/ci/tools.py`, the one use of the network in the pipeline, which a release leaves out). On a computer that installs JDUB the function copies the file named by its hash out of the `downloads` folder of a release. The same files, kept under their hashes, are what a runner has in its cache and what a release folder holds.

**Data as well as programs.** A row whose path ends in a slash is a folder of data that is unpacked whole. Nuclei's templates (about 14,600 files, MIT, a 20 MB download that unpacks to about 90 MB) are one: a runner and a customer scan with the same templates, chosen on the day someone ran `jdub ci pin` and not on the day of the scan. I did not use Nuclei's own update: with its update check on it fetches the templates of the day, with the check off (`-duc`) its update command does nothing, and its updater contacts its maker's server with a machine identifier. The pipeline passes `-duc` and `-ni` and never lets it reach out.

**Two names.** `src/jdub/toolbox.py` is the installer of these programs. The "toolbox image" of decisions 13 and 15 is a container image. Its recipe was written on 11 Dec 2026 ("The image of JDUB", below) and it has not been built with a real engine. It carries the programs of these lock files and the programs of the system that the jobs start (the next paragraph), and nothing else of its own for scanning, so the sentence of decisions 13, 15 and 16 that the image carries "the same programs SAM's image carries" now reads: the programs of JDUB's lock files, which SAM uses.

**What the image carries besides the tools (11 Dec 2026).** The scanners of the lock files are downloaded programs. The jobs and the release also start a few that the system holds: `zstd`, which unpacks the system images of k3s before the scan of the seed loads them, the command of the container engine, `git`, `bash`, `openssl`, `gh` and Python with its `venv` module. They are one list, `vars/host-programs.env`, and the toolbox image, the host kit (decision 18) and every runner are made to carry the whole of it, with the tools of `vars/tools.env`. The `jdub` wrapper runs the image the way SAM's wrapper runs SAM: it finds Docker or Podman, mounts the working folder and the state folder, and hands the image the socket of the engine, so the `docker` command in the image drives the engine of the host and the host needs nothing but the engine. The build of the image installs each line and ends by checking each with `command -v`, and an image that lacks one is not built (`docker` is copied from the image of Docker's own and checked with `docker --version`, and `podman` and `gh` are left out, as they are for a person's computer). `tests/test_host_programs.py` keeps the list whole: it reads the code for every program that is started or looked for, and fails when one is on neither list and when a line is no longer used. This was asked for on 11 Dec 2026, at 08:44. The image is written and has never been built with a real engine ("The image of JDUB", below). Not tried: the handing over of the socket, and a scan run inside it. The job pushes through the engine to a registry it started, so a toolbox that has the socket should work, but that is a reading of the code and not a run.

**What a person gets.** `jdub tools list` says each tool, its version and whether it is on the computer, `jdub tools install [NAMES] [--from FOLDER]` puts them there, and `jdub tools path` names the folder to put on the path. It is for a person who wants to scan their own work with what JDUB scans with, and for SAM.

**What it trusts.** `jdub ci pin` records the hash of what an address serves at that moment. Nothing checks the checksum file or the signature that a vendor's release may carry, so the first download is trusted and every later one is held to it. That is the weakest link in the chain, and the second question below is about it.

### What I did not do, and why

- **SAM's side: what is left.** Done on 9 Dec 2026: SAM's runner takes its tools from these files (its `ci/install-tools.sh` calls `jdub tools install`, its `vars/ci.env` pins the commit of JDUB, its runner check records JDUB's list as the evidence of a run); the five dropped scanners, ZAP, the NeuVector job and everything that read them are out of SAM; SAM's editor scan and its pipeline find the scanners in JDUB's tools folder (SAM's start command shows the folder to SAM read-only, and SAM puts its `bin` at the end of its path, so a program of SAM's own image is used first) and say how to get a missing one, because SAM never downloads a scanner; and SAM's scan of the files of its image runs JDUB's Gitleaks in a container of the image. Not done: Grype, Syft, Cosign and OPA are still SAM's own (question 8). SAM's image was not rebuilt, because this computer has no container engine and no Go toolchain, so the changes to it and the hand-over of the tools folder to a container were tried only with stand-ins. Checkov is a Python tool whose environment belongs to the Python of the computer that installed it, so from the tools folder it may not start inside SAM's container. `CI_JDUB_COMMIT` in SAM's `vars/ci.env` is empty until JDUB has a commit to pin, so until then SAM's pipelines on a forge end `did not run` at the tools job, unless a JDUB sits beside SAM or `CI_TOOLS_FROM` names a release folder.
- **The tools part of a release, beyond Python 3.10.** The release carries it now: `jdub release tools` gathers the programs and the wheels, `jdub release build --tools` packs them into `jdub-VERSION-tools.tar`, the `tools` job of the workflow does both, and the `proof` job installs from the release folder and starts every tool ([the release page](RELEASE.md) has the format). I built one for real here with Python 3.10: 12 programs and 103 wheels, 778 MiB. The wheels for Python 3.11 and 3.12 were never gathered (this computer has Python 3.10 only), the workflow never ran on a forge, and the customer's Python must have its `venv` module. Decision 36 asks what to do about the Python.
- **A scan of the cluster in the release proof.** The proof job runs the acceptance of a cluster from the release folder alone. Running the customer's own Nuclei against that cluster is the test that matters, and the program of a release has no command for it yet. I would rather settle what the command is (question 3) than put a job in the workflow that a customer cannot also run.
- **The toolbox image, built and scanned for real.** `image/Containerfile` has never been built with a real engine. Not known: the package names on UBI 9, that the Docker client copied out of `docker:cli` starts on that base, whether the base has the `find` that the step taking the setuid bits off uses, how big the image is, how long its six scans take and what they find, and whether the hand-over of the image between jobs works on a forge (the artifact `bulk-build-image`, and GitLab's assumption that one runner takes every job). The two checks of what is in the image have read only archives that the tests wrote. Not written: `oscap` and `clamav-scan` for this image, a job that lints the recipe with hadolint, and a job of the release workflow that builds and scans the image as a gate on a tag.
- **NeuVector on the images of the seed, and on SAM's image.** The `neuvector` jobs (one for each image of the seed) have never run with a real Docker. `jdub ci scan`, which SAM's job `neuvector-scan` calls for the image SAM builds, ran for real twice on 11 Dec 2026: on `alpine:3.20` (the scanner pulled, the registry of the scan started, 54 seconds, one high finding, the report written and read) and, from SAM's job, on SAM's own image of about 12 GB (718.6 seconds of the scanner's twenty minutes, 17 minutes 40 seconds for the job, 0 critical, 1,237 high, 9,049 medium and 1,072 low findings). It has not run on the images of the seed or on the runner of a forge, so the margin there is not known. The shape of the report it reads is the one SAM's old job read on its runner, and both runs read it; what the scanner writes for a clean image, or for an image that the registry of the scan cannot serve, was not seen.
- **Nuclei against a real cluster.** I ran the real Nuclei v3.11.1 against stand-in listeners with the Kubernetes, container and registry templates, and against custom templates. I did not run all 14,600 templates to the end, and no cluster that JDUB made was scanned.
- **arm64.** Every pinned program is for Linux on x86-64.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. One list, JDUB's, for the runner and the customer | The recommendation | The runner and the customer cannot differ, SAM carries less, and JDUB works without SAM |
| B. Two lists and a test that they agree | The first step I built in 3 Dec 2026 (a pin of SAM's list in JDUB) | Ruled out by your message: it is the duplicate |
| C. SAM owns the list and JDUB reads it | The direction before | JDUB would need SAM to be scanned, against decision 16's rule that JDUB builds without SAM |
| D. A third repository for the tools | A small project that both read | One more thing to release and pin, for a list of a hundred lines |
| E. One container image for each tool | Pull each scanner as an image from the registry | It needs an engine and a registry on every runner. It is the shape of the toolbox image, and the lock files feed it later |

| Question | Answer |
| --- | --- |
| Recommended | A: JDUB's lock files, one installer, a release that carries the tools file (the downloads and the wheels), and SAM on the same files |
| Alternatives considered | Two lists and a test (B), SAM's list (C), a third repository (D), an image for each tool (E) |
| For | One place to change a tool and one hash to check. A scan on a laptop, on a runner and at a customer is a scan with the same program. SAM's image is smaller, and a cluster that runs SAM as an agent does not carry scanners it does not use |
| Against | JDUB's lock files become something SAM depends on, so the two repositories must be committed together when the list changes. The first download of each program is trusted. A computer that is not Linux on x86-64 cannot run the programs |
| Cost and resources | The tools file of the release I built here is 778 MiB (815,800,320 bytes): the 12 programs as downloaded are 714 MiB (the SCAP content is 213 MB of it, Opengrep 162 MB and Cosign 147 MB, and the templates about 20 MB) and the 103 wheels for Python 3.10 are 64 MiB. The wheels for 3.11 and 3.12 add to it, and that is not measured |
| Operations and upkeep | A newer version is `jdub ci pin`, a read of the difference in Git and a pipeline run. A scheduled job that runs `pin` and proposes the change does not exist |

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Does SAM keep the small checkers its editor needs while you type (ShellCheck, hadolint, yamllint, Ruff, Kubeconform), or take every one from JDUB? | SAM keeps those, because they run with no JDUB present and are small, and takes every scanner (what reads a repository, an image or a cluster for findings) from JDUB. **Built this way (9 Dec 2026)**: ShellCheck, hadolint, yamllint, Ruff and Kubeconform stay in SAM's image, and every scanner but Grype (question 8) is JDUB's | How much SAM's image shrinks |
| 2 | Should `jdub ci pin` check the checksum or signature that a vendor publishes, where it publishes one (I have not listed which tools do)? | Yes, for the ones that publish, as the next step after the release carries the folder | Whether the first download is trusted or checked |
| 3 | Should a person who installed JDUB have a command that scans their own cluster with the Nuclei of the lock files (a `jdub scan`, for example), or only `jdub tools install` and the program by hand? | Only the tools for now, and a job in the proof that calls the program directly. A command comes with the findings policy of decision 13 | Whether the release workflow can scan the cluster it makes |
| 4 | When SAM runs on a computer that has no JDUB, should it say how to get the tools, or fetch them? | Say how: SAM never downloads a scanner. **Built this way (9 Dec 2026)**: a scanner that is missing is answered with `SAM never downloads a scanner: get them with JDUB (jdub tools install).` | Whether SAM's installer carries the tools part too |
| 5 | The Go scanners in SAM's image are built from source there. JDUB pins the vendor's own release binaries by hash. Is that the provenance you want? | Yes: a pinned vendor binary now, a build from source for the ones that need it later (decision 13's rule is about our own code) | Whether JDUB needs a Go toolchain on the builder |
| 6 | Which of SAM's other checkers that JDUB has no job for (dockle, tflint, actionlint, shfmt, codespell, OPA) stay in SAM? | None of them stay for scanning; each is kept only where an editor feature needs it, and I list them when I read SAM's jobs. **Built this way (9 Dec 2026)**: dockle is gone from SAM, and tflint, actionlint, shfmt, codespell and OPA stay as tools of its editor and its build | The size of the list |
| 7 | Does a release carry the programs whose jobs are off (the SCAP content, hadolint, Kubeconform, Conftest)? | Yes, everything in the lock files, so that a customer's set is the runner's set. It costs about 300 MB of the 714. This is how it is built: the tools file holds every program of the lock files | The size of the release folder |
| 8 | Grype, Syft and Cosign are in JDUB's lock files as the vendors' own binaries, and SAM's image also builds them from source (OPA is only in SAM's image, as the vendor's binary). SAM runs its own inside the image: Grype for the scan at the end of an image build and for the vulnerability database of an offline folder, Syft for `sam --sbom`, Cosign to sign an offline folder. Do they stay SAM's own, or does SAM's image take them from JDUB's tools folder? | They stay SAM's own for now: a scan, a bill of materials and a signature that are made inside the image need them there, and moving them is a change of SAM's image build, not of JDUB. Question 5 asks which provenance you want first | Whether SAM's image gets smaller still, and whether these three are on two lists |
| 9 | A release passes on programs under the GPL-3.0 (hadolint, ShellCheck, yamllint) and the LGPL-2.1 (Opengrep), which ask whoever passes them on to give the recipient the licence text and the way to the source of that version, and programs under the MIT and Apache-2.0 licences, which ask that their licence text stays with them. The download of Opengrep, Cosign and hadolint is one bare program with no licence text, and a release names only the address of each download (in `vars/tools.lock`), not the source of that version. Should the tools file carry, for every tool, its licence text and a list that gives each tool's tag, source address and hash, written when the files are gathered? | Yes. It costs a folder of text files and one list inside the tools file, and no program. Until then the credits say that a release is for use inside your own organisation | Whether a release can be passed on as it is |

**Order of work.** Each step ends with something you can run.

1. JDUB's list, the pin, the installer, `jdub tools`, the Nuclei job, the tests and the guides: done on 5 Dec 2026 and what the first release carries. I ran them here only; no forge has run them.
2. The release carries the tools: done on 9 Dec 2026. The tools file (the programs as downloaded and the wheels), `jdub release tools`, `build --tools`, `jdub tools install --from` of a release, the `tools` job and the proof's install and start steps. I ran it here with the real programs and Python 3.10 (778 MiB); the workflow has not run on a forge, and the Pythons 3.11 and 3.12 were not gathered. Decision 36 is the open question about Python.
3. SAM takes its tools from these files: done on 9 Dec 2026 for its runner (with the contract test changed in direction: SAM's scripts are compared with JDUB's list), for its editor scan and its pipeline scan (they find the scanners in the tools folder, and SAM never downloads one), and for removing the five dropped scanners and their readers from SAM. Left: Grype, Syft, Cosign and OPA in SAM's image (question 8), and a build of the image that shows the saving, which needs a computer with a container engine and the Go toolchain.
4. The proof scans the cluster it makes, once question 3 is answered.
5. A pin that checks vendors' checksums and signatures (question 2), and a scheduled job that proposes newer versions.


## Decision 36: The Python tools in a release: the customer's own Python and the wheels for each version, or a Python that the release carries

*Added on 9 Dec 2026, while building the tools file of decision 35. No message of yours asked for it. It is the one place where I stopped and did not choose for you.*

**Recommendation: keep what is built. The release carries the wheels of the Python tools (Ruff, yamllint, Checkov and the PyYAML that Checkov reads YAML with) for Python 3.10, 3.11 and 3.12, and a customer installs them into a virtual environment that the customer's own Python makes. Do not add a Python of our own to the release unless you say so. If you want the Python tools to work on a computer whose Python is missing, too new or without `venv`, the way I would build it is a pinned standalone CPython in the tools file (option B). I have not built that.**

**The problem.** The programs in the tools file (Gitleaks, Opengrep, Grype, Syft, Nuclei, Cosign and the rest) are single files, and they run wherever Linux on x86-64 does. The Python tools are not: Ruff, yamllint and Checkov need a Python, and a computer with no internet cannot fetch the packages it lacks. Three things follow from how it is built now.

- **A wheel belongs to a Python.** A package with compiled parts (some of Checkov's dependencies) has a different wheel for each minor version of Python, and `pip download` decides which dependencies apply by the Python that runs it. The tools file therefore holds a set of wheels for each Python in `RELEASE_TOOLS_PYTHON`, each gathered by that Python's own pip. A customer whose Python is not in the list gets the programs, and the Python tools are refused in one line. Only 3.10 was gathered here (103 wheels, 64 MiB). Python 3.11 and 3.12 were not, and neither were 3.13 and 3.14, which some current systems ship.
- **A virtual environment needs `venv`.** Debian and Ubuntu put that module in a separate package, which an air-gapped computer often lacks and cannot install. JDUB itself needs only Python's standard library and runs there; the Python tools would not install.
- **Python 3.10 is at the end of its life.** Its security support ended in October 2026, and JDUB's floor is still 3.10. The project below no longer builds it.

**What I looked at for option B, read only.**

- python-build-standalone (`astral-sh/python-build-standalone`, repository licence MPL-2.0; the interpreter in its archives is CPython). Its newest release, tagged 20261208, has CPython 3.11 to 3.15 and none older. For Linux on x86-64, `cpython-3.12.16+20261208-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz` is 30,506,565 bytes, and GitHub's API gives each asset's SHA-256 beside it, so a pin could take the hash from the release and not from a first download.
- I listed the contents of that 3.12 archive: 3,587 files, 1,049 symbolic links (all inside its `python` folder), 117 executable files and no hard links. `toolbox.unpack_folder` refuses links and does not keep the executable bit, so option B needs both, with the same checks on paths, and `jdub ci pin` needs a way to choose an asset of a release by a pattern.
- **I stopped there.** I had downloaded that one archive to list it, and I then tried to unpack it and run its interpreter to see whether the Python tools work on it. The system that checks my actions stopped that, as adding a binary to your supply chain that you had not chosen. I agree with it: a new third-party interpreter is your call. I deleted the archive and ran nothing from it, so option B is neither built nor tried.

### Options

| Option | What it is | My view |
| --- | --- | --- |
| A. The customer's Python and the wheels for each version | What is built | Nothing new in the supply chain, and the tools file stays a set of hashed files. The Python tools install only on a listed Python that has `venv` |
| B. A pinned standalone CPython in the tools file | The `install_only_stripped` build of one version (3.12), a row of `vars/tools.lock` like a program, and the wheels for that one version | The Python tools work whatever the customer's Python is, and the runner and the customer use the same interpreter. It is a new binary in the chain with an OpenSSL of its own, about 30 MB, code to write (links, executable bits, an asset pattern), and the project's choice of versions becomes ours: 3.10 is already gone |
| C. Programs only for a customer | The Python tools run on the runner and are left out of the tools file | The smallest. Ruff, yamllint and Checkov would not be the same ones at the customer, which is what decision 35 set out to end |
| D. Programs that need no Python | Each Python tool replaced by a program, where one exists | As far as I know Ruff publishes standalone builds of its own; I did not find out for yamllint or Checkov. It changes the list you chose on 3 Dec 2026 |

| Question | Answer |
| --- | --- |
| Recommended | A now, and B only if you answer yes to question 1 |
| Alternatives considered | B, C and D |
| For | A adds nothing to the supply chain, and it is built, tested, and run once with the real programs on Python 3.10 |
| Against | The Python tools install only on a listed Python that has `venv`. Each Python adds its wheels to a file that is 778 MiB already, and a computer on a Python newer than the list gets the programs and no Python tools |
| Cost and resources | The tools file I built holds the wheels for 3.10 only: 64 MiB of its 778 MiB. 3.11 and 3.12 would add about as much each (not measured). B adds about 30 MB for the interpreter and keeps the wheels to one version |
| Operations and upkeep | A: every release gathers the wheels again for each listed Python. B: it also moves the interpreter's pin when the project stops building a version |

### The questions

| # | Question | My default | What changes with the answer |
| --- | --- | --- | --- |
| 1 | Should a release carry a Python of its own for the Python tools (option B)? | No: the customer's Python and the wheels (A) | Whether Ruff, yamllint and Checkov install on a computer whose Python is missing, has no `venv` or is newer than the list |
| 2 | Which Pythons should the wheels be gathered for, if A stays? | `3.10 3.11 3.12`, as built. Add 3.13 and 3.14 once the pinned Python tools install on them and I have run them | Which customers get the Python tools, and the size of the tools file |
| 3 | If B: is a bundled CPython with its own OpenSSL acceptable under the FIPS rule? These tools do no TLS when they run offline, but the interpreter carries a crypto library that is not the system's validated module | I do not know, and it is yours to say; until you do, A | Whether B can be built at all |
| 4 | Is the action `actions/setup-python` (GitHub's own, MIT, v7.1.0, pinned by commit) acceptable as the fourth action of the release workflow, to put Python 3.10, 3.11 and 3.12 on the runner for the wheels? | Yes. With B the pinned interpreters would do that job and the action would go | Whether the workflow has a fourth action |

**Order of work, if you say yes to B.** (1) `jdub ci pin` takes an asset of a release by a pattern, with the digest GitHub gives. (2) `toolbox.unpack_folder` keeps links that stay inside the folder and executable bits. (3) `python_tool` makes its environments with the pinned interpreter. (4) The tools file carries the interpreter and the wheels of its version only. (5) The proof starts the Python tools with it. If you say no, nothing changes except what questions 2 and 4 decide.


## Roadmap: milestones, each with a test

I give an order, not dates: nothing has been timed, and after M1 I can estimate the rest from real time spent. Each milestone leaves a working deployment and has an acceptance test that I run before calling it done. Until the test has run, the milestone is not done.

*Figure: roadmap · 15 milestones, order only, no dates*

```mermaid
flowchart TB
  M0["M0 Settle"] --> skeleton
  subgraph skeleton["Walking skeleton: M1 to M3, M1b, M1c and M1d come first, in order"]
    direction LR
    M1["M1 Walking skeleton, Profile A"] --> M1b["M1b Host kit: nothing to install first"] --> M1c["M1c Looking at a cluster: the list and k9s"] --> M1d["M1d The management cluster: sign-in and Git"] --> M2["M2 Flux, Gitea and the three forges"] --> M3["M3 Entry, DNS and certificates"]
  end
  skeleton --> M3b["M3b Identity and access<br/>Keycloak, one access file, and who sees what"]
  M3b --> overlap
  subgraph overlap["M4 and M5 can overlap"]
    direction LR
    M4["M4 Storage, backup and restore"]
    M5["M5 Core apps and the update path"]
  end
  overlap -->|"needs M3 to M5 and M3b"| M6["M6 Workspaces and the development environment"]
  overlap -->|"needs M1d, M3b, M4 and M5"| M5b["M5b Watching the management cluster<br/>its logs, a mesh and a SIEM"]
  M6 --> M7["M7 Production level on real machines<br/>five clusters, segments and DDIL; needs real machines or a cloud account from you"]
  M5b --> M7
  M7 --> M8["M8 Release gate, evidence and regression<br/>starts once M2 has a runner; done before any release to D"]
  M8 --> M9["M9 SAM integration and handover<br/>last; SAM's side can start against recorded outputs"]
```

The picture gives the order; the table below says what exists at the end of each milestone and how I test it.

| # | Milestone | What exists at the end | Acceptance test |
| --- | --- | --- | --- |
| M0 | Settle | The answers to the eight questions, design records for the seventeen decisions, a check of BB core's package list against its current release, the repository skeleton (layout, schemas, docs index, lint), and SAM's pipeline pinned in `pipelines/shared/` with a skeleton toolbox image built and gated by it | The skeleton passes its own lint: schemas validate the examples, links resolve, and the no-internet and name checks pass. The skeleton image passes the shared gate and leaves a body of evidence. The sameness test passes, and fails when a shared job is removed. A test compares the scanner versions in SAM's image with the toolbox's and says where they differ |
| M1 | Walking skeleton, Profile A (CaiN) | `./jdub up`, `status --json`, `down` and `destroy` on your laptop with Docker, through the `nodes-container` adapter (CaiN) and the provider-neutral lint; the ops host containers (registry, Garage, DNS, time source); the first idle-memory table, with RKE2 against k3s, VictoriaMetrics and VictoriaLogs against Prometheus and Loki, and Falco on your kernel; Podman tried | From the seed archive, with the network disabled, `up` reaches 'cluster ready'. In A3, stopping one logical node leaves the cluster serving. The table says whether the 6 GB target fits. The provider-neutral lint fails on a planted provider name |
| M1b | The host kit: nothing to install first (decision 18) | `setup.cmd`, `install-wsl.cmd` and the `jdub.cmd` forwarder for Windows, which make the `jdub` distribution with the engine and Python in it and install WSL 2 itself, from an optional part of the kit, where it is missing; `jdub host check`, `install`, `status`, `stop` and `remove`; the finish that prints the next command; on Linux, a private engine and a standalone Python where the host has neither; the kit's pins in the lock, built by `jdub seed build`; the requirement tables in both READMEs and the list of steps that SAM's terminal cannot do; and, from decision 29, `setup.sh` for Linux, the one folder that carries JDUB's seed and SAM's offline folder with one list of hashes, the steps that trust the folder first, and the order in which an engine is chosen, with the stop on a Red Hat family host | On a Windows 11 PC with WSL 2 on and with no Python, no Docker and no administrator rights, with the network off: `setup.cmd`, then `jdub.cmd accept` passes 13 of 13. A second `setup.cmd` changes nothing, `host status` agrees with the lock, and `host remove` leaves no folder and no distribution, and your other distributions as they were. With WSL 2 off, `setup.cmd` stops, has changed nothing and names `install-wsl.cmd`; on a Windows 11 virtual machine with no WSL, `install-wsl.cmd` run as an administrator installs it and `accept` then passes, or the record says that part was not run. The run on your PC is made with Avast on and controlled folder access on, and every prompt is written down. `accept` is also run on cgroup v2. On Linux, nothing is installed where Docker works, a private engine is made where there is none, and the result on Podman is recorded. From the one folder of decision 29, with the network off: `setup.sh` on a host with a working Docker installs no engine, loads SAM's image and JDUB's seed, and `./jdub accept` passes. A planted changed file stops it before anything changes and is named, and a wrong `--list-hash` stops it. A second run changes nothing. With no engine and no root it stops with one sentence and has changed nothing. On a throwaway Red Hat family host with no engine it stops, prints one command and has changed nothing, and after Podman is installed the second run goes by the engine that answers, and the record says whether `accept` passed. The memory that SAM and one JDUB node use together is recorded |
| M1c | Looking at a cluster: the list and k9s (decision 19, amended) | `level` in the instance record, `jdub clusters [--json]`, `jdub open k9s` and `jdub open pipeline` with the read-only rule by level, a typed name for `--write` and an audit record, and k9s, kubectl and kubelogin pinned in the lock and carried by the kit. There is no console in JDUB. SAM's side, in its own plan, begins with a trial of its current k9s settings on a real k9s against your M1 cluster, and then reads `jdub clusters --json` | On your PC with the network off, `jdub.cmd clusters` lists your M1 cluster as local and read-write and a planted `prod` instance record as read-only. `jdub.cmd open k9s` opens k9s on the first. On the `prod` entry it opens k9s read-only, and `--write` asks for the cluster's name to be typed back: a wrong name changes nothing and the right one writes an audit record. `jdub.cmd accept` passes with SAM absent. k9s opened with a planted customer kubeconfig for one namespace shows that namespace and no other, and with a maintainer's kubeconfig it shows all, or the record says what k9s did instead. In SAM's plan, its list shows the same clusters from the recorded output of `jdub clusters --json` and says in one sentence that JDUB is missing when it is |
| M1d | The management cluster (decision 27) | `jdub init` makes the management cluster, light or HA, on this computer, on a provider named in your configuration, or by joining one that already runs (decision 32; the last two come with M7), and `jdub up` makes it first when none is known and the working cluster after it, on a laptop through the same adapter (CaiN) with a container network for each; the instance record names both and gives the management cluster a `kind` of its own; `jdub clusters [--json]` lists it; it can be stopped and started alone; how the two share a laptop's host ports for the Gateway is settled; and the idle-memory table of M1 gets rows for a second control plane (RKE2 and k3s, with and without Keycloak and Gitea running in it; M5b adds the rows with the mesh and the SIEM on). SAM's side, in its own plan, begins with the read of the instance record | On your PC with the network off, `jdub.cmd up` makes the management cluster and then the working cluster and reaches 'cluster ready' for each, and `jdub.cmd clusters` lists both, the management cluster by its own kind. Stopping and starting the management cluster alone leaves the working cluster as it was. A second `up` changes nothing, `jdub.cmd init --shape ha` makes three nodes and a second `init` changes nothing, and `jdub.cmd accept` passes with SAM absent. The memory table says whether the 6 GB target fits with both clusters, or the record says what does not fit and what shape a laptop then has (question 1 of decision 27). How the two share the host ports is recorded |
| M2 | Flux, Gitea and the three forges | Flux bootstrapped from an OCI artifact; Gitea, installed in the management cluster of M1d, with its own PostgreSQL, a runner and the toolbox; seeded repositories (the `jdub` and `config` repositories of decision 25, and the pipeline template, which on a laptop serves the one person's own apps); registration off and, on a laptop, the one person's account and token; the three generated forge files | A pipeline run on Gitea passes validate and smoke with no internet. The seeded template scans and builds a sample app. The generated files equal a fresh export, a hand edit to the template survives, and the lint finds no outside action |
| M3 | Entry, DNS and certificates | The Gateway, JDUB's DNS with its wildcard zone, step-ca with cert-manager and trust-manager, `jdub pki` (init, export-root, status, approve) and the trust bundle | A browser on the laptop opens `https://git.jdub.localhost` with no warning once the root is installed. A new test app gets a name and a certificate with no DNS or certificate step. A short-lived certificate renews by itself, a `suggest` request waits until approved, no served certificate is self-signed, and the air-gap test passes |
| M3b | Identity and access (decision 21) | A trial of Keycloak in the management cluster of M1d, installed by hand with its own database behind the Gateway, as the second trial after the one of 18 Nov that ran Keycloak alone and outside Kubernetes; the access file's schema and `jdub access` (add, invite, set, apply with `--dry-run`, list, show, revoke and audit), with the cluster half: namespaces with their seeds, role bindings, the guard policy and the API server's authentication file; kubelogin pinned in the lock and carried by the kit; the kubeconfig a customer is given; the Users screen as a design; for a maintainer, a Gitea account bound to their Keycloak identity, with its teams and a Git token made before they first sign in, and `jdub access seed`, `unseed` and the check of a token's age (decision 25), with a customer's GitLab half where GitLab is installed; and, from decision 26, the first start (a random one-time administrator, removed when a deployer has a second factor and within 72 hours), the group `/platform/deployers` with the roles owner, developer and viewer (`view` only in prod), a service identity for each app and the check that no vendor default sign-in works | On the M1 cluster with the network off: a maintainer sees every namespace. A customer of tenant A reads and writes in A's namespaces, is refused in B's for pods, logs, config maps and Secrets, and cannot list namespaces or nodes. The guard policy refuses removing the default-deny policy, editing the quota or the Pod Security labels, a privileged pod, and a binding to another tenant's group or a built-in one. A second `apply` changes nothing. A disabled person's access ends within a token's life, the time is recorded, and so is what happens when Keycloak is down and when the API server restarts meanwhile. The record says what k9s shows a customer and what Gitea shows through Keycloak. A maintainer who is added has, before their first sign-in, a Gitea account that the sign-in lands on and a token with which `git` reads and pushes as their teams allow. A person who is not in the file gets no account, and `revoke` ends the token and the sign-in. For decision 26: the first start prints a credential once, and a search of the cluster's Secrets, the logs and the repository does not find it after the start. The first `apply` makes the named deployers, and the temporary administrator is gone when a deployer has a second factor, and otherwise at the timer's limit. A deployer reaches the administrator pages of Keycloak and Gitea and a tenant's owner reaches neither. The check of vendor defaults finds none that works. A request from a person who is not a deployer is refused and writes nothing. In the prod environment the bindings give an owner, a developer and a viewer `view` and nothing more, and in dev and staging they give `admin`, `edit` and `view`. Replacing a service secret leaves the apps working |
| M4 | Storage, backup and restore | Storage by profile, Garage tested with Velero, Kopia and CloudNativePG, etcd snapshots, nightly backups with a second copy, and the restore drill | For Gitea: push a repository, back up, delete the namespace, restore into a scratch namespace and clone it back. For Keycloak, in the management cluster: back up, delete the namespace and restore it, and a person who set a password and a second factor before the backup signs in with them after it. A database restores to a chosen time. The second copy restores onto a clean ops host. The backup store choice is recorded |
| M5 | Core apps and the update path | The library chart, the `app.yaml` schema, the `jdub app` commands, the Core set of decision 4 (policy, metrics, logs, runtime security, identity, with Keycloak's operator, database and realm template as an ABLE app), OpenBao and External Secrets as ABLE apps with the secrets of each app moved from SOPS into the store one app at a time (decision 32), the intake with automatic patch updates, `jdub app check` (ABLE), overlays, `jdub eject` and the patch queue with its rebase, a floor under a project's scan rules, and each installed app's adapter for the reconciler (decision 26) | Install A, upgrade A, remove B, and nothing else changes. Each app passes its restore test. A new patch bundle placed in the intake updates one app by itself, and a bad one rolls itself back. The per-app memory table and the comparison of each swap with BB core's own choice exist. An overlay and a one-line patch survive an update, and a conflicting patch stops that release, names itself and leaves the old release running. `jdub app check` fails an app with no restore test. A project that loosens its scan rules below the floor is refused by the gate. A person added through the gate has an account in each installed app that the file lists A secret made in OpenBao reaches only the namespace of the app that asks for it, a person whose group has no policy for its path is refused, and the management cluster restored from its backup and its unseal keys gives the same secrets back (decision 32). |
| M5b | Watching the management cluster (decision 28) | A trial of Wazuh alone and a trial of Istio's ambient mode alone, each in a throwaway before it goes into the cluster; the mesh, the SIEM and the agents as ABLE apps of the management cluster, with their images through the gate's steps that exist by then; the mesh's certificates from an intermediate of step-ca; default-deny and allow rules by identity for Keycloak, Gitea and the SIEM; the `events` path for a first cluster; Falco's alerts, the API server's audit log and the apps' events read by the agent, with no active response defined; the dashboard's sign-in through Keycloak; `vm.max_map_count` set by the node image; the vulnerability snapshot loaded offline; the central collection of every cluster's metrics, logs and traces over the one-way `telemetry` opening, with each tenant's view cut to its own namespaces (decision 32), and the idle-memory table with the mesh and the SIEM on and off | On the management cluster of M1d with the network off: installing the mesh and the SIEM leaves the rest as it was, and each passes `jdub app check`, the SIEM with a restore test. With the mesh on, a pod with no rule for Keycloak's database is refused and Keycloak's own pod is served, and a sign-in and a Gitea push still work. Sign-in and a push also work with istiod stopped, with one ztunnel stopped and with the mesh turned off, and the record says what each did. A planted failed sign-in, a changed watched file and a Falco test alert on a node reach the SIEM. The agent opens its connection and the manager opens none into the node, and a configuration with an active response is refused. With the SIEM stopped, sign-in and Git work as before. A deployer signs in to the dashboard through Keycloak and a tenant's owner cannot. The vulnerability snapshot loads with the network off. The SIEM's indices restore in the drill of M4. The memory table says what the three management nodes need with all of it on, or the record says that the SIEM needs a cluster of its own A planted metric, log line and trace of a tenant on another cluster reach the management cluster's dashboard for a deployer and for that tenant's owner and for nobody else, and with the link cut that cluster keeps alerting and sends its queue when the link is back (decision 32). |
| M6 | Workspaces and the development environment (in the DSOP) | The `Workspace` resource and controller (or agent-sandbox), the gateway with OIDC through Keycloak and the 'My access' page, each workspace's namespace with the seeds of decision 21, the SAM image as a workspace with its scanners, the language toolchain images, the package registries filled from a dependency bundle, and dev as a second cluster | Two users cannot reach each other's namespace, volume or network, and a person's own token gives administrator in their `ws-<hash>` namespace and nothing in another. Files survive a restart, a drain and a host reboot. A workspace exported from one DSOP imports into a second JDUB with another identity provider. A user builds a sample app in the browser with no internet, scans it in the IDE, pushes it, and the pipeline deploys it into dev |
| M7 | Production level on real machines | `nodes-ssh` and `nodes-aws` (with the preflight and the capability report of decision 20, the image found by `image: auto`, the first-boot check and the fourth scope of the STIG of decision 33, and the JDUB node image, built from a recipe, imported once and found by its tags, of decision 34), HA, replicated storage, the management cluster with three nodes and its break-glass way of administration, the DSOP and the three environments, each in its own segment of the one network with `jdub segments check` and `jdub promote`, the `sign-in`, `git` and `events` openings, and an agent on every node and ops host (decisions 27 and 28), a Kubernetes minor upgrade, a rebuild from the three artifacts, `jdub export` and `jdub import` between two environments, and the sync window with its courier mode, the CouchDB ledger and the clock checks (decision 17) | Timed drills: lose a control-plane node, lose a worker, upgrade a minor from a bundle, rebuild an environment, rebuild the DSOP while the environments keep running, and move an environment to a second provider or to on-premises machines. A probe from each segment reaches nothing outside the openings. A stock image of a supported system passes the first-boot check and takes the kit, and an image of another system is refused with one reason and nothing changed (decision 33). A node started from the imported JDUB image fetches nothing at first boot and passes the same check, a lost control-plane node is replaced from it and joins, a cluster is restored on a new machine from a snapshot in the management cluster's store, and both times are recorded (decision 34). A planted event on a node of each of the other four clusters reaches the SIEM in the management cluster, and the manager opens no connection into any of them. An app is promoted by digest from dev to staging to prod, and a promotion that skips a stage is refused. A person signs in to prod through the management cluster's Keycloak over the `sign-in` opening, and a token made for dev is refused by prod. Stopping the management cluster leaves every cluster and app running and the break-glass ways working, issues no new sign-in until it is back, and the time to rebuild it from its backups is recorded. In prod a tenant's owner has `view` by hand and a `kubectl apply` by them is refused, and a change that they make, or that SAM makes as them, in their repository arrives only through their pipeline and the gate (decision 26). The link is cut at random points and every transfer completes across windows with no bad state, a short window finishes the first classes, each direction works alone, and a jump of the clock is caught. The recovery times are recorded. The container form of the image has the same package list and file hashes as the disk, and its first-boot check reports the kernel items as not tested here (decision 34) |
| M8 | Release gate, evidence and regression | The gate for every Core image (fetch, harden, scan, mitigate, workload checks, smoke test, evidence, signing), the body of evidence with calculated coverage, the control map that the standards page lists for an assessor (decision 22), the regression suites and `jdub rollback`, and the release job of decision 23 (the seed and the kit built, the assurance flags computed from the gate's results, a signature, a proof with the network blocked and a publication only on a pass; its seed build, proof and publishing can start earlier, once the first commit and a runner exist) and, from decision 29, the one installer folder for SAM and JDUB, built from the kit, the seed and the SAM release that the lock names, with one signed list and the hash of that list published apart | A seeded vulnerable image is mitigated or blocked. The coverage numbers recompute from the stored results and reach the floors on a sample. A deliberately broken release rolls back inside the health gate's time limit, and the state matches where it started. On the standards page each evidence item that the run produced moves from `sam` to `today`, and no other. A release run on a runner with the way out blocked is published only when `seed load`, `up` and `accept` pass on the signed files with no SKIP; a planted failure at each step leaves the draft unpublished; a flag is false for each planted missing, stale or failing result; a planted machine name, address or key header in the seed or the kit is found; a seed signed by another key is refused by a person who holds the right fingerprint. The installer folder is made by the same job and the proof runs the installer itself: a planted changed file in SAM's part, a SAM release whose list hash differs from the lock's, and a file missing from the list each fail the job, and the hash of the folder's list is the one that the page publishes |
| M9 | SAM integration and handover | The SAM contract v1 with tests in both repositories, the refusal to serve SAM's web terminal beyond its own machine without a sign-in, the Users screen in SAM's JDUB view with the request flow of decision 26 (as the person, in their name and through the gate), SAM's helm button with run and tear-down, its one question when it makes the management cluster with `jdub init`, and none when it starts it afterwards (decisions 27 and 32), `jdub test run`, SAM as a Core app in the DSOP with the repair agent, its policy file, the pipeline jobs of decision 16 and the fault bench, a security review, scans of every bundle, the consolidated guides and the product pages | SAM's recorded outputs validate, and SAM works as before with no JDUB. SAM's web server, started on an address other than the machine's own with no sign-in set, refuses to start. From SAM's button a local cluster comes up and opens its Gitea pipeline. SAM asks one question when it makes the management cluster with `jdub init`, remembers the answer in the person's own settings, starts it without a question afterwards, never starts it in `sam run` or in an unattended job, never starts another cluster this way, and says in one line when `jdub` is not reachable and starts nothing. `jdub test run` fails a broken chart with the pod's reason and passes the fixed one. The fault bench runs and its rate is recorded for each model size. A change outside the policy's paths or to a guard file is refused, and `jdub sam pause` stops automatic fixing. A person who has never seen the project deploys Profile A from the README alone, and the steps and time are recorded. A person who is not a deployer is refused at the Users screen and nothing is written, and a deployer's request appears in the audit record under their name with the name of whoever signed it |

M1 to M3 are the walking skeleton and come first, in order, with M1b, M1c and M1d between M1 and M2: M1b is what makes M1 usable on a computer that has nothing installed, M1c is what lets a person look at the cluster that M1b made, and M1d is the management cluster that M2's Gitea and M3b's Keycloak are installed into, so it comes before both. M3b follows M3 and comes before M4 and M5, because the trial of Keycloak needs the Gateway and a certificate from JDUB's own CA, and because M5 checks that each app signs in through it. M4 and M5 can overlap. M6 needs M3 to M5, and M3b. M5b needs M1d, M3b, M4 and M5 and can run beside M6, and M7 needs it, because M7 puts agents and the `events` opening on every cluster. M7 needs real machines or a cloud account from you. M8 can start once M2 has a runner and must finish before any release to D; the release job of decision 23 is part of it, and its first steps can run as soon as the first commit and a runner exist. M9 comes last, though SAM's side of the contract can be written against recorded outputs earlier.

## Documentation plan

Documentation is part of every milestone's definition of done: a milestone is not finished until its pages exist and have been followed from scratch. The user guide lives in `docs/`; design records and notes for maintainers live in `docs/dev/`. The user guide never asks you to read source files or build anything.

| Page | The question it answers | First written |
| --- | --- | --- |
| Start here | What is JDUB and why is it called that, what do I need, and how do I get a local JDUB running in three commands? | M1 |
| Air-gapped operation | What is a bundle, who is a builder, what is the intake, and how do I carry software in and check it? | M1 |
| Deployment profiles | Which profile do I need, and what does each one prove? | M1 |
| Installation | How do I install on a laptop, on virtual machines and on AWS? | M1 (laptop), M1b (nothing to install first), M7 (the rest) |
| The one installer | What is in the installer folder for SAM and JDUB, how do I check it, what do I run on Windows and on Linux, what does it install and where, and what does it do when an engine or something else is missing? | M1b, M8 |
| Looking at a cluster | How do I list the clusters JDUB made, open k9s on one, see what JDUB refuses to do by itself at staging and prod, and how does SAM's JDUB view use the same list? | M1c |
| The management cluster | What is the small cluster that holds sign-in and Git, what runs in it, how do I start, stop, back up and rebuild it, and what does SAM do with it? | M1d (what it is, how to start and stop it), M4 (backups), M7 (production), M9 (SAM) |
| Watching the platform | What do the metrics, logs and runtime alerts of each cluster show, what does the mesh do in the management cluster, what does the SIEM collect, how do I read an alert and how long are events kept, and what does it cost on a laptop? | M5b, M7 |
| Configuration | What can I set, where, and how is it checked? | M1, with schemas in M2 |
| Independent operation | How do I run JDUB without SAM? | M2 |
| Cloud agnostic by design | What does it mean, what does it save and cost, and what do I do when one environment goes down? | M1, rewritten in M7 |
| Credits and licences | Which projects is JDUB built from, under which licences, and why only open source? | M1, generated in M8 |
| CI/CD | How do the three forges share one pipeline, how do I edit a template, and how do I run a job by hand? | M2 |
| Networking and DNS | How do names and the Gateway work, why does a new app need no DNS change, and how do I point my DNS at JDUB? | M3 |
| Certificates and trust | How do I install the root, see what renews itself, approve a risky renewal, or use my own CA? | M3 |
| Backups and restoration | What is backed up, where, and how do I restore one app, one user or everything? | M4 |
| Core apps | What is in Core, why is each piece there, and how do I install, upgrade, remove, back up and restore an app? | M5 |
| Apps by level | Which program does JDUB bring at each level, why, and which NIST, ISO and DoD guidebook items does each relate to? | M1, made from data and checked by `jdub lint standards` |
| Standards and FedRAMP | How does JDUB stand to FedRAMP and the DoD levels, what does each family of controls get from it, what can an assessor be handed, and what changes with no internet? | M1, made from the same data and read again at M8 |
| Updates and upgrades | What updates itself, how do I pause it, and how do I upgrade JDUB, Kubernetes, an app or a node by hand? | M5, M7 |
| Users and access | How do I add a person, give them a role and the apps they need, give them a Git account and credential before they first sign in, take access away, and see who can do what? | M3b |
| Users and workspaces | How are users isolated, how do they keep their data, and how do I export one? | M6 |
| Customising JDUB | What can I change, where, and how does it survive an update? | M5 |
| SAM and the development environment | Where does SAM run at each level, what does it fix by itself, how do I limit it, what scanners does it carry and how are they tuned, and what does a developer get? | M6, M9 |
| Production level | What are the five clusters, how are they kept apart, and how do I promote an app from dev to staging to prod? | M7 |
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

**Product pages.** JDUB and SAM each get a product page of their own, in the style you described: large type, a laptop-style frame that shows the real interface with working buttons, the smiling shrug, and a diagram of every layer of the architecture that draws itself as you scroll, so a reader can see how each layer works. The JDUB page also draws CaiN, ABLE, the move between clouds, the one pipeline, the five clusters with their segments and promotion, the sync window, SAM's repair loop and IDE, and the credits for every open-source project it uses. They are built from the same files as the guides, so they cannot drift from them. They load nothing from outside (no web fonts, scripts or images from the web), so they work in the air gap and pass the same headless-browser test as the Core apps. A samaritan site could host both later. The JDUB guide is also published as its own page for SAM's Browser (decision 10).

## What I checked and what I did not

Nothing for JDUB has been built or run, so no behaviour described here is validated. What I did check is what I read: the SAM repository, the jdub repository, and the pages in the sources list.

**Read, and relied on**

| Claim | Where it comes from |
| --- | --- |
| BB core's core packages, and which are on by default: the Istio family and Kiali, logging (Alloy with Loki on by default; Elasticsearch with Fluent Bit optional), policy (Kyverno on by default; Gatekeeper optional), Prometheus and Grafana, Tempo, runtime security (NeuVector on by default, or a licensed alternative), cert-manager, the Gateway API and Renovate | BB core's pages titled "Package categorization" and "Packages" |
| BB core's add-ons, which Core replaces or leaves out, except Keycloak, which it keeps without Authservice (decision 21): Keycloak with Authservice, Vault and External Secrets, Metrics Server, Mimir and Thanos, Velero and MinIO, GitLab and its runner, Harbor, SonarQube, Anchore Enterprise, Fortify and Argo CD | The same two pages |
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
| Licences: Apache-2.0 for RKE2, Flux, CoreDNS, cert-manager, step-ca, Keycloak, kubelogin, Kyverno, Falco, VictoriaMetrics and VictoriaLogs, Longhorn, Velero, Kopia, CloudNativePG, CouchDB and Istio; MIT for Gitea and Terragrunt; MPL-2.0 for OpenTofu and SOPS; BSD-3-Clause for Valkey | Each project's own page, read on 14 Nov 2026, except Keycloak's and kubelogin's, which come from their licence files, read on 16 Nov 2026, and Istio's, which comes from its repository page, read on 4 Dec 2026. OpenTofu's comes from Wikipedia, step-ca's from Smallstep's knowledge base and VictoriaMetrics' from its documentation |
| Falco, Flux and CoreDNS are graduated CNCF projects; Longhorn and Kyverno are incubating; CloudNativePG and SOPS are sandbox projects | The same pages |
| The licences and jobs of the scanners (Grype, Syft, OSV-Scanner, Opengrep, Bandit, Ruff, Gitleaks, TruffleHog, ClamAV, OpenSCAP, hadolint, ShellCheck, yamllint, kube-linter, kubeconform, Conftest, Checkov, Cosign, ZAP, Nuclei, DefectDojo) | SAM's licence audit (`docs/dev/LICENSES.md`), read from each project's page on 6 Nov 2026 |
| Which scanners SAM carries and which are on at first, how a scan is run in the editor and in a pipeline, what a team can tune, and what no tuning can change | SAM's scanning guide (`docs/SCANNING.md`), written for this work and tested against SAM's own settings, not against a real scanner run |
| CouchDB replication sends only what the target lacks, keeps checkpoints and resumes from the last point of success, goes one way for each task, and runs over HTTP/1.1 with JSON documents | CouchDB's pages "Introduction to Replication" and "CouchDB Replication Protocol" |
| When two copies of a document change, CouchDB keeps both revisions, every peer picks the same winner by a deterministic rule, and the application settles it | CouchDB's page "Replication and conflict model" |
| CouchDB's storage is a "crash-only" design: committed data is never overwritten on disk, a partly flushed update is forgotten on restart, and apart from the header area no fix-up is needed after a crash | CouchDB's page "Technical Overview" |
| CouchDB is Apache-2.0, calls its replication the foundation of "Offline First" applications, and is also clustered. Its Apache Helm chart defaults to three nodes with persistent volumes off, and its README covers chart upgrades only | CouchDB's home page, and the chart's repository and README |
| CouchDB's upgrade guide describes a rolling restart across a cluster, one node at a time, "for a zero downtime upgrade", and says 2.x and 3.x are designed to allow mixed clusters meanwhile | CouchDB's page "Upgrading from prior CouchDB releases" |
| DDIL is expanded two ways: "denied, disrupted, intermittent and limited" and "disrupted, degraded, intermittent and low-bandwidth" | One vendor page that gives both |
| `wsl --install` is run from an administrator PowerShell and needs a restart, and `--no-distribution` leaves out the Ubuntu. `wsl --import` takes a name, a folder and a file (the file may be `-` for standard input), accepts `--version`, and starts the distribution as root. The page does not say whether import needs administrator rights. `--export`, `--terminate`, `--shutdown` and `--unregister` exist, and unregistering deletes the distribution's data for good | Microsoft's pages "Install WSL", "Basic commands for WSL" and "Import any Linux distribution" |
| In `wsl.conf`: the `[boot] command` runs as root when the instance starts and exists only on Windows 11 and Server 2022; `[automount] enabled = false` leaves drives unmounted but mountable by hand or through `fstab`; `[interop] enabled` and `appendWindowsPath` control Windows programs and the Windows path. In `.wslconfig`: `vmIdleTimeout` 60 s (Windows 11), `[general] instanceIdleTimeout` 15 s, `localhostForwarding` true, NAT as the default network mode, and `[automount] cgroups` (v1 or v2, default v2) with `isolateDistroCgroup`. The page does not say what counts as idle, and I read it in its source on GitHub, which may describe a newer WSL than your 2.3.17 | Microsoft's page "Advanced settings configuration in WSL" |
| Podman for Windows: a per-user installer needs no administrator rights; WSL must be installed first, with `wsl --install` from an administrator PowerShell; it needs WSL 2.5.1 or later and Windows 11; `podman machine init` pulls its image from quay.io; Hyper-V needs administrator rights for the first machine and exists only on Windows Pro, Enterprise and Education | Podman's tutorial "Podman for Windows" |
| Docker Desktop's current Windows page: a per-user installation needs no administrator rights to install or update, is the default and uses WSL 2 (2.1.5 or later); an all-users installation needs them; the Docker Subscription Service Agreement applies | Docker's page "Install Docker Desktop on Windows", read in its source on GitHub |
| Docker's static binaries are not recommended in production because they have no automatic security updates, their build-time dependencies are not patched by the distribution, updating is by hand, and they "may not include all functionalities provided by the dynamic packages". The archive gives `dockerd` and `docker`. The requirements are kernel 3.10 or newer, iptables 1.4, git 1.7, `ps`, XZ Utils 4.9 and a mounted cgroup hierarchy. The newest archive in the download listing was `docker-29.9.3.tgz` on 15 Nov 2026 | Docker's page "Install Docker Engine from binaries" and its static-binaries listing |
| Docker's rootless mode needs `newuidmap` and `newgidmap` and at least 65,536 sub-IDs for the user, and its page says nothing about Kubernetes nodes | Docker's page on rootless mode |
| python-build-standalone's own licence is MPL-2.0, and it recommends its `install_only` archives | Its repository |
| Your PC: Windows build 26200 (25H2), AMD64, not an administrator, WSL 2.3.17.0 with kernel 5.15.153.1-2, one distribution (Ubuntu-22.04, version 2), no Python, and a `.wslconfig` with `memory=12GB`, `processors=8` and `swap=4GB` | The three probe runs and the first run of `jdub.cmd`, 15 Nov 2026 |
| What the second and third probe runs measured, which is the table and the paragraph under it in decision 18 | The reports of runs 2 and 3, kept next to the probe on your PC |
| Microsoft's offline install: install the WSL package from the GitHub releases page; run `dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart` from an administrator PowerShell and likely restart; install a distribution from a `.wsl` file. WSL needs Windows 10 version 2004 (build 19041) or later, or Windows 11. The page does not mention Windows Server | Microsoft's page "Install WSL", its Offline install and Prerequisites sections |
| The WSL package installs for the whole computer (`Scope="perMachine"`) under `%ProgramFiles%\WSL`, allows downgrades (`MajorUpgrade AllowDowngrades="yes"`), runs a check named `WslValidateInstallation` and does not turn on the Virtual Machine Platform component itself. The repository's licence file is MIT | The WSL repository's `msipackage/package.wix.in` and `LICENSE`, read on 15 Nov 2026 |
| WSL 3.0.3 was published on 9 Oct 2026 and its notes say the kernel package was updated to 6.18.54.1. Its package is 367,575,040 bytes and the newest of the 2.x line, 2.7.14, is 258,990,080 bytes, with the digests in decision 18. 3.0.4 was a pre-release of 20 Oct | GitHub's release pages for `microsoft/WSL`. I read the sizes and digests in the listing earlier on 15 Nov and could not read them again when I wrote this, so `seed build` is what confirms them |
| WSL containers (`wslc`) were announced as generally available on 29 Sep 2026, with a command-line tool, an API for Windows programs, policy controls and a registry allow list; Compose support is the next focus; the announcement does not mention privileged containers, loading images with no network or a Docker-compatible socket | Microsoft's announcement "WSL containers now generally available" |
| The API server's authentication file: several JWT issuers, each with a URL, a CA, audiences, claim rules and a mapping of claims to a user name and groups with a required prefix, and rules on the resulting user, in CEL; the API server reloads the file; it cannot be used with the `--oidc-*` flags | Kubernetes' authentication page, read on 16 Nov 2026 |
| An ID token cannot be revoked and should be short-lived, a few minutes, and the API server does not call the identity provider for each request | The same page |
| The roles `view`, `edit` and `admin`: what each may do, that `edit` and `admin` write NetworkPolicies, that none of them writes a quota, a limit range or a namespace, and that `view` reads a namespace at the namespace scope | Kubernetes' RBAC page and the source of its bootstrap policy |
| The OIDC authenticator starts with the API server when the issuer cannot be reached, retries every 10 seconds, and rejects tokens meanwhile | The source of the authenticator (`oidc.go`) |
| A ValidatingAdmissionPolicy is built in and stable since 1.30, and its CEL can read the object, the old object, the request and the namespace | Kubernetes' page on it |
| A quota needs requests or limits from every container, and a limit range can set defaults; a default-deny egress policy blocks DNS; quotas do not protect against every kind of sharing, such as network traffic; tenants who do not trust each other may need a cluster each; Pod Security Admission has three levels and three modes | Kubernetes' pages on resource quotas, limit ranges, network policies, multi-tenancy and Pod Security Admission |
| k9s asks whether the person may list all namespaces and, if not, reports "user not authorized to list all namespaces"; its RBAC page asks for read access at both levels and does not say what the screen shows without it | The source of its client and its RBAC page |
| kubelogin is a kubectl plugin; it keeps the ID and refresh tokens in a cache on disk or in the keyring, refreshes and signs in again as needed, supports the device code flow (RFC 8628) and a mode where the person pastes a code, and is Apache-2.0 | Its README, usage page and licence file |
| Keycloak 26.8.2 (5 Nov 2026) is the newest release; its sizing page gives 1,250 MB of RAM for a pod with caches and 10,000 sessions; its FIPS mode needs jars it does not ship and is supported only on FIPS-enabled RHEL-compatible hosts; its X.509 sign-in finds a person by several fields and leaves the validation of the chain to the web container or proxy; an import skips a realm that exists; an export leaves out events, sessions and revoked tokens; its operator installs by a Helm chart or by manifests; it is Apache-2.0 | Keycloak's pages on sizing, FIPS, mutual TLS, import and export, the operator and its releases, the source of its X.509 page and group mapper, and its licence file |
| Dex's local connector keeps accounts as static passwords in its configuration, or through a gRPC API, and its page names no groups and no admin screen | Dex's page on the local connector |
| Keycloak's admin REST reference lists calls to create a user, reset a password (the body has a `temporary` field), add a user to a group, end all of a user's sessions and create a group, and the user has an `enabled` flag | Keycloak's admin REST API reference |
| Gitea's OIDC source can read a group claim, name the claim value for administrators and for restricted users, and map claimed groups to organisation teams | Gitea's authentication page |
| GitLab's group members API is on every tier; syncing members from SAML groups, and group settings for OIDC, are Premium or Ultimate | GitLab's pages on the API, group sync and OIDC |
| Grafana's generic OAuth settings for a role from a claim, an organisation mapping, and denying a sign-in that has no role; Team Sync is Enterprise only | The source of Grafana's page |
| VictoriaLogs' `extra_filters` and `extra_stream_filters` restrict what a query sees, and vmauth can set a tenant header for each user | VictoriaLogs' security and load balancing page |
| SAM's web terminal is published on 127.0.0.1 unless `WEB_BIND` says otherwise, opens only with a token, checks the page's origin, and prints a note and starts when the address is opened up | SAM's `vars/web.env` and `core/webterm/__main__.py` |
| FedRAMP's 2026 rules: what an offering is, the scope of the rules, the two routes and the classes, the dates, the control reference, the key indicators, the vulnerability rules and their days, continuous monitoring, significant changes, independent verification, cryptographic modules, the package overview and the rule on messages | FedRAMP's 2026 pages, one address each, under "Sources" on the standards page |
| NIST SP 800-53 Rev 5.2.0: 1,196 control and enhancement ids in 20 families, and the three baselines of 149, 287 and 370 controls | NIST's OSCAL catalog and its three baseline profiles, read in full; the extract keeps the hash of the catalog |
| The DoD DevSecOps guidebook's phases and activities, ISO/IEC 27002:2022's list of 93 controls (titles only), and the DoD cloud guide's impact levels | The guidebook's page, a third-party page for ISO's list because the standard is paid, and the first 100,000 of the cloud guide's 327,435 characters on a copy that is not DISA's |
| Keycloak 26.6 makes a temporary administrator at its first start from bootstrap options (a user name and password, or a client id and secret), only at the first start and in the master realm. The account "needs to be removed manually", the `bootstrap-admin` recovery commands need all nodes stopped, and the default name is `temp-admin` | Keycloak's page on bootstrap admin recovery for 26.6, read on 17 Nov 2026. JDUB pins 26.8 and its page was not read |
| Keycloak 26.2 lists fine-grained admin permissions (users, groups, clients and roles) as supported, and its notes do not say how a group scopes them | Keycloak's release notes for 26.2, read on 17 Nov 2026 |
| A minimum password of 15 characters (V-222536), and removal or disabling of temporary accounts 72 hours after they are made (V-222409) | DISA's Application Security and Development STIG, the listing of 2025-09-09, on STIG Viewer, read on 17 Nov 2026 |
| The text of NIST SP 800-53 Rev 5's AC-2(9), IA-2(5), CM-3 and CM-5, and the titles of CM-5(4), Dual Authorization, and CM-5(5), Privilege Limitation for Production and Operation | Cloudaware's copy of Rev 5, read on 17 Nov 2026 |
| Wazuh 4.14.10 was released on 5 Nov 2026 and is the newest 4.14 release in its release notes, and its Docker examples use it. The GitHub release list I could read was older than the notes, and showed 5.0.0 Beta 5 as a pre-release | Wazuh's release notes index and its single-node Docker deployment page, and the project's GitHub release list, read on 18 Nov 2026 |
| The main Wazuh repository is the GNU GPL version 2 with an exception for linking OpenSSL, its quickstart says its components are under GPLv2 and Apache-2.0, and its Kubernetes repository says GPLv2 | The LICENSE file of the wazuh repository, Wazuh's quickstart page and the front page of wazuh-kubernetes, read on 18 Nov 2026 |
| Wazuh's sizing for the three parts on one host with 90 days of alerts: 4 vCPU and 8 GiB for 1 to 25 agents, 8 vCPU and 8 GiB for 26 to 50 and for 51 to 100, with 50, 100 and 200 GB of disk, and larger sites distribute. Its Docker deployment asks 8 GB of RAM, 4 cores and 50 GB, and sets `vm.max_map_count` to 262144, naming 65530 as the default | Wazuh's quickstart page and its single-node Docker deployment page |
| Wazuh installs with no internet from three files made on a connected host, and its vulnerability data can be updated offline from a snapshot zip that comes from its CTI API and is named by an `offline-url` entry | Wazuh's offline installation page and its offline update page for vulnerability detection, which stops after its first step |
| Wazuh on Kubernetes: a master and a worker StatefulSet of the manager image, an indexer StatefulSet, a dashboard Deployment, services on 55000 and 1515 (master), 1514 (workers) and 443 (dashboard), and a stated minimum of 2 CPU units, 3 Gi of memory and 2 Gi of storage | Wazuh's Kubernetes configuration page |
| The Wazuh agent establishes the connection to the server on 1514 over TCP, its messages are AES-encrypted by default with 256-bit keys, with Blowfish optional, and the API is on 55000, the indexer on 9200 and the dashboard on 443 | Wazuh's architecture page |
| Active response runs scripts on the monitored endpoint. The option `location` can be the agent that saw the event, one agent or all agents, and `disabled` is mandatory in every block, with no default stated | Wazuh's page on active response and its reference for the option |
| Wazuh documents sign-in to its dashboard through Keycloak by SAML, with a realm role called `wazuh-admins` sent in a Role list mapper as the attribute `Roles`, one such mapper to a client, and a read-only variant that I did not read | Wazuh's single sign-on page for Keycloak, cut off before the read-only part |
| Istio 1.32.0 was announced on 9 Nov 2026 and supports Kubernetes 1.33 to 1.37. 1.31 added a FIPS 140-3 policy, TLS 1.2 or later with FIPS-compliant cipher suites and the P-256 and P-384 curves, and supports Kubernetes 1.32 to 1.36. The patched versions with no known CVEs are 1.32.0 and later, 1.31.4 and later and 1.30.8 and later | Istio's announcements for 1.32 and 1.31 and its page of supported releases |
| Ambient mode has been stable since 1.24 for ztunnel, waypoints and the APIs. ztunnel is a per-node proxy, written in Rust, for mutual TLS and layer 4. Waypoints are optional Envoy proxies outside application pods and heavier than ztunnel alone | Istio's 1.24 announcement and its ambient overview page |
| Istio's prerequisites page has notes for k3s and Cilium and none for RKE2 or Canal. Istio's default authority makes a self-signed root, and a `cacerts` secret in `istio-system` plugs in an intermediate from your own root, in instructions that the page calls demonstration only | Istio's platform prerequisites page and its page on plugging in CA certificates |
| Cilium's mutual authentication is marked beta in the documentation of Cilium 1.20.5 and works only with SPIFFE, through SPIRE | Cilium's mutual authentication page |
| Linkerd's source is Apache 2.0, the open-source project has published no stable builds since 2.15 in Feb 2024, edge releases are free, and Buoyant's stable builds are free for individuals and companies under 50 employees and paid above | Buoyant's article on how Linkerd licensing works |
| Elasticsearch and Kibana source is offered under SSPL 1.0, AGPLv3 and the Elastic License v2, and the default distribution is under the Elastic License 2.0. Graylog is released under version 1 of the SSPL. OpenSearch is Apache-2.0. Security Onion asks 24 GB of RAM for a standalone installation and 16 GB for a manager | Elastic's licensing FAQ, Graylog's README, OpenSearch's repository and Security Onion's hardware page |
| Red Hat's guide for RHEL 9 says that Red Hat removed the Docker engine and the `docker` command from RHEL 8 and that Docker from upstream projects is "unsupported in RHEL 9", installs the container tools with `dnf install container-tools` or with `podman`, `buildah` and `skopeo` one by one, has a `podman-docker` package that runs the matching `podman` command for each `docker` command, says that a rootless container cannot use a port below 1024 and that rootless containers have been generally available since RHEL 8.1, and does not say outright that Podman is the default engine | The chapter "Starting with containers" of Red Hat's "Building, running, and managing containers" for RHEL 9, read on 18 Nov 2026 |
| Rootless Podman's shortcomings as its manual page lists them: no ports below 1024; commands that "can easily fail" when `/etc/subuid` and `/etc/subgid` are not set for the user, with sub-ID support in some identity providers such as FreeIPA and not in many others; 65,536 UIDs and GIDs in a standard configuration; no NFS or parallel-filesystem home directories; no resource limits on cgroups v1; no device nodes for a process without the capability to make them; and pasta as the default networking tool since Podman 5.0 | The manual page podman-rootless(7), in the copy on the Arch Linux manual site, whose Podman version I did not see, read on 18 Nov 2026 |
| kind's rootless page: Docker 20.10 or later or Podman 3.0 or later; cgroup v2; only the cpu controller delegated by default on systemd 252 or later, and `Delegate=yes` for the rest; the kernel modules `ip6_tables`, `ip6table_nat`, `ip_tables` and `iptable_nat`, without which "most networking components, such as Ingress and Gateway controllers" break; ports below 1024, which the sysctl `net.ipv4.ip_unprivileged_port_start` can lower; a Podman PID limit and inotify limits that may be too low; and the limits of rootless Docker, whose OverlayFS needs kernel 5.11 or later or an Ubuntu or Debian kernel and which cannot mount block storage or NFS | kind's page "Rootless", read on 18 Nov 2026 |
| Kubernetes 1.37 made `KubeletInUserNamespace`, its rootless mode, beta. Its post says the gate is on by default, that enabling it does not put the kubelet into a user namespace, that the namespace "has to be created outside of Kubernetes", with rootless Docker for example, that it may break compatibility with specific CNI and CSI drivers, and it lists no formal requirements. Of the task page I read only the description, "Beta since Kubernetes v1.37", because its body came back cut off | The post of 4 Sep 2026, read in its later part, and the task page "Running Kubernetes Node Components as a Non-root User", read on 18 Nov 2026 |
| k3s's rootless mode for the server is marked experimental, needs cgroup v2 delegation, supports neither cgroup v1 nor hybrid, must run as a systemd user service, supports no multi-node rootless cluster and no second rootless k3s process on a node, does not make Services reachable from the host directly, and gives port 6443 and the ports below 1024 an offset of 10,000. Its needs for the kernel, sysctls and storage are not stated | k3s's "Advanced options" page in its Chinese-language edition, which the tool translated, read on 18 Nov 2026 |
| RKE2's quick start says that its installation "must be run as the root user or through `sudo`", and mentions no rootless mode on that page | RKE2's quick start page, read on 18 Nov 2026 |
| SAM's own build puts the `sam` command in `/usr/local/bin` or, when that is not writable, in `~/.local/bin`, keeps its evidence under `$XDG_DATA_HOME` or `~/.local/share`, and starts its backend with `sam --start` | SAM's `scripts/build.sh`, read on 18 Nov 2026 |
| CNSA 2.0 asks for AES-256, ML-KEM-1024, ML-DSA-87, SHA-384 or SHA-512, and LMS or XMSS for firmware and software signing. Hybrid is not required and is allowed only where NSA recommends it, such as IKEv2 with ML-KEM-1024 added. New national security systems comply from 1 Jan 2027 and the algorithms are mandatory by 31 Dec 2031 | NSA's CNSA 2.0 FAQ, read on 3 Dec 2026 through a tool that returns a summary |
| The Department of War CIO's memo of 18 Nov 2025 asks for approval from the Director, DoW CIO PQC, before post-quantum technology is tested, piloted or used, bans new commercial pre-shared-key or symmetric-key quantum resistance and ends the existing ones by 31 Dec 2030, bans quantum key distribution without an exception, asks for an inventory of all cryptography, and does not mention hybrid | The memo, read the same way |
| OMB M-26-15 allows hybrid and does not require it, puts key establishment in 2028 to 2030 and signatures in 2031, requires an inventory, a cryptographic bill of materials and crypto agility, and does not apply to national security systems | The memo, read the same way |
| Istio takes `meshConfig.tlsDefaults.ecdhCurves: X25519MLKEM768` for gateway and external TLS, and `COMPLIANCE_POLICY: pqc` on its control plane and on ztunnel for the mesh. Red Hat says post-quantum algorithms are not available on its OpenShift clusters in FIPS mode | Red Hat's page for OpenShift Service Mesh 3.3, which uses Istio 1.28.10 in its examples. Istio's own page was not opened |
| A Go 1.24.7 client and server on one machine offer X25519MLKEM768 by default, use it when both are pinned to it, and with `GODEBUG=tlsmlkem=0` neither offers it. A server pinned to it refuses a client that offers X25519 only | Tried on 3 Dec 2026 on a loopback with a short program of the standard library, which is not kept in the repository |
| Caddy 2.10 supports x25519mlkem768 by default | Caddy's release page for 2.10.0 |
| libreswan 5.4, of 13 Aug 2026, supports ML_KEM_768 in IKE_SA_INIT and IKE_INTERMEDIATE and implements IKE_ADDITIONAL_KE for RFC 9370, and needs NSS 3.118.1 or newer. The changelog names no 1024 | libreswan's changelog |
| OpenSSH 10.0 uses mlkem768x25519-sha256 by default, and 10.1 warns when a connection's key agreement is not post-quantum, with the option WarnWeakCrypto, on by default. That 9.9 had it first is from my earlier reading, and the 9.9 text was cut off in the page | OpenSSH's release notes |
| SOPS 3.13.0 sends `age1pq1` recipients and `AGE-SECRET-KEY-PQ-1` identities to age's `ParseHybridRecipient` and `ParseHybridIdentity`, and requires age 1.3.1 and Go 1.25.0. Its release page, dated 8 May, says nothing of post-quantum keys | The source of `age/keysource.go` and the `go.mod` at the tag v3.13.0, and the release page |
| `age-keygen -pq` makes hybrid keys, recipients start `age1pq1` and identities `AGE-SECRET-KEY-PQ-1`. The README calls them hybrid and does not spell out the algorithm, and its example names the type mlkem768x25519 | age's README |
| OpenBao 2.7.0 has TLS key-exchange preferences on its listeners, with X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024 and MLKEM1024 among the choices, and pure post-quantum TLS; ML-DSA in its PKI and Transit; and nothing about auto-unseal. Go's OCSP does not support ML-DSA | OpenBao's release notes for 2.7.0 |
| BIND 9 has a DISA STIG, with a release of 25 Feb 2026 in the viewer's listing; PowerDNS has Lua records such as `ifportup`; CoreDNS has a `loadbalance` plugin that shuffles the order of the records in an answer | STIG Viewer's listing, PowerDNS's page on Lua records and CoreDNS's page on `loadbalance`, all found by search on 3 Dec 2026 and opened only as far as their titles and my earlier reading |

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
| Istio's gateway with WebSockets and on every worker; how fast the multi-address DNS fails over | M3 |
| step-ca issuing through cert-manager's ACME issuer behind the Gateway | M3 |
| The `suggest` flow: cert-manager with its built-in approver off and JDUB's own approver | M3 |
| RKE2 certificate renewal on a schedule, and whether `rke2 certificate rotate` can run server by server without an outage | M3 |
| The TLS suites and key sizes (I read only the abstract of NIST SP 800-52 Rev. 2) | M3 |
| A route to an intermediate CA under the DoD roots | Your PKI office, before M7 |
| Garage, RustFS and SeaweedFS with Velero, Kopia, CloudNativePG and Longhorn | M4 |
| BB core's package list against its current release | M0 |
| The footprint of each BB core package and of each lighter swap | M5 |
| Authservice without the mesh, which I assume is not needed because the apps speak OIDC themselves, and each Core app signing in through Keycloak | M5 |
| The intake and automatic updates: signature checks, version rules, health gates and automatic revert | M5, M7 |
| agent-sandbox pause and resume and its behaviour on node loss; gVisor or Kata on your nodes; the Kubernetes default of 300 seconds before eviction from a lost node | M6 |
| A Kubernetes minor upgrade through the system-upgrade-controller from an offline bundle, with its privileged job admitted by the policy engine | M7 |
| Moving between providers and between CPU architectures; a `nodes-azure` module does not exist | M7 |
| Hardening levels on real images, scanner output formats for the coverage numbers, STIG content for each base image, the coverage settings' defaults, and Iron Bank's and Chainguard's access terms | M8 |
| SAM's helm button, the graceful tear-down and `jdub test run` | M9 |
| CaiN: whether RKE2 or k3s runs well as node containers on Docker Desktop, WSL2 and Podman, and the wrapper's use of the container socket on Windows | M1 |
| The provider-neutral lint, and the contract test of every adapter | M1, M7 |
| SAM's pipeline pinned into the JDUB repository, with the sameness test, and the versions of Grype, Syft and Cosign in SAM's image against those of JDUB's lock files (decision 35, question 8) | M0 |
| Overlays, `jdub eject`, site builds, the rebase of a patch queue onto a new release, `jdub app check`, and a floor under a project's scan rules | M5 |
| The development environment: toolchain images, package registries inside Gitea filled from a dependency bundle, scanners in the IDE, and a user building and deploying with no internet | M6 |
| SAM as a Core app in the DSOP: its policy enforced by Kyverno and access rules, the model service's footprint, the pipeline jobs, and the fault bench result for each model size | M9 |
| The four clusters: one network for each on every adapter, `jdub segments check`, promotion by digest between clusters, and a DSOP release rehearsed on a restored copy | M7 |
| DDIL: a transfer cut at random points, courier mode, priority classes in a short window, the CouchDB ledger after a power loss, the sync agent's mutual TLS, a clock step, stale scanner data, and a second site passing a release to a first | M7, M8 |
| CouchDB's memory footprint on an ops host, its behaviour with the chart's defaults, and a rolling restart of a three-node cluster | M7 |
| Any recovery time or recovery point | M7 |
| An empty AWS account in GovCloud or the Secret Region: the preflight's dry run, the one VPC, the zone counts, an image the account can launch, OpenTofu's AWS plugin with its checks of credentials skipped, and `jdub segments check` in the one network | Decision 20, M7 |
| Why neither holder showed a window or a taskbar button on your PC (you saw none), whether a session can be held on a Windows with no desktop, why `127.0.0.1:18081` did not answer, whether Windows programs can be kept from starting inside the distribution (the switch had no visible effect), the exact delay before the distribution stops, and anything on Windows 10 or on WSL 2.5 and later | Questions 10 and 12 of decision 18, then M1b |
| `install-wsl.cmd` on a PC with no WSL: the package, the Virtual Machine Platform step from an elevated command prompt, the restart and the import after it | Question 11, in M1b |
| The kit's WSL package and the engine on cgroup v2, which M1 has never run on | Question 12, in M1b |
| Avast, and Windows Security's controlled folder access, with the kit. The third probe run drew no prompt from Avast, which says little about the kit | Question 13, in M1b |
| What a private engine on Linux needs from the host that the kit cannot carry | Question 14, in M1b |
| Looking at a cluster: SAM's k9s settings against a real k9s, k9s's read-only flag on the pinned version, `jdub open k9s` and the typed name for `--write`, SAM's strip and extra views, and how k9s behaves for an account that cannot list namespaces | Decision 19 (amended), milestone M1c, and SAM's own plan |
| Docker Engine's static binaries in a minimal root file system, started without systemd, running the seed's containers and passing the accepted run | M1b |
| A private engine beside another one, rootless Docker with privileged nodes, and JDUB on Podman on a RHEL-compatible host | M1b |
| The licences and contents of the kit's parts (Alpine's mini root file system, Docker's static archive, python-build-standalone's archives and WSL's package) and their scan results | M1b (licences), M8 (scans) |
| Docker Desktop's agreement, its behaviour with no network, and JDUB running on it | Not planned; before `host check` calls it supported |
| A kit update that keeps the cluster's data, and whether the nodes come back correctly when the next command restarts the engine after a restart of Windows | M1b |
| Keycloak with JDUB's sizes: its idle memory with a database (the trial of 18 Nov saw one process at about 490 to 560 MiB with its embedded database and no load, in my sandbox, which is not JDUB's configuration), its start time, and the device code flow for a public client | M3b, M5 |
| The API server taking Keycloak's tokens: the audience of each cluster's client, the prefix and the user rules, and what happens when Keycloak is down and when the API server restarts meanwhile. The trial of 18 Nov saw the group claim with full paths, `iat`, `exp` and the audience in the tokens, and had no API server | M3b |
| What a customer can and cannot do with the seeds on a real cluster: the `get` of their own namespace and no list, the guard policy telling the reconciler from a customer by the request's user, a privileged pod, a binding to another tenant's group, and a change to the quota or the Pod Security labels | M3b |
| How k9s looks for an account that cannot list namespaces or nodes (also named under decision 19) | M1c, M3b |
| How long a token of a disabled person keeps working, and whether rotating the realm's signing key ends it sooner | M3b |
| Keycloak's fine-grained admin permissions: read in 26.8.2's page on 17 Nov (decision 26) and not tried, with how a group scopes them, and the call that makes a subgroup | M3b |
| Keycloak 26.8.2's first administrator, its recovery, a minimum password length of 15, how the deployers administer the `jdub` realm, and that its admin API shows a person's second factor: read on 17 Nov, and tried alone, outside Kubernetes and in development mode, on 18 Nov (decision 26, the trial). Not tried: its operator's Secret and what the operator does at a restart, production mode, PostgreSQL and TLS | M3b |
| The management cluster (decision 27): that a second control plane fits a laptop beside the working cluster with Keycloak and Gitea in it, how two clusters share a laptop's host ports for the Gateway, that the other clusters' API servers take tokens from a Keycloak in another cluster, that its break-glass way alone is workable for a deployer, the `mgmt` segment with the `sign-in` and `git` openings and the Gateway's rule on admin paths, the machine count of four, and SAM's question and its start | Decision 27, M1d, M3b, M7, M9 |
| Each app's own default administrator and its switch for local sign-in: read for eight apps and not tried, and unread for the rest; the list of vendor defaults that the check tries; and GitLab's Owner role against Maintainer in a subgroup, read and not tried (decision 26) | M3b, M5 |
| The first credential passed in for one start and deleted with its Secret, the 72-hour removal, the deployers' bindings in each environment, and the request flow as the person with their own token (decision 26) | M3b, M9 |
| How a replaced service secret is sealed and stored, and a sealed local administrator that a person asks for with their own sign-in, sees once and finds replaced after the use (decision 26) | M3b, M5 |
| A push by SSH key for a person with no Gitea password, and the reconciler's own token and scopes. Tried on Gitea 1.27.3 with a stand-in provider (decision 25): the API for organisations and teams, a pre-made account that a first sign-in lands on, and tokens that never expire | M3b, M5 |
| Keycloak's `sub` and group claim against a Gitea account made beforehand, `jdub access seed` inside Gitea's container, the folder and `git-credential-jdub`, and Gitea on PostgreSQL and behind TLS with JDUB's own CA | Decision 25, M3b |
| GitLab for customers: accounts, groups, identities and tokens through its API, its weight in a DSOP, and a customer's pipeline reaching only their own virtual cluster | Decision 25, the milestone that installs GitLab, and M5 |
| GitLab's sign-in setup and the reconciler's calls to its group members API | The milestone that installs GitLab |
| A proxy in front of VictoriaLogs and VictoriaMetrics that checks a person's token and limits a query to their namespaces | M5 |
| Smart-card sign-in: the DoD's certificates as trust anchors, revocation with no internet, the path of the certificate from the Gateway to Keycloak, and Keycloak on a FIPS-enabled host | After M3b, with your PKI office |
| SAM's web server refusing to start beyond the machine without a sign-in, and SAM behind the gateway's sign-in | M6, M9 |
| Whether a customer may create routes for their hostnames, and the quotas that suit a tenant, which are settings I chose and not measurements | M3b |
| Whether the verdicts and the control lists of the 18 families would hold with an assessor, and whether any of the mapping is what an authorising official would accept | An assessment, after M8 and with a person who is qualified to give one |
| FedRAMP's own Rev 5 baseline lists, the 2026 per-class lists, the text of the 46 key indicators and the count of the Low Impact SaaS baseline | Decision 22, step 2 of its order of work |
| The part of the DoD cloud guide that deals with FIPS 140, and the cryptographic status of RKE2, Istio's gateway (Envoy), age and SOPS | Decision 22, with M3 and M8 |
| A feed for CISA's known-exploited list, a program for the ops host's time source, and a path for FedRAMP's messages and reports out of an air-gapped site | Decision 22, steps 5 and 6 of its order of work, and M7 |
| That each program in the apps table runs in JDUB at the level the table gives: two are built and passed the first milestone's acceptance run on one computer, 22 are defined in SAM's pipeline (a job may be switched off), four are partly built and 35 are design only | The milestone that installs each |
| That Istio's ambient mode runs on RKE2 with Canal, on a CaiN node and on a laptop kernel, that its CNI agent chains, and what istiod, the agent and ztunnel weigh on a node | A trial before M5b, then M5b |
| That Istio's authority can be an intermediate from step-ca, and that the gateway's traffic reaches pods that are in the mesh, and which of a waypoint's rules it meets | M5b |
| That Wazuh's three parts run from the seed with no network at JDUB's replica counts, that `vm.max_map_count` is set where it must be, and what they weigh beside Keycloak and Gitea on the three management nodes | A trial before M5b, then M5b and M7 |
| That no stable Wazuh 5.x exists, and what one would change | M5b, before the pin |
| How ports 1514 and 1515 reach the manager through the entry, the `events` opening and its probe, and what an agent keeps while it cannot send | M5b and M7 |
| That Wazuh's dashboard signs in through Keycloak, by SAML as documented or by OpenID Connect, with roles from the access file | M5b |
| That the vulnerability snapshot loads and detection works in a JDUB cluster | M5b |
| Which of Wazuh's rules carry a NIST mapping, and how the two apps sit on the standards page. I read no control text for them | M5b and M8 |
| Whether Iron Bank carries Istio's and Keycloak's images at the versions JDUB pins, and that it carries no Wazuh image. I saw search listings only and opened none | M8, for each image |
| Whether any of these images, or Istio's FIPS policy, meets a validated module | Decision 22, M8 |
| The retention figures of question 5, which are mine and not from a rule I read, and whether the three management nodes can carry the SIEM | Your authorising official, and M5b |
| That rootless Podman or rootless Docker runs SAM's container and its graphics-card path, JDUB's helper containers or a JDUB node, on cgroup v1 or v2, and that RKE2 can run in one at all | The trial of decision 29's question 2, by part |
| That JDUB runs on Podman, and that `podman-docker` is enough for its `docker` calls | M1b |
| How the installer tells a Red Hat family host, and that its one printed command installs a working Podman from a site's own repository with no internet | M1b, on a throwaway Red Hat family host |
| That `setup.sh` can do its first steps in a plain shell with no Python on the hosts that matter | M1b |
| That cosign, or something already on a host, verifies the list's signature with no network, and that the hash of each release's list can be published where a person can reach it | M8 and question 1 of decision 23 |
| That SAM's offline folder works carried unchanged inside the installer folder, and that its signed list can be named in the lock by tag and by hash. SAM's job has run against stand-ins only | M8, with SAM's job |
| The size of the installer folder, how long its proof takes, and whether SAM and a JDUB node run together in the memory a machine has | The first run of the release job, and M1b's acceptance run |
| That SAM runs from the `jdub` distribution on Windows with its graphics-card path, and how a newer installer replaces an older install | Decision 18, questions 6 and 9 |
| That any hybrid setting of decision 30 works in a JDUB cluster: the gateway, the mesh, the API server, the tunnels, the shells and OpenBao. Only a Go loopback test ran | M3 for the gateway, M5b for the mesh, M7 for the tunnels and shells |
| Whether Istio's FIPS policy and its post-quantum policy can both be asked for, and what the build that JDUB pins does in FIPS mode | A trial before M5b |
| Whether libreswan 5.4 with NSS 3.118.1 runs in FIPS mode with ML-KEM, which module of NSS is validated, and libreswan's words for the setting | M7, with decision 22 |
| That a fleet that says `classical` stops every program from offering the hybrid group. Go 1.24 and later offer it unless told not to, and Istio needs a list of curves | M5b |
| Which version of SOPS Flux's controller carries | M2, when Flux is pinned |
| Whether the node image carries an OpenSSH and an OpenSSL that offer the hybrid choices, and what its crypto policy needs | M7, with the node image |
| Whether Keycloak's Java ends TLS with the hybrid group, which matters because the sign-in gateway passes TLS through | M3b, and the smart-card trial |
| Whether step-ca, cert-manager or cosign can use ML-DSA. I did not read their release notes | Decision 22, M8 |
| What the hybrid handshake costs, and whether any network gear of a site refuses a larger first message | M5b |
| Whether the installer's list of decision 29 should use SHA-384 or SHA-512, which CNSA 2.0 names, in place of SHA-256 | Decision 29's step in M8 |
| Whether SAM's tools are built with Go 1.24 or newer, and what its image's OpenSSL offers | SAM's own check, which its page names |
| That a name server's address survives the replacement of its node, and that a name server works its `edge` list out alone and keeps the last one when it cannot ask | M3 and M7 |
| That the newest versions that `jdub ci pin` took on 5 Dec 2026 keep working on a forge's runner. On this computer every job that can run passed with them (definition, code-rules, yamllint, Checkov, Syft, ShellCheck, Ruff, Gitleaks, Opengrep); Grype could not reach its database server and Nuclei had no cluster, so both ended as `did not run` | The first run of the pipeline on a forge, and M8 |
| That Nuclei with the pinned templates runs to its end against a cluster that JDUB made, in a time a forge allows (about 14,600 templates), and finds nothing on a healthy one that it should not. I ran the real program against stand-in listeners with a subset of the templates | The first release proof that scans a cluster (decision 35, step 4) |
| That `jdub tools install --from` of a release folder, on a clean runner, gives the programs the pipeline ran. I ran it here with a real release folder and the real programs (9 Dec 2026, Python 3.10) and each one started, on a computer whose network was not cut. The wheels for Python 3.11 and 3.12 have never been gathered | The first run of the release workflow, whose proof job does it |
| That Grype, with its database, finds the vulnerabilities in the packages that Syft listed. The server of its database was not reachable where I worked | The first run on a forge or on your computer |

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

**The host kit**, read on 15 Nov 2026

- Microsoft: [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install), [Basic commands for WSL](https://learn.microsoft.com/en-us/windows/wsl/basic-commands), [Import any Linux distribution](https://learn.microsoft.com/en-us/windows/wsl/use-custom-distro) and [Advanced settings configuration in WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config), the last three also read in their source in the [documentation repository](https://github.com/MicrosoftDocs/WSL)
- [Podman for Windows](https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md)
- Docker: [Install Docker Engine from binaries](https://docs.docker.com/engine/install/binaries/), its [static binaries listing](https://download.docker.com/linux/static/stable/x86_64/), [rootless mode](https://docs.docker.com/engine/security/rootless/) and [Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [python-build-standalone](https://github.com/astral-sh/python-build-standalone)
- JDUB's own probe, in `scripts/spikes/windows-wsl/`, and its three runs on your PC
- WSL's own releases, [release 3.0.3](https://github.com/microsoft/WSL/releases/tag/3.0.3), the package's source [`msipackage/package.wix.in`](https://raw.githubusercontent.com/microsoft/WSL/master/msipackage/package.wix.in) and its [licence](https://raw.githubusercontent.com/microsoft/WSL/master/LICENSE)
- Microsoft's announcement [WSL containers now generally available](https://blogs.windows.com/windowsdeveloper/2026/09/29/wsl-containers-now-generally-available/)

**Licences and credits**

- [Falco](https://github.com/falcosecurity/falco), [Keycloak](https://github.com/keycloak/keycloak), [kubelogin](https://github.com/int128/kubelogin) and [Kyverno](https://github.com/kyverno/kyverno)
- [VictoriaMetrics and VictoriaLogs](https://docs.victoriametrics.com/victoriastack/)
- [Gitea](https://github.com/go-gitea/gitea) and [Istio](https://github.com/istio/istio) (read on 4 Dec 2026)
- [step-ca's licence](https://support.smallstep.com/what-is-the-license-agreement-for-step-ca-and-step), [cert-manager](https://github.com/cert-manager/cert-manager) and [CoreDNS](https://github.com/coredns/coredns)
- [RKE2](https://github.com/rancher/rke2), [Flux](https://github.com/fluxcd/flux2), [Longhorn](https://github.com/longhorn/longhorn) and [CloudNativePG](https://github.com/cloudnative-pg/cloudnative-pg)
- [Velero](https://github.com/vmware-tanzu/velero), [Kopia](https://github.com/kopia/kopia), [SOPS](https://github.com/getsops/sops) and [Valkey](https://github.com/valkey-io/valkey)
- [Terragrunt](https://github.com/gruntwork-io/terragrunt) and [OpenTofu](https://en.wikipedia.org/wiki/OpenTofu)
- SAM's licence audit for the scanners: `docs/dev/LICENSES.md` in the SAM repository

**AWS partitions, networks and the DoD cloud guides (decision 20, read on 15 Nov 2026)**

- [DoD Cloud Computing SRG v1r3](https://rmf.org/wp-content/uploads/2018/05/Cloud_Computing_SRG_v1r3.pdf) (a 2017 copy: the current release is on public.cyber.mil) and [AWS and DoD impact levels](https://aws.amazon.com/compliance/dod/)
- [GovCloud VPC differences](https://docs.aws.amazon.com/govcloud-us/latest/UserGuide/govcloud-vpc.html) and [GovCloud EC2 differences](https://docs.aws.amazon.com/govcloud-us/latest/UserGuide/govcloud-ec2.html)
- [EC2 API reference](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/Welcome.html), [RunInstances](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_RunInstances.html) and [VM Import permissions](https://docs.aws.amazon.com/vm-import/latest/userguide/required-permissions.html)
- [AWS regions and zones](https://aws.amazon.com/about-aws/global-infrastructure/regions_az/) and [AWS subnets](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html)
- [AWS route tables](https://docs.aws.amazon.com/vpc/latest/userguide/RouteTables.html), [route priority](https://docs.aws.amazon.com/vpc/latest/userguide/route-tables-priority.html) and [replacing the local route's target](https://docs.aws.amazon.com/vpc/latest/userguide/replace-local-route-target.html)
- [AWS security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html) and [VPC peering basics](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html)
- [Cloud Computing Mission Owner Network SRG V1R2](https://cyber.trackr.live/stig/Cloud_Computing_Mission_Owner_Network_Security_Requirements_Guide/1/2) (a mirror of DISA's STIG) and [AWS prescriptive guidance for the VDSS](https://docs.aws.amazon.com/prescriptive-guidance/latest/secure-architecture-dod/virtual-data-center-security-stack.html)
- [AWS logical separation whitepaper](https://docs.aws.amazon.com/es_es/whitepapers/latest/logical-separation/case-study.html) (marked historical)
- [Azure IL6](https://learn.microsoft.com/en-us/azure/compliance/offerings/offering-dod-il6) and [Google Distributed Cloud air-gapped at IL6](https://cloud.google.com/blog/topics/public-sector/google-distributed-cloud-gdc-gdc-air-gapped-appliance-achieve-dod-impact-level-6-il6-authorization)

**Identity and access (decision 21, read on 15 and 16 Nov 2026)**

- Kubernetes: [authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), [RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) and the source of its [bootstrap policy](https://raw.githubusercontent.com/kubernetes/kubernetes/master/plugin/pkg/auth/authorizer/rbac/bootstrappolicy/policy.go) and of its [OIDC authenticator](https://raw.githubusercontent.com/kubernetes/kubernetes/master/staging/src/k8s.io/apiserver/plugin/pkg/authenticator/token/oidc/oidc.go)
- Kubernetes: [ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/), [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/), [resource quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/), [limit ranges](https://kubernetes.io/docs/concepts/policy/limit-range/), [network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) and [multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/)
- [k9s: RBAC](https://k9scli.io/topics/rbac/) and the source of its [client](https://raw.githubusercontent.com/derailed/k9s/master/internal/client/client.go)
- kubelogin: its [README](https://raw.githubusercontent.com/int128/kubelogin/master/README.md), its [usage page](https://raw.githubusercontent.com/int128/kubelogin/master/docs/usage.md) and its [licence](https://raw.githubusercontent.com/int128/kubelogin/master/LICENSE)
- Keycloak: [sizing](https://www.keycloak.org/high-availability/multi-cluster/concepts-memory-and-cpu-sizing), [FIPS](https://www.keycloak.org/server/fips), [mutual TLS](https://www.keycloak.org/server/mutual-tls), [import and export](https://www.keycloak.org/server/importExport), the [operator](https://www.keycloak.org/operator/installation), the [admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html) and the [releases](https://github.com/keycloak/keycloak/releases)
- Keycloak's source: its [X.509 page](https://raw.githubusercontent.com/keycloak/keycloak/main/docs/documentation/server_admin/topics/authentication/x509.adoc), its [group mapper](https://raw.githubusercontent.com/keycloak/keycloak/main/services/src/main/java/org/keycloak/protocol/oidc/mappers/GroupMembershipMapper.java) and its [licence](https://raw.githubusercontent.com/keycloak/keycloak/main/LICENSE.txt)
- [Dex: local connector](https://dexidp.io/docs/connectors/local/)
- [Gitea: authentication](https://docs.gitea.com/usage/authentication)
- GitLab: the [group members API](https://docs.gitlab.com/api/group_members/), [SAML group sync](https://docs.gitlab.com/user/group/saml_sso/group_sync/) and [OIDC](https://docs.gitlab.com/administration/auth/oidc/)
- Grafana: the source of its page on [generic OAuth](https://raw.githubusercontent.com/grafana/grafana/main/docs/sources/setup-grafana/configure-access/configure-authentication/generic-oauth/index.md)
- [VictoriaLogs: security and load balancing](https://docs.victoriametrics.com/victorialogs/security-and-lb/)
- SAM's own `vars/web.env` and `core/webterm/__main__.py`

**Standards and FedRAMP (decision 22)**

- Every address that decision 22 rests on, with the title its page gave and the day it was opened, is under "Sources" on [Standards and FedRAMP](../STANDARDS.md). The list is made from `docs/data/links.json`, which a test keeps free of links that nobody opened.

**Throwaway clusters and test machines (decision 24), read on 16 Nov 2026**

- vCluster: its [repository](https://github.com/loft-sh/vcluster), its [releases page](https://github.com/loft-sh/vcluster/releases) and the [latest release as GitHub's API gives it](https://api.github.com/repos/loft-sh/vcluster/releases/latest); the pages on [open source, Free and paid](https://vcluster.com/docs/vcluster/introduction/oss-vs-free), [design principles](https://vcluster.com/docs/vcluster/introduction/design-principles), [RBAC settings](https://vcluster.com/docs/vcluster/next/configure/vcluster-yaml/rbac), [private nodes](https://vcluster.com/docs/vcluster/configure/vcluster-yaml/private-nodes) and the [air-gapped install](https://vcluster.com/docs/vcluster/deploy/control-plane/container/security/air-gapped)
- [KubeVirt: installation](https://kubevirt.io/user-guide/cluster_admin/installation/)
- The controls behind the lifetime figures: [AC-2(2) on Tenable](https://tenable.com/audits/references/800-53/AC-2%282%29) (its list of linked audit items has the DoD checks with 72 hours), [CCI-000016 on Tenable](https://tenable.com/audits/references/CCI/CCI-000016), [AC-12 on Tenable](https://tenable.com/audits/references/800-53/AC-12) and [SC-10 on UpGuard](https://www.upguard.com/compliance/nist-sp-800-53/sc/sc-10)

**Administrators, the first start and default accounts (decision 26), read on 17 Nov 2026**

- Keycloak: [bootstrap admin recovery, 26.6](https://www.keycloak.org/26.6/server/bootstrap-admin-recovery), the [release notes of 26.2](https://www.keycloak.org/2025/04/keycloak-2620-released) and [a mirror of the page on password policies](https://ahus1.github.io/keycloak-antora/server-admin/latest/authentication/password-policies), which states no version
- DISA's Application Security and Development STIG, the listing of 2025-09-09, on STIG Viewer: [V-222536](https://www.stigviewer.com/stigs/application_security_and_development/2025-09-09/finding/V-222536) and [V-222409](https://www.stigviewer.com/stigs/application_security_and_development/2025-09-09/finding/V-222409)
- NIST SP 800-53 Rev 5 on Cloudaware's copy: [AC-2(9)](https://ce.prod.cloudaware.com/frameworks/nist-sp-800-53-r5/ac/02/09), [IA-2(5)](https://ce.prod.cloudaware.com/frameworks/nist-sp-800-53-r5/ia/02/05), [CM-3](https://ce.prod.cloudaware.com/frameworks/nist-sp-800-53-r5/cm/03) and [CM-5](https://ce.prod.cloudaware.com/frameworks/nist-sp-800-53-r5/cm/05), with the titles of its enhancements
- Keycloak 26.8.2, in the project's documentation source at that tag, which the site's guides are made from: [first administrator](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/assembly-creating-first-admin.adoc), [password policies](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/authentication/password-policies.adoc), [sign-in flows](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/authentication/flows.adoc), [required actions](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/users/con-required-actions.adoc), [credentials](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/users/ref-user-credentials.adoc), [creating users](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/users/proc-creating-user.adoc), [dedicated realm consoles](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/admin-console-permissions/per-realm.adoc), [master realm roles](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/admin-console-permissions/master-realm.adoc), [fine-grained admin permissions, version 2](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/admin-console-permissions/fine-grain-v2.adoc), [the admin API's audience](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/admin-console-permissions/admin-api-audience.adoc), [mappers](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/clients/con-protocol-mappers.adoc), [client secret rotation](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/clients/oidc/con-secret-rotation.adoc), [service accounts](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/documentation/server_admin/topics/clients/oidc/proc-using-a-service-account.adoc); and its guides on [bootstrapping and recovering an admin account](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/guides/server/bootstrap-admin-recovery.adoc), on the operator's [basic deployment](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/guides/operator/basic-deployment.adoc) and on its [advanced configuration](https://raw.githubusercontent.com/keycloak/keycloak/26.8.2/docs/guides/operator/advanced-configuration.adoc). I also read the file list and the text constants of the password-policy classes in the unpacked 26.8.2 release, and ran nothing from it
- The first start of other apps: Gitea 1.27.3's [example configuration](https://raw.githubusercontent.com/go-gitea/gitea/v1.27.3/custom/conf/app.example.ini) and [command-line page](https://docs.gitea.com/administration/command-line); Grafana's [defaults file on its main branch](https://raw.githubusercontent.com/grafana/grafana/main/conf/defaults.ini); DefectDojo's [first-start command on its master branch](https://raw.githubusercontent.com/DefectDojo/django-DefectDojo/master/dojo/management/commands/complete_initialization.py); CouchDB's [default.ini](https://raw.githubusercontent.com/apache/couchdb/main/rel/overlay/etc/default.ini) and [vm.args](https://raw.githubusercontent.com/apache/couchdb/main/rel/overlay/etc/vm.args) on its main branch and the [container's script for 3.5.1](https://raw.githubusercontent.com/apache/couchdb-docker/main/3.5.1/docker-entrypoint.sh); Garage's [page on the configuration file](https://garagehq.deuxfleurs.fr/documentation/reference-manual/configuration/); step-ca's [page on production](https://smallstep.com/docs/step-ca/certificate-authority-server-production/); and GitLab's [chart page on secrets](https://docs.gitlab.com/charts/installation/secrets/), its [chart page on deployment](https://docs.gitlab.com/charts/installation/deployment/), the [Linux package's page on installing](https://new.docs.gitlab.com/omnibus/installation) and its [permissions page](https://docs.gitlab.com/user/permissions) (19.6)
- Kubernetes: [Using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- Inside the project: SAM's `docs/dev/IDENTITY_MODES.md` and `docs/dev/ACCESS.md`, read again on 17 Nov 2026

**The management cluster and the trial of Keycloak (decisions 26 and 27), 18 Nov 2026**

- Keycloak 26.8.2, which the trial ran: its [release on GitHub](https://github.com/keycloak/keycloak/releases/tag/26.8.2), and [the trial note](KEYCLOAK_TRIAL.md) that records what it did

**Watching the management cluster (decision 28), 18 Nov 2026**

- Wazuh: its [quickstart](https://documentation.wazuh.com/current/quickstart.html), [offline installation](https://documentation.wazuh.com/current/deployment-options/offline-installation.html), [single-node Docker deployment](https://documentation.wazuh.com/current/deployment-options/docker/wazuh-container.html), [Kubernetes configuration](https://documentation.wazuh.com/current/deployment-options/deploying-with-kubernetes/kubernetes-conf.html), [architecture](https://documentation.wazuh.com/current/getting-started/architecture.html), [offline update of vulnerability data](https://documentation.wazuh.com/current/user-manual/capabilities/vulnerability-detection/offline-update.html), [active response](https://documentation.wazuh.com/current/user-manual/capabilities/active-response/index.html) and [its option](https://documentation.wazuh.com/current/user-manual/reference/ossec-conf/active-response.html), [sign-in through Keycloak](https://documentation.wazuh.com/current/user-manual/user-administration/single-sign-on/administrator/keycloak.html), [release notes](https://documentation.wazuh.com/current/release-notes/index.html), [GitHub releases](https://github.com/wazuh/wazuh/releases), the [LICENSE file](https://raw.githubusercontent.com/wazuh/wazuh/master/LICENSE) and the [Kubernetes repository](https://github.com/wazuh/wazuh-kubernetes)
- Istio: the announcements for [1.32](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/), [1.31](https://istio.io/latest/news/releases/1.31.x/announcing-1.31/) and [1.24](https://istio.io/latest/news/releases/1.24.x/announcing-1.24/), the [supported releases](https://istio.io/latest/docs/releases/supported-releases/), the [ambient overview](https://istio.io/latest/docs/ambient/overview/), the [platform prerequisites](https://istio.io/latest/docs/ambient/install/platform-prerequisites/) and [plugging in CA certificates](https://istio.io/latest/docs/tasks/security/cert-management/plugin-ca-cert/)
- The others: [Cilium's mutual authentication](https://docs.cilium.io/en/stable/network/servicemesh/mutual-authentication/mutual-authentication/), [Buoyant on Linkerd's licensing](https://www.buoyant.io/articles/how-linkerd-licensing-actually-works-apache-2-0-edge-releases-and-what-bel-pays-for), [Elastic's licensing FAQ](https://www.elastic.co/pricing/faq/licensing), [Graylog](https://github.com/Graylog2/graylog2-server), [OpenSearch](https://github.com/opensearch-project/OpenSearch) and [Security Onion's hardware page](https://docs.securityonion.net/en/2.4/hardware.html)

**One installer for SAM and JDUB (decision 29), 18 Nov 2026**

- Engines: Red Hat's [Starting with containers](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/building_running_and_managing_containers/assembly_starting-with-containers_building-running-and-managing-containers) for RHEL 9, and the manual page on [rootless Podman](https://man.archlinux.org/man/podman-rootless.7.en), in the copy on the Arch Linux manual site
- Rootless Kubernetes: kind's [Rootless](https://kind.sigs.k8s.io/docs/user/rootless/), Kubernetes' [Running Kubernetes Node Components as a Non-root User](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-in-userns) and its post [Kubernetes v1.37: KubeletInUserNamespace (aka Rootless mode) Graduates to Beta](https://kubernetes.io/blog/2026/09/04/kubernetes-v1-37-rootless-beta/), k3s's [advanced options](https://docs.k3s.io/zh/advanced) in its Chinese-language edition, and RKE2's [quick start](https://docs.rke2.io/install/quickstart)
- I read each page through a tool that returns a summary with quotations, and not the page itself. The body of the Kubernetes task page came back cut off, so I read its description only.

**Keeping the names up (decision 6, amended), and post-quantum cryptography (decision 30), 3 Dec 2026**

- DNS: CoreDNS's [loadbalance](https://coredns.io/plugins/loadbalance) plugin, PowerDNS's [Lua records](https://doc.powerdns.com/authoritative/lua-records/functions.html), and a finding of the BIND 9 STIG of 25 Feb 2026 in the [STIG Viewer](https://www.stigviewer.com/stigs/bind_9x/2026-02-25/finding/V-272403).
- The rules: NSA's [CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF), the Department of War CIO's [Preparing for Migration to Post Quantum Cryptography](https://dodcio.defense.gov/Portals/0/Documents/Library/PreparingForMigrationPQC.pdf) and OMB's [M-26-15](https://www.whitehouse.gov/wp-content/uploads/2026/06/M-26-15-Execution-of-the-Migration-to-Post-Quantum-Cryptography.pdf). The Department's [PQC strategy](https://dodcio.defense.gov/Portals/0/Documents/Library/DoW-PQC-Strategy.pdf) turned up in a search and I did not open it.
- Mesh and servers: Red Hat's [Post-quantum cryptography](https://docs.redhat.com/en/documentation/red_hat_openshift_service_mesh/3.3/html/installing/ossm-pqc-install) page for OpenShift Service Mesh 3.3, the [Go 1.24 release notes](https://go.dev/doc/go1.24), Kubernetes' post [Post-Quantum Cryptography in Kubernetes](https://www.kubernetes.dev/blog/2025/07/18/pqc-in-k8s/) and [Caddy 2.10.0](https://github.com/caddyserver/caddy/releases/tag/v2.10.0).
- Tunnels and shells: libreswan's [changelog](https://download.libreswan.org/CHANGES) (the 5.4 section), [RFC 9370](https://www.rfc-editor.org/rfc/rfc9370) and the [IKEv2 ML-KEM draft](https://www.ietf.org/archive/id/draft-ietf-ipsecme-ikev2-mlkem-07.html), [strongSwan 6.0.0](https://strongswan.org/blog/2024/12/03/strongswan-6.0.0-released.html), which also has ML-KEM and was not chosen because one tool does the job, and OpenSSH's [release notes](https://www.openssh.org/releasenotes.html).
- Secrets: [age](https://github.com/FiloSottile/age), SOPS's [age/keysource.go](https://raw.githubusercontent.com/getsops/sops/v3.13.0/age/keysource.go) and [go.mod](https://raw.githubusercontent.com/getsops/sops/v3.13.0/go.mod) at v3.13.0 and its [release page](https://github.com/getsops/sops/releases/tag/v3.13.0), and OpenBao's [2.7.0 release notes](https://openbao.org/community/release-notes/2-7-0/).
- On the wire: Google's [Advancing our amazing bet on asymmetric cryptography](https://blog.google/chromium/advancing-our-amazing-bet-on-asymmetric/) (Chrome 124 turned a hybrid group on by default, and the rollout found TLS middlebox products that mishandled the larger first message) and TechRadar's [report on it](https://techradar.com/pro/security/google-chromes-new-post-quantum-cryptography-is-causing-some-issues). For SAM: `scripts/lib/web.sh` (`publish_address`), `scripts/sam-wrapper.sh` and `scripts/entrypoint.sh` of the SAM repository, read on 3 Dec 2026.
- I read each page through a tool that returns a summary and not the page itself, except the Go test, which I ran.

**The entry is Istio's gateway (decisions 4, 6 and 28, amended), 4 Dec 2026**

- RKE2's [Networking Services](https://docs.rke2.io/networking/networking_services) page (Traefik is deployed by default from RKE2 1.36, and `ingress-controller: none` turns the ingress controller off), Istio's [Configure waypoint proxies](https://istio.io/latest/docs/ambient/usage/waypoint/) page (ingress traffic does not use a service's waypoint by default, the label `istio.io/ingress-use-waypoint`, and istiod's `ENABLE_INGRESS_WAYPOINT_ROUTING`, default false) and Istio's [repository page](https://github.com/istio/istio) (Apache-2.0).
- I read each page through a tool that returns a summary and not the page itself.

**The tools that scan, check and sign (decision 35), 5 Dec 2026**

- Nuclei [v3.11.1](https://github.com/projectdiscovery/nuclei/releases/tag/v3.11.1) and its [templates](https://github.com/projectdiscovery/nuclei-templates), tag v10.5.4. I ran the program here and read its own help output and the repository's release list. What I wrote about `-duc` and the updater is what I saw it do, not what a page says.
- For `jdub ci pin`: GitHub's `releases/latest` address and its API for the newest tag of a repository, and PyPI's JSON for the versions of a Python tool. I ran both here against the real services, in a scratch copy of the repository.
- The sizes in decision 35 are the sizes the servers reported for the pinned files, asked for here on 5 Dec 2026. I did not read any vendor's page about its checksums or signatures (question 2).
- For the release workflow, 9 Dec 2026: the [release page of `actions/setup-python` v7.1.0](https://github.com/actions/setup-python/releases/tag/v7.1.0) (published 22 Oct 2026) and the commit its tag names, read through GitHub's API here. I did not run the action.
- For decision 36: the [release list of python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases) through GitHub's API (tag 20261208, the asset sizes and the SHA-256 that GitHub gives each asset, the licence of the repository), and the contents of one archive, which I listed and did not run.
