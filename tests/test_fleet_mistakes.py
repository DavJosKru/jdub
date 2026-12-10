"""Planned mistakes: each is a copy of the sample files with one change, refused in words that say what to fix."""
import copy
import dataclasses
import re
import unittest

from tests import support
from jdub.fleet import data
from jdub.fleet.check import check

F, S = "fleet", "segments"
COPY = {"id": "copy", "from": "dev", "to": "prod", "ports": [443], "why": "copy data from dev into prod"}
DB = ("set", F, "gateways.db", {"listeners": [{"port": 5432, "protocol": "TCP"}]})
DB_PAGE = {"cluster": "dev", "name": "db", "host": "db", "to": "tenant-apps", "via": "db", "who": "tenants"}
PROMOTE = {"id": "promote", "from": "dsop", "to": "environments", "to-host": "ops", "ports": [443], "why": "push a signed artifact into the intake"}
METALLB = [("set", F, "clusters.prod.substrate", "baremetal"), ("set", F, "edge.prod", {"source": "metallb", "pool": "10.0.255.0/28"})]


def state(module, cluster, value):
    """Make the operation that sets one program to a state in one cluster.

    Inputs:
        module: the program.
        cluster: the cluster.
        value: enabled, paused or disabled.
    Returns:
        The operation, to be applied with apply.
    Calls:
        None.
    """
    return ("state", module, cluster, value)


def step(node, part):
    """Find what one part of a path names inside a mapping or a list.

    A part is a key, an index, id=value (the item of a list whose key id is value) or =value (the item that is value).

    Inputs:
        node: the mapping or the list.
        part: the part of the path.
    Returns:
        The key or the index.
    Calls:
        KeyError
    """
    if not isinstance(node, list):
        return part
    if part.isdigit():
        return int(part)
    key, _, value = part.partition("=")
    for index, item in enumerate(node):
        if (item.get(key) if key else item) == value:
            return index
    raise KeyError(part)


def apply(ops, docs):
    """Make the changes of one case in the two documents.

    The operations are ("set", file, path, value), ("del", file, path), ("add", file, path, value) and ("state", module, cluster, state).

    Inputs:
        ops: the operations, in order.
        docs: the documents by name, fleet and segments; they are changed.
    Returns:
        Nothing.
    Calls:
        step - Find what one part of a path names inside a mapping or a list.
        TypeError
    """
    for op in ops:
        if op[0] == "state":
            entry = docs[F]["modules"].setdefault(op[1], {"default": "disabled"})
            entry.setdefault("clusters", {})[op[2]] = op[3]
            continue
        parts = op[2].split(".")
        node = docs[op[1]]
        for part in parts[:-1]:
            node = node.setdefault(part, {}) if isinstance(node, dict) else node[step(node, part)]
            if not isinstance(node, (dict, list)):
                raise TypeError(op)
        last = step(node, parts[-1])
        if op[0] == "set":
            node[last] = op[3]
        elif op[0] == "del":
            del node[last]
        else:
            node[last].append(op[3])


