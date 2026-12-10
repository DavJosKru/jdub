"""The parts that make the names, the front door, the policies and the files of each cluster: what they write is what the two files say, read back by code of the test's own."""
import fnmatch
import json
import re
import unittest
from collections import Counter
from typing import NamedTuple

from tests import support
from jdub import yamlish
from jdub.fleet import data
from jdub.fleet.check import check
from jdub.fleet.effective import effective
from jdub.fleet.render import plan
from tests.test_fleet_changes import TRIALS, add_staging_2, insert_after
from tests.test_fleet_mistakes import DB, DB_PAGE, F, METALLB, S, apply, state
from tests.test_fleet_render import kind

RULES = data.load(support.repo_settings())
# the names each zone answers besides the ones it keeps for itself: the pages exposed in the cluster and the machines that an opening reaches in it
HOSTS = {"mgmt": ["events", "git", "id", "siem"], "dsop": ["chat", "code", "findings", "images", "inventory"], "dev": ["apps"], "staging": ["apps"], "prod": ["apps"]}
# the zones each cluster's DNS serves: its own, then those of the clusters it may start a flow to, in the order of segments.yaml
SERVED = {"mgmt": ["mgmt"], "dsop": ["dsop", "dev", "staging", "prod", "mgmt"], "dev": ["dev", "mgmt"], "staging": ["staging", "mgmt"], "prod": ["prod", "mgmt"]}
# the machines that answer for each zone: the ops host, then one for each member of the control plane (3 in every pool of the samples but dev's, which has 1)
NAME_SERVERS = {"mgmt": 4, "dsop": 4, "dev": 2, "staging": 4, "prod": 4}
# what each one-line change of the trials changes among the files, counted by the kind of file (a file that is made or removed counts as changed)
REACH = {
    "turn Tempo off in every cluster": {"programs": 5},
    "pause Thanos in prod only": {"programs": 1},
    "put NeuVector in protect mode in prod only": {"programs": 1},
    "keep Loki's logs 90 days instead of 30, where prod does not say otherwise": {"programs": 4},
    "give prod 6 workers instead of 4": {"nodes.tfvars.json": 1},
    "shorten the DNS lifetime from 10 to 5 seconds": {"dns": 17},
    "change the domain": {"cluster.yaml": 5, "dns": 29, "front-door": 15},
    "expose one more page": {"dns": 1, "front-door": 3},
    "open one more flow, prod to management": {"dns": 5, "firewall": 6, "tunnels": 1},
    "move dev to bare metal": {"cluster.yaml": 1, "nodes.tfvars.json": 1},
    "move prod to bare metal and give it a floating address": {"cluster.yaml": 1, "dns": 2, "front-door": 2, "nodes.tfvars.json": 1, "programs": 1},
    "make the network's one range bigger, a /16 to a /15": {"nodes.tfvars.json": 5},
    "put prod's mesh in sidecar mode": {"programs": 1},
    "switch the web application firewall from detect to block in prod only": {"programs": 1},
    "replace the nodes every 7 days instead of 14": {"cluster.yaml": 5, "nodes.tfvars.json": 5},
    "ask for a card at sign-in, but do not require one": {"programs": 1},
    "add a staging cluster, staging-2": {"cluster.yaml": 1, "dns": 5, "firewall": 22, "front-door": 3, "nodes.tfvars.json": 1, "policies": 1, "programs": 44, "tunnels": 2},
}


class Skip(NamedTuple):
    """A key that cannot be changed on its own, and the reason."""

    why: str


def to(new):
    """Make the change that gives a key one other value.

    Inputs:
        new: the value.
    Returns:
        A function from (file, path, old value) to the changes.
    Calls:
        None.
    """
    return lambda which, path, old: [("set", which, path, new)]


def skip(why):
    """Make the answer for a key that cannot be changed on its own.

    Inputs:
        why: the reason.
    Returns:
        A function from (file, path, old value) to a Skip.
    Calls:
        Skip - A key that cannot be changed on its own, and the reason.
    """
    return lambda which, path, old: Skip(why)


def generic(which, path, old):
    """Change a key in the way that suits most keys.

    It flips a yes or no, adds one to a number and adds a letter to a word.

    Inputs:
        which: fleet or segments.
        path: the dotted path of the key.
        old: its value.
    Returns:
        The changes.
    Calls:
        None.
    """
    return [("set", which, path, (not old) if isinstance(old, bool) else old + 1 if isinstance(old, int) else old + "x")]


