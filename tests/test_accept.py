"""The acceptance run.

That it reports truthfully (PASS, FAIL and SKIP each mean one thing), blocks what depends on a failure, and always cleans up.
"""
import datetime
import json
import unittest
from unittest import mock

from tests import support
from jdub import JdubError, accept
from jdub.proc import Result
from jdub.runtime_fake import FakeRuntime

NOW = datetime.datetime(2026, 11, 14, 19, 30, 0, tzinfo=datetime.timezone.utc)
NAMES = ["container runtime answers", "seed is on this machine", "standard comes up (one node)", "the network has no way out", "jdub status says running",
         "the ops host works", "data survives down and up", "idle memory is inside the budget", "destroy --purge leaves nothing",
         "local-dev comes up (three nodes)", "the cluster survives losing its first node", "the lost node rejoins", "destroy --purge leaves nothing (local-dev)"]


class Tweaked(FakeRuntime):
    """A fake runtime whose answers a test can change.

    Tweak(name, argv) may return a Result to use instead of the usual one.
    """

    tweak = None

    def exec(self, name, argv, timeout=60, stdin=None):
        """Run a command, or answer as the test says.

        Inputs:
            name: the container.
            argv: the command.
            timeout: seconds to wait.
            stdin: text to send.
        Returns:
            The result the test gave, or the usual one.
        Calls:
            self.tweak
        """
        if self.tweak is not None:
            got = self.tweak(name, list(argv))
            if got is not None:
                return got
        return super().exec(name, argv, timeout, stdin)


