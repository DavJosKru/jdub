"""Changes people make: one line of the samples changes what it is meant to and nothing else, and the same files serve a laptop."""
import copy
import difflib
import json
import unittest
from collections import Counter

from tests import support
from jdub import yamlish
from jdub.fleet import data, network
from jdub.fleet.check import check
from jdub.fleet.effective import effective

# what a laptop does not need, because an app in the cluster cannot see it
LAPTOP_OFF = ["thanos", "tempo", "kiali", "headlamp", "velero", "garage", "keda", "cluster-autoscaler", "opencost",
              "wazuh-agent", "wazuh-server", "soar", "netflow", "chaos-mesh", "vcluster", "gpu"]
# what an app in the cluster meets, and so what a test cluster has to have for the app to behave as it will in prod
APP_SEES = ["istio", "gateway-api", "coraza-waf", "cert-manager", "step-ca", "trust-manager", "kyverno", "kyverno-policies", "neuvector", "authservice",
            "external-secrets", "openbao", "cloudnative-pg", "pgaudit", "valkey", "couchdb", "prometheus", "loki", "alloy", "grafana", "metrics-server", "argocd"]
STAGING_2 = ("  prod:\n    control-plane: {kind: control-plane, size: 3}\n    workers:       {kind: worker, size: 4, min: 4, max: 12, autoscale: true}\n"
             "    storage:       {kind: storage, size: 3}\n")


def sub_in_line(text, prefix, old, new):
    """Change a piece of the one line that starts with a prefix.

    Inputs:
        text: the file.
        prefix: how the line starts, once its indent is taken away; exactly one line must.
        old: the piece of the line to change.
        new: what takes its place.
    Returns:
        The file with the change.
    Calls:
        None.
    """
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.strip().startswith(prefix)]
    assert len(at) == 1, (prefix, at)
    assert old in lines[at[0]], (prefix, old)
    lines[at[0]] = lines[at[0]].replace(old, new, 1)
    return "\n".join(lines)


def insert_after(text, prefix, new_lines):
    """Add lines after the one line that starts with a prefix.

    Inputs:
        text: the file.
        prefix: how the line starts, once its indent is taken away; exactly one line must.
        new_lines: the lines to add.
    Returns:
        The file with the lines.
    Calls:
        None.
    """
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if line.strip().startswith(prefix)]
    assert len(at) == 1, (prefix, at)
    lines[at[0] + 1:at[0] + 1] = new_lines
    return "\n".join(lines)


def lines_changed(before, after):
    """Count the lines a person typed or edited: those added, plus those changed.

    Inputs:
        before: the file as it was.
        after: the file as it is.
    Returns:
        The number of lines.
    Calls:
        difflib.SequenceMatcher
    """
    total = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before.splitlines(), after.splitlines(), autojunk=False).get_opcodes():
        if tag != "equal":
            total += max(i2 - i1, j2 - j1)
    return total


def derive(rules, fleet, seg):
    """List everything a renderer would write that a person could see change, as plain values.

    Two versions can then be compared, thing by thing.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
    Returns:
        The things by kind: modules, pools, names, edge, machines, dns, flows, tunnels, network, rotation, nodes and posture.
    Calls:
        effective - Work out, for each cluster, the state and settings of every program in the catalogue.
        network.network
        json.dumps - writes JSON text
    """
    eff = effective(rules, fleet)
    flows, tunnels, _ = network.network(rules, fleet, seg)
    domain = fleet["fleet"]["domain"]
    return {
        "modules": {(c, m): (s, json.dumps(k, sort_keys=True)) for c, row in eff.items() for m, (s, k) in row.items()},
        "pools": {(c, p): json.dumps(v, sort_keys=True) for c, group in fleet["pools"].items() for p, v in group.items()},
        "names": {(x["cluster"], x["host"]): (f"{x['host']}.{x['cluster']}.{domain}", x["to"], x["via"], x["who"]) for x in fleet["expose"]},
        "edge": {c: json.dumps(e, sort_keys=True) for c, e in fleet["edge"].items()},
        "machines": {c: v["substrate"] for c, v in fleet["clusters"].items()},
        "dns": {"ttl": fleet["dns"]["ttl"], "upstream": json.dumps(fleet["dns"]["upstream"])},
        "flows": {f: 1 for f in flows},
        "tunnels": {t: rules.encryption[seg["encryption"]] for t in tunnels},
        "network": {"range": seg["network"]["range"]},
        "rotation": dict(fleet["rotation"]),
        "nodes": dict(fleet["nodes"]),
        "posture": {"level": fleet["fleet"]["level"], "airgap": fleet["fleet"]["airgap"]},
    }