HEADER = skip("the header of the file: it names the file and its version, and nothing is rendered from it")
ONE = skip("the only value that is brought, so there is no other to try")
# the keys that the generic change does not suit, by "<file>:<path>" with * for a name or an index; the first match wins, and a key that none matches is changed the generic way
CHANGE = [
    ("fleet:schemaVersion", HEADER), ("fleet:kind", HEADER), ("segments:schemaVersion", HEADER), ("segments:kind", HEADER),
    ("fleet:fleet.secrets", ONE), ("fleet:nodes.image", ONE), ("fleet:nodes.selinux", ONE), ("segments:default", ONE), ("segments:encryption", ONE), ("segments:openings.*.mode", ONE),
    ("fleet:nodes.fips", skip("the check refuses false while the tunnels between ops hosts need the operating system in FIPS mode")),
    ("fleet:dns.answer-on.*", lambda which, path, old: [("set", which, "dns.answer-on", ["control-plane"] if old == "ops" else ["ops"])]), ("fleet:crypto.quantum", to("classical")),
    ("fleet:fleet.level", to("il4")), ("fleet:dns.upstream", to(["10.0.0.2"])), ("fleet:rotation.nodes-days", to(7)), ("fleet:profiles.*.distribution", to("k3s")),
    ("fleet:clusters.mgmt.profile", skip("there is one management cluster and one DSOP, each of a kind of its own")), ("fleet:clusters.dsop.profile", skip("see the management cluster")),
    ("fleet:clusters.*.profile", lambda which, path, old: [("set", which, path, {"development": "staging", "staging": "production", "production": "development"}[old])]),
    ("fleet:clusters.*.substrate", to("baremetal")),
    ("fleet:pools.*.*.kind", skip("a pool is of the kind its name says, and the check wants each kind where it is")),
    ("fleet:pools.*.control-plane.size", lambda which, path, old: [("set", which, path, 5 if old == 3 else 3)]),
    ("fleet:pools.*.workers.min", lambda which, path, old: [("set", which, path, old - 1 if old > 1 else old + 1)]),
    ("fleet:edge.*.source", lambda which, path, old: [("set", which, path.rsplit(".", 1)[0], {"source": "byo", "reach": "private", "address": "10.0.9.9"})]),
    ("fleet:edge.*.reach", skip("a public door needs two other keys, il2 and a fleet that is not air-gapped: the edge tests try it")),
    ("fleet:gateways.*.listeners.*.protocol", lambda which, path, old: Skip("Keycloak must see the person's card") if ".signin." in path else [("set", which, path, "TLS")]),
    ("fleet:expose.*.cluster", skip("the host name must be free in the other cluster: the trial 'expose one more page' tries where a page goes")),
    ("fleet:expose.*.to", lambda which, path, old: [("set", which, path, "grafana" if old == "tenant-apps" else "tenant-apps")]),
    ("fleet:expose.*.via", lambda which, path, old: Skip("Keycloak must see the person's card") if old == "signin" else [("set", which, path, {"apps": "tools", "tools": "apps"}[old])]),
    ("fleet:expose.*.who", lambda which, path, old: [("set", which, path, {"everyone": "maintainers", "maintainers": "tenants", "tenants": "everyone"}[old])]),
    ("segments:network.range", to("10.0.0.0/15")),
    ("segments:segments.*", skip("a segment is named for its cluster")),
    ("segments:openings.*.id", lambda which, path, old: Skip("a program's need names this opening") if old in ("sign-in", "events") else generic(which, path, old)),
    ("segments:openings.*.from*", skip("which segments start a flow is what the trial 'open one more flow' tries")),
    ("segments:openings.*.to", skip("see from")),
    ("segments:openings.*.ports.*", lambda which, path, old: [("set", which, path, old + 10)]),
]


def render(ops=(), edits=None):
    """Check and render the samples after some changes.

    Inputs:
        ops: changes in the form of the mistakes table, made in the samples as they are read.
        edits: or changes to the text of the files, as a person would type them, by name (fleet, segments).
    Returns:
        (fleet.yaml, segments.yaml, the plan), as they are after the changes. A change the check refuses stops the test.
    Calls:
        support.fleet_samples - Read the two sample files of the fleet as they are.
        apply - Make the changes of one case in the two documents.
        yamlish.loads
        check - Check fleet.yaml and segments.yaml, each alone and then against each other.
        plan.build - Work out every file of a render from two files that passed the check.
    """
    if edits is None:
        fleet, seg, _ = support.fleet_samples()
        docs = {F: fleet, S: seg}
        apply(ops, docs)
    else:
        texts = {name: (support.REPO / "examples" / f"{name}.yaml").read_text(encoding="utf-8") for name in (F, S)}
        docs = {name: yamlish.loads(edits[name](text) if name in edits else text) for name, text in texts.items()}
    found = check(RULES, docs[F], docs[S]).errors
    assert not found, found
    return docs[F], docs[S], plan.build(RULES, docs[F], docs[S])


def parse_zone(text, edges=("10.0.1.2", "10.0.1.3")):
    """Fill in the words of a zone template and read it as a zone.

    Inputs:
        text: the template.
        edges: the addresses of the Ready workers, as a name server would list them.
    Returns:
        (the origin, the lifetime, the records as (name, type, values)), with the name server n at 10.0.2.n.
    Calls:
        re.sub - replaces pattern matches
    """
    text = re.sub(r"\$\{NS(\d+)_ADDRESS\}", lambda found: f"10.0.2.{found[1]}", text)
    text = text.replace("${SERIAL}", "7").replace("${OPS_ADDRESS}", "10.0.1.1").replace("${EDGE_RECORDS}", "\n".join(f"edge IN A {address}" for address in edges))
    assert "${" not in text, text
    origin, ttl, records = None, None, []
    for line in text.splitlines():
        words = line.split(";")[0].replace("(", " ").replace(")", " ").split()
        if not words:
            continue
        if words[0] == "$ORIGIN":
            origin = words[1]
        elif words[0] == "$TTL":
            ttl = int(words[1])
        else:
            assert words[1] == "IN", line
            records.append((words[0], words[2], words[3:]))
    return origin, ttl, records