# each case: what it is, the changes, and words that one finding must hold (None: the files must pass)
CASES = [
    ("the samples as they are", [], None),
    # modules, settings and needs
    ("Istio disabled in prod", [state("istio", "prod", "disabled")], ("needs gateway", "prod has no front door")),
    ("a typo in NeuVector's mode ('monitr')", [("set", F, "modules.neuvector.settings.mode", "monitr")], "'monitr' is not one of"),
    ("prod's pool autoscales, but the autoscaler is disabled in prod", [state("cluster-autoscaler", "prod", "disabled")], "cluster-autoscaler is not enabled"),
    ("a hostname typed into a setting", [("set", F, "modules.velero.settings", {"schedule": "backup.example.test"})], "looks like a hostname"),
    ("an IP address typed into a setting", [("set", F, "modules.velero.settings", {"schedule": "10.20.30.40"})], "looks like a hostname or an address"),
    ("an overlay with no reason", [("set", F, "overlays", [{"name": "patch-loki", "target": "loki"}])], "the key 'reason' is missing"),
    ("an overlay with a one-word reason", [("set", F, "overlays", [{"name": "patch-loki", "target": "loki", "reason": "later"}])], "needs a reason"),
    ("Keycloak enabled in prod", [state("keycloak", "prod", "enabled")], "not meant for a cluster of kind production"),
    ("Chaos Mesh enabled in prod", [state("chaos-mesh", "prod", "enabled")], "not meant for a cluster of kind production"),
    ("a GPU pool while the gpu module is disabled", [("set", F, "pools.dsop.gpus", {"kind": "gpu", "size": 1})], "needs the gpu module"),
    ("an administrator password typed as a value", [("set", F, "modules.defectdojo.settings.adminPassword", "hunter2")], "adminPassword"),
    ("a control plane of two", [("set", F, "pools.prod.control-plane.size", 2)], "1, 3 or 5"),
    ("a storage pool set to autoscale", [("set", F, "pools.prod.storage", {"kind": "storage", "size": 3, "autoscale": True, "min": 3, "max": 6})], "is fixed"),
    ("Harbor disabled while the sample still exposes it", [state("harbor", "dsop", "disabled")], "nothing to reach"),
    ("pgAudit set to log everything (allowed)", [("set", F, "modules.pgaudit.settings", {"log": ["all"]})], None),
    ("pgAudit set to a class that does not exist ('reads')", [("set", F, "modules.pgaudit.settings", {"log": ["reads"]})], "'reads' is not one of"),
    ("Tempo disabled in dev (only optional uses lose it)", [state("tempo", "dev", "disabled")], None),
    ("Loki disabled in dev (Alloy needs it)", [state("loki", "dev", "disabled")], "needs log-store"),
    ("Thanos paused in prod", [state("thanos", "prod", "paused")], None),
    ("a program in a cluster that does not exist", [("set", F, "modules.tempo.clusters.qa", "disabled")], "'qa' is not a cluster of this fleet"),
    # the edge, with nothing from a cloud
    ("an NLB as prod's edge source", [("set", F, "edge.prod", {"source": "nlb"})], "names a cloud service"),
    ("Elastic IPs as dev's edge source", [("set", F, "edge.dev", {"source": "eip"})], "names a cloud service"),
    ("an S3 bucket named as a bring-your-own object store", [("set", F, "clusters.dsop.byo", {"object-store": "s3://acme-backups"})], "names a cloud service"),
    ("DNS pointed at a cloud resolver", [("set", F, "dns.upstream", ["route53-resolver"])], "names a cloud service"),
    ("MetalLB listed under modules", [("set", F, "modules.metallb", {"default": "enabled"})], "not switched here"),
    ("MetalLB as the edge of dev, which runs on EC2", [("set", F, "edge.dev", {"source": "metallb", "pool": "10.0.250.0/28"})], "cannot announce"),
    ("MetalLB with no pool", [("set", F, "clusters.prod.substrate", "baremetal"), ("set", F, "edge.prod", {"source": "metallb"})], "needs a pool"),
    ("MetalLB with a pool outside the network",
     [("set", F, "clusters.prod.substrate", "baremetal"), ("set", F, "edge.prod", {"source": "metallb", "pool": "10.99.0.0/28"})], "is outside the network range"),
    ("two clusters whose MetalLB pools overlap",
     METALLB + [("set", F, "clusters.staging.substrate", "baremetal"), ("set", F, "edge.staging", {"source": "metallb", "pool": "10.0.255.0/29"})], "overlaps the pool of"),
    ("MetalLB on bare metal, with a pool inside the segment (allowed)", METALLB, None),
    ("a bring-your-own edge with no address", [("set", F, "edge.staging", {"source": "byo"})], "needs an address"),
    ("a DNS edge given a pool", [("set", F, "edge.staging", {"source": "dns", "pool": "10.0.251.0/28"})], "takes neither a pool nor an address"),
    # the front door, the nodes, rotation, the card and the response
    ("a public front door at il5", [("set", F, "edge.prod.reach", "public")], "allowed at il2 only"),
    ("a public front door at il2 on an air-gapped fleet", [("set", F, "fleet.level", "il2"), ("set", F, "edge.prod.reach", "public")], "the fleet is air-gapped"),
    ("a public front door at il2 on a fleet that is not air-gapped (allowed, with a note)",
     [("set", F, "fleet.level", "il2"), ("set", F, "fleet.airgap", False), ("set", F, "edge.prod.reach", "public")], None),
    ("an il6 fleet that is not air-gapped", [("set", F, "fleet.level", "il6"), ("set", F, "fleet.airgap", False)], "closed network"),
    ("the nodes' FIPS mode off while encryption is fips", [("set", F, "nodes.fips", False)], "needs the operating system of every ops host"),
    ("nodes replaced every 30 days", [("set", F, "rotation.nodes-days", 30)], "at least every 14 days"),
    ("keys kept for 3 years", [("set", F, "rotation.keys-days", 1095)], "under 2 years"),
    ("node-repave disabled in prod", [state("node-repave", "prod", "disabled")], "replaces nodes"),
    ("sign-in with a card, but Keycloak behind the gateway that ends TLS", [("set", F, "expose.0.via", "apps")], "passes TLS through"),
    ("sign-in with a card, revoked by OCSP, on an air-gapped fleet", [("set", F, "modules.keycloak.settings.revocation", "ocsp")], "uses crl"),
    ("sign-in with a card and no certificate authority bundle", [("del", F, "modules.keycloak.settings.truststore")], "has no truststore"),
    ("sign-in with a card switched off (allowed)", [("set", F, "modules.keycloak.settings", {"x509": "none"})], None),
    ("the SOAR enabled in prod", [state("soar", "prod", "enabled")], "not meant for a cluster of kind production"),
    ("the SOAR set to act on its own (allowed, with a note)", [("set", F, "modules.soar.settings.response", "automatic")], None),
    ("the SOAR enabled while Wazuh's server is disabled", [state("wazuh-server", "mgmt", "disabled")], "soar is enabled and needs siem"),
    ("the web application firewall in a mode that does not exist ('monitor')", [("set", F, "modules.coraza-waf.settings.mode", "monitor")], "'monitor' is not one of"),
    ("the web application firewall set to block (allowed)", [("set", F, "modules.coraza-waf.settings.mode", "block")], None),
    ("prod's mesh in sidecar mode (allowed)", [("set", F, "modules.istio.clusters.prod", {"settings": {"mesh": "sidecar"}})], None),
    ("a typo in the mesh mode ('ambiant')", [("set", F, "modules.istio.settings.mesh", "ambiant")], "'ambiant' is not one of"),
    # what the schema leaves to words, and the shape of the files
    ("a program name one letter off ('istioo')", [("set", F, "modules.istioo", {"default": "enabled"})], "did you mean 'istio'?"),
    ("a cluster named with capitals and an underscore", [("set", F, "clusters.Prod_1", {"profile": "production", "substrate": "ec2"})], "a cluster's name is lowercase letters"),
    ("a substrate that is not brought ('kvm')", [("set", F, "clusters.dev.substrate", "kvm")], "'kvm' is not one of"),
    ("no cluster at all", [("set", F, "clusters", {})], "clusters needs at least one entry"),
    ("a key the file does not know in a cluster", [("set", F, "clusters.dev.colour", "red")], "the key 'colour' is not known"),
    ("a pool size written in words", [("set", F, "pools.prod.workers.size", "four")], "is not of type integer"),
    ("a port that is no port", [("set", S, "openings.0.ports", [70000])], "70000"),
    ("an unknown section in a file", [("set", F, "oops", {})], "unknown section 'oops'"),
    ("DNS upstream given as a word that is not none", [("set", F, "dns.upstream", "internet")], "is not an address: write none"),
    ("DNS upstream given as a host name", [("set", F, "dns.upstream", ["resolver.example.test"])], "is not an address: write the address of a resolver you run"),
    ("DNS upstream given as an empty list", [("set", F, "dns.upstream", [])], "is an empty list"),
    ("DNS upstream given as the address of a resolver the site runs (allowed)", [("set", F, "dns.upstream", ["10.0.0.2"])], None),
    ("name servers listed as none", [("set", F, "dns.answer-on", [])], "needs at least 1 items"),
    ("a kind of machine that is not a name server ('worker')", [("set", F, "dns.answer-on", ["worker"])], "'worker' is not one of"),
    ("a kind of name server listed twice", [("set", F, "dns.answer-on", ["ops", "ops"])], "the items must all be different"),
    ("name servers on the control plane only, and no pools listed for dev", [("set", F, "dns.answer-on", ["control-plane"]), ("del", F, "pools.dev")], "no machine answers for its zone"),
    ("name servers on the ops host only (allowed, with a note)", [("set", F, "dns.answer-on", ["ops"])], None),
    ("the section dns.answer-on left out", [("del", F, "dns.answer-on")], "the key 'answer-on' is missing"),
    ("post-quantum protection written as 'off'", [("set", F, "crypto.quantum", "off")], "older YAML readers"),
    ("post-quantum protection that is not one of the two ('maybe')", [("set", F, "crypto.quantum", "maybe")], "'maybe' is not one of"),
    ("the section crypto left out", [("del", F, "crypto")], "the key 'crypto' is missing"),
    ("post-quantum protection classical (allowed, with a note)", [("set", F, "crypto.quantum", "classical")], None),
    # the clusters and the segments
    ("two clusters of the management kind", [("set", F, "clusters.dev.profile", "management")], "exactly one cluster must have the management profile, found 2"),
    ("no cluster of the management kind", [("set", F, "clusters.mgmt.profile", "dsop")], "exactly one cluster must have the management profile, found 0"),
    ("a cluster whose profile is not defined", [("set", F, "clusters.dev.profile", "B2")], "profile 'B2' is not defined under profiles"),
    ("a profile that is not one of the five kinds", [("set", F, "profiles.E", {"distribution": "rke2"}), ("set", F, "clusters.dev.profile", "E")], "is not one of the five kinds"),
    ("an opening from a segment to itself", [("add", S, "openings", dict(COPY, **{"from": "dev", "to": "dev"}))], "an opening must join two different segments"),
    # pools
    ("a pool of 20 machines where the most is 12", [("set", F, "pools.prod.workers.size", 20)], "is outside min 4 and max 12"),
    ("autoscaling with no node group provider in prod", [state("node-group-provider", "prod", "disabled")], "nothing in prod provides node-scaler"),
    ("a pool for a cluster that does not exist", [("set", F, "pools.lab", {"control-plane": {"kind": "control-plane", "size": 1}})], "pools.lab: cluster is not defined"),
    ("a cluster with no control plane", [("del", F, "pools.prod.control-plane")], "a cluster needs a control-plane pool"),
    # the front door
    ("a page of a cluster that does not exist", [("set", F, "expose.1.cluster", "lab")], "cluster 'lab' is not defined"),
    ("a page through a gateway that is not defined", [("set", F, "expose.1.via", "backdoor")], "gateway 'backdoor' is not defined under gateways"),
    ("a page that points at a program that does not exist", [("set", F, "expose.1.to", "gitea2")], "'gitea2' is not a module"),
    ("a cluster with pages and no edge entry", [("del", F, "edge.staging")], "staging has no edge entry"),
    ("a page for nobody in particular ('anyone')", [("set", F, "expose.0.who", "anyone")], "'anyone' is not one of ['everyone', 'maintainers', 'tenants']"),
    ("a page at the host name 'edge', which every cluster's DNS keeps", [("set", F, "expose.8.host", "edge")], "is a name that every cluster's DNS keeps for itself"),
    ("a page at the host name 'ops', which every cluster's DNS keeps", [("set", F, "expose.8.host", "ops")], "is a name that every cluster's DNS keeps for itself"),
    ("a page at the host name 'ns1', which every cluster's DNS keeps for its first name server", [("set", F, "expose.8.host", "ns1")], "is a name that every cluster's DNS keeps for itself"),
    ("a page at the host name 'ns8', the last name that the limit keeps", [("set", F, "expose.8.host", "ns8")], "is a name that every cluster's DNS keeps for itself"),
    ("a page at the host name 'ns' (allowed: the zone keeps ns1 and the ones after it, and not ns)", [("set", F, "expose.8.host", "ns")], None),
    ("a gateway with two listeners on one port", [("set", F, "gateways.apps.listeners", [{"port": 443, "protocol": "HTTPS"}, {"port": 443, "protocol": "TLS"}])],
     "port 443 has more than one listener"),
    ("two pages asking for one TCP port", [DB, ("add", F, "expose", DB_PAGE), ("add", F, "expose", dict(DB_PAGE, name="db-2", host="db-2"))],
     "a TCP listener has no name to tell them apart"),
    ("one page on a TCP port of its own (allowed)", [DB, ("add", F, "expose", DB_PAGE)], None),
    ("one port asked for as HTTP by one page and as HTTPS by another",
     [("set", F, "gateways.plain", {"listeners": [{"port": 443, "protocol": "HTTP"}]}), ("add", F, "expose", dict(DB_PAGE, name="plain", host="plain", via="plain"))],
     "is asked for as HTTP and as HTTPS"),
    ("two pages on one host name in a cluster",
     [("add", F, "expose", {"cluster": "dsop", "name": "code-2", "host": "code", "to": "gitlab", "via": "apps", "who": "tenants"})], "host 'code' is used twice in dsop"),
    ("an edge entry for a cluster that does not exist", [("set", F, "edge.lab", {"source": "dns"})], "edge.lab: cluster is not defined"),
    ("a floating-address pool that is not an address", [("set", F, "clusters.prod.substrate", "baremetal"), ("set", F, "edge.prod", {"source": "metallb", "pool": "banana"})], "is not an address"),
    ("MetalLB given an address instead of a pool",
     [("set", F, "clusters.prod.substrate", "baremetal"), ("set", F, "edge.prod", {"source": "metallb", "address": "10.0.255.1"})], "takes a pool, not an address"),
    ("a bring-your-own edge with an address inside the network (allowed)", [("set", F, "edge.staging", {"source": "byo", "address": "10.0.4.10"})], None),
    # overlays
    ("an overlay for a program that does not exist", [("set", F, "overlays", [{"name": "patch-x", "target": "nonesuch", "reason": "a patch for a program that is not there"}])], "'nonesuch' is not a module"),
    ("an overlay for a cluster that does not exist", [("set", F, "overlays", [{"name": "patch-x", "target": "loki", "cluster": "lab", "reason": "a patch for a cluster that is not there"}])], "cluster 'lab' is not defined"),
    # the walls
    ("no 'events' opening to management", [("del", S, "openings.id=events")], "no 'events' opening from"),
    ("an opening that reaches the machine 'edge', a name every cluster's DNS keeps", [("set", S, "openings.id=git.to-host", "edge")],
     "to-host 'edge' is a name that every cluster's DNS keeps for itself"),
    ("a network range that holds the pods of the distribution (10.42.0.0/16)", [("set", S, "network.range", "10.42.0.0/16")], "overlaps the pods range of rke2"),
    ("an opening from dev to prod", [("add", S, "openings", COPY)], "environments cannot reach each other"),
    ("an opening from every environment to every environment", [("add", S, "openings", dict(COPY, **{"from": "environments", "to": "environments"}))], "environments cannot reach each other"),
    ("an opening to a segment that does not exist", [("add", S, "openings", dict(COPY, **{"from": "dsop", "to": "lab"}))], "is not a segment"),
    ("an opening with no ports", [("del", S, "openings.0.ports")], "the key 'ports' is missing"),
    ("an opening with no reason", [("del", S, "openings.0.why")], "the key 'why' is missing"),
    ("an opening id used twice", [("add", S, "openings", PROMOTE)], "used twice"),
    ("the default changed from deny to allow", [("set", S, "default", "allow")], "must be 'deny', and it is 'allow'"),
    ("encryption set to none", [("set", S, "encryption", "none")], "'none' is not one of fips"),
    ("encryption set to the other tool, WireGuard (not brought)", [("set", S, "encryption", "standard")], "'standard' is not one of fips"),
    ("a segment given an address range of its own (the old layout)",
     [("set", S, "segments", {n: {"cidr": f"10.{i + 1}0.0.0/16"} for i, n in enumerate(["dsop", "dev", "staging", "prod", "mgmt"])})], "an address range of its own"),
    ("a network range that the internet routes", [("set", S, "network.range", "8.8.8.0/24")], "is not a private range"),
    ("a network range too small for the pools", [("set", S, "network.range", "10.0.0.0/27")], "holds 30 machines"),
    ("a network range that is not an address range", [("set", S, "network.range", "10.0.0.0/33")], "is not an address range"),
    ("a cluster with no segment", [("del", S, "segments.=prod")], "has no segment of the same name"),
    ("a segment with no cluster", [("add", S, "segments", "lab")], "has no cluster of the same name"),
    ("the host firewall switched off from fleet.yaml", [("set", F, "modules.host-firewall", {"default": "disabled"})], "modules.host-firewall is not a module"),
    # the two files
    ("the openings written in fleet.yaml", [("set", F, "openings", [PROMOTE])], "belongs in segments.yaml"),
    ("a modules section written in segments.yaml", [("set", S, "modules", {})], "belongs in fleet.yaml"),
    # turning a program off, bringing your own, and adding one the list does not have
    ("Loki in dev switched off and the customer's own log store named under byo (allowed)",
     [state("loki", "dev", "disabled"), ("set", F, "clusters.dev.byo.log-store", "logs.acme.example.test")], None),
    ("the customer's own log store named as a cloud service",
     [state("loki", "dev", "disabled"), ("set", F, "clusters.dev.byo.log-store", "cloudwatch")], "names a cloud service"),
    ("a program the list does not know (a module folder would have to add it)", [("set", F, "modules.my-scanner", {"default": "enabled"})], "is not in the catalogue"),
    # YAML's traps
    ("a state written the old way ('on')", [("set", F, "modules.tempo.default", "on")], "older YAML readers"),
    ("a yes or no written as a word ('off')", [("set", F, "modules.neuvector.settings.scanner", "off")], "older YAML readers"),
    ("a state written as a boolean (true)", [("set", F, "modules.tempo.default", True)], "is not one of ['enabled', 'paused', 'disabled']"),
    ("a name written as 1.10, which YAML reads as the number 1.1", [("set", F, "fleet.name", 1.1)], "is not of type string"),
]