def changes(before, after):
    """Count, for each kind of thing, how many of them differ between two versions.

    Inputs:
        before: what derive gave for the first version.
        after: what derive gave for the second.
    Returns:
        A count for each kind in which something differs.
    Calls:
        Counter
    """
    out = Counter()
    for kind in after:
        for key in set(before[kind]) | set(after[kind]):
            if before[kind].get(key) != after[kind].get(key):
                out[kind] += 1
    return out


def laptop(fleet, seg):
    """Make the same two files for a laptop.

    The laptop has management and one test cluster, each a control plane of one and one worker, on k3s, with what an app cannot see switched off.
    A line that names a cluster the laptop does not have is dropped, because the check refuses a line for a cluster that is not there.

    Inputs:
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
    Returns:
        (fleet.yaml, segments.yaml) for the laptop, as copies.
    Calls:
        copy.deepcopy
    """
    f, s = copy.deepcopy(fleet), copy.deepcopy(seg)
    f["profiles"] = {"management": {"distribution": "k3s"}, "development": {"distribution": "k3s"}}
    f["clusters"] = {"mgmt": {"profile": "management", "substrate": "baremetal"}, "dev": {"profile": "development", "substrate": "baremetal", "byo": {"storage-class": "local-path"}}}
    f["pools"] = {c: {"control-plane": {"kind": "control-plane", "size": 1}, "workers": {"kind": "worker", "size": 1}} for c in ("mgmt", "dev")}
    f["edge"] = {c: {"source": "dns", "reach": "private"} for c in ("mgmt", "dev")}
    f["expose"] = [x for x in f["expose"] if x["cluster"] in ("mgmt", "dev") and x["to"] != "wazuh-server"]
    for module in LAPTOP_OFF:
        entry = f["modules"].setdefault(module, {"default": "disabled"})
        entry["default"] = "disabled"
        entry.pop("clusters", None)
    for entry in f["modules"].values():
        kept = {c: line for c, line in (entry.get("clusters") or {}).items() if c in f["clusters"]}
        entry["clusters"] = kept
        if not kept:
            entry.pop("clusters")
    f["modules"]["keycloak"]["settings"] = {"x509": "none"}
    s["segments"] = ["dev", "mgmt"]
    s["openings"] = [dict(o, **{"from": "dev"}) for o in s["openings"] if o["id"] in ("sign-in", "git")]
    return f, s


def prod_workers_6(text):
    """Give prod's workers a starting size of 6 where they had 4.

    Inputs:
        text: fleet.yaml.
    Returns:
        The file with the change.
    Calls:
        sub_in_line - Change a piece of the one line that starts with a prefix.
    """
    return sub_in_line(text, "workers:       {kind: worker, size: 4, min: 4, max: 12", "size: 4, min: 4", "size: 6, min: 4")


def add_staging_2(text):
    """Add a second staging cluster to fleet.yaml: its line, its edge, one page and its pools.

    Inputs:
        text: fleet.yaml.
    Returns:
        The file with the cluster.
    Calls:
        insert_after - Add lines after the one line that starts with a prefix.
    """
    text = insert_after(text, "staging: {profile: staging", ["  staging-2: {profile: staging,     substrate: ec2}"])
    text = insert_after(text, "staging: {source: dns", ["  staging-2: {source: dns, reach: private}"])
    text = insert_after(text, "- {cluster: prod,    name: apps", ["  - {cluster: staging-2, name: apps, host: apps, to: tenant-apps, via: apps, who: tenants}"])
    assert text.count(STAGING_2) == 1
    return text.replace(STAGING_2, "  staging-2:\n    control-plane: {kind: control-plane, size: 3}\n    workers:       {kind: worker, size: 3, min: 2, max: 6, autoscale: true}\n"
                        "    storage:       {kind: storage, size: 3}\n" + STAGING_2)