def parse_corefile(text):
    """Read a CoreDNS file that the renderer made.

    It gives the zones with the file each reads and how often, and the resolvers it forwards to. A zone that does not shuffle its addresses is not found.

    Inputs:
        text: the file.
    Returns:
        (the zones as (name, file, seconds), the lines of resolvers).
    Calls:
        re.findall - lists every pattern match
    """
    assert text.count("{") == text.count("}"), text
    zones = re.findall(r"^(\S+) \{\n    file (\S+) \{\n        reload (\d+)s\n    \}\n    loadbalance\n    errors\n\}$", text, re.M)
    return zones, re.findall(r"^\. \{\n    forward \. ([0-9. ]+)\n    errors\n\}$", text, re.M)


def leaves(doc, path=()):
    """List every value at the end of a mapping or a list, with the path to it.

    Inputs:
        doc: the mapping, the list or the value.
        path: the path so far.
    Returns:
        The pairs (path, value), in the order of the file.
    Calls:
        leaves - List every value at the end of a mapping or a list, with the path to it.
    """
    if isinstance(doc, dict):
        return [item for key, value in doc.items() for item in leaves(value, path + (key,))]
    if isinstance(doc, list):
        return [item for index, value in enumerate(doc) for item in leaves(value, path + (index,))]
    return [(path, doc)]


def read(made, path):
    """Read a rendered file back as the value it holds.

    Inputs:
        made: the plan.
        path: the path of the file.
    Returns:
        The value.
    Calls:
        yamlish.loads
    """
    return yamlish.loads(made.files[path])


