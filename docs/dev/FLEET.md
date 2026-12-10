# The fleet files, their check and the renderer

Two files say what a fleet is. `fleet.yaml` says what the clusters are and what runs in them, and `segments.yaml` says who may talk to whom. `jdub fleet check` reads both and refuses a bad pair before anything is made from it, and `jdub fleet render` writes what every cluster and every machine is given from a pair that passes. This page says what the check and the renderer do, where their numbers come from, how the walls are proved, how to add to them, and what is not built or not tried.

Built on 3 Dec 2026: the check as the first slice of the production design (decisions 2, 20, 27 and 28 of [the design record](EVALUATION.md)), and the renderer as the second. Nothing here makes a cluster. The renderer writes files, and nothing reads them yet: the ops hosts, the tunnels, the module folders and the programs are all still to come.

## What is shown and what is not

Shown, for the check, by `tests/test_fleet.py`, `tests/test_fleet_mistakes.py` and `tests/test_fleet_changes.py`:

- the two samples in `examples/` pass with no error and three notes (a control plane of one, programs not shown to run with no internet, and the hybrid post-quantum setting beside FIPS mode), and make 25 allowed flows, 7 tunnels and 3 pairs of segments with neither;
- 132 planned changes, each a copy of the samples with one change, are each refused with the words that name the mistake, and the changes that are allowed pass; and a cluster with more name servers than the limit is refused;
- seventeen changes of one line (or a few) change what they are meant to and nothing else: turning a program off, pausing it in one cluster, a setting in one cluster, a pool size, the domain, one more page, one more flow, a whole new cluster in eight lines;
- the same two files, cut down to management and one test cluster, pass the same checks with the programs an app meets switched on in the modes of prod.

Shown, for the renderer, by `tests/test_fleet_render.py`, `tests/test_fleet_walls.py` and `tests/test_fleet_parts.py`:

- the samples make 298 files, the same text every time, all plain ASCII, and every YAML and JSON file reads back as the value it was meant to be with JDUB's own reader; where PyYAML (which follows the older YAML rules) is installed, it reads the emitter's awkward cases as the same values;
- the same seventeen one-line changes, rendered, change the files in the table of `test_fleet_parts.py` and no others (turning Tempo off changes five program files; shortening the DNS lifetime changes the 17 DNS files; one more flow changes one tunnel file, six firewall files and five zones), and every key of the two samples outside `modules`, changed to another value that the check accepts, changes at least one file, except the keys that cannot be changed alone, which the test names with the reason (the settings under `modules` are compared with the effective table in the programs test);
- the writer: the manifest is the form `sha256sum -c` reads and is written last; a second render touches nothing; a file changed by hand is found and put back; the files of something taken out are removed; a folder that JDUB did not make, a manifest that is not JDUB's and a link in the way are refused with nothing written;
- the walls, by a model of the firewall (see "How the walls are proved" below), and by the real `nft` parser;
- the zone templates read as zones once the words are filled in, with an NS record and an address for each name server (and, where dnspython is installed, by it), a Corefile lists the zones it should, a Gateway has a listener for each page and port, a certificate exists for each name that ends TLS and lasts as long as `rotation.service-certs-days` says, and a cluster whose Kyverno is off gets a warning and no policy.

Not shown: that any program in the catalogue runs, that two ops hosts can make an IPsec tunnel in FIPS mode, that a Gateway made from these files carries traffic, that a rule file loads and filters on a machine, or that the offline behaviour of the programs marked `untried` is what the notes hope. No packet has crossed any rule that the renderer wrote. The catalogue is my proposal, written from the design: which program provides which capability was not read from the programs.

## Where things are

