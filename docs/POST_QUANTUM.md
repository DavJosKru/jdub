# Post-quantum protection

JDUB asks for protection against a future quantum computer on the paths it controls, and SAM's security guide says what SAM does about its own. This page says what JDUB asks for, how each way in stands, how secrets are sealed, what stays classical, and what you decide.

**Designed, not tested.** JDUB writes the setting, and the words each tool needs, into the files of each cluster. Nothing reads those files yet, and no post-quantum handshake has been tried on a machine, a cluster or a network. Nothing here has been assessed by anyone, and this page does not say that a system is quantum safe.

## What you will have at the end

You know what `crypto.quantum` asks for, which of your ways in have a tool that can do it and which do not, how secrets are sealed so that a recording made today cannot be read later, what stays classical, and what to decide before you switch it on.

## The idea

- A quantum computer that does not exist yet could open traffic that someone records today. So the step to move first is the key exchange, where two machines agree on a key. A signature has to be forged while it still counts, so signatures wait for the tools, and the rules that were read put them later.
- JDUB asks for a **hybrid** key exchange: a post-quantum one beside the classical one, so that the traffic stays closed unless both are broken. It adds a post-quantum step and never takes the classical one away.
- Where a tool has no post-quantum key exchange yet, the table below says so. Nothing is hidden behind the word "hybrid".
- SAM ends no TLS itself, so its guide says what to ask of the proxy in front of it, what the programs it carries do on their own and what has not been checked ([Working with SAM](WITH_SAM.md) says where the two meet).

## What you need first

The two files of a fleet, as in [Commands](COMMANDS.md) (`fleet check` and `fleet render`), and an answer to the question about approval under "What you decide".

## Steps

1. Open `fleet.yaml` and find the part that says what it asks for:

   ```yaml
   crypto:
     quantum: hybrid                 # hybrid or classical
   ```

   `hybrid` asks each tool that has one for a post-quantum key exchange beside the classical one. `classical` asks for the classical key exchange alone. The sample says `hybrid`. Write `classical` if your site has not got the approval that its rules ask for before post-quantum technology is tested or used (see below).
2. Run `jdub fleet check`. It adds a note for each of three things that the setting cannot promise: `hybrid` with the machines in FIPS mode, `hybrid` at level il6, and `classical`. Read the notes.
3. Run `jdub fleet render`. In each cluster the file `cluster.yaml` now has a part called `crypto` with the words for each tool (the TLS group, the second key exchange of the tunnels, the key exchange of SSH and the kind of recipient that secrets are sealed to), and each tunnel file says which second key exchange it wants, or none.
4. Seal your secrets to post-quantum recipients, as under "Secrets" below. Nothing in `fleet.yaml` does that for you.

## Where each way in stands

"Asked for" is what `hybrid` means for the tool, and "oldest release" is the oldest one that has the feature, as its own notes say. Every row is in the same state: the files say it today, no program reads them yet, and none of it has run in a cluster.

| Way in or path | Tool | Asked for with `hybrid` | Oldest release |
| --- | --- | --- | --- |
| A person's browser, or a tool, at the front door | Istio | The group X25519MLKEM768 beside the classical ones | Istio 1.27 |
| Between pods | Istio | The post-quantum policy of the mesh | Istio 1.27 |
| A person or a program to the Kubernetes API | Kubernetes, built with Go | The group X25519MLKEM768, which Go offers by default | Go 1.24, Kubernetes 1.33 |
| Between clusters, ops host to ops host | libreswan | ML-KEM-768 as a second key exchange after the classical one (RFC 9370) | libreswan 5.4 with NSS 3.118.1 |
| A person's shell on an ops host | OpenSSH | The key exchange mlkem768x25519-sha256 | OpenSSH 9.9 |
| Secrets in Git | SOPS with age | Hybrid recipients, which start with `age1pq1` | SOPS 3.13.0 with age 1.3.0 |
| Secrets in OpenBao | OpenBao | The group X25519MLKEM768 in the key-exchange preferences of its listeners | OpenBao 2.7 |
| Names | CoreDNS | Nothing: the zones are not secret, and DNSSEC is not used | |

Three things the table cannot say:

- **The other end decides.** A connection is post-quantum only when both ends offer the group. A browser or a tool that does not offer it connects as before, with the classical key exchange.
- **Keycloak.** The sign-in gateway passes TLS through to Keycloak, so Keycloak's own Java decides there. Whether it offers the group was not checked.
- **A program that offers the group by itself.** A program built with Go 1.24 or later offers the hybrid group unless it is told not to. So `classical` is not a promise that none is offered, and each program that does it has to be told, which is the work of the programs' own files.

## Secrets

SOPS keeps each value with AES-256-GCM and keeps the key to the values wrapped once for each recipient. Only the wrapping depends on a public-key scheme, and from SOPS 3.13.0 and age 1.3.0 the wrapping can use age's hybrid recipients: ML-KEM-768 together with X25519. So SOPS is neither changed nor forked, and no other tool is needed. A secret that is kept in Git, or that is put into OpenBao from Git, is protected by the recipients you list.

