"""jdub status and jdub measure: what they collect, how it reads, and that they cope with a cluster that is not there."""
import json
import unittest

from tests import support
from jdub import JdubError, lifecycle, measure, status
from jdub.runtime_fake import FakeRuntime

TEXT_ABSENT = """cluster jdub-local: standard, one node (logical)
state: absent
runtime: fake 0.0
nodes: jdub-local-node-1 missing
kubeconfig: none (jdub kubectl works without it)
seed: complete
jdub 0.1.0 (milestone M1)"""


class Dying(FakeRuntime):
    """A runtime on which the DNS container starts and then stops."""

    def start(self, name):
        """Start the container and stop the DNS one again at once.

        Inputs:
            name: the container.
        Returns:
            Nothing.
        Calls:
            self.move - Change the state of a container.
        """
        super().start(name)
        if name.endswith("-dns"):
            self.move(name, "exited")


class Base(unittest.TestCase):
    """A lab, a runtime and a context."""

    def setUp(self):
        """Make the lab and the context.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)

    def make(self, wanted="standard", **runtime):
        """Make the runtime and the context.

        Inputs:
            wanted: the variant.
            runtime: FakeRuntime arguments.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
        """
        self.rt = self.lab.runtime(**runtime)
        self.ctx, self.lines, self.clock = self.lab.context(self.rt, wanted)


class StatusTests(Base):
    """The states a cluster can be in, and how each is shown."""

    def test_absent(self):
        """Nothing made yet: the state is absent, every node is missing, and the seed is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            status.collect
            self.assertEqual
            status.render
        """
        self.make()
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["nodes"], data["services"], data["serving"], data["ready"]), ("absent", {"jdub-local-node-1": "missing"}, {}, False, 0))
        self.assertEqual(status.render(data), TEXT_ABSENT)

    def test_absent_names_the_other_clusters_that_are_here(self):
        """Absent lists the other clusters that are here.

        When the cluster asked for is not there but others are, status lists them, so that a person knows what to name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            lifecycle.up
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make()
        other, _, _ = self.lab.context(self.rt, "standard", "test")
        lifecycle.up(other)
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["others"]), ("absent", ["test"]))
        self.assertIn("clusters here: test (add --name NAME to pick one)", status.render(data))
        self.assertEqual(status.collect(other)["others"], [])

    def test_running(self):
        """After up everything is there, and the JSON has the keys a program can rely on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            status.collect
            self.assertEqual
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
            json.loads - parses JSON text
            status.to_json
            self.assertIn
            status.render
        """
        self.make()
        lifecycle.up(self.ctx)
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["ready"], data["serving"]), ("running", 1, True))
        self.assertEqual(data["services"], {"registry": "running", "object-store": "running", "dns": "running"})
        self.assertEqual(data["nodes"], {"jdub-local-node-1": "Ready"})
        self.assertEqual(data["kubeconfig"], str(self.ctx.kubeconfig_path()))
        self.assertEqual((data["logical"], data["substrate"], data["version"], data["milestone"], data["problem"]), (True, "container", "0.1.0", "M1", ""))
        self.assertEqual(sorted(json.loads(status.to_json(data))), sorted(["cluster", "profile", "shape", "logical", "substrate", "runtime", "state", "ready",
                                                                           "serving", "nodes", "services", "kubeconfig", "seed", "version", "milestone", "problem", "others"]))
        self.assertIn("state: running (1 node(s) ready, API answering)", status.render(data))
        self.assertIn("ops host: registry running, object-store running, dns running", status.render(data))

    def test_stopped(self):
        """After down: stopped, nodes stopped, the API is not asked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.down
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make()
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["nodes"], data["serving"]), ("stopped", {"jdub-local-node-1": "stopped"}, False))
        self.assertIn("state: stopped\n", status.render(data))

    def test_degraded_when_a_node_is_down(self):
        """Two of three nodes up: the API answers, and the state is degraded, with the stopped node named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.ctx.nodes.stop
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.ctx.nodes.stop("jdub-local", ["jdub-local-node-3"])
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["ready"], data["serving"]), ("degraded", 2, True))
        self.assertEqual(data["nodes"], {"jdub-local-node-1": "Ready", "jdub-local-node-2": "Ready", "jdub-local-node-3": "stopped"})
        self.assertIn("state: degraded (2 node(s) ready, API answering)", status.render(data))

    def test_degraded_without_a_quorum(self):
        """Two of three stopped: nothing answers, and the text says the API is not answering.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.ctx.nodes.stop
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.ctx.nodes.stop("jdub-local", ["jdub-local-node-2", "jdub-local-node-3"])
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["serving"], data["ready"]), ("degraded", False, 0))
        self.assertIn("(0 node(s) ready, API not answering)", status.render(data))

    def test_degraded_when_an_ops_service_is_down(self):
        """The cluster answers but the DNS container stopped, so it is not called running.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            lifecycle.up
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.rt = self.lab.runtime()
        self.rt.__class__ = Dying
        self.ctx, self.lines, self.clock = self.lab.context(self.rt)
        lifecycle.up(self.ctx)
        data = status.collect(self.ctx)
        self.assertEqual((data["state"], data["services"]["dns"]), ("degraded", "stopped"))
        self.assertIn("dns stopped", status.render(data))

    def test_an_unreachable_runtime_is_a_state_not_a_crash(self):
        """If the runtime does not answer, the state is unknown, the problem is said, and the exit is clean.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.rt.fail.add - Add a file to the plan.
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make()
        self.rt.fail.add("info")
        data = status.collect(self.ctx)
        self.assertEqual(data["state"], "unknown")
        self.assertIn("injected failure", data["problem"])
        self.assertEqual(status.render(data).splitlines()[1].split(". ")[0], "state: unknown")

    def test_the_seed_is_reported(self):
        """A machine without the seed lists what is missing and the two ways to get it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            status.collect
            self.assertEqual
            self.assertIn
            status.render
        """
        self.make(seeded=False)
        data = status.collect(self.ctx)
        self.assertEqual(data["seed"], {"ready": False, "missing": ["k3s", "registry", "garage", "coredns", "k3s-airgap"]})
        self.assertIn("seed: missing k3s, registry, garage, coredns, k3s-airgap ('jdub seed build' with internet, or 'jdub seed load FOLDER' without)", status.render(data))


class MeasureTests(Base):
    """The idle-memory table."""

    def test_rows_total_and_budget(self):
        """Servers first, then the ops host; a total; what is left of the budget.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            measure.collect
            self.assertEqual
            measure.render
            self.assertIn
            self.assertNotIn
        """
        self.make()
        lifecycle.up(self.ctx)
        data = measure.collect(self.ctx)
        self.assertEqual([(r["name"], r["role"], r["mib"]) for r in data["rows"]],
                         [("jdub-local-node-1", "server", 520.0), ("jdub-local-registry", "registry", 14.0), ("jdub-local-garage", "object-store", 38.0), ("jdub-local-dns", "dns", 12.0)])
        self.assertEqual((data["total_mib"], data["budget_mib"], data["left_mib"], data["within"], data["settled"]), (584.0, 6144, 5560.0, True, False))
        text = measure.render(data)
        self.assertIn("(right now; 'jdub measure --settle' waits for idle)", text)
        self.assertIn("total", text)
        self.assertIn("5560.0 MiB", text)
        self.assertNotIn("over the budget", text)

    def test_three_nodes_come_first_in_name_order(self):
        """All three servers precede the ops host.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            measure.collect
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual([r["role"] for r in measure.collect(self.ctx)["rows"]], ["server"] * 3 + ["registry", "object-store", "dns"])

    def test_over_the_budget_is_said(self):
        """A budget below the use says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            measure.collect
            self.assertFalse
            self.assertEqual
            self.assertIn
            measure.render
        """
        self.lab.cfg.values["JDUB_MEMORY_TARGET_MB"] = "500"
        self.make()
        lifecycle.up(self.ctx)
        data = measure.collect(self.ctx)
        self.assertFalse(data["within"])
        self.assertEqual(data["left_mib"], -84.0)
        self.assertIn("(over the budget)", measure.render(data))

    def test_settle_waits_first(self):
        """With --settle the clock moves by JDUB_SETTLE_SECONDS before the figures are read.

        The table says idle.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            measure.collect
            self.assertEqual
            self.assertTrue
            self.assertIn
            measure.render
        """
        self.lab.cfg.values["JDUB_SETTLE_SECONDS"] = "60"
        self.make()
        lifecycle.up(self.ctx)
        before = self.clock.now
        data = measure.collect(self.ctx, settle=True)
        self.assertEqual(self.clock.now - before, 60)
        self.assertTrue(data["settled"])
        self.assertIn("(idle)", measure.render(data))
        self.assertIn("waiting 60 seconds so that the cluster is idle", self.lines)

    def test_nothing_running(self):
        """A stopped cluster has nothing to measure; the error says what to run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.down
            self.assertRaises
            measure.collect
            self.assertIn
        """
        self.make()
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        with self.assertRaises(JdubError) as caught:
            measure.collect(self.ctx)
        self.assertIn("nothing to measure", str(caught.exception))
        self.assertIn("jdub up", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