# each trial: what it is, the edits of the files as a person would type them, what must change (a number for each kind of thing), and how many lines are typed
TRIALS = [
    ("turn Tempo off in every cluster", {"fleet": lambda t: sub_in_line(t, "tempo:", "default: enabled", "default: disabled")}, {"modules": 5}, 1),
    ("pause Thanos in prod only", {"fleet": lambda t: sub_in_line(t, "thanos:", "{default: enabled}", "{default: enabled, clusters: {prod: paused}}")}, {"modules": 1}, 1),
    ("put NeuVector in protect mode in prod only",
     {"fleet": lambda t: sub_in_line(t, "neuvector:", "dsop: {settings: {scanner: true}}}", "dsop: {settings: {scanner: true}}, prod: {settings: {mode: protect}}}")}, {"modules": 1}, 1),
    ("keep Loki's logs 90 days instead of 30, where prod does not say otherwise", {"fleet": lambda t: sub_in_line(t, "loki:", "retentionDays: 30", "retentionDays: 90")}, {"modules": 4}, 1),
    ("give prod 6 workers instead of 4", {"fleet": prod_workers_6}, {"pools": 1}, 1),
    ("shorten the DNS lifetime from 10 to 5 seconds", {"fleet": lambda t: sub_in_line(t, "ttl:", "ttl: 10", "ttl: 5")}, {"dns": 1}, 1),
    ("change the domain", {"fleet": lambda t: sub_in_line(t, "domain:", "example.test", "corp.example")}, {"names": 11}, 1),
    ("expose one more page",
     {"fleet": lambda t: insert_after(t, "- {cluster: dsop,    name: findings", ["  - {cluster: dsop,    name: metrics,   host: metrics,   to: grafana,         via: tools,    who: maintainers}"])},
     {"names": 1}, 1),
    ("open one more flow, prod to management",
     {"segments": lambda t: insert_after(t, "- {id: events", ["  - {id: backup-copy, from: prod, to: mgmt, to-host: backup, ports: [443], why: a second copy of prod's backups in another segment}"])}, {"flows": 1}, 1),
    ("move dev to bare metal", {"fleet": lambda t: sub_in_line(t, "dev:     {profile: development", "substrate: ec2", "substrate: baremetal")}, {"machines": 1}, 1),
    ("move prod to bare metal and give it a floating address",
     {"fleet": lambda t: sub_in_line(sub_in_line(t, "prod:    {profile: production", "substrate: ec2", "substrate: baremetal"), "prod:    {source: dns", "{source: dns, reach: private}",
                                     "{source: metallb, reach: private, pool: 10.0.255.0/28}")}, {"machines": 1, "edge": 1, "modules": 1}, 2),
    ("make the network's one range bigger, a /16 to a /15", {"segments": lambda t: sub_in_line(t, "range:", "10.0.0.0/16", "10.0.0.0/15")}, {"network": 1}, 1),
    ("put prod's mesh in sidecar mode",
     {"fleet": lambda t: sub_in_line(t, "istio:", "settings: {mesh: ambient}}", "settings: {mesh: ambient}, clusters: {prod: {settings: {mesh: sidecar}}}}")}, {"modules": 1}, 1),
    ("switch the web application firewall from detect to block in prod only",
     {"fleet": lambda t: sub_in_line(t, "coraza-waf:", "paranoia: 1}}", "paranoia: 1}, clusters: {prod: {settings: {mode: block}}}}")}, {"modules": 1}, 1),
    ("replace the nodes every 7 days instead of 14", {"fleet": lambda t: sub_in_line(t, "nodes-days:", "nodes-days: 14", "nodes-days: 7")}, {"rotation": 1}, 1),
    ("ask for a card at sign-in, but do not require one", {"fleet": lambda t: sub_in_line(t, "keycloak:", "x509: required", "x509: optional")}, {"modules": 1}, 1),
    ("add a staging cluster, staging-2",
     {"fleet": add_staging_2, "segments": lambda t: insert_after(t, "- staging", ["  - staging-2"])},
     {"modules": "all", "pools": 3, "names": 1, "edge": 1, "machines": 1, "flows": 7, "tunnels": 2}, 8),
]