| Path | What it holds |
| --- | --- |
| `examples/fleet.yaml`, `examples/segments.yaml` | The sample fleet: five clusters (management, DSOP, dev, staging, prod) in one network. `jdub fleet check` and `jdub fleet render` read them when they are given no folder (`JDUB_FLEET_DIR`) |
| `schemas/fleet.schema.json`, `schemas/segments.schema.json` | The shape of each file. A word that must be one of a list of programs, kinds or substrates is not in them: it is checked from the data below, so the lists live in one place |
| `iac/shipped/catalogue/rules.yaml` | The kinds of cluster, the limits with their sources, what each substrate can do, the pod and service ranges of each distribution, the names every cluster's DNS keeps, the tunnel tool, the words that each choice of `crypto.quantum` gives to each tool and the oldest release of each tool that has them, the capabilities that come from another cluster, the walls and the words that name a cloud service |
| `iac/shipped/catalogue/catalogue.yaml` | Every program a fleet may run, one line each: `scope`, `default`, `provides`, `requires`, `uses`, `provides-when`, `settings`, `derived` and `offline` |
| `src/jdub/fleet/` | The check, one module for each stage (see the next section) |
| `src/jdub/fleet/render/` | The renderer: `emit.py` writes YAML and JSON, `model.py` holds what every part reads, one part makes each kind of file (`cluster.py`, `walls.py`, `tunnels.py`, `names.py`, `doors.py`, `programs.py`), `plan.py` puts them together, and `files.py` and `command.py` write the plan into a folder |
| `tests/nftmodel.py` | A small model of nftables that reads exactly the rule forms the renderer writes and works out what a packet would meet; the walls tests are built on it |

## The stages of the check

The check runs in this order, and a stage that finds an error stops the ones after it, because they assume the files are whole.

1. **Size and sections**: a file has at most `limits.file-lines` lines (comments and blank lines count), and each section is in the file it belongs in.
2. **Shape**: words that older YAML readers turn into booleans (`on`, `off`, `yes`, `no`), a cloud service named anywhere but as a `substrate`, each file against its schema, then the catalogue (the program exists, its settings follow its own schema, a line for a cluster names a cluster the fleet has), then cluster names, substrates, the tunnel tool and the DNS upstream.
3. **Pairs**: exactly one cluster of the management kind, each cluster has a segment of the same name and the other way round, and the network is one private range that holds none of the pod or service ranges of the distributions in use.
4. **Openings**: each id is used once, each end is a segment, no opening joins two environments, and no opening reaches a machine by a name that every cluster's DNS keeps for itself (`edge` and `ns1` to `ns8`), except `ops`.
5. **Rules on the facts** (`Facts` in `facts.py` holds what each cluster really runs): where each program may run, what must not be typed into a setting, overlays, the needs of every enabled program, the pages and their gateways (one listener for each port of a gateway, and names that share a port in one cluster must be told apart by name), the front door at the fleet's level, the edge, the pools, the name servers (some machine answers for each zone, and not more than `limits.name-servers`), the posture of the machines, the notes about programs not yet shown to run offline, and the notes about the post-quantum setting (hybrid beside FIPS mode, hybrid at il6, and classical).

A note is not an error. It says something true that a person reviewing a change may not want: a control plane of one, a program that is paused, a program that cannot run without something the cluster lacks (and so runs without it), a public front door, and a response that acts without approval.

## Where a rule comes from

