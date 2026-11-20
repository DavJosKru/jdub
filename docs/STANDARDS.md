# Standards and FedRAMP

How JDUB relates to FedRAMP, and to the DoD cloud levels that build on it: what the rules say as read on 16 Nov 2026, the 18 families of controls with what JDUB brings and what stays with the operator, and what changes with no internet. One source for the guide page and for the site.

**Designed, not tested.** Nothing on this page has been assessed by anyone, and no part of JDUB has been run against FedRAMP's rules. The rules were read on 16 Nov 2026. The [apps table](APPS.md) is made from the same data.

## The short version

- FedRAMP authorizes a cloud service offering, which its rules define as a specific, packaged cloud computing product or service supplied by a cloud service provider for use by customers. A platform is not authorized by itself; an offering built on it can be. ([FedRAMP 2026: definitions](https://www.fedramp.gov/2026/definitions/))
- The scope page says software that is delivered separately, for installation on an agency's own systems, is entirely outside FedRAMP's scope. A site that runs JDUB on its own machines answers to its own authorizing official. A provider that sells a cloud service built on JDUB to agencies is in scope, and its boundary is every resource likely to handle federal customer data. ([FedRAMP 2026: minimum assessment scope](https://www.fedramp.gov/2026/reference/minimum-assessment-scope/))
- A tool supplies controls and evidence, and most of every control is policy, people and process that no tool sees. JDUB's body of evidence says what each check left behind for a control. It never says that a control is met, and the design record says that no tool can make a system authorized, accredited or compliant. ([The design record](dev/EVALUATION.md))
- Nothing here has been assessed or tried against FedRAMP. Each part is design unless its row says SAM runs it today, and the wording on this page is 'designed, not tested'. ([The design record](dev/EVALUATION.md))
- The rules are moving. Everything below was read from fedramp.gov on 16 Nov 2026, and some dates are FedRAMP's own estimates. ([FedRAMP Consolidated Rules for 2026](https://www.fedramp.gov/2026/))

## What you can hand an assessor

These are the things JDUB is meant to leave behind that an assessor can look at. The state says whether each exists.

| What | State | Where it is |
| --- | --- | --- |
| The design record: every decision, what was checked and what was not. | `today` | the maintainers' notes |
| This page and the apps table, with the data they are made from (JSON), so a tool can read them. | `today` | the guides, and the data folder |
| A bill of materials for every image, in CycloneDX and SPDX, with the licence of every package. | `sam` | the evidence folder of a run |
| The scan reports of every job, the accepted findings with the date each ends, and the coverage figure calculated from the raw results. | `sam` | the evidence folder of a run |
| A map from each NIST control to what the checks left behind for it. It says what ran, and never that a control is met. | `sam` | the evidence folder of a run |
| The signed manifest of the evidence, and a command that checks every hash and that no file was added or removed. | `sam` | the evidence folder of a run |
| The pinned lock files and image digests of a release, and the signatures on the bundles. | `design` | each release |
| The access file's Git history with the approvals, and the reconciler's log of every access change. | `design` | the configuration repository and the ops host |
| The profile file of each cluster, which is its configuration baseline. | `design` | the configuration repository |
| The segments file, and the result of the check that probes every segment from every other. | `design` | the configuration repository and the pipeline |
| Backup schedules, the result of each restore test, and the record of each rollback rehearsal. | `design` | the ops host |

| State | It means |
| --- | --- |
| `today` | It exists now, in the repository. |
| `sam` | SAM's pipeline writes it today; JDUB's own gate (M8) is design. |
| `design` | Design only. |

## The standards this page maps to

| Standard | Version | How JDUB uses it | Read it |
| --- | --- | --- | --- |
| **NIST SP 800-53 Rev 5, and the baselines of SP 800-53B** | catalog 5.2.0 | The controls that every page cites. Each id is checked against NIST's catalog, and the Low, Moderate and High baselines say which controls a level starts with. | [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) |
| **FedRAMP Consolidated Rules for 2026** | the 2026 rules, read on 16 Nov 2026 | What a cloud service provider has to do to be authorized and to stay authorized. The families section says what JDUB brings toward each family of controls and what stays with the operator. | [FedRAMP Consolidated Rules for 2026](https://www.fedramp.gov/2026/); [FedRAMP 2026: full Rev5 control reference](https://www.fedramp.gov/2026/reference/controls/) |
| **DoD Cloud Computing Security Requirements Guide** | version 1 release 2, 30 Jan 2025 | Which FedRAMP level, and which extra requirements, each DoD impact level needs. JDUB holds no provisional authorization at any level. | [DoD Cloud Computing SRG v1r2, on a copy at rmf.org](https://rmf.org/wp-content/uploads/2025/05/DoD-Cloud-Service-Provider-SRG-Jan-2025.pdf) |
| **DoD Enterprise DevSecOps Fundamentals, and the Activities and Tools Guidebook** | 2.5, April 2025 | The activities of the ten phases of the DoD software lifecycle. The apps table names the activity each program supports. | [DoD Enterprise DevSecOps Fundamentals](https://dodcio.defense.gov/Portals/0/Documents/Library/DoD%20Enterprise%20DevSecOps%20Fundamentals%20v2.5.pdf); [DoD Enterprise DevSecOps Activities and Tools Guidebook 2.5](https://dodcio.defense.gov/Portals/0/Documents/Library/DevSecOpsActivitesToolsGuidebook.pdf) |
| **ISO/IEC 27002:2022 (the controls of Annex A of ISO/IEC 27001:2022)** | 2022 | The 93 controls of Annex A, cited by id and title only. ISO's own text is paid and was not read; the list comes from a third-party page. | [ISO/IEC 27002:2022 (catalogue page)](https://www.iso.org/standard/75652.html); [ISO 27001:2022 Annex A control list (third party)](https://ismsdirectory.com/iso-27001-controls) |

## What the rules say now

- The FedRAMP Consolidated Rules for 2026 are the current rules. Their pages cover definitions, dates, responsibilities of each party, and a reference section. ([FedRAMP Consolidated Rules for 2026](https://www.fedramp.gov/2026/))
- A certification has a class, 'increasing from minimal assurance at Class A to significant assurance at Class D'. Rev5 certifications come in classes B, C and D and 20x certifications in classes A, B and C. The definitions page does not say which class matches Low, Moderate or High, and this page does not guess. ([FedRAMP 2026: definitions](https://www.fedramp.gov/2026/definitions/))
- A provider chooses 20x (a newer approach with automation) or Rev5 (for services that run their own infrastructure or support the most mission-critical work). FedRAMP's definitions call Rev5 'a legacy approach based primarily on documented plans' and 20x 'a modern approach based primarily on measured outcomes'. ([FedRAMP 2026: providers](https://www.fedramp.gov/2026/providers/))
- Mandatory adoption of the 2026 rules is 1 Jan 2027, and the end of new Rev5 certifications is 11 Jun 2027. Early adoption was optional from 4 Jul 2026. ([FedRAMP 2026: important dates](https://www.fedramp.gov/2026/timeline/))
- 20x is in Phase 3 (FY26 Q3 to Q4). A Phase 4 pilot for Class D High is estimated for FY27 Q1 to Q2 and the Phase 5 end of new Rev5 certifications for FY27 Q3 to Q4. FedRAMP calls these dates estimates. ([FedRAMP 20x](https://www.fedramp.gov/20x/))
- FedRAMP's control reference lists 1,014 active controls and control enhancements in 20 families, taken from NIST's SP 800-53 Rev 5 catalog 5.2.0 (withdrawn controls left out). That is the whole catalog, not a baseline. ([FedRAMP 2026: full Rev5 control reference](https://www.fedramp.gov/2026/reference/controls/))
- The Key Security Indicators are 46 indicators in 10 themes. Each has an outcome statement and related SP 800-53 mappings. Five of them are optional for classes B and C. ([FedRAMP 2026: key security indicators](https://www.fedramp.gov/2026/reference/key-security-indicators/))
- Vulnerability detection and response sets how often a provider looks and how fast it fixes. Drift-prone resources are checked at least every 14 days, others at least monthly, representative samples at least every 3 days, and machine-based resources of a Rev5 Class C service are verified at least monthly. Known exploited vulnerabilities carry the due dates of CISA's list. ([FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/))
- The vulnerability rules are optional from 4 Jul 2026, apply to an initial or ongoing certification from 7 Dec 2026, and have a grace period that ends 7 Mar 2027. ([FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/))
- An Ongoing Certification Report is made every three months, in a form a person can read, and a quarterly review with agencies is optional for Class A, recommended for B and required for C and D. ([FedRAMP 2026: collaborative continuous monitoring](https://www.fedramp.gov/2026/reference/collaborative-continuous-monitoring/))
- A change to the service is routine (no notice), adaptive (tell FedRAMP within 10 business days after) or transformative (notice 30 business days before the first plans and 10 before the final plans, then 5 after the work is finished and 5 after it is verified, with the documents updated within 30 business days). An emergency change may be made and notified afterwards. Notices are in JSON and in a human-readable form. ([FedRAMP 2026: significant change notification](https://www.fedramp.gov/2026/reference/rev5/c/significant-change-notification/))
- A Class C provider must pass an independent verification and validation assessment by a FedRAMP-recognized assessor every year. Every applicable Rev5 control is covered at least once in three years, and assessors check that what runs is what is documented and that it works at a technical level, not only on paper. ([FedRAMP 2026: independent verification and validation](https://www.fedramp.gov/2026/reference/rev5/c/independent-verification-and-validation/))
- A provider must document its cryptographic modules, including whether each is validated under NIST's module programme. For federal customer data a Class C provider should use modules, or update streams of modules, with an active validation. The page that was read does not name FIPS 140. ([FedRAMP 2026: cryptographic module use](https://www.fedramp.gov/2026/reference/rev5/c/cryptographic-module-use/))
- For Rev5 a Certification Package Overview replaces the base system security plan. It holds metadata, public information and policies, the information resources and flows, third-party resources, cryptographic module documentation, the IVV material and, for Class C, an assessor summary. It is human-readable and has a JSON form against FedRAMP's own schema. The page does not mention OSCAL. ([FedRAMP 2026: certification package overview](https://www.fedramp.gov/2026/reference/rev5/c/certification-package-overview/))
- A provider must keep an email address that receives messages from FedRAMP, and must act on an emergency message within the time the message gives. For Class C the default is by 3:00 p.m. Eastern Time on the second business day. ([FedRAMP 2026: addressing FedRAMP communication](https://www.fedramp.gov/2026/reference/rev5/c/addressing-fedramp-communication/))
- OMB memorandum M-24-15 is dated 25 Jul 2024, rescinds the Federal CIO's 2011 memorandum and responds to the FedRAMP Authorization Act of 2022. Only its introduction and contents could be read. ([OMB memorandum M-24-15](https://fedramp.gov/2026/authority/m-24-15/))
- CISA's Binding Operational Directive 26-04, 'Prioritizing Security Updates Based on Risk', was announced on 10 Jun 2026. It ranks fixes by exposure, known-exploited status, automation of the exploit and the harm after it, and combines BODs 19-02 and 22-01. FedRAMP's vulnerability rules use its known-exploited list for due dates. ([CISA bulletin on BOD 26-04](https://content.govdelivery.com/accounts/USDHSCISA/bulletins/41b445a))

### Baselines

| Baseline | NIST SP 800-53B controls | FedRAMP Rev 5 controls |
| --- | --- | --- |
| Low | 149 | 156 |
| Moderate | 287 | 323 |
| High | 370 | 410 |

NIST's own baselines are in SP 800-53B for Rev 5.2.0, and the counts were made from NIST's OSCAL profiles. FedRAMP's Rev 5 baselines are from FedRAMP's own Rev 5 transition slides (2023), and they are larger than NIST's. No count for a Low Impact SaaS (LI-SaaS) baseline was found on any page that was read, so none is given here. ([FedRAMP Rev 5 transition overview (2023)](https://www.fedramp.gov/assets/resources/documents/Rev-5-Transition-Overview-Presentation.pdf); [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final))

### DoD impact levels

| Level | For | Needs |
| --- | --- | --- |
| **IL2** | Publicly releasable information and non-CUI information that is not public | FedRAMP Moderate |
| **IL4** | Controlled unclassified information (CUI) | FedRAMP Moderate plus the CNSSI 1253 overlays (a combination with High is also allowed) |
| **IL5** | Higher-protection CUI and national security systems | FedRAMP High plus overlays |
| **IL6** | Classified information up to SECRET | FedRAMP High plus the classified overlay |

From the DoD Cloud Computing Security Requirements Guide, version 1 release 2, 30 Jan 2025. The first 100,000 of 327,435 characters were read, on a copy held on rmf.org and not on DISA's own site, so check it against DISA's. In the part that was read, a provisional authorization 'is not directly usable for a separate on-premises instantiation' of an offering (section 4.5), and a DoD-owned offering needs a full ATO, which may be used in place of a provisional authorization (section 4.2). The text on FIPS 140 was not in the part that was read. JDUB holds no provisional authorization at any level. ([DoD Cloud Computing SRG v1r2, on a copy at rmf.org](https://rmf.org/wp-content/uploads/2025/05/DoD-Cloud-Service-Provider-SRG-Jan-2025.pdf))

### Days to fix a vulnerability

How many days FedRAMP's 2026 vulnerability rules allow to fix a vulnerability, by its Potential Agency Impact rating (PAIN) and by whether it is likely exploitable (LEV) and internet-reachable (IRV), as the table reads on 16 Nov 2026.

| Potential Agency Impact | Likely exploitable and internet-reachable | Likely exploitable, not internet-reachable | Not likely exploitable |
| --- | --- | --- | --- |
| PAIN-5 | 2 days | 4 days | 16 days |
| PAIN-4 | 4 days | 8 days | 64 days |
| PAIN-3 | 16 days | 32 days | 128 days |
| PAIN-2 | 48 days | 128 days | 192 days |

LEV is a vulnerability that is not fully mitigated and is reachable by a likely threat actor. IRV is a vulnerability in a machine-based resource that might be exploited by a payload sent to it. NIRV and NLEV are their opposites. PAIN is the Potential Agency Impact N-rating, whose levels FedRAMP defines in its agency rules (VER-EVA-EPA), which was not read.

### The key security indicators

| Theme | Indicators | JDUB pieces | Verdict | What it says |
| --- | --- | --- | --- | --- |
| Cybersecurity Education | 1 | - | Stays with you | People's training; nothing technical. |
| Change Management | 4 | Flux, The release gate and the body of evidence, Bundles, the intake and the update path, The regression suite and rollback | JDUB partly provides | Changes are reviewed files, applied by Flux, tested and rolled back in rehearsal; the approvals are people's. |
| Cloud Native Architecture | 8 | RKE2, Traefik, Kyverno, Workspaces and their gateway | JDUB partly provides | Segments, default-deny network policy and images by digest; whether the service meets each indicator is for the provider to show. |
| Identity and Access Management | 6 | Keycloak, The access file and its reconciler, kubelogin | JDUB partly provides | One identity store and one access file (design). Smart-card sign-in is not designed yet. |
| Incident Response | 3 | Falco, VictoriaLogs | JDUB partly provides | Detection and records; the plan and the reporting stay with the provider. |
| Monitoring, Logging and Auditing | 5 | VictoriaMetrics, VictoriaLogs, Fluent Bit, Falco | JDUB partly provides | Metrics, logs and runtime alerts on the site. |
| Policy and Inventory | 5 | Syft, Kyverno, OpenTofu | JDUB partly provides | An inventory from the bills of materials and policy as code; the written policies stay with the provider. |
| Recovery Planning | 4 | Velero, Kopia, Garage, The regression suite and rollback | JDUB partly provides | Backups, restore tests and rehearsed rollbacks; the plan itself stays. |
| Supply Chain Risk | 2 | Syft, Cosign, The release gate and the body of evidence | JDUB partly provides | Bills of materials, signatures and the licence gate. |
| Service Configuration | 8 | Kyverno, OpenSCAP with ComplianceAsCode content, Conftest with Open Policy Agent, kube-linter, Flux | JDUB partly provides | Hardening checks and policy at admission, so a setting that drifts is put back. |

Only the ten themes and the number of indicators in each were read, not the text of the 46 indicators, so JDUB is matched to a theme and not to an indicator. Each indicator has related SP 800-53 mappings that a later pass can match one by one.

## The control families

NIST's three baselines draw on 18 of the 20 families of SP 800-53, and this section takes those 18 one at a time. The other 2 are PM (Program Management) and PT (Personally Identifiable Information Processing and Transparency): no control of theirs is in a baseline, so they are left out. FedRAMP's own baselines are larger than NIST's and their lists were not read, so a family may hold a control that FedRAMP asks for and this page does not name.

The mapping is a start. Together the family lists and the [apps table](APPS.md) name 103 of the 370 controls of NIST's High baseline, which holds the other two. The rest have not been mapped. Each family has one of three verdicts, and each is a reading of the design: nothing has been tried or assessed.

| Verdict | What it says |
| --- | --- |
| **JDUB provides** | JDUB brings the technical mechanism and the evidence for most of the family's technical controls. The policy, plan and people controls still stay with the operator. |
| **JDUB partly provides** | JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor. |
| **Stays with you** | JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in. |

| Family | Verdict | JDUB pieces |
| --- | --- | --- |
| **AC** Access Control | JDUB partly provides | Keycloak, The access file and its reconciler, kubelogin, Kyverno, Workspaces and their gateway, Gitea |
| **AT** Awareness and Training | Stays with you | - |
| **AU** Audit and Accountability | JDUB partly provides | VictoriaLogs, Fluent Bit, VictoriaMetrics, Falco, The access file and its reconciler, RKE2 |
| **CA** Assessment, Authorization, and Monitoring | JDUB partly provides | The release gate and the body of evidence, DefectDojo, VictoriaMetrics, Grafana |
| **CM** Configuration Management | JDUB provides | Flux, OpenTofu, Terragrunt, Helm, Kyverno, The release gate and the body of evidence, Bundles, the intake and the update path, Syft, OpenSCAP with ComplianceAsCode content, RKE2, The regression suite and rollback, The jdub command, CNCF Distribution |
| **CP** Contingency Planning | JDUB partly provides | Velero, Kopia, Garage, CloudNativePG, Longhorn, The regression suite and rollback, CouchDB |
| **IA** Identification and Authentication | JDUB partly provides | Keycloak, kubelogin, step-ca, cert-manager, SOPS |
| **IR** Incident Response | JDUB partly provides | Falco, VictoriaLogs |
| **MA** Maintenance | Stays with you | - |
| **MP** Media Protection | Stays with you | - |
| **PE** Physical and Environmental Protection | Stays with you | - |
| **PL** Planning | Stays with you | - |
| **PS** Personnel Security | JDUB partly provides | The access file and its reconciler |
| **RA** Risk Assessment | JDUB partly provides | Grype, OSV-Scanner, Syft, The release gate and the body of evidence, DefectDojo, ClamAV, OWASP ZAP, Nuclei |
| **SA** System and Services Acquisition | JDUB partly provides | The release gate and the body of evidence, Opengrep, Bandit, Ruff, ShellCheck, hadolint, Gitea, Gitea runner, OWASP ZAP, The regression suite and rollback, SAM, The jdub command |
| **SC** System and Communications Protection | JDUB partly provides | Traefik, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, SOPS, age, RKE2, Workspaces and their gateway, Valkey |
| **SI** System and Information Integrity | JDUB partly provides | Grype, OSV-Scanner, ClamAV, Falco, Cosign, Kyverno, Bundles, the intake and the update path, VictoriaMetrics, The release gate and the body of evidence |
| **SR** Supply Chain Risk Management | JDUB partly provides | Syft, Grype, Cosign, The release gate and the body of evidence, CNCF Distribution, Bundles, the intake and the update path |

### AC: Access Control

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Keycloak, The access file and its reconciler, kubelogin, Kyverno, Workspaces and their gateway, Gitea.
- **What JDUB brings:** One place for people (Keycloak) and one reviewed file that says who gets what in the cluster and in the apps. Role bindings, network policy and a guard policy that stops a customer lifting their own limits. Tokens that end.
- **What stays with you:** Policy and procedures, the system use notice, who may hold an account and when to remove it, and remote access rules for your own sites.
- **What you can hand an assessor:** The access file and its Git history, the reconciler's log, the realm export, and the role bindings and network policies as applied.
- **With no internet:** Sign-in needs Keycloak, which runs in the site's own management cluster, so nothing calls out. If that cluster is down every other cluster keeps its role bindings and gives no new sign-ins; each ops host keeps a break-glass way in.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Kubernetes: RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/); [Keycloak documentation](https://www.keycloak.org/documentation)

**Controls JDUB helps with (8):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| AC-2 | Account Management | Low |
| AC-2(1) | Automated System Account Management | Moderate |
| AC-3 | Access Enforcement | Low |
| AC-4 | Information Flow Enforcement | Moderate |
| AC-5 | Separation of Duties | Moderate |
| AC-6 | Least Privilege | Moderate |
| AC-12 | Session Termination | Moderate |
| AC-17 | Remote Access | Low |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| AC-1 | Policy and Procedures | Low |
| AC-8 | System Use Notification | Low |

NIST's baselines hold 46 controls of this family. This page names 10 of them; the rest are not mapped.

### AT: Awareness and Training

**Stays with you.** JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in.

- **JDUB pieces:** none.
- **What JDUB brings:** The guides and the design record can be used as training material, and nothing else.
- **What stays with you:** The training of people, including role-based training.
- **What you can hand an assessor:** None from JDUB; your own training records.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| AT-1 | Policy and Procedures | Low |
| AT-2 | Literacy Training and Awareness | Low |
| AT-3 | Role-based Training | Low |

NIST's baselines hold 6 controls of this family. This page names 3 of them; the rest are not mapped.

### AU: Audit and Accountability

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** VictoriaLogs, Fluent Bit, VictoriaMetrics, Falco, The access file and its reconciler, RKE2.
- **What JDUB brings:** The logs of every pod and node collected and kept on the site, searchable. The runtime watcher's alerts. The reconciler's log of every access change. The API server's audit log once its policy is set.
- **What stays with you:** Which events to record and for how long, reviewing them, protecting the logs from the people who write them, a failure alert for the logging itself, and the time source. The record names no program for the time source yet.
- **What you can hand an assessor:** The store's settings and retention, sample queries, and the audit policy file.
- **With no internet:** Logs stay on the site. Sending them anywhere is the operator's path, which is the same problem as the quarterly report below.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Kubernetes: auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/); [RKE2 CIS hardening guide](https://docs.rke2.io/security/hardening_guide)

**Controls JDUB helps with (6):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| AU-3 | Content of Audit Records | Low |
| AU-4 | Audit Log Storage Capacity | Low |
| AU-6 | Audit Record Review, Analysis, and Reporting | Low |
| AU-7 | Audit Record Reduction and Report Generation | Moderate |
| AU-11 | Audit Record Retention | Low |
| AU-12 | Audit Record Generation | Low |

**Controls that stay with you (4):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| AU-2 | Event Logging | Low |
| AU-5 | Response to Audit Logging Process Failures | Low |
| AU-8 | Time Stamps | Low |
| AU-9 | Protection of Audit Information | Low |

NIST's baselines hold 25 controls of this family. This page names 10 of them; the rest are not mapped.

### CA: Assessment, Authorization, and Monitoring

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** The release gate and the body of evidence, DefectDojo, VictoriaMetrics, Grafana.
- **What JDUB brings:** Evidence for an assessor to read, with a map from each control to what the checks left behind. A list of every opening between segments, each with its reason. An optional findings server for tracking what was found and what was accepted.
- **What stays with you:** The assessment itself (done by someone independent), the decision to authorize, penetration testing, and the plan of action and milestones as a document.
- **What you can hand an assessor:** The body of evidence, the segments file and its check results, and the findings server's export.
- **With no internet:** Continuous monitoring has duties that need a way out of the site; see below.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [FedRAMP 2026: collaborative continuous monitoring](https://www.fedramp.gov/2026/reference/collaborative-continuous-monitoring/); [FedRAMP 2026: independent verification and validation](https://www.fedramp.gov/2026/reference/rev5/c/independent-verification-and-validation/)

**Controls JDUB helps with (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CA-3 | Information Exchange | Low |
| CA-7 | Continuous Monitoring | Low |

**Controls that stay with you (4):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CA-2 | Control Assessments | Low |
| CA-5 | Plan of Action and Milestones | Low |
| CA-6 | Authorization | Low |
| CA-8 | Penetration Testing | High |

NIST's baselines hold 14 controls of this family. This page names 6 of them; the rest are not mapped.

### CM: Configuration Management

**JDUB provides.** JDUB brings the technical mechanism and the evidence for most of the family's technical controls. The policy, plan and people controls still stay with the operator.

- **JDUB pieces:** Flux, OpenTofu, Terragrunt, Helm, Kyverno, The release gate and the body of evidence, Bundles, the intake and the update path, Syft, OpenSCAP with ComplianceAsCode content, RKE2, The regression suite and rollback, The jdub command, CNCF Distribution.
- **What JDUB brings:** Everything is a file in Git that a reviewed change alters. Flux and OpenTofu apply it and put drift back. Lock files and image digests fix every version. A bill of materials lists every package. Policy refuses what breaks a rule. The licence gate fails an image with a denied licence.
- **What stays with you:** The policy and the configuration management plan, impact analysis by a person, and who approves a change.
- **What you can hand an assessor:** Lock files, digests, the profile files, the bills of materials, the policy files and the Git history.
- **With no internet:** Bundles replace pulling: a new version arrives as a signed file, which suits an air gap and is slower than a pull.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/); [Flux documentation](https://fluxcd.io/flux/); [Kyverno documentation](https://kyverno.io/docs/)

**Controls JDUB helps with (8):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CM-2 | Baseline Configuration | Low |
| CM-3 | Configuration Change Control | Moderate |
| CM-5 | Access Restrictions for Change | Low |
| CM-6 | Configuration Settings | Low |
| CM-7 | Least Functionality | Low |
| CM-8 | System Component Inventory | Low |
| CM-10 | Software Usage Restrictions | Low |
| CM-14 | Signed Components | none of the three |

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CM-1 | Policy and Procedures | Low |
| CM-4 | Impact Analyses | Low |
| CM-9 | Configuration Management Plan | Moderate |

NIST's baselines hold 32 controls of this family. This page names 10 of them; the rest are not mapped.

### CP: Contingency Planning

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Velero, Kopia, Garage, CloudNativePG, Longhorn, The regression suite and rollback, CouchDB.
- **What JDUB brings:** Nightly volume and database backups in two copies, a restore into a scratch namespace to prove each one, a rehearsed rollback, and replicas on different nodes.
- **What stays with you:** The contingency plan and its training, an alternate processing site, and where the second copy physically is.
- **What you can hand an assessor:** Backup schedules, restore-test results and rollback rehearsal records.
- **With no internet:** The second copy has to be carried, or sent through an opening that a person approves.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Velero documentation](https://velero.io/docs/)

**Controls JDUB helps with (4):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CP-4 | Contingency Plan Testing | Low |
| CP-6 | Alternate Storage Site | Moderate |
| CP-9 | System Backup | Low |
| CP-10 | System Recovery and Reconstitution | Low |

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| CP-2 | Contingency Plan | Low |
| CP-3 | Contingency Training | Low |
| CP-7 | Alternate Processing Site | Moderate |

NIST's baselines hold 35 controls of this family. This page names 7 of them; the rest are not mapped.

### IA: Identification and Authentication

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Keycloak, kubelogin, step-ca, cert-manager, SOPS.
- **What JDUB brings:** Sign-in through Keycloak with a password policy and a second factor set in its realm template (design), short-lived tokens, certificates from JDUB's own authority and secrets kept out of plain text in Git.
- **What stays with you:** Identity proofing, how credentials are issued to people, and anyone outside the organisation who signs in. Smart-card sign-in with DoD certificates is not designed yet and waits for your PKI office. Keycloak's FIPS mode needs jars you supply.
- **What you can hand an assessor:** The realm export, the password and second-factor settings, and the certificate chain.
- **With no internet:** No external identity provider is reached. All sign-in is on the site.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Keycloak FIPS 140-2 support](https://www.keycloak.org/server/fips); [Keycloak documentation](https://www.keycloak.org/documentation)

**Controls JDUB helps with (8):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| IA-2 | Identification and Authentication (Organizational Users) | Low |
| IA-2(1) | Multi-factor Authentication to Privileged Accounts | Low |
| IA-2(2) | Multi-factor Authentication to Non-privileged Accounts | Low |
| IA-4 | Identifier Management | Low |
| IA-5 | Authenticator Management | Low |
| IA-5(1) | Password-based Authentication | Low |
| IA-5(2) | Public Key-based Authentication | Moderate |
| IA-5(7) | No Embedded Unencrypted Static Authenticators | none of the three |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| IA-8 | Identification and Authentication (Non-organizational Users) | Low |
| IA-12 | Identity Proofing | Moderate |

NIST's baselines hold 26 controls of this family. This page names 9 of them; the rest are not mapped.

### IR: Incident Response

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Falco, VictoriaLogs.
- **What JDUB brings:** Detection and records: runtime alerts, logs and metrics kept on the site. That is the detection and analysis part of incident handling, not the whole of it.
- **What stays with you:** The plan, the team, reporting to the agency and to FedRAMP, and exercises. FedRAMP also expects a provider to keep an inbox for its messages and to act on an emergency one by the time it gives.
- **What you can hand an assessor:** Alert rules, runtime rules and the log store's settings.
- **With no internet:** A message from FedRAMP has to reach someone on the site, which needs a connected path or a courier.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [FedRAMP 2026: addressing FedRAMP communication](https://www.fedramp.gov/2026/reference/rev5/c/addressing-fedramp-communication/)

**Controls JDUB helps with (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| IR-4 | Incident Handling | Low |
| IR-5 | Incident Monitoring | Low |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| IR-6 | Incident Reporting | Low |
| IR-8 | Incident Response Plan | Low |

NIST's baselines hold 18 controls of this family. This page names 4 of them; the rest are not mapped.

### MA: Maintenance

**Stays with you.** JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in.

- **JDUB pieces:** none.
- **What JDUB brings:** Nothing technical. The break-glass way into each ops host is logged, which helps a maintenance record and is not a maintenance control.
- **What stays with you:** Who maintains the hardware and with what tools, and any remote maintenance by a vendor.
- **What you can hand an assessor:** None from JDUB.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| MA-2 | Controlled Maintenance | Low |
| MA-4 | Nonlocal Maintenance | Low |

NIST's baselines hold 12 controls of this family. This page names 2 of them; the rest are not mapped.

### MP: Media Protection

**Stays with you.** JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in.

- **JDUB pieces:** none.
- **What JDUB brings:** Files that cross the air gap are signed and hashed, so a carried drive can be checked when it arrives. That is not protection of the drive.
- **What stays with you:** Marking, storing, carrying and wiping media.
- **What you can hand an assessor:** The signed manifests of bundles.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

**Controls that stay with you (4):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| MP-2 | Media Access | Low |
| MP-4 | Media Storage | Moderate |
| MP-5 | Media Transport | Moderate |
| MP-6 | Media Sanitization | Low |

NIST's baselines hold 10 controls of this family. This page names 4 of them; the rest are not mapped.

### PE: Physical and Environmental Protection

**Stays with you.** JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in.

- **JDUB pieces:** none.
- **What JDUB brings:** Nothing.
- **What stays with you:** The building, the racks and the power. On a cloud provider these are the provider's, and on your own site they are yours.
- **What you can hand an assessor:** None from JDUB.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| PE-2 | Physical Access Authorizations | Low |
| PE-3 | Physical Access Control | Low |

NIST's baselines hold 25 controls of this family. This page names 2 of them; the rest are not mapped.

### PL: Planning

**Stays with you.** JDUB brings nothing technical for the family. It stays with the operator, the assessor or the place the machines stand in.

- **JDUB pieces:** none.
- **What JDUB brings:** Parts of what a plan needs: the inventory, the data flows between segments and the notes on cryptography. FedRAMP's 2026 rules replace the base system security plan of a Rev5 certification with a Certification Package Overview that asks for these.
- **What stays with you:** Writing the plan or the overview.
- **What you can hand an assessor:** The design record, the apps table and the segments file.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [FedRAMP 2026: certification package overview](https://www.fedramp.gov/2026/reference/rev5/c/certification-package-overview/)

**Controls that stay with you (1):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| PL-2 | System Security and Privacy Plans | Low |

NIST's baselines hold 7 controls of this family. This page names 1 of them; the rest are not mapped.

### PS: Personnel Security

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** The access file and its reconciler.
- **What JDUB brings:** Taking a person's access away at once is one command in the design, and it is recorded as an emergency.
- **What stays with you:** Screening, transfers and everything else about people.
- **What you can hand an assessor:** The reconciler's log of a revoke.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

**Controls JDUB helps with (1):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| PS-4 | Personnel Termination | Low |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| PS-3 | Personnel Screening | Low |
| PS-5 | Personnel Transfer | Low |

NIST's baselines hold 10 controls of this family. This page names 3 of them; the rest are not mapped.

### RA: Risk Assessment

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Grype, OSV-Scanner, Syft, The release gate and the body of evidence, DefectDojo, ClamAV, OWASP ZAP, Nuclei.
- **What JDUB brings:** Scans of every image and dependency before release, a database folder refreshed from the builder, reports kept with the evidence and an exceptions file whose entries end on a date.
- **What stays with you:** The risk assessment, the decision to accept a risk, criticality analysis, and scans of your own machines and network.
- **What you can hand an assessor:** The reports, the exceptions file and the coverage figure.
- **With no internet:** A scan only knows what its database knows, so its age is the age of the folder the builder carried in. FedRAMP asks for detection every 14 days or monthly and ties fixes to CISA's known-exploited list; the design has no feed for that list yet.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/); [Anchore Open Source (Syft and Grype)](https://oss.anchore.com/docs/)

**Controls JDUB helps with (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| RA-5 | Vulnerability Monitoring and Scanning | Low |
| RA-5(2) | Update Vulnerabilities to Be Scanned | Low |

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| RA-3 | Risk Assessment | Low |
| RA-7 | Risk Response | Low |
| RA-9 | Criticality Analysis | Moderate |

NIST's baselines hold 11 controls of this family. This page names 5 of them; the rest are not mapped.

### SA: System and Services Acquisition

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** The release gate and the body of evidence, Opengrep, Bandit, Ruff, ShellCheck, hadolint, Gitea, Gitea runner, OWASP ZAP, The regression suite and rollback, SAM, The jdub command.
- **What JDUB brings:** Static and dynamic checks and tests on every change and before release, the same ones in the developer's IDE, and a record of who changed what.
- **What stays with you:** Buying, the contracts with outside services, and deciding to stop using a component that is no longer supported.
- **What you can hand an assessor:** Test results, the pipeline definition and run records.
- **With no internet:** The checks run on the site's own runners and need no internet. Their rules and vulnerability data are as new as the last data folder carried in.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [NIST SP 800-218 (SSDF 1.1)](https://csrc.nist.gov/pubs/sp/800/218/final)

**Controls JDUB helps with (5):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SA-10 | Developer Configuration Management | Moderate |
| SA-11 | Developer Testing and Evaluation | Moderate |
| SA-11(1) | Static Code Analysis | none of the three |
| SA-11(8) | Dynamic Code Analysis | none of the three |
| SA-15 | Development Process, Standards, and Tools | Moderate |

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SA-4 | Acquisition Process | Low |
| SA-9 | External System Services | Low |
| SA-22 | Unsupported System Components | Low |

NIST's baselines hold 21 controls of this family. This page names 6 of them; the rest are not mapped.

### SC: System and Communications Protection

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Traefik, CoreDNS, cert-manager, trust-manager, step-ca, Kyverno, SOPS, age, RKE2, Workspaces and their gateway, Valkey.
- **What JDUB brings:** Each cluster in its own segment with deny by default, and every opening listed with its reason. Default-deny network policy in every app namespace. TLS 1.2 and 1.3 only on every route, from JDUB's own two-level authority, with ECDSA P-384 or RSA 3072 keys (the choice of key type is the design's own and has not been checked). Names answered by JDUB's own DNS.
- **What stays with you:** Validated cryptography. JDUB makes no claim of FIPS-validated modules: age and SOPS are not validated, Keycloak's FIPS mode needs jars you supply, and Traefik's TLS is not claimed. Also denial-of-service protection and the encryption of the hosts' own disks, which the record does not design.
- **What you can hand an assessor:** The segments file, the network policies, the certificate chain and the TLS settings.
- **With no internet:** No public authority and no public DNS are reachable, so JDUB runs its own. FedRAMP's rule is to document every cryptographic module and, for federal customer data, to use validated ones where it can. FIPS 140-2 modules go to NIST's Historical list after 21 Sep 2026.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [Kubernetes: network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/); [FedRAMP 2026: cryptographic module use](https://www.fedramp.gov/2026/reference/rev5/c/cryptographic-module-use/); [FedRAMP 2026: Rev5 control guidance](https://www.fedramp.gov/2026/reference/rev5-control-guidance/); [NIST Cryptographic Module Validation Program](https://csrc.nist.gov/projects/cryptographic-module-validation-program); [NIST SP 800-140C (approved security functions)](https://csrc.nist.gov/projects/cryptographic-module-validation-program/sp-800-140-series-supplemental-information/sp800-140c)

**Controls JDUB helps with (8):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SC-4 | Information in Shared System Resources | Moderate |
| SC-7 | Boundary Protection | Low |
| SC-8 | Transmission Confidentiality and Integrity | Moderate |
| SC-12 | Cryptographic Key Establishment and Management | Low |
| SC-17 | Public Key Infrastructure Certificates | Moderate |
| SC-22 | Architecture and Provisioning for Name/Address Resolution Service | Low |
| SC-23 | Session Authenticity | Moderate |
| SC-28 | Protection of Information at Rest | Moderate |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SC-5 | Denial-of-service Protection | Low |
| SC-13 | Cryptographic Protection | Low |

NIST's baselines hold 30 controls of this family. This page names 10 of them; the rest are not mapped.

### SI: System and Information Integrity

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Grype, OSV-Scanner, ClamAV, Falco, Cosign, Kyverno, Bundles, the intake and the update path, VictoriaMetrics, The release gate and the body of evidence.
- **What JDUB brings:** Flaws found before release and fixed through a signed bundle, malware scanning of images, runtime watching, and signatures checked on the way in.
- **What stays with you:** Security alerts and advisories, which need a feed that the design does not have for CISA's known-exploited list, and the handling and retention of information.
- **What you can hand an assessor:** Scan reports, signatures, admission logs and runtime alerts.
- **With no internet:** A fix arrives as a signed bundle, so its speed is the speed of the courier or the link. FedRAMP's fix times run from 2 days to 192 days by rating (see the table).
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/); [Cosign documentation](https://docs.sigstore.dev/cosign/)

**Controls JDUB helps with (4):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SI-2 | Flaw Remediation | Low |
| SI-3 | Malicious Code Protection | Low |
| SI-4 | System Monitoring | Low |
| SI-7 | Software, Firmware, and Information Integrity | Moderate |

**Controls that stay with you (2):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SI-5 | Security Alerts, Advisories, and Directives | Low |
| SI-12 | Information Management and Retention | Low |

NIST's baselines hold 28 controls of this family. This page names 6 of them; the rest are not mapped.

### SR: Supply Chain Risk Management

**JDUB partly provides.** JDUB brings a mechanism and evidence for some of the family's controls. The rest stays with the operator or the assessor.

- **JDUB pieces:** Syft, Grype, Cosign, The release gate and the body of evidence, CNCF Distribution, Bundles, the intake and the update path.
- **What JDUB brings:** Everything that comes in is a signed bundle. Every image is pinned by digest with its source recorded, has a bill of materials and passes the licence gate.
- **What stays with you:** The supply chain risk plan, assessments of suppliers and what is bought from whom.
- **What you can hand an assessor:** The bills of materials, the signatures and the provenance records.
- **With no internet:** Signatures and hashes are checked at the intake with no internet. A supplier's later warning about a component arrives only with the next data folder.
- **Read more:** [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final); [NIST SP 800-218 (SSDF 1.1)](https://csrc.nist.gov/pubs/sp/800/218/final)

**Controls JDUB helps with (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SR-3 | Supply Chain Controls and Processes | Low |
| SR-4 | Provenance | none of the three |
| SR-11 | Component Authenticity | Low |

**Controls that stay with you (3):**

| Control | Title | Lowest NIST baseline |
| --- | --- | --- |
| SR-2 | Supply Chain Risk Management Plan | Low |
| SR-5 | Acquisition Strategies, Tools, and Methods | Low |
| SR-6 | Supplier Assessments and Reviews | Moderate |

NIST's baselines hold 14 controls of this family. This page names 5 of them; the rest are not mapped.

## What changes with no internet

A site with no internet cannot do what FedRAMP's rules assume as a matter of course: fetch fresh scan data, send a report, receive a message. These are the places where that shows.

- **Continuous monitoring.** FedRAMP wants a human-readable Ongoing Certification Report every three months and, for Class C and D, a quarterly review with agencies. JDUB's evidence folders are the input. The report itself has to leave the site by a path your authorizing official approves, or be carried out. ([FedRAMP 2026: collaborative continuous monitoring](https://www.fedramp.gov/2026/reference/collaborative-continuous-monitoring/))
- **Finding vulnerabilities.** The scanners work from database folders that the builder carries in, so a scan is as old as its folder. Detection every 14 days or monthly is only possible if the folder is refreshed that often. ([FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/))
- **Fixing them.** A fix arrives as a signed bundle, so the time to fix is the time to rebuild, scan, sign and carry. FedRAMP's times run from 2 days (the worst rating, likely exploitable and internet-reachable) to 192 days (the mildest). A courier that comes weekly cannot meet 2 days. ([FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/))
- **Known exploited vulnerabilities.** FedRAMP's rules take due dates from CISA's known-exploited list. The design has no feed for it. It would be one more data pack, carried like the others, and its date would be the date of the pack. ([CISA bulletin on BOD 26-04](https://content.govdelivery.com/accounts/USDHSCISA/bulletins/41b445a); [FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/))
- **Changes.** A signed bundle is the change. JDUB can record the class and the date of each change in the evidence. The notice to FedRAMP goes by the provider's own path, and an emergency change may be notified afterwards. ([FedRAMP 2026: significant change notification](https://www.fedramp.gov/2026/reference/rev5/c/significant-change-notification/))
- **Messages from FedRAMP.** The inbox rule needs a mailbox that someone reads. On a site with no link, that is a connected person or a courier, and the site's ledger (decision 17) can carry the message in. ([FedRAMP 2026: addressing FedRAMP communication](https://www.fedramp.gov/2026/reference/rev5/c/addressing-fedramp-communication/))
- **Time.** Evidence is stamped by the ops host's clock. The record gives every ops host a time source and names no program for it yet.

## OSCAL: evaluated, not built

What was read: FedRAMP's 2026 Certification Package Overview is human-readable plus JSON against FedRAMP's own schema, and the page does not mention OSCAL. FedRAMP's control reference vendors NIST's OSCAL catalog (5.2.0), and JDUB's tests read the same catalog through their own extract. JDUB's evidence folder has its own JSON format (boe/1). So no rule that was read asks for OSCAL, and none is built. If an assessor asks for it, the first step is a mapping from the evidence's control map to OSCAL, tried on a copy. ([NIST OSCAL](https://pages.nist.gov/OSCAL/); [FedRAMP 2026: certification package overview](https://www.fedramp.gov/2026/reference/rev5/c/certification-package-overview/); [FedRAMP 2026: full Rev5 control reference](https://www.fedramp.gov/2026/reference/controls/))

## What this page does not say

- The design has no feed for CISA's known-exploited list, which FedRAMP's vulnerability rules use for due dates.
- No claim of FIPS-validated cryptography. age and SOPS are not on NIST's list of approved security functions for module validation, Keycloak's FIPS mode needs jars the operator adds, and Traefik's TLS is not claimed. RKE2's own cryptographic status was not read.
- FedRAMP's inbox, quarterly report and message duties need a path out of an air-gapped site, which the design gives only as a courier or the site's ledger.
- A scan is only as new as its database folder, which bounds how fast FedRAMP's vulnerability timeframes can be met.
- No program is chosen for each ops host's time source.
- Not opened or not read in full: ISO's own text of 27001 and 27002 (paid; the control list comes from a third-party page), the NSA and CISA Kubernetes hardening guide and CISA's own page for BOD 26-04 (neither loaded; only the bulletin was read), OMB M-24-15 beyond its introduction, the text on FIPS 140 in the DoD cloud guide, the per-class control lists on FedRAMP's site, the text of the 46 indicators, and a count for the Low Impact SaaS baseline.
- Nothing here has been assessed by anyone, and no part of JDUB has been run against FedRAMP's rules.

## Sources

Every address was opened on the day shown, and the title is what the page said it was. A page that could not be opened is not listed, and the text that needed it says so.

- [Anchore Open Source (Syft and Grype)](https://oss.anchore.com/docs/): the page said "Welcome | Anchore Open Source". Opened on 16 Nov 2026.
- [CISA bulletin on BOD 26-04](https://content.govdelivery.com/accounts/USDHSCISA/bulletins/41b445a): the page said "CISA Releases Binding Operational Directive 26-04 on Prioritizing Security Updates Based on Risk". Opened on 16 Nov 2026. CISA's own page for the directive did not load; the bulletin did.
- [Cosign documentation](https://docs.sigstore.dev/cosign/): the page said "Cosign - Sigstore". Opened on 16 Nov 2026.
- [DoD Cloud Computing SRG v1r2, on a copy at rmf.org](https://rmf.org/wp-content/uploads/2025/05/DoD-Cloud-Service-Provider-SRG-Jan-2025.pdf): the page said "Cloud Service Provider (CSP) Security Requirements Guide (SRG), Version 1, Release 2, 30 January 2025 (DISA for DOD)". Opened on 16 Nov 2026. A copy held on rmf.org, not DISA's own site. Only the first 100,000 of 327,435 characters were read.
- [DoD Enterprise DevSecOps Activities and Tools Guidebook 2.5](https://dodcio.defense.gov/Portals/0/Documents/Library/DevSecOpsActivitesToolsGuidebook.pdf): the page said "DoD Enterprise DevSecOps Activities & Tools Guidebook (Version 2.5, April 2025)". Opened on 16 Nov 2026.
- [DoD Enterprise DevSecOps Fundamentals](https://dodcio.defense.gov/Portals/0/Documents/Library/DoD%20Enterprise%20DevSecOps%20Fundamentals%20v2.5.pdf): the page said "DoD Enterprise DevSecOps Fundamentals". Opened on 16 Nov 2026.
- [FedRAMP 2026: addressing FedRAMP communication](https://www.fedramp.gov/2026/reference/rev5/c/addressing-fedramp-communication/): the page said "Addressing FedRAMP Communication - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: certification package overview](https://www.fedramp.gov/2026/reference/rev5/c/certification-package-overview/): the page said "Certification Package Overview - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: collaborative continuous monitoring](https://www.fedramp.gov/2026/reference/collaborative-continuous-monitoring/): the page said "Collaborative Continuous Monitoring - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: cryptographic module use](https://www.fedramp.gov/2026/reference/rev5/c/cryptographic-module-use/): the page said "Cryptographic Module Use - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: definitions](https://www.fedramp.gov/2026/definitions/): the page said "FedRAMP Definitions - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: full Rev5 control reference](https://www.fedramp.gov/2026/reference/controls/): the page said "Full Rev5 Control Reference - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: important dates](https://www.fedramp.gov/2026/timeline/): the page said "Important Dates - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: independent verification and validation](https://www.fedramp.gov/2026/reference/rev5/c/independent-verification-and-validation/): the page said "Independent Verification and Validation - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: key security indicators](https://www.fedramp.gov/2026/reference/key-security-indicators/): the page said "Key Security Indicators - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: minimum assessment scope](https://www.fedramp.gov/2026/reference/minimum-assessment-scope/): the page said "Minimum Assessment Scope - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: providers](https://www.fedramp.gov/2026/providers/): the page said "Providers - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: Rev5 control guidance](https://www.fedramp.gov/2026/reference/rev5-control-guidance/): the page said "Rev5 Control Guidance - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: significant change notification](https://www.fedramp.gov/2026/reference/rev5/c/significant-change-notification/): the page said "Significant Change Notification - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 2026: vulnerability detection and response](https://www.fedramp.gov/2026/reference/rev5/c/vulnerability-detection-and-response/): the page said "Vulnerability Detection and Response - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP 20x](https://www.fedramp.gov/20x/): the page said "FedRAMP 20x". Opened on 16 Nov 2026.
- [FedRAMP Consolidated Rules for 2026](https://www.fedramp.gov/2026/): the page said "2026 - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026.
- [FedRAMP Rev 5 transition overview (2023)](https://www.fedramp.gov/assets/resources/documents/Rev-5-Transition-Overview-Presentation.pdf): the page said "Rev. 5 Transition Overview". Opened on 16 Nov 2026. A PDF of slides from 2023.
- [Flux documentation](https://fluxcd.io/flux/): the page said "Flux Documentation | Flux". Opened on 16 Nov 2026.
- [ISO 27001:2022 Annex A control list (third party)](https://ismsdirectory.com/iso-27001-controls): the page said "ISO 27001:2022 Annex A Controls (third-party list)". Opened on 16 Nov 2026. A third party's list. ISO's own text is paid and was not read.
- [ISO/IEC 27002:2022 (catalogue page)](https://www.iso.org/standard/75652.html): the page said "Information security, cybersecurity and privacy protection — Information security controls (ISO/IEC 27002:2022)". Opened on 16 Nov 2026. The catalogue page only; the standard itself is paid.
- [Keycloak documentation](https://www.keycloak.org/documentation): the page said "Documentation - Keycloak". Opened on 16 Nov 2026.
- [Keycloak FIPS 140-2 support](https://www.keycloak.org/server/fips): the page said "FIPS 140-2 support - Keycloak". Opened on 16 Nov 2026.
- [Kubernetes: auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): the page said "Auditing | Kubernetes". Opened on 16 Nov 2026.
- [Kubernetes: network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): the page said "Network Policies | Kubernetes". Opened on 16 Nov 2026.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): the page said "Pod Security Admission | Kubernetes". Opened on 16 Nov 2026.
- [Kubernetes: RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): the page said "Using RBAC Authorization | Kubernetes". Opened on 16 Nov 2026.
- [Kyverno documentation](https://kyverno.io/docs/): the page said "Introduction | Kyverno". Opened on 16 Nov 2026.
- [NIST Cryptographic Module Validation Program](https://csrc.nist.gov/projects/cryptographic-module-validation-program): the page said "Cryptographic Module Validation Program | CSRC". Opened on 16 Nov 2026.
- [NIST OSCAL](https://pages.nist.gov/OSCAL/): the page said "OSCAL - Open Security Controls Assessment Language". Opened on 16 Nov 2026.
- [NIST SP 800-140C (approved security functions)](https://csrc.nist.gov/projects/cryptographic-module-validation-program/sp-800-140-series-supplemental-information/sp800-140c): the page said "SP 800-140C: Approved Security Functions - Cryptographic Module Validation Program | CSRC". Opened on 16 Nov 2026.
- [NIST SP 800-218 (SSDF 1.1)](https://csrc.nist.gov/pubs/sp/800/218/final): the page said "Secure Software Development Framework (SSDF) Version 1.1: Recommendations for Mitigating the Risk of Software Vulnerabilities". Opened on 16 Nov 2026.
- [NIST SP 800-53 Rev 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): the page said "SP 800-53 Rev. 5, Security and Privacy Controls for Information Systems and Organizations | CSRC". Opened on 16 Nov 2026.
- [OMB memorandum M-24-15](https://fedramp.gov/2026/authority/m-24-15/): the page said "OMB Memorandum M-24-15 - FedRAMP Consolidated Rules for 2026". Opened on 16 Nov 2026. Only the introduction and contents could be read.
- [RKE2 CIS hardening guide](https://docs.rke2.io/security/hardening_guide): the page said "CIS Hardening Guide | RKE2". Opened on 16 Nov 2026.
- [Velero documentation](https://velero.io/docs/): the page said "Documentation (velero.io/docs/v1.19)". Opened on 16 Nov 2026.