- Make the keys as age's own page says (age 1.3 makes a post-quantum identity with `age-keygen -pq`; not run here), and put only `age1pq1` recipients in your SOPS settings.
- A secret is only as strong as its weakest recipient. If one classical `age1` recipient is also listed, a break of that key opens the secret. A check that every recipient starts with `age1pq1` is a question left open in the maintainers' notes.
- The cipher that age uses to wrap the key is not a FIPS-approved cipher as far as is known, and JDUB makes no FIPS claim for age or SOPS.
- OpenBao's own storage is AES-256-GCM, and its unseal key is split with Shamir's scheme, which does not rest on a public-key problem. What OpenBao 2.7 does about auto-unseal is not known, and JDUB does not unseal with a cloud service.

## What stays classical

- **Certificates and signatures.** The authority that makes certificates, the signatures on images and bundles, and the node image keep their classical algorithms. OpenBao 2.7 can make ML-DSA certificates, but its notes warn that the OCSP check cannot read them, and no tool that JDUB uses for the others was found to have ML-DSA. The rules that were read ask for the key exchange first and the signatures later.
- **The installer's list of hashes.** It uses SHA-256, and CNSA 2.0 names SHA-384 or SHA-512.
- **Names.** The zones are not secret.

## What you decide

1. **Approval.** The Department of War CIO's memo of 18 Nov 2025 asks for approval from its post-quantum office before any post-quantum technology is tested, evaluated, piloted, bought or used. JDUB cannot see which rules bind your site. If you have not got the approval, write `classical`.
2. **National security systems.** NSA's CNSA 2.0 asks for ML-KEM-1024 and allows a hybrid only where NSA recommends it. The tools here offer ML-KEM-768 (libreswan 5.4 and OpenSSH have no 1024), and JDUB offers no third value, so at il6 the check says that `hybrid` does not meet it.
3. **FIPS mode.** With the machines in FIPS mode, a program's FIPS build may not offer the post-quantum group. Istio's FIPS policy and its post-quantum policy are separate values of one setting, and Red Hat says post-quantum algorithms are not available on its clusters in FIPS mode. JDUB switches neither off in the files, and the check says so. Which wins in a program is for a trial on a cluster to decide.
4. **An inventory.** The memo asks for an inventory of all cryptography, and OMB's M-26-15 for civilian agencies asks for a cryptographic bill of materials. The table above is only a start.

## What has not been tried

- Any of it on a machine, a cluster or a network. The words are written to files, and no program reads them yet.
- A hybrid handshake through your firewalls. The first message of a hybrid handshake is about 1.2 KB bigger than a classical one. Google reported that Chrome's rollout in 2024 found some network products that mishandled it, so the risk is real, and whether the equipment of your site does is not known from here.
- The second key exchange of libreswan is not written as a line for its configuration, because its exact words were not read.
- Go's standard library is the only part that was run: two Go programs on one computer, on 3 Dec 2026, finished a handshake with the group X25519MLKEM768, and a program told not to offer it did not. That shows the group works between two Go programs, and nothing more.

## If it does not work

Connections that stall after you switch to `hybrid` may be a firewall or a proxy that mishandles the larger first message. Write `classical`, render again, and compare. `jdub fleet check` says what it found in words, so run it first. If a note says something you do not understand, the maintainers' notes have the long answer, with what was read and when.

## Sources

Read on 3 Dec 2026. The maintainers' notes give each with what it was used for.

- [CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/0/CSI_CNSA_2.0_FAQ_.PDF), NSA.
- [Preparing for Migration to Post Quantum Cryptography](https://dodcio.defense.gov/Portals/0/Documents/Library/PreparingForMigrationPQC.pdf), Department of War CIO, 18 Nov 2025.
- [M-26-15](https://www.whitehouse.gov/wp-content/uploads/2026/06/M-26-15-Execution-of-the-Migration-to-Post-Quantum-Cryptography.pdf), OMB, June 2026.
- [Post-quantum cryptography in OpenShift Service Mesh 3.3](https://docs.redhat.com/en/documentation/red_hat_openshift_service_mesh/3.3/html/installing/ossm-pqc-install), Red Hat.
- [Go 1.24 release notes](https://go.dev/doc/go1.24), [Post-Quantum Cryptography in Kubernetes](https://www.kubernetes.dev/blog/2025/07/18/pqc-in-k8s/) and [OpenSSH release notes](https://www.openssh.org/releasenotes.html).
- [libreswan's changelog](https://download.libreswan.org/CHANGES) and [RFC 9370](https://www.rfc-editor.org/rfc/rfc9370).
- [Advancing our amazing bet on asymmetric cryptography](https://blog.google/chromium/advancing-our-amazing-bet-on-asymmetric/), Google.
- [age](https://github.com/FiloSottile/age), [SOPS 3.13.0](https://github.com/getsops/sops/releases/tag/v3.13.0) and [OpenBao 2.7.0](https://openbao.org/community/release-notes/2-7-0/).