class NamesTests(unittest.TestCase):
    """The zones and the CoreDNS files are what the pages, the openings and the edge say."""

    def test_a_zone_is_a_zone_once_the_name_servers_have_filled_in_its_words(self):
        """Each template reads as a zone once a name server has filled in its words.

        Each template has one SOA, an NS record and an address for each name server, the ops host, the edge and a name for each page.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            HOSTS.items
            self.subTest
            self.assertEqual
            re.findall - lists every pattern match
            parse_zone - Fill in the words of a zone template and read it as a zone.
        """
        fleet, _, made = render()
        for cname, hosts in HOSTS.items():
            with self.subTest(cname):
                text = made.files[f"clusters/{cname}/dns/{cname}.example.test.zone.tmpl"]
                servers = [f"ns{number}" for number in range(1, NAME_SERVERS[cname] + 1)]
                self.assertEqual(re.findall(r"\$\{?\w*\}?", text), ["$ORIGIN", "$TTL", "${SERIAL}"] + [f"${{{name.upper()}_ADDRESS}}" for name in servers] + ["${OPS_ADDRESS}", "${EDGE_RECORDS}"])
                origin, ttl, records = parse_zone(text)
                self.assertEqual((origin, ttl), (f"{cname}.example.test.", fleet["dns"]["ttl"]))
                soa = [values for _, type_, values in records if type_ == "SOA"]
                self.assertEqual(soa, [[f"ns1.{origin}", f"hostmaster.{origin}", "7", "3600", "600", "86400", str(ttl)]])
                self.assertEqual([r for r in records if r[1] == "NS"], [("@", "NS", [f"{name}.{origin}"]) for name in servers])
                addresses = {name: [v[0] for n, t, v in records if t == "A" and n == name] for name in servers + ["ops", "edge"]}
                self.assertEqual(addresses, {**{name: [f"10.0.2.{number}"] for number, name in enumerate(servers, 1)}, "ops": ["10.0.1.1"], "edge": ["10.0.1.2", "10.0.1.3"]})
                self.assertEqual(sorted((n, v) for n, t, v in records if t == "CNAME"), sorted((host, ["edge"]) for host in hosts))

    def test_a_zone_is_the_same_file_in_every_folder_that_serves_it(self):
        """A zone that two clusters serve is one text in both folders.

        That way no cluster answers from an old copy.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            SERVED.items
            self.assertEqual
        """
        _, _, made = render()
        for cname, zones in SERVED.items():
            for zone in zones:
                name = f"{zone}.example.test.zone.tmpl"
                self.assertEqual(made.files[f"clusters/{cname}/dns/{name}"], made.files[f"clusters/{zone}/dns/{name}"], (cname, zone))

    def test_the_corefile_serves_its_own_zone_and_the_zones_it_may_start_a_flow_to(self):
        """Each CoreDNS file serves its own zone and the zones it may start a flow to.

        Each CoreDNS file lists the zones of the table, each read from its own file, reloaded as often as the lifetime says and shuffled, and refuses the rest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            SERVED.items
            self.subTest
            parse_corefile - Read a CoreDNS file that the renderer made.
            self.assertEqual
            self.assertIn
        """
        fleet, _, made = render()
        for cname, zones in SERVED.items():
            with self.subTest(cname):
                text = made.files[f"clusters/{cname}/dns/Corefile"]
                found, forward = parse_corefile(text)
                self.assertEqual(found, [(f"{z}.example.test", f"/etc/coredns/{z}.example.test.zone", str(fleet["dns"]["ttl"])) for z in zones])
                self.assertEqual(forward, [])
                self.assertIn("dns.upstream is none", text)
                self.assertIn(f"on each of its name servers: ns1 is the ops host, and ns2{' is a control-plane node' if NAME_SERVERS[cname] == 2 else f' to ns{NAME_SERVERS[cname]} are control-plane nodes'}.", text)
                templates = sorted(p.rsplit("/", 1)[1] for p in made.files if p.startswith(f"clusters/{cname}/dns/") and p.endswith(".tmpl"))
                self.assertEqual(templates, sorted(f"{z}.example.test.zone.tmpl" for z in zones))

    def test_resolvers_that_the_site_runs_are_where_other_names_go(self):
        """A list of resolvers is where other names go, and with none they are refused.

        With a list of resolvers the CoreDNS file forwards every other name to them, and with none it says that it refuses.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.assertEqual
            parse_corefile - Read a CoreDNS file that the renderer made.
            self.assertNotIn
        """
        _, _, made = render([("set", F, "dns.upstream", ["10.0.0.2", "10.0.0.3"])])
        text = made.files["clusters/prod/dns/Corefile"]
        self.assertEqual(parse_corefile(text)[1], ["10.0.0.2 10.0.0.3"])
        self.assertNotIn("dns.upstream is none", text)

    def test_a_fixed_address_is_in_the_zone_and_a_dns_edge_leaves_the_records_to_the_ops_host(self):
        """A fixed address is in the zone, and a dns edge leaves the records to the ops host.

        A pool gives the zone its first address, a bring-your-own edge gives its own, and the other clusters keep the three words.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            render - Check and render the samples after some changes.
            self.assertNotIn
            self.assertEqual
            parse_zone - Fill in the words of a zone template and read it as a zone.
            self.assertIn
        """
        for label, ops, cname, address in (("a pool", METALLB, "prod", "10.0.255.1"), ("an address", [("set", F, "edge.dev", {"source": "byo", "address": "10.0.9.9/24"})], "dev", "10.0.9.9")):
            with self.subTest(label):
                _, _, made = render(ops)
                zone = made.files[f"clusters/{cname}/dns/{cname}.example.test.zone.tmpl"]
                self.assertNotIn("${EDGE_RECORDS}", zone)
                self.assertEqual([values for name, _, values in parse_zone(zone)[2] if name == "edge"], [[address]])
                other = "staging" if cname != "staging" else "prod"
                self.assertIn("${EDGE_RECORDS}", made.files[f"clusters/{other}/dns/{other}.example.test.zone.tmpl"])

    def test_a_real_zone_reader_agrees_when_one_is_at_hand(self):
        """Where dnspython is installed, it reads every zone and finds the names that the test expects.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.skipTest
            render - Check and render the samples after some changes.
            HOSTS.items
            self.subTest
            re.sub - replaces pattern matches
            dns.zone.from_text
            self.assertEqual
        """
        try:
            import dns.zone
        except ImportError:
            self.skipTest("dnspython is not installed here")
        _, _, made = render()
        for cname, hosts in HOSTS.items():
            with self.subTest(cname):
                text = made.files[f"clusters/{cname}/dns/{cname}.example.test.zone.tmpl"]
                text = re.sub(r"\$\{NS(\d+)_ADDRESS\}", lambda found: f"10.0.2.{found[1]}", text)
                text = text.replace("${SERIAL}", "7").replace("${OPS_ADDRESS}", "10.0.1.1").replace("${EDGE_RECORDS}", "edge IN A 10.0.1.2")
                zone = dns.zone.from_text(text, origin=f"{cname}.example.test.", relativize=False)
                names = [f"ns{number}" for number in range(1, NAME_SERVERS[cname] + 1)] + ["ops", "edge"] + hosts
                self.assertEqual(sorted(str(name) for name in zone.nodes), sorted([f"{cname}.example.test."] + [f"{h}.{cname}.example.test." for h in names]))


def wanted_listeners(fleet, cname):
    """List what the Gateway of a cluster must have.

    It is worked out from the pages that are exposed in the cluster and the gateways they go through.

    Inputs:
        fleet: fleet.yaml, as read.
        cname: the cluster.
    Returns:
        The listeners as (name, port, protocol, hostname or None), in the order of expose.
    Calls:
        None.
    """
    out = []
    for line in fleet["expose"]:
        if line["cluster"] == cname:
            for spec in fleet["gateways"][line["via"]]["listeners"]:
                out.append((f"{line['host']}-{spec['port']}", spec["port"], spec["protocol"], None if spec["protocol"] == "TCP" else f"{line['host']}.{cname}.{fleet['fleet']['domain']}"))
    return out