| Rule | Where it comes from | Where it is set |
| --- | --- | --- |
| A file stays under 500 lines | The rule you gave on 3 Dec: separate files, each under 500 lines, a change in one line | `limits.file-lines` |
| Nodes are replaced at least every 14 days | The DoD multi-cluster design, Table 10 | `limits.node-days` |
| Keys live under 2 years (730 days) | NIST SP 800-57 | `limits.key-days` |
| A control plane has 1, 3 or 5 members | etcd needs a majority | `pools.py` |
| Fixed pools (control plane, storage) cannot scale | The design of 3 Dec: only worker pools scale, and only with the autoscaler and a node-group provider | `pools.py` |
| The tunnel between ops hosts needs the machines in FIPS mode | The design of 3 Dec (your answer "fips encryption"): IPsec through libreswan, in FIPS mode | `iac/shipped/catalogue/rules.yaml`, `posture.py` |
| Two environments may never be joined | Decision 2, as amended | `pairs.py` |
| The network's range holds no pod or service range | RKE2 and K3s both give pods 10.42.0.0/16 and services 10.43.0.0/16 by default, and a machine and a pod cannot have the same address. Read from their documentation; not tried | `distributions` in `iac/shipped/catalogue/rules.yaml`, `pairs.py` |
| `edge`, `ops` and `ns1` to `ns8` are never the host of a page | Each zone keeps them for the front door, the ops host and the name servers; the count comes from `limits.name-servers` | `reserved-names` and `limits` in `iac/shipped/catalogue/rules.yaml`, `door.py`, `pairs.py` |
| A zone has name servers, and at most 8 | The names stay up when a machine goes down only if more than one machine answers (decision 6, amended); 8 is mine, a guard, and no source gives it | `dns.answer-on` in `fleet.yaml`, `limits.name-servers`, `servers.py` |
| `crypto.quantum` is `hybrid` or `classical`, and says what it cannot promise | A post-quantum key exchange beside the classical one wherever a tool has it; `classical` for a site without the approval that the Department of War's memo asks for before use. Decision 30 gives the sources | `crypto.quantum` in `fleet.yaml`, `quantum` in `iac/shipped/catalogue/rules.yaml`, `quantum.py` |
| A public front door only at il2, never air-gapped; il6 is air-gapped | The design of 3 Dec (your answer on reaching the sites from inside and outside the cloud). The reading of the DoD cloud rules behind it has not been checked against their text | `door.py` |
| A floating address needs a substrate that can announce one | An EC2 network cannot; `rules.yaml` says which substrates can | `door.py`, `iac/shipped/catalogue/rules.yaml` |
| Sign-in with a card needs the authority's bundle, TLS passed through, and CRL when air-gapped | A card's certificate must reach Keycloak, and an OCSP responder is a thing an air-gapped site lacks | `posture.py` |
| The response to an event acts on its own only as a note | Decision 28: a person approves anything that changes a cluster | `posture.py` |

A limit that comes from a standard is written beside its number in `iac/shipped/catalogue/rules.yaml`, and a test reads that comment, so the number cannot change without its source.

## The renderer

`jdub fleet render` runs the check, and when there is no error writes a folder (by default `JDUB_FLEET_OUT`) with these files. A folder is made for each cluster, and a name below stands for each cluster, role, program or pair.

| File | What it holds |
| --- | --- |
| `clusters/NAME/cluster.yaml` | What the cluster is: its kind, where it runs, its zone, the machines that answer for the zone (`ns1`, `ns2` and so on, each as `ops` or `control-plane`), its front door, how long things live in it, the words that `crypto.quantum` gives to each tool, and what it brings itself |
| `clusters/NAME/nodes.tfvars.json` | The variables of the node groups, with underscores in their names for OpenTofu: the image, FIPS, SELinux, how long a node lives, and each pool with its sizes |
| `clusters/NAME/firewall/ROLE.nft` | The host firewall of each role of machine in the cluster: `ops` and one for each kind of pool |
| `clusters/NAME/dns/Corefile` and `ZONE.zone.tmpl` | The CoreDNS file that every name server of the cluster runs, and the template of the zone of each cluster it serves |
| `clusters/NAME/front-door/gateway.yaml` | The cluster's one Gateway, with a listener for each page and port |
| `clusters/NAME/front-door/routes.yaml` | What each name leads to: the program that answers, the gateway and listeners, and who may reach it |
| `clusters/NAME/front-door/certificates.yaml` | A Certificate for each name that ends TLS at the gateway (none when all pass TLS through) |
| `clusters/NAME/front-door/address-pool.yaml` | The pool of a floating address, where the edge is `metallb` |
| `clusters/NAME/policies/isolate-namespaces.yaml` | The Kyverno rule that gives a namespace that carries the label `jdub.io/network: isolate` a default-deny network policy, a way to the cluster's DNS and a way inside the namespace |
| `clusters/NAME/programs/PROGRAM.yaml` | One file for each program that is enabled or paused in the cluster: its state and its settings, a secret still the reference `{ref: name}` |
| `tunnels/A-B.yaml` | One file for each pair of segments that an opening joins: the tool, the second key exchange that `crypto.quantum` asks for (or none), and each flow it carries with its reason |
| `MANIFEST.sha256` | The hash of every other file, written last |