class Base(unittest.TestCase):
    """A lab, a clock and the lines shown."""

    def setUp(self):
        """Make the lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            support.Clock - A clock that moves only when something sleeps, so that a wait of five minutes takes no time in a test.
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.clock, self.lines = support.Clock(), []

    def run_all(self, rt=None, keep=False):
        """Run the whole acceptance and return its report.

        Inputs:
            rt: a runtime, default a seeded fake.
            keep: the --keep flag.
        Returns:
            The Report.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            accept.run
        """
        self.rt = rt or self.lab.runtime()
        return accept.run(self.lab.cfg, self.rt, self.lines.append, keep, self.clock.sleep, self.clock, lambda: NOW)

    def started(self, variant="standard", **runtime):
        """Make an Acceptance and start its cluster, so that one step can be tried alone.

        Inputs:
            variant: standard or local-dev.
            runtime: FakeRuntime arguments.
        Returns:
            The Acceptance.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            accept.Acceptance
            self.acc.start
        """
        self.rt = self.lab.runtime(**runtime)
        self.rt.__class__ = Tweaked
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "true"
        self.acc = accept.Acceptance(self.lab.cfg, self.rt, self.lines.append, self.clock.sleep, self.clock, lambda: NOW)
        self.acc.start(variant)
        return self.acc

    def nothing_left(self):
        """Assert that the runtime holds nothing and the state folder has no trace of the cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertFalse
            self.lab.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
        """
        self.assertEqual((self.rt.state["containers"], self.rt.state["volumes"], self.rt.state["networks"]), ({}, {}, {}))
        self.assertFalse((self.lab.cfg.state_dir() / "jdub-accept").exists())


class RunTests(Base):
    """The whole run."""

    def test_everything_passes_on_the_fake(self):
        """Thirteen checks, in order, all PASS; the verdict says passed; nothing is left behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.assertEqual
            self.assertTrue
            self.nothing_left - Assert that the runtime holds nothing and the state folder has no trace of the cluster.
        """
        report = self.run_all()
        self.assertEqual([s["name"] for s in report.steps], NAMES)
        self.assertEqual([s["status"] for s in report.steps], ["PASS"] * 13)
        self.assertTrue(report.ok)
        self.assertEqual(report.counts(), {"PASS": 13, "FAIL": 0, "SKIP": 0})
        self.assertTrue(report.text().endswith("13 passed, 0 failed, 0 skipped: milestone M1 acceptance PASSED"))
        self.assertEqual(report.runtime, "fake 0.0")
        self.nothing_left()

    def test_your_own_configuration_is_not_read(self):
        """The run proves what JDUB makes.

        Files in your configuration folder, even a broken one, change nothing and are not opened.

        A file that switches the registry and the DNS off, opens the network and asks for three nodes is there, and so is a broken file for the cluster of the run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.assertEqual
            self.assertTrue
        """
        folder = self.lab.root / "iac" / "config"
        (folder / "clusters" / "jdub-accept").mkdir(parents=True)
        (folder / "all.yaml").write_text("schemaVersion: 1\nkind: config\ncluster:\n  nodes: 3\n  domain: mine.example\nnetwork:\n  isolated: false\n"
                                         "programs:\n  ops-registry: {enabled: false}\n  ops-dns: {enabled: false}\n", encoding="utf-8")
        (folder / "clusters" / "jdub-accept" / "cluster.yaml").write_text("cluster: [this is not YAML\n", encoding="utf-8")
        report = self.run_all()
        self.assertEqual([s["status"] for s in report.steps], ["PASS"] * 13)
        self.assertTrue(any("no kubeconfig was written" in line for line in self.lines))

    def test_the_memory_table_is_in_the_report(self):
        """The idle figures are kept, shown in the text, and written to the data.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.assertEqual
            self.assertIn
        """
        report = self.run_all()
        self.assertEqual((report.memory["total_mib"], report.memory["settled"]), (584.0, True))
        self.assertIn("memory in use by jdub-accept (idle)", report.text())
        self.assertEqual(report.data()["memory"]["total_mib"], 584.0)

    def test_the_network_is_made_with_no_way_out(self):
        """The run forces JDUB_NETWORK_INTERNAL, whatever the settings say.

        It tells the user nothing was published.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.assertTrue
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "0"
        self.run_all()
        self.assertTrue(any("no kubeconfig was written" in l for l in self.lines))

    def test_save_writes_a_text_and_a_json_report(self):
        """Both files are in ci-out/, named by milestone and time, and the JSON agrees with the report.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            accept.save
            self.assertEqual
            json.loads - parses JSON text
        """
        report = self.run_all()
        text_path, json_path = accept.save(self.lab.cfg, report)
        self.assertEqual((text_path.name, json_path.name), ("accept-M1-20261114T193000Z.txt", "accept-M1-20261114T193000Z.json"))
        self.assertEqual(text_path.parent, self.lab.root / "ci-out")
        self.assertEqual(text_path.read_text(encoding="utf-8"), report.text() + "\n")
        data = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual((data["ok"], data["milestone"], len(data["steps"]), data["counts"]["PASS"]), (True, "M1", 13, 13))

    def test_keep_leaves_the_cluster_of_three(self):
        """With --keep the last check is not run and the cluster of three stays.

        The line says how to remove it, so that it can be looked at first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.assertEqual
            self.assertIn
        """
        report = self.run_all(keep=True)
        self.assertEqual([s["name"] for s in report.steps], NAMES[:-1])
        self.assertEqual(len([n for n in self.rt.state["containers"] if "node" in n]), 3)
        self.assertIn("--keep: the cluster jdub-accept is left running; 'jdub destroy --purge --name jdub-accept' removes it", self.lines)

    def test_your_own_cluster_is_never_the_one_removed(self):
        """A JDUB_ACCEPT_CLUSTER that names the user's own cluster is refused before anything is touched.

        The user's own cluster is the one 'jdub up' makes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.run_all - Run the whole acceptance and return its report.
            self.assertIn
            self.assertEqual
        """
        self.lab.cfg.values["JDUB_ACCEPT_CLUSTER"] = "jdub-local"
        with self.assertRaises(JdubError) as caught:
            self.run_all()
        self.assertIn("give it another name", str(caught.exception))
        self.assertEqual(self.rt.state["containers"], {})

    def test_what_an_interrupted_run_left_is_removed_first(self):
        """What a stopped run left is removed first, so the next run does not refuse its cluster of one.

        A cluster of three left by a run that was stopped must not make the next run refuse.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.lines.clear
            accept.run
            self.assertIn
            self.assertTrue
            self.nothing_left - Assert that the runtime holds nothing and the state folder has no trace of the cluster.
        """
        self.started("local-dev")
        self.lines.clear()
        report = accept.run(self.lab.cfg, self.rt, self.lines.append, False, self.clock.sleep, self.clock, lambda: NOW)
        self.assertIn("removing what an earlier acceptance run left in jdub-accept", self.lines)
        self.assertTrue(report.ok)
        self.nothing_left()

    def test_a_machine_without_the_seed(self):
        """The seed check fails with the command to run, and what needs a cluster is skipped with a reason.

        The verdict is FAILED.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
            self.assertIn
            self.assertFalse
            self.assertTrue
        """
        report = self.run_all(self.lab.runtime(seeded=False))
        self.assertEqual([s["status"] for s in report.steps], ["PASS", "FAIL"] + ["SKIP"] * 11)
        self.assertIn("jdub seed build", report.steps[1]["detail"])
        self.assertEqual(report.steps[2]["detail"], "an earlier check failed")
        self.assertFalse(report.ok)
        self.assertTrue(report.text().endswith("milestone M1 acceptance FAILED"))
        self.assertEqual(self.rt.state["containers"], {})

    def test_a_runtime_that_does_not_answer(self):
        """The first check fails, nothing else is tried, and the report says the runtime was not reached.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
            self.assertIn
        """
        report = self.run_all(self.lab.runtime(fail=["info"]))
        self.assertEqual([s["status"] for s in report.steps], ["FAIL"] + ["SKIP"] * 12)
        self.assertIn("container runtime: not reached", report.text())

    def test_a_failed_start_blocks_what_needs_it_and_still_cleans_up(self):
        """When standard fails to come up, the five checks that need it are skipped and the removal still runs.

        local-dev is tried too (it can fail the same way), and nothing is left.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
            self.assertIn
            self.assertFalse
            self.nothing_left - Assert that the runtime holds nothing and the state folder has no trace of the cluster.
        """
        report = self.run_all(self.lab.runtime(fail=["create:jdub-accept-node-1"]))
        self.assertEqual([s["status"] for s in report.steps],
                         ["PASS", "PASS", "FAIL"] + ["SKIP"] * 5 + ["PASS", "FAIL", "SKIP", "SKIP", "PASS"])
        self.assertIn("injected failure for jdub-accept-node-1", report.steps[2]["detail"])
        self.assertFalse(report.ok)
        self.nothing_left()

    def test_a_cleanup_that_fails_is_a_line_not_a_crash(self):
        """If removal itself breaks, the run still ends with a report that says the cleanup did not finish.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_all - Run the whole acceptance and return its report.
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertTrue
            self.assertFalse
            self.assertEqual
        """
        report = self.run_all(self.lab.runtime(fail=["rm"]))
        self.assertTrue(any(l.startswith("cleanup of jdub-accept did not finish") for l in self.lines))
        self.assertFalse(report.ok)
        self.assertEqual(len(report.steps), 13)