# allowed changes that the files say a word about: what it is, the changes, and words that one note must hold
NOTES = [
    ("the SOAR set to act on its own", [("set", F, "modules.soar.settings.response", "automatic")], "soar may act without approval"),
    ("a public front door at il2 on a fleet that is not air-gapped",
     [("set", F, "fleet.level", "il2"), ("set", F, "fleet.airgap", False), ("set", F, "edge.prod.reach", "public")], "prod: its front door is public"),
    ("Thanos paused in prod", [state("thanos", "prod", "paused")], "prod: thanos is paused"),
    ("Tempo disabled in dev", [state("tempo", "dev", "disabled")], "dev: grafana can use trace-store"),
    ("prod's workers set to autoscale between 4 and 4", [("set", F, "pools.prod.workers", {"kind": "worker", "size": 4, "min": 4, "max": 4, "autoscale": True})], "so it cannot scale"),
    ("no pools listed for dev", [("del", F, "pools.dev")], "dev: no pools are listed"),
    ("a control plane of one in prod", [("set", F, "pools.prod.control-plane.size", 1)], "prod: its control plane has one member"),
    ("name servers on the ops host only", [("set", F, "dns.answer-on", ["ops"])], "prod: one machine answers for its zone"),
    ("the samples: hybrid and FIPS together", [], "crypto.quantum is hybrid and nodes.fips is true"),
    ("hybrid at il6", [("set", F, "fleet.level", "il6")], "crypto.quantum is hybrid at il6"),
    ("post-quantum protection classical", [("set", F, "crypto.quantum", "classical")], "crypto.quantum is classical"),
]