class DoorTests(unittest.TestCase):
    """The Gateway, its certificates, its routes and its pool are what expose, the gateways and the edge say."""

    def test_each_gateway_listener_is_one_name_on_one_port_of_its_gateway(self):
        """A Gateway has one listener for each page and port, ended or passed through as its protocol says.

        A cluster's Gateway has the listeners that its pages ask for, each ended or passed through as its protocol says, and one rule lets every namespace route to it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.subTest
            read - Read a rendered file back as the value it holds.
            self.assertEqual
            wanted_listeners - List what the Gateway of a cluster must have.
        """
        fleet, _, made = render([DB, ("add", F, "expose", DB_PAGE)])
        for cname in HOSTS:
            with self.subTest(cname):
                gateway = read(made, f"clusters/{cname}/front-door/gateway.yaml")
                self.assertEqual((gateway["kind"], gateway["metadata"]["name"], gateway["metadata"]["namespace"], gateway["spec"]["gatewayClassName"]), ("Gateway", "front-door", "istio-ingress", "istio"))
                found = gateway["spec"]["listeners"]
                self.assertEqual([(x["name"], x["port"], x["protocol"], x.get("hostname")) for x in found], wanted_listeners(fleet, cname))
                for one in found:
                    host = one["name"].rsplit("-", 1)[0]
                    tls = {"HTTPS": {"mode": "Terminate", "certificateRefs": [{"kind": "Secret", "name": f"{host}-tls"}]}, "TLS": {"mode": "Passthrough"}}.get(one["protocol"])
                    self.assertEqual(one.get("tls"), tls, one["name"])
                    self.assertEqual(one["allowedRoutes"], {"namespaces": {"from": "All"}})

    def test_a_name_that_ends_tls_has_a_certificate_and_one_that_passes_it_through_has_none(self):
        """A name that ends TLS has a certificate, and one that passes TLS through has none.

        The certificates are those of the HTTPS names, each for its own host name, from the authority of the fleet and for as long as the rotation says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.subTest
            read - Read a rendered file back as the value it holds.
            wanted_listeners - List what the Gateway of a cluster must have.
            self.assertEqual
            self.assertNotIn
        """
        for days in (60, 30):
            fleet, _, made = render([("set", F, "rotation.service-certs-days", days)])
            for cname in HOSTS:
                with self.subTest(f"{cname} {days}"):
                    items = read(made, f"clusters/{cname}/front-door/certificates.yaml")["items"]
                    want = [(f"{h}-tls", f"{h}.{cname}.example.test") for h, _, p, _ in [(n.rsplit("-", 1)[0], 0, proto, 0) for n, _, proto, _ in wanted_listeners(fleet, cname)] if p == "HTTPS"]
                    self.assertEqual([(i["spec"]["secretName"], i["spec"]["dnsNames"][0]) for i in items], want)
                    for item in items:
                        self.assertEqual((item["kind"], item["metadata"]["name"], item["spec"]["duration"], item["spec"]["issuerRef"]), ("Certificate", item["spec"]["secretName"], f"{days * 24}h", {"name": "jdub-ca", "kind": "ClusterIssuer"}))
            self.assertNotIn("id-tls", made.files["clusters/mgmt/front-door/certificates.yaml"])

    def test_a_cluster_whose_names_all_pass_tls_through_has_no_certificates_file(self):
        """A cluster with no name that ends TLS has no certificates file.

        A TLS name and a TCP name need no certificate, so a cluster with only those has none, and one with no page has no front door at all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        _, _, made = render([("set", F, "expose.8.via", "signin")])
        self.assertIn("clusters/dev/front-door/gateway.yaml", made.files)
        self.assertNotIn("clusters/dev/front-door/certificates.yaml", made.files)
        self.assertIn("clusters/prod/front-door/certificates.yaml", made.files)
        _, _, made = render([("del", F, "expose.8")])
        self.assertEqual([p for p in made.files if p.startswith("clusters/dev/front-door/")], [])
        self.assertIn("clusters/dev/policies/isolate-namespaces.yaml", made.files)

    def test_a_tcp_name_has_no_host_name_and_no_certificate(self):
        """A TCP listener has no host name, no TLS and no certificate.

        A TCP listener is told by its port alone, so it has neither a host name nor TLS, and it gets no certificate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            read - Read a rendered file back as the value it holds.
            self.assertEqual
        """
        _, _, made = render([DB, ("add", F, "expose", DB_PAGE)])
        one = [x for x in read(made, "clusters/dev/front-door/gateway.yaml")["spec"]["listeners"] if x["name"] == "db-5432"]
        self.assertEqual(one, [{"name": "db-5432", "port": 5432, "protocol": "TCP", "allowedRoutes": {"namespaces": {"from": "All"}}}])
        self.assertEqual([i["spec"]["secretName"] for i in read(made, "clusters/dev/front-door/certificates.yaml")["items"]], ["apps-tls"])

    def test_the_routes_say_where_each_name_goes_and_who_may_reach_it(self):
        """The routes say where each name goes and who may reach it.

        Each page is a row with its host name, the program that answers, its gateway, its listeners and who may reach it, and every listener it names is in the Gateway.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.subTest
            read - Read a rendered file back as the value it holds.
            self.assertEqual
            self.assertIn
        """
        fleet, _, made = render()
        for cname in HOSTS:
            with self.subTest(cname):
                rows = read(made, f"clusters/{cname}/front-door/routes.yaml")["routes"]
                lines = [line for line in fleet["expose"] if line["cluster"] == cname]
                self.assertEqual([(r["name"], r["host"], r["program"], r["gateway"], r["who"]) for r in rows],
                                 [(x["name"], f"{x['host']}.{cname}.example.test", x["to"], x["via"], x["who"]) for x in lines])
                names = [x["name"] for x in read(made, f"clusters/{cname}/front-door/gateway.yaml")["spec"]["listeners"]]
                for row in rows:
                    for listener in row["listeners"]:
                        self.assertIn(listener, names)

    def test_a_floating_address_comes_with_a_pool_and_the_gateway_asks_for_it(self):
        """A floating address comes with a pool, and the Gateway asks for it.

        A metallb edge makes a pool and an advertisement, gives the Gateway the first address and the program its file; the other clusters get none of them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            read - Read a rendered file back as the value it holds.
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        _, _, made = render(METALLB)
        items = read(made, "clusters/prod/front-door/address-pool.yaml")["items"]
        self.assertEqual([(i["kind"], i["spec"].get("addresses"), i["spec"].get("ipAddressPools")) for i in items], [("IPAddressPool", ["10.0.255.0/28"], None), ("L2Advertisement", None, ["front-door"])])
        self.assertEqual(read(made, "clusters/prod/front-door/gateway.yaml")["spec"]["addresses"], [{"type": "IPAddress", "value": "10.0.255.1"}])
        self.assertEqual(read(made, "clusters/prod/cluster.yaml")["front-door"], {"source": "metallb", "reach": "private", "address": "10.0.255.1"})
        self.assertIn("clusters/prod/programs/metallb.yaml", made.files)
        for other in ("mgmt", "dsop", "dev", "staging"):
            self.assertNotIn(f"clusters/{other}/front-door/address-pool.yaml", made.files)
            self.assertNotIn("addresses", read(made, f"clusters/{other}/front-door/gateway.yaml")["spec"])
            self.assertNotIn("address", read(made, f"clusters/{other}/cluster.yaml")["front-door"])

    def test_a_public_door_is_said_in_the_cluster_file(self):
        """The reach of a door reaches the file of its cluster and no other.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.assertEqual
            read - Read a rendered file back as the value it holds.
        """
        _, _, made = render([("set", F, "fleet.level", "il2"), ("set", F, "fleet.airgap", False), ("set", F, "edge.prod.reach", "public")])
        self.assertEqual({c: read(made, f"clusters/{c}/cluster.yaml")["front-door"]["reach"] for c in HOSTS}, {**{c: "private" for c in HOSTS}, "prod": "public"})