class StepTests(Base):
    """Each check on its own, with the answer it must give for each way things can be."""

    def test_isolation(self):
        """The isolation check passes when the probe fails, and fails when the probe got out.

        It also fails when the network is not isolated, and is skipped when there is no wget.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
            Result
            self.assertIn
            mock.patch.object
        """
        acc = self.started()
        self.assertEqual(acc.isolated()[0], "PASS")
        self.rt.tweak = lambda name, argv: Result(0, "reached", "") if argv[0] == "wget" else None
        word, detail = acc.isolated()
        self.assertEqual(word, "FAIL")
        self.assertIn("a node reached http://1.1.1.1/", detail)
        self.rt.tweak = lambda name, argv: Result(127, "", "wget: not found") if argv[0] == "wget" else None
        word, detail = acc.isolated()
        self.assertEqual(word, "SKIP")
        self.assertIn("no wget", detail)
        self.rt.tweak = None
        with mock.patch.object(self.rt, "network_internal", lambda name: False):
            word, detail = acc.isolated()
        self.assertEqual((word, detail), ("FAIL", "the network jdub-accept-net was not made with no way out"))

    def test_status_must_say_running(self):
        """With one of three nodes stopped it says degraded, and that fails the check.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
            self.assertIn
        """
        acc = self.started("local-dev")
        self.assertEqual(acc.state()[0], "PASS")
        acc.ctx.nodes.stop("jdub-accept", ["jdub-accept-node-3"])
        word, detail = acc.state()
        self.assertEqual(word, "FAIL")
        self.assertIn("state degraded, 2 of 3 node(s) ready", detail)

    def test_ops_pass(self):
        """The registry answers, the DNS gives the configured address, the object store runs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
        """
        word, detail = self.started().ops()
        self.assertEqual(word, "PASS")
        self.assertEqual(detail, "the registry answers; the DNS answers check.jdub.localhost with 127.0.0.1; the object store runs")

    def test_ops_fail_when_an_answer_is_wrong(self):
        """A registry that does not say {} and a DNS that gives another address fail, with what was seen.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            Result
            self.assertEqual
            self.assertIn
        """
        acc = self.started()
        self.rt.tweak = lambda name, argv: Result(0, "<html>", "") if argv[0] == "wget" and "registry" in name else None
        self.assertEqual(acc.ops()[0], "FAIL")
        self.rt.tweak = lambda name, argv: Result(0, "Name:\tx\nAddress: 9.9.9.9\n", "") if argv[0] == "nslookup" else None
        word, detail = acc.ops()
        self.assertEqual(word, "FAIL")
        self.assertIn("did not answer check.jdub.localhost with 127.0.0.1", detail)

    def test_ops_skip_when_a_tool_is_not_in_the_image(self):
        """A missing wget or nslookup is SKIP and is named, never a pass.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            Result
            self.assertEqual
        """
        acc = self.started()
        self.rt.tweak = lambda name, argv: Result(1, "", "wget: applet not found") if argv[0] == "wget" else (Result(127, "", "") if argv[0] == "nslookup" else None)
        word, detail = acc.ops()
        self.assertEqual(word, "SKIP")
        self.assertEqual(detail, "the object store runs; not checked: registry (no wget in its image), DNS (no nslookup in the node image)")

    def test_ops_fail_when_a_service_is_down_or_missing(self):
        """A stopped object store and a container that does not exist are failures.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.rt.stop
            self.assertEqual
            self.rt.remove
        """
        acc = self.started()
        self.rt.stop("jdub-accept-garage")
        self.assertEqual(acc.ops(), ("FAIL", "the object store is not running"))
        self.rt.remove("jdub-accept-dns")
        self.assertEqual(acc.ops(), ("FAIL", "the cluster has no container for: dns"))

    def test_data_survives(self):
        """PASS when the config map is back after down and up.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
            self.assertIn
        """
        word, detail = self.started().keeps_data()
        self.assertEqual(word, "PASS")
        self.assertIn("the config map written before was still there", detail)

    def test_data_that_is_gone_fails(self):
        """A config map that is missing after up is a failure, and says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            mock.patch.object
            self.assertEqual
            self.assertIn
        """
        acc = self.started()
        original = accept.lifecycle.down

        def forgetful(ctx):
            """Stop the cluster and lose its data."""
            original(ctx)
            for volume in self.rt.state["volumes"].values():
                volume.pop("configmaps", None)

        with mock.patch.object(accept.lifecycle, "down", forgetful):
            word, detail = acc.keeps_data()
        self.assertEqual(word, "FAIL")
        self.assertIn("is gone after 'up'", detail)

    def test_a_write_that_fails_is_reported_with_the_reason(self):
        """kubectl's own words are in the finding.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            Result
            self.assertEqual
        """
        acc = self.started()
        self.rt.tweak = lambda name, argv: Result(1, "", "boom") if argv[:2] == ["kubectl", "create"] else None
        self.assertEqual(acc.keeps_data(), ("FAIL", "kubectl could not write a config map: boom"))

    def test_idle_memory_against_the_budget(self):
        """Inside the budget passes; over it fails, and the table is kept either way.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
        """
        acc = self.started()
        word, detail = acc.idle()
        self.assertEqual((word, detail), ("PASS", "584 MiB of the 6144 MiB budget for the whole platform; 5560 MiB are left"))
        self.lab.cfg.values["JDUB_MEMORY_TARGET_MB"] = "100"
        self.assertEqual(acc.idle()[0], "FAIL")
        self.assertEqual(acc.report.memory["budget_mib"], 100)

    def test_remove_checks_that_nothing_is_left(self):
        """A volume that survives is named in the failure.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            mock.patch.object
            self.assertEqual
            self.assertIn
        """
        acc = self.started()
        with mock.patch.object(self.rt, "volume_remove", lambda name: None):
            word, detail = acc.remove()
        self.assertEqual(word, "FAIL")
        self.assertIn("left behind: ", detail)
        self.assertIn("jdub-accept-node-1-data", detail)

    def test_remove_with_no_cluster(self):
        """Nothing was made, so it is SKIP and says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            accept.Acceptance
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
        """
        acc = accept.Acceptance(self.lab.cfg, self.lab.runtime(), print, self.clock.sleep, self.clock, lambda: NOW)
        self.assertEqual(acc.remove(), ("SKIP", "no cluster was made"))

    def test_failover_and_rejoin(self):
        """With two of three up, losing the first node leaves the API answering through the second.

        Starting it again makes all three ready.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.assertEqual
            self.assertIn
        """
        acc = self.started("local-dev")
        word, detail = acc.failover()
        self.assertEqual(word, "PASS")
        self.assertIn("jdub-accept-node-1 stopped, and the API answered through jdub-accept-node-2", detail)
        self.assertEqual(acc.rejoin()[0], "PASS")
        self.assertEqual(acc.state()[0], "PASS")

    def test_failover_fails_when_the_quorum_is_lost(self):
        """When a second node is already down, losing the first leaves one of three and no API.

        After JDUB_FAILOVER_WAIT the check fails.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.started - Make an Acceptance and start its cluster, so that one step can be tried alone.
            self.rt.stop
            self.assertEqual
            self.assertIn
        """
        self.lab.cfg.values["JDUB_FAILOVER_WAIT"] = "5"
        acc = self.started("local-dev")
        self.rt.stop("jdub-accept-node-2")
        word, detail = acc.failover()
        self.assertEqual(word, "FAIL")
        self.assertIn("5 seconds after jdub-accept-node-1 stopped the API still does not answer through another node", detail)