class ChangeTests(unittest.TestCase):
    """A person changes the samples a line at a time, and the files say what that changed."""

    def setUp(self):
        """Read the rules and the text of the samples.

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
        self.texts = {name: (support.REPO / "examples" / f"{name}.yaml").read_text(encoding="utf-8") for name in ("fleet", "segments")}

    def test_each_one_line_change_changes_what_it_means_to_and_nothing_else(self):
        """Each trial passes the check and changes only what it should, in the lines it should.

        A trial passes the check, changes only the kinds of thing it is meant to, and takes the number of lines a person types.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            derive - List everything a renderer would write that a person could see change, as plain values.
            self.subTest
            yamlish.loads
            check - Check fleet.yaml and segments.yaml, each alone and then against each other.
            self.assertEqual
            changes - Count, for each kind of thing, how many of them differ between two versions.
            lines_changed - Count the lines a person typed or edited: those added, plus those changed.
        """
        base = derive(self.rules, self.fleet, self.seg)
        for label, edits, want, size in TRIALS:
            with self.subTest(label):
                text = {name: edits[name](self.texts[name]) if name in edits else self.texts[name] for name in ("fleet", "segments")}
                fleet, seg = yamlish.loads(text["fleet"]), yamlish.loads(text["segments"])
                result = check(self.rules, fleet, seg, {"fleet.yaml": len(text["fleet"].splitlines()), "segments.yaml": len(text["segments"].splitlines())})
                self.assertEqual(result.errors, [], label)
                want = {kind: len(self.rules.modules) if count == "all" else count for kind, count in want.items()}
                self.assertEqual(dict(changes(base, derive(self.rules, fleet, seg))), want, label)
                self.assertEqual(sum(lines_changed(self.texts[name], text[name]) for name in text), size, label)

    def test_most_trials_are_a_single_line(self):
        """The design asks for one-line changes, so most trials are one line and none is long.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreaterEqual
            self.assertLessEqual
        """
        sizes = [size for _, _, _, size in TRIALS]
        self.assertGreaterEqual(sum(1 for size in sizes if size == 1), 14)
        self.assertLessEqual(max(sizes), 8)

    def test_the_same_two_files_serve_a_laptop(self):
        """The same two files, cut down to a laptop, pass the same checks.

        Management and one test cluster pass them, with the programs an app meets switched on, in the modes of prod.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            laptop - Make the same two files for a laptop.
            self.assertEqual
            check - Check fleet.yaml and segments.yaml, each alone and then against each other.
            effective - Work out, for each cluster, the state and settings of every program in the catalogue.
            self.subTest
        """
        fleet, seg = laptop(self.fleet, self.seg)
        self.assertEqual(check(self.rules, fleet, seg).errors, [])
        prod, mine = effective(self.rules, self.fleet)["prod"], effective(self.rules, fleet)["dev"]
        for name in APP_SEES:
            with self.subTest(name):
                self.assertEqual((prod[name][0], mine[name][0]), ("enabled", "enabled"))
        for name, key in (("neuvector", "mode"), ("coraza-waf", "mode"), ("istio", "mesh")):
            self.assertEqual(prod[name][1][key], mine[name][1][key], name)
        self.assertEqual([m for m in LAPTOP_OFF if mine[m][0] != "disabled"], [])

    def test_the_laptop_is_a_fleet_of_two_machines_a_cluster_at_most(self):
        """The laptop has two clusters and four machines, and its segments are the two.

        Its files name two clusters, a control plane of one in each, and no machine more than the pools say.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            laptop - Make the same two files for a laptop.
            self.assertEqual
        """
        fleet, seg = laptop(self.fleet, self.seg)
        self.assertEqual(list(fleet["clusters"]), ["mgmt", "dev"])
        self.assertEqual(sum(p["size"] for group in fleet["pools"].values() for p in group.values()), 4)
        self.assertEqual(seg["segments"], ["dev", "mgmt"])


if __name__ == "__main__":
    unittest.main()