class PolicyTests(unittest.TestCase):
    """The rule for new namespaces denies everything but DNS and the namespace itself, and a cluster without Kyverno is told so."""

    def test_the_isolation_policy_denies_everything_but_dns_and_the_namespace_itself(self):
        """The isolation policy denies everything but DNS and the namespace itself.

        Three rules generate a default-deny, a way to the DNS of the cluster and a way inside the namespace, for the namespaces that carry the label.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.subTest
            read - Read a rendered file back as the value it holds.
            self.assertEqual
            self.assertNotIn
        """
        _, _, made = render()
        for cname in HOSTS:
            with self.subTest(cname):
                policy = read(made, f"clusters/{cname}/policies/isolate-namespaces.yaml")
                self.assertEqual((policy["kind"], policy["metadata"]["name"]), ("ClusterPolicy", "jdub-isolate-namespaces"))
                rules = {rule["name"]: rule for rule in policy["spec"]["rules"]}
                self.assertEqual(list(rules), ["default-deny", "allow-dns", "allow-same-namespace"])
                for rule in rules.values():
                    self.assertEqual(rule["match"]["any"][0]["resources"], {"kinds": ["Namespace"], "selector": {"matchLabels": {"jdub.io/network": "isolate"}}})
                    self.assertEqual((rule["generate"]["kind"], rule["generate"]["synchronize"], rule["generate"]["namespace"]), ("NetworkPolicy", True, "{{request.object.metadata.name}}"))
                deny = rules["default-deny"]["generate"]["data"]["spec"]
                self.assertEqual((deny["podSelector"], deny["policyTypes"]), ({}, ["Ingress", "Egress"]))
                self.assertNotIn("ingress", deny)
                self.assertNotIn("egress", deny)
                dns = rules["allow-dns"]["generate"]["data"]["spec"]["egress"]
                self.assertEqual(dns, [{"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}], "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]}])
                same = rules["allow-same-namespace"]["generate"]["data"]["spec"]
                self.assertEqual((same["ingress"], same["egress"]), ([{"from": [{"podSelector": {}}]}], [{"to": [{"podSelector": {}}]}]))

    def test_a_cluster_without_kyverno_gets_a_warning_and_no_policy(self):
        """A cluster without Kyverno gets a warning and no policy.

        Where Kyverno is off nothing can make the policies, so the plan says so and writes none for that cluster, and no warning for the others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            state - Make the operation that sets one program to a state in one cluster.
            self.assertEqual
            self.assertNotIn
            self.assertIn
        """
        _, _, made = render([state(name, "dev", "disabled") for name in ("kyverno", "kyverno-policies", "kyverno-reporter")])
        self.assertEqual(made.warnings, ["dev: kyverno is disabled, so nothing gives a new namespace a default-deny network policy"])
        self.assertNotIn("clusters/dev/policies/isolate-namespaces.yaml", made.files)
        self.assertIn("clusters/prod/policies/isolate-namespaces.yaml", made.files)