class HelperTests(Base):
    """The small parts."""

    def acceptance(self):
        """Make an Acceptance that has not started anything.

        Inputs:
            None.
        Returns:
            The Acceptance.
        Calls:
            accept.Acceptance
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
        """
        return accept.Acceptance(self.lab.cfg, self.lab.runtime(), self.lines.append, self.clock.sleep, self.clock, lambda: NOW)

    def test_check_turns_errors_into_failures(self):
        """A JdubError becomes its message and any other surprise becomes a line that names it.

        Neither stops the run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.acceptance - Make an Acceptance that has not started anything.
            JdubError
            ValueError
            self.assertFalse
            self.assertEqual
        """
        acc = self.acceptance()

        def refuse():
            """Fail the way JDUB does."""
            raise JdubError("no way")

        def surprise():
            """Fail the way a bug does."""
            raise ValueError("odd")

        self.assertFalse(acc.check("one", refuse, needs=False))
        self.assertFalse(acc.check("two", surprise, needs=False))
        self.assertEqual([(s["status"], s["detail"]) for s in acc.report.steps], [("FAIL", "no way"), ("FAIL", "unexpected ValueError: odd")])

    def test_a_failure_blocks_only_what_needs_it(self):
        """After a FAIL a check that needs a cluster is skipped; one that does not is run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.acceptance - Make an Acceptance that has not started anything.
            self.assertEqual
        """
        acc = self.acceptance()
        acc.check("breaks", lambda: ("FAIL", "x"))
        acc.check("needs a cluster", lambda: ("PASS", "ran"))
        acc.check("does not", lambda: ("PASS", "ran"), needs=False)
        self.assertEqual([s["status"] for s in acc.report.steps], ["FAIL", "SKIP", "PASS"])

    def test_a_skip_is_not_a_pass(self):
        """A run with a SKIP and no FAIL is ok, but the verdict says some checks were skipped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.acceptance - Make an Acceptance that has not started anything.
            self.assertTrue
        """
        acc = self.acceptance()
        acc.check("a", lambda: ("PASS", "x"))
        acc.check("b", lambda: ("SKIP", "no tool"))
        self.assertTrue(acc.report.ok)
        self.assertTrue(acc.report.text().endswith("1 passed, 0 failed, 1 skipped: milestone M1 acceptance PASSED, but some checks were skipped"))

    def test_missing_tool(self):
        """Exit 126 and 127 and the runtimes' own words for 'no such program' count as a missing tool.

        An ordinary failure does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            accept.missing_tool
            Result
            self.assertFalse
        """
        self.assertTrue(accept.missing_tool(Result(127, "", "")))
        self.assertTrue(accept.missing_tool(Result(126, "", "")))
        self.assertTrue(accept.missing_tool(Result(1, "", 'exec: "wget": executable file not found in $PATH')))
        self.assertTrue(accept.missing_tool(Result(1, "", "wget: applet not found")))
        self.assertFalse(accept.missing_tool(Result(1, "", "connection refused")))
        self.assertFalse(accept.missing_tool(Result(0, "ok", "")))

    def test_runtime_step_mentions_a_small_machine(self):
        """It reports the runtime, and says when the memory is under the minimum.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.acceptance - Make an Acceptance that has not started anything.
            self.assertEqual
            accept.runtime_step
            self.assertTrue
        """
        acc = self.acceptance()
        self.assertEqual(accept.runtime_step(acc), ("PASS", "fake 0.0, cgroup v2, 8.0 GB for containers, 4 processors, x86_64"))
        info = acc.rt.info()
        acc.rt.info = lambda: dict(info, memory_bytes=2 * 1024 ** 3)
        self.assertTrue(accept.runtime_step(acc)[1].endswith("(a cluster is happier with more)"))


if __name__ == "__main__":
    unittest.main()