**How a file is written.** Each part adds its files to one plan in memory, and the writer compares the plan with the folder before it touches anything. The text is the same for the same two files, because nothing in it comes from a clock, a random number or an address on this machine. YAML goes through `emit.py`, which writes the subset that JDUB's reader and the older YAML 1.1 readers read the same way: a word is plain only if no reader could take it for a number, a boolean or a null, and everything else is in double quotes. The writer refuses a folder that holds files and no manifest, a manifest line that is not a hash and a path inside the folder, and a link in the way; each file is written to a name beside it and then moved over it, so nobody reads half a file; the manifest goes last.

**The walls.** Each machine is given the firewall of its role. In its input chain the first rule that matches decides, and the rules come in this order:

1. Packets of a connection that was allowed are accepted, and loopback, and DHCP replies.
2. On a machine that is not an ops host, the pod and service ranges of the cluster's distribution are accepted (they are the machines' own pods).
3. The machines of the same segment are accepted (`members_NAME`).
4. On an ops host, the IPsec ports and ESP from the ops hosts of the partner segments, for each pair that has a tunnel.
5. For each opening that reaches this machine: TCP from the machines of the segment it comes from to the ports it lists. The `to-host` of the opening picks the machines: none named means every machine of the cluster, `ops` the ops host, and any other name the edge workers that answer for the front door.
6. Everything else from another segment is dropped by name, so that no later rule can let it in.
7. A few ICMP types are kept so that path discovery works; on each name server (the kinds of machine in `dns.answer-on`: the ops host, the control-plane nodes, or both), DNS (port 53, UDP and TCP) is open to everything not dropped above, which is the segment itself and the customer's own link; and on a worker, the ports of the front door.

Then the policy is `drop`. The output chain is `accept` by default: a machine can still reach the provider's own services it needs to boot and the customer's link, but it cannot start a connection to another segment that an opening does not list. The ops host also has a forward chain that lets through the same openings, so that traffic that is routed through the two ops hosts meets the same list a second time. The sets that hold the machines (`members_NAME`, `ops_NAME`, `edge_NAME`) are written empty and filled from an inventory by the ops host, which is not built; a rule file loads again without losing them.

Only TCP is opened, and only IPv4: an IPv6 network range is refused. `mode: read-only` on an opening is for the program on the other side and is not a firewall matter, so it appears in the tunnel file and not in the rules.

**How the walls are proved.** `tests/nftmodel.py` reads the rule files the renderer wrote and evaluates a packet against a chain the way nftables does (the first rule that matches decides, then the policy). It reads only the rule forms the renderer writes, and a line it does not know is an error. `tests/test_fleet_walls.py` then works out, from `segments.yaml`, the fleet's gateways and its pages alone and never from the rule files, what every pair of machines and every port should meet, and compares: end to end, and in three views that each stand alone, the receiving machine's input chain, the sending machine's output chain and the forward chains of the two ops hosts. More than five thousand packets are tried over the samples (over a hundred that should get through across segments, and thousands that should not), and the four views hold again for a fleet of six clusters (one with a hyphen in its name) and for the laptop's two. A rule that is taken out, moved or changed in a copy of the files is noticed by at least one view. The real `nft` then reads every file (`nft -c`) and loads one twice to see that the sets keep what was put in them. That runs in a throwaway network namespace and is skipped on a computer that cannot make one.

What this does not prove is that the kernel agrees with the model: no packet has crossed a rule that the renderer wrote.

**The names and the front door.** The zone of a cluster is `NAME.DOMAIN`. Every name server of the cluster answers for it. They are the kinds of machine in `dns.answer-on` (the ops host, the control-plane nodes, or both), so that a cluster with an ops host and a control plane of three has four, called `ns1` to `ns4` in that order, and its names go only when all four do. The zone has an `NS` record and an address for each of them. `ops` is the ops host, `edge` is the address of the front door (the Ready workers for a `dns` edge, the first address of the pool for `metallb`, the address given for `byo`), and each page and each machine that an opening reaches by name is a `CNAME` to `edge`. The zone is a template with words that each name server fills in from its inventory by itself, so that no one of them is the master and any one can answer alone (the serial, the address of the ops host, the address of each name server and the lines for the workers); the header comment does not carry those words, because a plain search and replace would turn it into a broken zone. Each Corefile serves its own zone and the zones of the clusters it may start a flow to, shuffles the order of the addresses it gives (`loadbalance`), and forwards other names to the resolvers of `dns.upstream` or refuses them. A control plane has 1, 3 or 5 members, so a cluster has at most six name servers, and `limits.name-servers` is a guard that the check keeps.