def cluster_facts(fleet, cname):
    """List what the file of a cluster must say, from fleet.yaml alone.

    Inputs:
        fleet: fleet.yaml, as read.
        cname: the cluster.
    Returns:
        The facts, as clusters/<name>/cluster.yaml holds them.
    Calls:
        None.
    """
    cluster, edge, whole = fleet["clusters"][cname], fleet["edge"][cname], fleet["fleet"]
    answer, members = fleet["dns"]["answer-on"], sum(pool["size"] for pool in fleet["pools"][cname].values() if pool["kind"] == "control-plane")
    servers = (["ops"] if "ops" in answer else []) + (["control-plane"] * members if "control-plane" in answer else [])
    words = {"hybrid": {"tls-group": "X25519MLKEM768", "ike-additional-key-exchange": "ML-KEM-768", "ssh-key-exchange": "mlkem768x25519-sha256", "secrets-recipients": "age-hybrid"},
             "classical": {"tls-group": "none", "ike-additional-key-exchange": "none", "ssh-key-exchange": "none", "secrets-recipients": "age"}}[fleet["crypto"]["quantum"]]
    return {"fleet": whole["name"], "cluster": cname, "segment": cname, "profile": cluster["profile"], "distribution": fleet["profiles"][cluster["profile"]]["distribution"],
            "substrate": cluster["substrate"], "zone": f"{cname}.{whole['domain']}", "name-servers": {f"ns{number}": kind for number, kind in enumerate(servers, 1)},
            "level": whole["level"], "airgap": whole["airgap"], "secrets": whole["secrets"], "front-door": {"source": edge["source"], "reach": edge["reach"]},
            "rotation": fleet["rotation"], "crypto": {"quantum": fleet["crypto"]["quantum"], **words}, "byo": cluster.get("byo", {})}


def node_variables(fleet, seg, cname):
    """List what the variables of the node groups of a cluster must say, from the two files alone.

    Inputs:
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
        cname: the cluster.
    Returns:
        The variables, as clusters/<name>/nodes.tfvars.json holds them.
    Calls:
        None.
    """
    cluster, nodes, pools = fleet["clusters"][cname], fleet["nodes"], {}
    for name, pool in fleet["pools"][cname].items():
        pools[name] = {"kind": pool["kind"], "size": pool["size"], "min": pool.get("min", pool["size"]), "max": pool.get("max", pool["size"]), "autoscale": pool.get("autoscale", False)}
        if "machine" in pool:
            pools[name]["machine"] = pool["machine"]
    return {"cluster": cname, "profile": cluster["profile"], "distribution": fleet["profiles"][cluster["profile"]]["distribution"], "substrate": cluster["substrate"],
            "network_range": seg["network"]["range"], "image": nodes["image"], "fips": nodes["fips"], "selinux": nodes["selinux"], "replace_after_days": fleet["rotation"]["nodes-days"],
            "ops_hosts": 1, "pools": pools}