class MistakeTests(unittest.TestCase):
    """Each planned mistake is refused for the planned reason, and each allowed change passes."""

    def setUp(self):
        """Read the rules and the samples.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            support.fleet_samples - Read the two sample files of the fleet as they are.
        """
        self.rules = data.load(support.repo_settings())
        self.fleet, self.seg, self.lines = support.fleet_samples()

    def run_case(self, ops):
        """Check a copy of the samples with the changes of one case made in it.

        Inputs:
            ops: the changes.
        Returns:
            What the check made of the copy: its errors and its notes.
        Calls:
            copy.deepcopy
            apply - Make the changes of one case in the two documents.
            check - Check fleet.yaml and segments.yaml, each alone and then against each other.
        """
        docs = {F: copy.deepcopy(self.fleet), S: copy.deepcopy(self.seg)}
        apply(ops, docs)
        return check(self.rules, docs[F], docs[S], self.lines)

    def test_each_planned_mistake_is_refused_for_its_own_reason(self):
        """A mistake is refused with the words that name it, and an allowed change gives no error at all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.run_case - Check a copy of the samples with the changes of one case made in it.
            self.assertEqual
            self.assertTrue
        """
        for label, ops, want in CASES:
            with self.subTest(label):
                result = self.run_case(ops)
                words = () if want is None else (want,) if isinstance(want, str) else want
                if not words:
                    self.assertEqual(result.errors, [], label)
                for word in words:
                    self.assertTrue([e for e in result.errors if word in e], f"{label}: wanted {word!r} in {result.errors}")

    def test_an_allowed_change_with_something_to_say_says_it_in_a_note(self):
        """The change passes with no error, and one note says the word that a person should hear.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.run_case - Check a copy of the samples with the changes of one case made in it.
            self.assertEqual
            self.assertTrue
        """
        for label, ops, word in NOTES:
            with self.subTest(label):
                result = self.run_case(ops)
                self.assertEqual(result.errors, [], label)
                self.assertTrue([n for n in result.notes if word in n], f"{label}: wanted {word!r} in {result.notes}")

    def test_more_name_servers_than_the_limit_are_refused(self):
        """A cluster with more name servers than the limit is refused with its count and the limit.

        The samples stay under the limit, so the test lowers it to 3, where the four clusters of four name servers are over it and dev's two are not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            dataclasses.replace
            re.match - matches a pattern at the start of text
            check - Check fleet.yaml and segments.yaml, each alone and then against each other.
            self.assertEqual
        """
        rules = dataclasses.replace(self.rules, limits={**self.rules.limits, "name-servers": 3})
        found = [re.match(r"fleet.yaml: (\S+) would have (\d+) name servers, and the limit is 3 ", error) for error in check(rules, self.fleet, self.seg, self.lines).errors]
        self.assertEqual([(m[1], m[2]) for m in found if m], [("mgmt", "4"), ("dsop", "4"), ("staging", "4"), ("prod", "4")])
        self.assertEqual(len([m for m in found if m]), len(found))

    def test_the_table_is_wide_and_each_case_is_its_own(self):
        """The table holds a case for each rule and no case twice.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreater
            self.assertEqual
        """
        labels = [label for label, _, _ in CASES]
        self.assertGreater(len(labels), 100)
        self.assertEqual(len(labels), len(set(labels)))

    def test_a_case_changes_the_samples_and_nothing_else(self):
        """The samples are copied for each case, so one case can never leave a change for the next.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            copy.deepcopy
            self.run_case - Check a copy of the samples with the changes of one case made in it.
            self.assertEqual
            support.fleet_samples - Read the two sample files of the fleet as they are.
        """
        before = copy.deepcopy((self.fleet, self.seg))
        self.run_case([("set", F, "fleet.level", "il6"), ("set", S, "default", "allow")])
        self.assertEqual((self.fleet, self.seg), before)
        self.assertEqual(support.fleet_samples()[:2], before)


if __name__ == "__main__":
    unittest.main()
