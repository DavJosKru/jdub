"""The walls: a model that reads the firewall files says they let through what segments.yaml opens and nothing else, and the real nft takes them."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests import support
from tests import nftmodel as nm
from tests.test_fleet_changes import add_staging_2, insert_after, laptop
from jdub import yamlish
from jdub.fleet import data, network
from jdub.fleet.render import plan

TCP_EXTRA = (22, 53, 80, 8080, 10250)
UDP_PORTS = (53, 500, 4500, 4789, 8472)
KEPT_ICMP = ("destination-unreachable", "time-exceeded", "parameter-problem")


def sample_texts():
    """Read the text of the two samples.

    Inputs:
        None.
    Returns:
        (fleet.yaml, segments.yaml) as text.
    Calls:
        None.
    """
    return tuple((support.REPO / "examples" / name).read_text(encoding="utf-8") for name in ("fleet.yaml", "segments.yaml"))


def staging_2():
    """Make the two files with a second staging cluster.

    Inputs:
        None.
    Returns:
        (fleet, segments) as read.
    Calls:
        sample_texts - Read the text of the two samples.
        yamlish.loads
        add_staging_2 - Add a second staging cluster to fleet.yaml: its line, its edge, one page and its pools.
        insert_after - Add lines after the one line that starts with a prefix.
    """
    fleet, seg = sample_texts()
    return yamlish.loads(add_staging_2(fleet)), yamlish.loads(insert_after(seg, "- staging", ["  - staging-2"]))


def the_samples():
    """Read the two samples.

    Inputs:
        None.
    Returns:
        (fleet, segments) as read.
    Calls:
        support.fleet_samples - Read the two sample files of the fleet as they are.
    """
    fleet, seg, _ = support.fleet_samples()
    return fleet, seg


def the_laptop():
    """Make the two files for a laptop.

    Inputs:
        None.
    Returns:
        (fleet, segments) as read.
    Calls:
        support.fleet_samples - Read the two sample files of the fleet as they are.
        laptop - Make the same two files for a laptop.
    """
    fleet, seg, _ = support.fleet_samples()
    return laptop(fleet, seg)


class World:
    """One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through."""

    def __init__(self, fleet, seg):
        """Render the fleet, read every firewall file, and work out what segments.yaml opens.

        Inputs:
            fleet: fleet.yaml, as read.
            seg: segments.yaml, as read.
        Returns:
            Nothing.
        Calls:
            data.load
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
            nm.read - Read a file the renderer wrote into its chains.
            self.files.items - Give one setting as a list of items separated by commas, each trimmed.
            network.network
        """
        self.rules, self.fleet, self.seg = data.load(support.repo_settings()), fleet, seg
        self.files = {path: text for path, text in plan.build(self.rules, fleet, seg).files.items() if path.endswith(".nft")}
        self.sets = {(path.split("/")[1], path.split("/")[3][:-4]): nm.read(text) for path, text in self.files.items()}
        flows, tunnels, _ = network.network(self.rules, fleet, seg)
        self.flows, self.tunnels = flows, {frozenset(pair) for pair in tunnels}
        gateways = fleet.get("gateways") or {}
        self.door = {c: {s["port"] for x in fleet["expose"] if x["cluster"] == c for s in gateways[x["via"]]["listeners"]} for c in fleet["clusters"]}
        self.machines = sorted(self.sets)

    def expected(self, pkt):
        """Say what the design says about a packet: whether it should get through.

        This is worked out from segments.yaml and fleet.yaml and from nothing the renderer wrote.

        Inputs:
            pkt: the packet.
        Returns:
            True when it should get through.
        Calls:
            None.
        """
        src, dst = pkt.src, pkt.dst
        if pkt.proto == "icmp":
            return pkt.icmp in KEPT_ICMP if src is None else src[0] == dst[0]
        if src is None and pkt.proto == "udp" and (pkt.sport, pkt.dport) == (67, 68):
            return True
        if src is None:
            if pkt.dport == 53 and pkt.proto in ("tcp", "udp") and dst[1] in self.fleet["dns"]["answer-on"]:
                return True
            if pkt.addr:
                return dst[1] != "ops"
            return pkt.proto == "tcp" and dst[1] == "worker" and pkt.dport in self.door[dst[0]]
        if src[0] == dst[0]:
            return True
        if pkt.proto == "tcp":
            return any((a, b, port) == (src[0], dst[0], pkt.dport) and (host == "-" or dst[1] == ("ops" if host == "ops" else "worker"))
                       for _, a, b, host, port in self.flows)
        return pkt.proto in ("esp", "udp") and (pkt.proto == "esp" or pkt.dport in (500, 4500)) and (src[1], dst[1]) == ("ops", "ops") and frozenset((src[0], dst[0])) in self.tunnels

    def probes(self):
        """Make every packet worth trying.

        The packets come from each machine, a pod and the outside, and go to each machine, on the ports and kinds that matter.

        Inputs:
            None.
        Returns:
            The packets.
        Calls:
            self.door.values
            nm.Packet - One packet to try: who sends it (None for a pod or for the outside), who gets it, and what it is.
        """
        ports = sorted({port for *_, port in self.flows} | {p for door in self.door.values() for p in door} | set(TCP_EXTRA))
        out = []
        for dst in self.machines:
            for src in [None, *self.machines]:
                out += [nm.Packet(src, dst, "tcp", dport=port) for port in ports]
                out += [nm.Packet(src, dst, "udp", dport=port) for port in UDP_PORTS]
                out += [nm.Packet(src, dst, "esp"), nm.Packet(src, dst, "icmp", icmp="echo-request"), nm.Packet(src, dst, "icmp", icmp="destination-unreachable")]
            out += [nm.Packet(None, dst, "tcp", dport=port, addr="10.42.3.4") for port in (10250, 6443, 443)]
            out += [nm.Packet(None, dst, "udp", sport=67, dport=68), nm.Packet(None, dst, "udp", dport=53, addr="10.42.3.4")]
        return out

    def wrong(self, sets=None, view="path"):
        """Find the packets that the rules treat differently from the design, as seen from one place.

        The views are the whole way (path), the receiver's input chain alone (arrives), the sender's output chain alone (leaves) and the forward chains of the two
        ops hosts alone (transit): each machine must keep the promise by itself, so that a machine whose neighbour has no rules is still safe.

        Inputs:
            sets: the chains to try, by kind of machine (default: those of the render).
            view: path, arrives, leaves or transit.
        Returns:
            A line for each packet where the model and the design disagree.
        Calls:
            self.expected - Say what the design says about a packet: whether it should get through.
            self.probes - Make every packet worth trying.
        """
        sets = sets or self.sets
        test = {"path": nm.delivered, "arrives": nm.arrives, "leaves": nm.leaves, "transit": nm.passes}[view]
        tunnel = lambda p: p.proto == "esp" or p.dport in (500, 4500) and p.proto == "udp"
        pick = {"path": lambda p: True, "arrives": lambda p: True, "leaves": lambda p: p.src is not None,
                "transit": lambda p: p.src is not None and p.src[0] != p.dst[0] and not tunnel(p)}[view]
        return [f"{view}: {p.src} -> {p.dst} {p.proto} {p.dport or p.icmp}: design {self.expected(p)}" for p in self.probes() if pick(p) and test(sets, p) != self.expected(p)]


def door_first(lines):
    """Move the rule of the front door to the top of the input chain.

    It goes above everything that refuses another segment.

    Inputs:
        lines: the lines of a firewall file.
    Returns:
        The lines with the change.
    Calls:
        None.
    """
    door = [line for line in lines if "front door" in line]
    rest = [line for line in lines if "front door" not in line]
    at = rest.index("    chain input {") + 3
    return rest[:at] + door + rest[at:]


def can_nft():
    """Say whether this machine has nft and lets a program make a network of its own to try it in.

    Inputs:
        None.
    Returns:
        True when `unshare -Urn nft -c` works.
    Calls:
        shutil.which - finds a program on PATH
        subprocess.run - runs an outside command and waits
    """
    if not shutil.which("nft") or not shutil.which("unshare"):
        return False
    probe = subprocess.run(["unshare", "-Urn", "nft", "-c", "-f", "/dev/null"], capture_output=True, check=False)
    return probe.returncode == 0


class ReaderTests(unittest.TestCase):
    """The reader of the rules does what nftables does with them: the first rule that matches decides, and the policy decides the rest."""

    def test_the_first_rule_that_matches_decides_and_the_policy_decides_the_rest(self):
        """The first rule that matches decides, and the policy decides the rest.

        An accept before a drop wins, a drop before an accept wins, and a packet that matches nothing gets the policy.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            nm.read - Read a file the renderer wrote into its chains.
            nm.Packet - One packet to try: who sends it (None for a pod or for the outside), who gets it, and what it is.
            self.assertEqual
        """
        text = ('chain input {\n type filter hook input priority filter; policy drop;\n ip saddr @members_a tcp dport 443 accept\n ip saddr @members_a drop\n'
                ' iifname { "lo", "cali*" } accept\n ip saddr { 10.42.0.0/16 } accept\n}\n')
        chain = nm.read(text)["input"]
        at = lambda **kw: nm.Packet(kw.pop("src", ("a", "worker")), ("b", "worker"), **kw)
        self.assertEqual(chain.verdict(at(dport=443)), "accept")
        self.assertEqual(chain.verdict(at(dport=80)), "drop")
        self.assertEqual(chain.verdict(at(src=None, dport=80)), "drop")
        self.assertEqual(chain.verdict(at(src=None, dport=80, iif="cali1234")), "accept")
        self.assertEqual(chain.verdict(at(src=None, dport=80, addr="10.42.1.1")), "accept")
        self.assertEqual(chain.verdict(at(src=None, dport=80, addr="10.43.1.1")), "drop")

    def test_a_rule_it_does_not_know_is_an_error_and_not_a_guess(self):
        """A word the renderer does not write, and a rule with no verdict, stop the reader.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            nm.compile_rule - Read one rule of the forms the renderer writes.
            nm.Packet - One packet to try: who sends it (None for a pod or for the outside), who gets it, and what it is.
        """
        for text in ("ip6 saddr @members_a accept", "ip saddr @members_a", "tcp flags syn accept", "ip saddr @mystery_a accept"):
            with self.assertRaises(ValueError, msg=text):
                nm.compile_rule(text).tests[0](nm.Packet(("a", "ops"), ("b", "ops")))


class WallTests(unittest.TestCase):
    """For each fleet, the rules of every kind of machine let through exactly the packets that segments.yaml and fleet.yaml say."""

    def test_the_samples_let_through_exactly_what_the_files_open(self):
        """The samples let through exactly what the files open.

        Over thousands of packets, the model and the design agree on the whole way and for each machine's own rules alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            World - One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through.
            the_samples - Read the two samples.
            self.assertGreater
            self.assertEqual
        """
        world = World(*the_samples())
        probes = world.probes()
        self.assertGreater(len(probes), 5000)
        for view in ("path", "arrives", "leaves", "transit"):
            self.assertEqual(world.wrong(view=view)[:5], [], view)
        across = [p for p in probes if p.src and p.src[0] != p.dst[0]]
        self.assertGreater(len([p for p in across if world.expected(p)]), 100)
        self.assertGreater(len([p for p in across if not world.expected(p)]), 3000)

    def test_a_second_staging_cluster_and_a_laptop_hold_as_well(self):
        """The same holds for a fleet of six clusters with a name that has a hyphen, and for the laptop's two.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            World - One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through.
            staging_2 - Make the two files with a second staging cluster.
            the_laptop - Make the two files for a laptop.
            self.assertIn
            self.assertEqual
        """
        six, two = World(*staging_2()), World(*the_laptop())
        self.assertIn(("staging-2", "worker"), six.sets)
        self.assertEqual(sorted({seg for seg, _ in two.sets}), ["dev", "mgmt"])
        for world in (six, two):
            for view in ("path", "arrives", "leaves", "transit"):
                self.assertEqual(world.wrong(view=view)[:5], [], view)

    def test_the_model_notices_when_a_rule_goes_missing_or_moves(self):
        """The model notices when a rule goes missing, moves or changes.

        Taking a rule away, changing a port, and putting the front door above the drops each make some view disagree with the design.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            World - One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through.
            the_samples - Read the two samples.
            self.assertNotEqual
            nm.read - Read a file the renderer wrote into its chains.
            self.subTest
            self.assertTrue
        """
        world = World(*the_samples())
        edits = [
            ("clusters/dev/firewall/worker.nft", lambda lines: [x for x in lines if 'comment "opening read"' not in x], ("path", "arrives")),
            ("clusters/dev/firewall/worker.nft", lambda lines: [x.replace("{ 443, 6443 }", "{ 443, 6444 }") for x in lines], ("path", "arrives")),
            ("clusters/staging/firewall/worker.nft", lambda lines: [x for x in lines if x.strip() != "ip saddr @members_prod drop"], ("arrives",)),
            ("clusters/dsop/firewall/ops.nft", lambda lines: [x for x in lines if "ip daddr @ops_dev udp dport" not in x], ("path", "leaves")),
            ("clusters/prod/firewall/worker.nft", door_first, ("arrives",)),
            ("clusters/mgmt/firewall/ops.nft", lambda lines: [x for x in lines if not ("ip daddr @edge_mgmt" in x and "opening events" in x)], ("transit",)),
        ]
        for path, edit, views in edits:
            lines = world.files[path].splitlines()
            changed = edit(lines)
            self.assertNotEqual(changed, lines, path)
            seg, role = path.split("/")[1], path.split("/")[3][:-4]
            broken = dict(world.sets)
            broken[(seg, role)] = nm.read("\n".join(changed) + "\n")
            for view in views:
                with self.subTest(path=path, view=view):
                    self.assertTrue(world.wrong(broken, view), "the model did not notice")


class RealNftTests(unittest.TestCase):
    """The real nft, in a network of its own, takes every file and keeps what the sets hold when a file is loaded again."""

    @classmethod
    def setUpClass(cls):
        """Find out whether nft can be tried here.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            can_nft - Say whether this machine has nft and lets a program make a network of its own to try it in.
            unittest.SkipTest
        """
        if not can_nft():
            raise unittest.SkipTest("nft, or a network namespace to try it in, is not available here")

    def test_nft_checks_every_file_of_the_samples_and_of_a_fleet_with_a_hyphen(self):
        """The real nft reads every file of the samples and of a fleet with a hyphen without complaint.

        `nft -c` reads each file without complaint, for the five clusters of the samples and for six with staging-2.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            World - One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through.
            the_samples - Read the two samples.
            staging_2 - Make the two files with a second staging cluster.
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            subprocess.run - runs an outside command and waits
            self.assertEqual
        """
        for name, world in (("samples", World(*the_samples())), ("six clusters", World(*staging_2()))):
            with tempfile.TemporaryDirectory() as tmp:
                for path, text in world.files.items():
                    where = Path(tmp) / path.replace("/", "_")
                    where.write_text(text, encoding="utf-8")
                    done = subprocess.run(["unshare", "-Urn", "nft", "-c", "-f", str(where)], capture_output=True, text=True, check=False)
                    self.assertEqual((done.returncode, done.stderr), (0, ""), f"{name}: {path}")

    def test_loading_a_file_again_keeps_the_machines_in_its_sets(self):
        """Loading a file again keeps the machines in its sets.

        Load a file, add two addresses to a set, load the file again, and the set still holds them while the rules are the file's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            World - One fleet, as a person wrote it, with what its rules say, what the model reads and a way to ask what should be let through.
            the_samples - Read the two samples.
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            subprocess.run - runs an outside command and waits
            self.assertEqual
            self.assertIn
            os.environ.get - reads an environment variable
        """
        world = World(*the_samples())
        with tempfile.TemporaryDirectory() as tmp:
            where = Path(tmp) / "ops.nft"
            where.write_text(world.files["clusters/dev/firewall/ops.nft"], encoding="utf-8")
            script = (f"nft -f {where} && nft add element inet jdub members_dev '{{ 10.0.1.1, 10.0.1.2 }}' && nft -f {where} && nft list set inet jdub members_dev "
                      f"&& nft list chain inet jdub input")
            done = subprocess.run(["unshare", "-Urn", "sh", "-c", script], capture_output=True, text=True, check=False)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertIn("elements = { 10.0.1.1, 10.0.1.2 }", done.stdout)
        self.assertIn('ip saddr @members_dsop tcp dport 443 accept comment "opening promote"', done.stdout)
        self.assertEqual(os.environ.get("JDUB_NOPE"), None)


if __name__ == "__main__":
    unittest.main()