class FileTests(unittest.TestCase):
    """The file of each cluster, its node variables and its program files hold what fleet.yaml says."""

    def test_the_file_of_a_cluster_and_its_node_variables_say_what_fleet_yaml_says(self):
        """The file of a cluster and its node variables say what fleet.yaml says.

        Each cluster's facts and variables equal what is worked out from the two files by code of the test's own, for the samples and for six clusters.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            insert_after - Add lines after the one line that starts with a prefix.
            render - Check and render the samples after some changes.
            self.subTest
            self.assertEqual
            read - Read a rendered file back as the value it holds.
            cluster_facts - List what the file of a cluster must say, from fleet.yaml alone.
            json.loads - parses JSON text
            node_variables - List what the variables of the node groups of a cluster must say, from the two files alone.
        """
        for label, edits in (("the samples", None), ("six clusters", {F: add_staging_2, S: lambda text: insert_after(text, "- staging", ["  - staging-2"])})):
            fleet, seg, made = render(edits=edits)
            for cname in fleet["clusters"]:
                with self.subTest(f"{label} {cname}"):
                    self.assertEqual(read(made, f"clusters/{cname}/cluster.yaml"), cluster_facts(fleet, cname))
                    self.assertEqual(json.loads(made.files[f"clusters/{cname}/nodes.tfvars.json"]), node_variables(fleet, seg, cname))

    def test_a_program_has_a_file_unless_it_is_disabled_and_the_file_holds_what_it_runs_with(self):
        """A program has a file unless it is disabled, and the file holds what it runs with.

        Each program that is enabled or paused has a file with its state and its settings as the effective table gives them, and a disabled one has none.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            effective - Work out, for each cluster, the state and settings of every program in the catalogue.
            self.assertNotIn
            self.assertEqual
            read - Read a rendered file back as the value it holds.
        """
        fleet, _, made = render()
        seen = 0
        for cname, row in effective(RULES, fleet).items():
            for name, (how, settings) in row.items():
                path = f"clusters/{cname}/programs/{name}.yaml"
                if how == "disabled":
                    self.assertNotIn(path, made.files, path)
                else:
                    seen += 1
                    self.assertEqual(read(made, path), {"program": name, "cluster": cname, "state": how, "settings": settings}, path)
        self.assertEqual(seen, len([p for p in made.files if "/programs/" in p]))

    def test_a_setting_that_one_cluster_changes_is_changed_in_that_cluster_only(self):
        """A setting that one cluster changes is changed in that cluster only.

        Loki keeps a year of logs in prod and a month elsewhere, NeuVector has one controller in dev, and its scanner runs in the DSOP only.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            read - Read a rendered file back as the value it holds.
            self.assertEqual
        """
        _, _, made = render()

        def setting(cname, name, key):
            """Read one setting of one program in one cluster."""
            return read(made, f"clusters/{cname}/programs/{name}.yaml")["settings"][key]
        self.assertEqual({c: setting(c, "loki", "retentionDays") for c in HOSTS}, {"mgmt": 30, "dsop": 30, "dev": 30, "staging": 30, "prod": 365})
        self.assertEqual({c: setting(c, "neuvector", "controllers") for c in HOSTS}, {"mgmt": 3, "dsop": 3, "dev": 1, "staging": 3, "prod": 3})
        self.assertEqual({c: setting(c, "neuvector", "scanner") for c in HOSTS}, {"mgmt": False, "dsop": True, "dev": False, "staging": False, "prod": False})


class ReachTests(unittest.TestCase):
    """What a person types reaches the files: each one-line change changes the files it should, and every key of the two files changes at least one."""

    def test_each_one_line_change_reaches_the_files_it_should(self):
        """Each one-line change changes the files in the table and no others.

        Each trial of the changes test changes the kinds of file in the table, in the counts of the table, and no others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            self.subTest
            self.assertEqual
            Counter
            kind - Say what kind of file a rendered path is.
        """
        _, _, before = render()
        for label, edits, _, _ in TRIALS:
            with self.subTest(label):
                _, _, after = render(edits=edits)
                changed = [path for path in set(before.files) | set(after.files) if before.files.get(path) != after.files.get(path)]
                self.assertEqual(dict(Counter(kind(path) for path in changed)), REACH[label], label)
        self.assertEqual(sorted(REACH), sorted(label for label, _, _, _ in TRIALS))

    def test_every_key_a_person_can_change_reaches_a_file(self):
        """Every key a person can change reaches at least one file.

        Each key of the two samples, changed to another value that the check accepts, changes at least one file; the rest are named with the reason.

        The keys under modules are left out here, because the table of programs above compares each program's file with what the effective settings say.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            render - Check and render the samples after some changes.
            Counter
            leaves - List every value at the end of a mapping or a list, with the path to it.
            fnmatch.fnmatchcase
            self.subTest
            self.assertNotEqual
            self.assertEqual
            self.assertGreater
            self.assertLess
        """
        fleet, seg, base = render()
        matched, tried, skipped = Counter(), 0, []
        for which, doc in ((F, fleet), (S, seg)):
            for path, value in leaves(doc):
                if path[0] == "modules":
                    continue
                dotted = ".".join(str(part) for part in path)
                how = next((fn for pattern, fn in CHANGE if fnmatch.fnmatchcase(f"{which}:{dotted}", pattern) and not matched.update([pattern])), generic)
                ops = how(which, dotted, value)
                if isinstance(ops, Skip):
                    skipped.append(f"{which}:{dotted}")
                    continue
                with self.subTest(f"{which}:{dotted}"):
                    _, _, made = render(ops)
                    self.assertNotEqual(made.files, base.files, f"{which}:{dotted} changes no file")
                    tried += 1
        self.assertEqual([pattern for pattern, _ in CHANGE if not matched[pattern]], [], "an entry of the table matches no key")
        self.assertGreater(tried, 100)
        self.assertLess(len(skipped), tried)


if __name__ == "__main__":
    unittest.main()