**Why the names stay up, and why not BIND.** What keeps a name up when a machine goes down is not the choice of DNS server. It is several name servers on machines that do not die together, an `edge` answer that lists only the Ready workers (each name server works its list out by itself, and keeps the last list it had when the cluster cannot be reached), a short lifetime (`dns.ttl`) with the order of the addresses shuffled, clients that try the next address, and nothing in front of the workers. CoreDNS does all of that and is already the DNS of the cluster, so BIND is not needed; it has a DISA STIG, so a `named.conf` in place of the `Corefile` stays possible. The record is decision 6 of [the design record](EVALUATION.md), amended on 3 Dec 2026.

**Post-quantum.** `crypto.quantum` is `hybrid` or `classical`. The renderer writes the words that the choice gives to each tool (`quantum` in `iac/shipped/catalogue/rules.yaml`: the TLS group, the second key exchange of IPsec, the key exchange of SSH and the kind of recipient that SOPS seals to) into the `crypto` part of every `cluster.yaml`, and the second key exchange into every tunnel file. Nothing reads them yet. The check adds a note for each of three things that a site may choose and that the setting cannot promise: hybrid beside FIPS mode (a program's FIPS build may not offer the group), hybrid at il6 (CNSA 2.0 asks for ML-KEM-1024 and the tools here have 768), and classical (nothing is set against a future quantum computer, and a program built with Go 1.24 or later may offer the group by itself). The oldest release of each tool that has the words is in `quantum.needs` and in [the guide on post-quantum protection](../POST_QUANTUM.md), and a test keeps the two the same; nothing compares it with a pin, because no program has one yet. The record is decision 30.

Each cluster that exposes something has one Gateway (two would fight for the host ports of a worker), with a listener for each page and port, named `HOST-PORT`. A name that ends in HTTPS is ended at the gateway with a certificate, and a name that is TLS is passed through, so that Keycloak sees the person's card. The certificate has the length of `rotation.service-certs-days` and comes from an issuer named `jdub-ca`.

## How to

- **Add a program.** Add one line to `iac/shipped/catalogue/catalogue.yaml`, in the style of its neighbours. `tests/test_fleet.py` checks that every need of every program is met by some other program and that every scope is a kind of cluster that exists. A program that has no module folder yet will have none until M7.
- **Change a limit.** Edit `limits` in `iac/shipped/catalogue/rules.yaml` with its source in the comment, then change the case in `tests/test_fleet_mistakes.py` that names it.
- **Change what `crypto.quantum` gives a tool.** Edit the word under `quantum.hybrid` and `quantum.classical` in `iac/shipped/catalogue/rules.yaml` (both must name the same tools), then change the same word in `cluster_facts` of `tests/test_fleet_parts.py`, which does not read the rules. To add a tool's release, edit `quantum.needs` and the table in the guide on post-quantum protection.
- **Add a kind of cluster, a substrate or a tunnel tool.** Add it to `kinds`, `substrates` or `encryption` in `iac/shipped/catalogue/rules.yaml`. A kind also needs a profile file in `iac/shipped/defaults/profiles/` (milestone M7). A distribution also needs its pod and service ranges under `distributions`.
- **Add a rule to the check.** Write a function that takes `Facts` in `programs.py`, `door.py`, `pools.py`, `servers.py`, `posture.py` or `quantum.py`, add it to the list in `check.py`, and add a row to `CASES` in `tests/test_fleet_mistakes.py`. A rule with no row is not shown to work.
- **Add a kind of file to the render.** Write a module in `src/jdub/fleet/render/` with a function `add(ctx, plan)` that calls `plan.add(path, text)` for each file, and list it in `plan.py`. Write each YAML file with `emit.dump`. Add its kind to the table in `tests/test_fleet_render.py`, and a test for its content to `tests/test_fleet_parts.py`. A key of the two files that no file shows is found by the test that changes every key.
- **Change what a firewall rule says.** Change `walls.py`, and `tests/nftmodel.py` when the rule is of a new form. The model and the renderer must agree on a form before the tests mean anything, and the oracle in `tests/test_fleet_walls.py` must be changed from the design, not from the new rules.
- **Keep the code small.** Run `python3 scripts/codecheck.py --write` after a change, then `./jdub lint`. No module of the package may name a cloud provider: those words are read from `vars/lint.env`.

## What is not built

- The chart folders in `iac/shipped/charts/`, one for each program with its chart pin and its offline file list. The renderer writes one file for each program with its settings, and nothing reads it.
- The programs themselves. The catalogue has 58 lines and none but the three of the ops host (`ops-registry`, `ops-garage`, `ops-dns`) has been run in this repository.
- The ops host and the control-plane nodes as name servers: each has to fill in the zone templates by itself and run CoreDNS; the ops host also has to keep the inventory sets that the firewall files name (until it does, a machine that loads a file lets in only what the unconditional rules allow), make the IPsec tunnels in FIPS mode from `tunnels/*.yaml`, and route the segments through the ops hosts, so that the forward chains and the tunnels mean something.
- A kernel check of the walls: loading the rules in namespaces and sending packets. Whether an EC2 network honours a next hop inside one subnet is not checked either, and IPsec from host to host is the fallback.
- The addresses of the name servers: the site's own DNS, or the delegation to each zone, lists them, so each must keep its address when its machine is replaced (every 14 days at most). No module does that yet, and how it is done is not decided. Nor does anything yet put the name servers on machines that do not fail together, or work out the `edge` list by itself and keep the last one.
- Anything that reads the post-quantum words: Istio's `ecdhCurves` and `COMPLIANCE_POLICY`, the second key exchange of libreswan, OpenSSH's key exchange, OpenBao's listeners and SOPS's recipients are each the work of a program's own file or module folder. No hybrid handshake has been tried on a node or a cluster, and none of the tools has been run here but Go's standard library (decision 30).
- A front door that works: a `dns` edge needs the gateway to listen on the host network of each worker, because traffic that a host port sends on by address translation does not meet the input chain of the host, and so is not filtered by it; a `metallb` or `byo` edge needs a Service with the address. The Gateway carries an annotation that says which, and the program's own files are to do the rest. The management cluster's Gateway has a terminating listener and a pass-through listener on port 443. The Gateway API lets listeners that are told apart by their names share a port, but I did not read whether it lets these two kinds share one, or whether Istio serves both at once: neither has been tried.
- Names for tenant apps: a page that goes to `tenant-apps` has one name, not a name for each app, so the wildcard of decision 6 is not rendered. When the app bundle (M5) says how an app is named, the zone and the Gateway get a wildcard line.
- Anything that applies an overlay: the check lists them, and the renderer says in a note that none is applied.
- Anything that gives a tenant's namespace its label: the isolation rule only touches namespaces that carry `jdub.io/network: isolate`, so that it cannot cut off a namespace the platform needs, and nothing sets the label yet.
- The issuer `jdub-ca` that the certificates name, and the names of the Services that the routes lead to: both belong to the programs' own files.
- Containers on an ops host: they meet the host's input chain like any other machine, and what they should be allowed has not been decided.
- Other protocols than TCP, and IPv6.
- A setting for the base of the node image (the free image first, RHEL image mode with a subscription): `nodes.image` takes the one word `bootc` and no free base is chosen yet.
- A laptop sample. The tests make the laptop's files from the samples; a shipped copy would be a second sample folder.
- The rendered `cluster.yaml` of each cluster is not yet the `config` kind of `iac/config` (decision 31): the two have different lines. Making the renderer write the configuration of each cluster in that kind, so that one folder holds a real cluster's configuration as it holds a laptop's, is M7.
- A measure of how many clusters fit in 500 lines. It was made once, with a scratch writer that is not in the repository.

## The setting

`JDUB_FLEET_DIR` names the folder `jdub fleet check` and `jdub fleet render` read when they are given none, and `JDUB_FLEET_OUT` the folder `jdub fleet render` writes when it is given none. Both are in [the settings guide](../SETTINGS.md) with the others.
