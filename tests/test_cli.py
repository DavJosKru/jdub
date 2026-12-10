"""The jdub command line: exit codes, the one-line failure format SAM depends on, the words that pass through to kubectl, and a real process."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from tests import support
from jdub import JdubError, __main__ as entry, cli
from jdub.runtime import CliRuntime
from jdub.runtime_fake import FakeRuntime

PIPELINE = "jdub: open failed: the pipeline arrives with milestone M2 (Flux and Gitea); until then 'jdub kubectl' works on the cluster\n"


class Broken(FakeRuntime):
    """A runtime whose first question goes wrong in the way a test says."""

    problem = RuntimeError("boom")

    def info(self):
        """Fail.

        Inputs:
            None.
        Returns:
            Nothing. It raises the error the test set.
        Calls:
            None.
        """
        raise self.problem


class Base(unittest.TestCase):
    """A lab with a seeded fake runtime."""

    def setUp(self):
        """Make them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.rt = self.lab.runtime()

    def cli(self, *argv, **more):
        """Run a command on the lab's runtime.

        Inputs:
            argv: the words.
            more: arguments of Lab.cli.
        Returns:
            (code, out, err).
        Calls:
            self.lab.cli
        """
        more.setdefault("rt", self.rt)
        return self.lab.cli(*argv, **more)


class ExitCodeTests(Base):
    """What each kind of ending returns."""

    def test_version(self):
        """One line on the standard output, exit 0: SAM reads it to know that a jdub is there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cli
        """
        self.assertEqual(self.cli("--version"), (0, "jdub 0.1.0\n", ""))

    def test_a_command_that_does_not_exist_is_2(self):
        """argparse's own exit code, with its message on the error output.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.cli("frobnicate")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("invalid choice: 'frobnicate'", err)
        self.assertEqual(self.cli()[0], 2)
        self.assertEqual(self.cli("open", "nothing")[0], 2)
        self.assertEqual(self.cli("--runtime", "xyz", "up")[0], 2)

    def test_up_then_the_rest(self):
        """up (with SAM's words), status, down, status: 0, 0, 0 and 1 (a stopped cluster is not running).

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, out, err = self.cli("up", "--profile", "A")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.rstrip().endswith("cluster ready"))
        code, out, _ = self.cli("status")
        self.assertEqual(code, 0)
        self.assertIn("state: running (1 node(s) ready, API answering)", out)
        self.assertEqual(self.cli("down")[0], 0)
        code, out, _ = self.cli("status")
        self.assertEqual(code, 1)
        self.assertIn("state: stopped", out)
        self.assertEqual(self.cli("destroy")[0], 0)

    def test_status_json_is_json(self):
        """A program can read it, and the exit code still says whether the cluster runs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            json.loads - parses JSON text
        """
        self.cli("up")
        code, out, _ = self.cli("status", "--json")
        self.assertEqual((code, json.loads(out)["state"], json.loads(out)["ready"]), (0, "running", 1))
        self.cli("down")
        code, out, _ = self.cli("status", "--json")
        self.assertEqual((code, json.loads(out)["state"]), (1, "stopped"))

    def test_status_of_an_unreachable_runtime(self):
        """The command answers instead of failing: state unknown, with the reason, and exit 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            FakeRuntime
            self.assertEqual
            self.assertIn
            json.loads - parses JSON text
        """
        code, out, err = self.cli("status", rt=FakeRuntime(fail=["info"]))
        self.assertEqual((code, err), (1, ""))
        self.assertIn("state: unknown. ", out)
        code, out, _ = self.cli("status", "--json", rt=FakeRuntime(fail=["info"]))
        self.assertEqual((code, json.loads(out)["state"]), (1, "unknown"))

    def test_status_of_a_profile_that_does_not_exist(self):
        """Without --json it fails in the usual form; with --json it still prints JSON.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertTrue
            self.assertIn
            json.loads - parses JSON text
        """
        code, out, err = self.cli("status", "--profile", "Z")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("jdub: status failed: there is no profile 'Z'"))
        code, out, _ = self.cli("status", "--profile", "Z", "--json")
        self.assertEqual(code, 1)
        self.assertIn("there is no profile 'Z'", json.loads(out)["problem"])


class FailureFormatTests(Base):
    """Every failure is `jdub: COMMAND failed: WHY` on one line, exit 1: SAM shows that line to the person."""

    def test_one_line_with_the_command_and_the_reason(self):
        """On a machine without the seed, progress is on standard output and the failure is one error line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, out, err = self.cli("up", rt=self.lab.runtime(seeded=False))
        self.assertEqual(code, 1)
        self.assertEqual(err.count("\n"), 1)
        self.assertTrue(err.startswith("jdub: up failed: this machine does not have what a cluster is made from"))
        self.assertIn("container runtime: fake 0.0", out)

    def test_every_command_uses_its_own_name(self):
        """The word after 'jdub:' is the command that failed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertTrue
        """
        for words, expect in ((("kubectl", "get", "nodes"), "kubectl"), (("measure",), "measure"), (("seed", "load"), "seed")):
            code, _, err = self.cli(*words)
            self.assertEqual(code, 1)
            self.assertTrue(err.startswith(f"jdub: {expect} failed: "), err)

    def test_later_milestones_say_so(self):
        """open pipeline and test run give SAM's buttons an honest line instead of 'unknown command'.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cli
            self.assertTrue
        """
        self.assertEqual(self.cli("open", "pipeline", "--print"), (69, "", PIPELINE))
        code, out, err = self.cli("test", "run", "--project", "x", "--json")
        self.assertEqual((code, out), (69, ""))
        self.assertTrue(err.startswith("jdub: test failed: testing an app on the cluster arrives with milestone M9"))

    def test_a_bug_is_one_line_too(self):
        """An unexpected exception is named in one line, with how to see more; JDUB_DEBUG shows the traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            Broken - A runtime whose first question goes wrong in the way a test says.
            self.assertEqual
            self.assertRaises
        """
        code, _, err = self.cli("up", rt=Broken())
        self.assertEqual((code, err), (1, "jdub: up failed: unexpected RuntimeError: boom (set JDUB_DEBUG=1 for the details)\n"))
        with self.assertRaises(RuntimeError):
            self.cli("up", rt=Broken(), JDUB_DEBUG="1")

    def test_ctrl_c(self):
        """130, like a shell, and a short line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Broken - A runtime whose first question goes wrong in the way a test says.
            KeyboardInterrupt
            self.assertEqual
            self.cli
        """
        broken = Broken()
        broken.problem = KeyboardInterrupt()
        self.assertEqual(self.cli("up", rt=broken), (130, "profile: standard: one node (logical), k3s in containers\n", "jdub: up was interrupted\n"))


class DestroyTests(Base):
    """--purge asks first."""

    def setUp(self):
        """Make a cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
        """
        super().setUp()
        self.cli("up")

    def test_purge_needs_yes_when_there_is_no_terminal(self):
        """A script cannot be asked, so it must say --yes; nothing is removed without it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        code, _, err = self.cli("destroy", "--purge")
        self.assertEqual(code, 1)
        self.assertEqual(err, "jdub: destroy failed: --purge removes all the cluster's data: run it again with --yes to say you mean it\n")
        self.assertEqual(len(self.rt.state["containers"]), 4)
        self.assertEqual(self.cli("destroy", "--purge", "--yes")[0], 0)
        self.assertEqual((self.rt.state["containers"], self.rt.state["volumes"]), ({}, {}))

    def test_a_person_at_a_terminal_is_asked(self):
        """'yes' goes on; anything else cancels with nothing removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        code, _, err = self.cli("destroy", "--purge", stdin="no\n", tty=True)
        self.assertEqual((code, err), (1, "jdub: destroy failed: cancelled; nothing was removed\n"))
        self.assertEqual(len(self.rt.state["containers"]), 4)
        self.assertEqual(self.cli("destroy", "--purge", stdin="Yes\n", tty=True)[0], 0)
        self.assertEqual(self.rt.state["volumes"], {})

    def test_destroy_without_purge_asks_nothing(self):
        """The data is kept, so there is nothing to confirm.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cli
        """
        self.assertEqual(self.cli("destroy")[0], 0)
        self.assertEqual(len(self.rt.state["volumes"]), 4)


class KubectlTests(Base):
    """The words after kubectl are kubectl's."""

    def test_options_are_not_read_as_jdubs(self):
        """-o wide reaches kubectl (which here does not know it) and does not make argparse stop with exit 2.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        self.cli("up")
        code, out, err = self.cli("kubectl", "get", "nodes", "-o", "wide")
        self.assertEqual((code, out, err), (1, "", "fake kubectl: not understood: get nodes -o wide\n"))

    def test_no_words_means_get_nodes(self):
        """The default is the question people ask first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
        """
        self.cli("up")
        code, out, _ = self.cli("kubectl")
        self.assertEqual(code, 0)
        self.assertIn("jdub-local-node-1   Ready", out)

    def test_name_may_follow_kubectl(self):
        """--name picks the cluster; it is the one option JDUB reads after kubectl.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
        """
        self.cli("up", "--name", "other")
        self.assertEqual(self.cli("kubectl", "--name", "other", "get", "nodes")[0], 0)
        self.cli("up", "--name", "second")
        code, _, err = self.cli("kubectl", "get", "nodes")
        self.assertEqual(code, 1)
        self.assertIn("no server of jdub-local is running", err)
        self.assertIn("clusters here: other, second (add --name NAME to pick one)", err)

    def test_kubectl_with_no_name_works_on_the_only_cluster_and_says_so_apart_from_kubectl_s_answer(self):
        """The note goes to the error output, not to what a program reads.

        So the standard output is only kubectl's answer.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        self.cli("up", "--name", "other")
        code, out, err = self.cli("kubectl", "get", "nodes")
        self.assertEqual(code, 0)
        self.assertIn("other-node-1", out)
        self.assertNotIn("only cluster", out)
        self.assertEqual(err, "no cluster named jdub-local is here: using other, the only cluster on this computer ('--name NAME' picks another)\n")

    def test_status_with_no_name_uses_the_only_cluster_and_its_json_stays_json(self):
        """The text form says so in the text; the JSON form keeps the note off the standard output.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            json.loads - parses JSON text
            self.assertTrue
            self.assertIn
        """
        self.cli("up", "--name", "other")
        code, out, err = self.cli("status", "--json")
        self.assertEqual((code, json.loads(out)["cluster"], err.count("using other")), (0, "other", 1))
        code, out, _ = self.cli("status")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("no cluster named jdub-local is here: using other"))
        self.assertIn("cluster other:", out)

    def test_down_follows_the_only_cluster_and_destroy_does_not(self):
        """down works on the only cluster there is; destroy lists the clusters and removes nothing.

        down is harmless; removing a cluster that was not named is not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
        """
        self.cli("up", "--name", "other")
        code, out, _ = self.cli("down")
        self.assertEqual(code, 0)
        self.assertIn("using other", out)
        self.assertIn("'jdub up --name other' starts them again", out)
        code, out, _ = self.cli("destroy", "--purge", "--yes")
        self.assertEqual(code, 0)
        self.assertIn("there is no cluster jdub-local: nothing to remove; clusters here: other (add --name NAME to pick one)", out)
        self.assertEqual(self.cli("destroy", "--purge", "--yes", "--name", "other")[0], 0)
        self.assertEqual(self.cli("clusters")[1], "no clusters on this computer: 'jdub up' makes one\n")

    def test_up_makes_the_cluster_of_the_profile_even_when_another_is_here(self):
        """up never takes another cluster's place.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            json.loads - parses JSON text
            self.assertEqual
        """
        self.cli("up", "--name", "other")
        self.cli("up")
        names = [row["name"] for row in json.loads(self.cli("clusters", "--json")[1])["clusters"]]
        self.assertEqual(names, ["jdub-local", "other"])

    def test_clusters_lists_what_is_here_as_text_and_as_json(self):
        """clusters lists each cluster with its shape and state, as text and as JSON.

        A * marks the cluster that a command with no name works on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cli
            json.loads - parses JSON text
        """
        self.assertEqual(self.cli("clusters"), (0, "no clusters on this computer: 'jdub up' makes one\n", ""))
        self.assertEqual(json.loads(self.cli("clusters", "--json")[1]), {"clusters": []})
        self.cli("up")
        self.cli("up", "--profile", "local-dev", "--name", "dev")
        code, out, err = self.cli("clusters")
        self.assertEqual((code, err), (0, ""))
        rows = [line.split() for line in out.splitlines()]
        self.assertEqual(rows, [["NAME", "PROFILE", "NODES", "STATE"], ["dev", "local-dev", "3/3", "running"], ["*", "jdub-local", "standard", "1/1", "running"],
                                ["*", "is", "the", "cluster", "that", "a", "command", "works", "on", "when", "it", "is", "given", "no", "--name"]])
        listed = json.loads(self.cli("clusters", "--json")[1])["clusters"]
        self.assertEqual([(r["name"], r["profile"], r["nodes"], r["expected"], r["state"], r["current"]) for r in listed],
                         [("dev", "local-dev", 3, 3, "running", False), ("jdub-local", "standard", 1, 1, "running", True)])

    def test_the_runtime_option_before_the_command(self):
        """--runtime goes before kubectl and is JDUB's; what follows is not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
        """
        code, _, err = self.lab.cli("--runtime", "fake", "kubectl", "get", "nodes", "--help")
        self.assertEqual(code, 1)
        self.assertEqual(err, "jdub: kubectl failed: no server of jdub-local is running: start it with 'jdub up'\n")

    def test_splitting(self):
        """The words JDUB reads, and the words kubectl gets.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        split = cli.split_kubectl
        self.assertEqual(split(["up", "--profile", "A"]), (["up", "--profile", "A"], []))
        self.assertEqual(split(["kubectl", "get", "pods", "-A"]), (["kubectl"], ["get", "pods", "-A"]))
        self.assertEqual(split(["--runtime", "fake", "kubectl", "-n", "x", "get", "pods"]), (["--runtime", "fake", "kubectl"], ["-n", "x", "get", "pods"]))
        self.assertEqual(split(["kubectl", "--name", "c", "--version"]), (["kubectl", "--name", "c"], ["--version"]))
        self.assertEqual(split(["kubectl", "--name"]), (["kubectl"], ["--name"]))
        self.assertEqual(split(["--version"]), (["--version"], []))
        self.assertEqual(split([]), ([], []))


class MeasureTests(Base):
    """The memory table, from the command line."""

    def test_table_json_and_budget(self):
        """0 inside the budget, 1 over it; JSON on request.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
            json.loads - parses JSON text
        """
        self.cli("up")
        code, out, _ = self.cli("measure")
        self.assertEqual(code, 0)
        self.assertIn("total", out)
        self.assertEqual(json.loads(self.cli("measure", "--json")[1])["total_mib"], 584.0)
        self.assertEqual(self.cli("measure", JDUB_MEMORY_TARGET_MB="100")[0], 1)

    def test_nothing_running(self):
        """The failure line says what to run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        code, _, err = self.cli("measure")
        self.assertEqual(code, 1)
        self.assertEqual(err, "jdub: measure failed: no machine of jdub-local is running, so there is nothing to measure: start it with 'jdub up'\n")


class SeedTests(Base):
    """seed build, load and status."""

    def test_status_build_status(self):
        """1 while something is missing, then 0 after the build; the fake runtime downloads nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.cli
            self.assertEqual
            self.assertIn
        """
        empty = self.lab.runtime(seeded=False)
        code, out, _ = self.cli("seed", "status", rt=empty)
        self.assertEqual(code, 1)
        self.assertIn("not on this machine", out)
        self.assertIn("k3s system images", out)
        self.assertIn("not scanned, not hardened", out)
        code, out, _ = self.cli("seed", "build", rt=empty)
        self.assertEqual(code, 0)
        self.assertIn("the seed is in ", out.splitlines()[-1])
        self.assertIn("pinned by digest and nothing more: not scanned, not hardened", out)
        self.assertEqual(self.cli("seed", "status", rt=empty)[0], 0)

    def test_load_needs_the_folder(self):
        """Without it the message names the command to type.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        code, _, err = self.cli("seed", "load")
        self.assertEqual((code, err), (1, "jdub: seed failed: 'jdub seed load' needs the folder that 'jdub seed build' made: jdub seed load FOLDER\n"))

    def test_load_from_another_machine(self):
        """A seed built in one lab loads into another, and then up works there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
            self.assertEqual
        """
        self.cli("seed", "build", rt=self.lab.runtime(seeded=False))
        other = support.Lab()
        self.addCleanup(other.close)
        rt = other.runtime(seeded=False)
        code, out, _ = other.cli("seed", "load", str(self.lab.cfg.state_dir() / "seed"), rt=rt)
        self.assertEqual(code, 0, out)
        self.assertEqual(other.cli("up", rt=rt)[0], 0)


class AcceptTests(Base):
    """jdub accept writes the report where the milestone says."""

    def test_pass_writes_both_files(self):
        """The text is on the screen, the two files are in ci-out, and the exit code is 0.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        code, out, _ = self.cli("accept")
        self.assertEqual(code, 0)
        self.assertIn("13 passed, 0 failed, 0 skipped: milestone M1 acceptance PASSED", out)
        files = sorted(p.name for p in (self.lab.root / "ci-out").iterdir())
        self.assertEqual([f.split(".")[-1] for f in files], ["json", "txt"])
        self.assertTrue(all(f.startswith("accept-M1-") for f in files))
        self.assertIn("the report is in ", out.splitlines()[-1])

    def test_a_failed_run_is_1_and_still_written(self):
        """The person gets a file to paste back even when it failed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertEqual
            self.assertIn
        """
        code, out, _ = self.cli("accept", rt=self.lab.runtime(seeded=False))
        self.assertEqual(code, 1)
        self.assertIn("acceptance FAILED", out)
        self.assertEqual(len(list((self.lab.root / "ci-out").iterdir())), 2)


class DocsTests(Base):
    """What SAM reads: the folder of guides on the first line."""

    def test_path_prints_only_the_folder(self):
        """One line, an existing folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cli
        """
        (self.lab.root / "docs").mkdir()
        self.assertEqual(self.cli("docs", "--path"), (0, f"{self.lab.root / 'docs'}\n", ""))

    def test_without_path_the_guides_follow(self):
        """The folder first, then each top-level guide with its title.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
        """
        folder = self.lab.root / "docs"
        folder.mkdir()
        (folder / "GETTING_STARTED.md").write_text("# Getting started\n\ntext\n", encoding="utf-8")
        (folder / "notes.txt").write_text("not a guide", encoding="utf-8")
        code, out, _ = self.cli("docs")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], str(folder))
        self.assertEqual(out.splitlines()[1:], ["  GETTING_STARTED.md            Getting started"])

    def test_no_folder(self):
        """A missing folder is a failure in the usual form.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cli
            self.assertEqual
            self.assertTrue
        """
        code, _, err = self.cli("docs", "--path")
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("jdub: docs failed: the folder of guides, "))


class RuntimeChoiceTests(Base):
    """Which container runtime is used."""

    def test_the_setting_names_one(self):
        """JDUB_RUNTIME=xyz is an error that lists the choices.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
        """
        code, _, err = self.lab.cli("up", JDUB_RUNTIME="xyz")
        self.assertEqual((code, err), (1, "jdub: up failed: JDUB_RUNTIME must be auto, docker or podman, and it is 'xyz'\n"))

    def test_auto_prefers_docker_then_podman(self):
        """The first of the two on the PATH, and a clear message when there is neither.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.assertEqual
            cli.pick_runtime
            cli.Hooks
            self.assertRaises
        """
        cfg = self.lab.cfg
        cfg.values["JDUB_RUNTIME"] = "auto"
        both = {"docker": "/usr/bin/docker", "podman": "/usr/bin/podman"}
        with mock.patch("jdub.cli.shutil.which", lambda name: both.get(name)):
            self.assertEqual(cli.pick_runtime(cfg, cli.Hooks()).name, "docker")
        with mock.patch("jdub.cli.shutil.which", lambda name: both.get(name) if name == "podman" else None):
            self.assertEqual(cli.pick_runtime(cfg, cli.Hooks()).name, "podman")
        with mock.patch("jdub.cli.shutil.which", lambda name: None):
            with self.assertRaises(JdubError) as caught:
                cli.pick_runtime(cfg, cli.Hooks())
        self.assertEqual(str(caught.exception), "neither docker nor podman is installed: install Docker Desktop (or Podman), start it, and try again")

    def test_named_and_fake_runtimes(self):
        """docker and podman are used as named; fake keeps its state in the file the setting names.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cli.pick_runtime
            cli.Hooks
            self.assertIsInstance
            self.assertEqual
        """
        cfg = self.lab.cfg
        for name in ("docker", "podman"):
            cfg.values["JDUB_RUNTIME"] = name
            chosen = cli.pick_runtime(cfg, cli.Hooks())
            self.assertIsInstance(chosen, CliRuntime)
            self.assertEqual(chosen.name, name)
        cfg.values["JDUB_RUNTIME"] = "fake"
        self.assertEqual(cli.pick_runtime(cfg, cli.Hooks()).path, cfg.get("JDUB_FAKE_STATE"))

    def test_the_option_wins_over_the_setting(self):
        """--runtime fake works with JDUB_RUNTIME=docker, so a computer with no Docker can still see the flow.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        code, out, _ = self.lab.cli("--runtime", "fake", "status", JDUB_RUNTIME="docker")
        self.assertEqual(code, 1)
        self.assertIn("runtime: fake 0.0", out)

    def test_old_python_is_told_so(self):
        """Python 3.9 gets one plain sentence and exit 1 before anything else is imported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            mock.patch
            self.assertEqual
            entry.start
        """
        with mock.patch.object(sys, "version_info", (3, 9, 0)), mock.patch("sys.stderr") as shown:
            self.assertEqual(entry.start(), 1)
        self.assertEqual("".join(c.args[0] for c in shown.write.call_args_list), "jdub: Python 3.10 or newer is needed, and this is 3.9\n")


class ProcessTests(unittest.TestCase):
    """The real thing: a separate process, as a person starts it, on the fake runtime."""

    def setUp(self):
        """Make a lab for it to work in.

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

    def run_jdub(self, *argv, wrapper=False):
        """Run jdub as a process.

        Inputs:
            argv: the words after jdub.
            wrapper: True runs the sh wrapper, False runs python -m jdub.
        Returns:
            The finished process.
        Calls:
            subprocess.run - runs an outside command and waits
        """
        env = dict(os.environ, **self.lab.env, JDUB_ROOT=str(self.lab.root), PYTHONPATH=str(support.REPO / "src"))
        command = ["sh", str(support.REPO / "jdub")] if wrapper else [sys.executable, "-m", "jdub"]
        return subprocess.run(command + list(argv), env=env, cwd=str(self.lab.path), capture_output=True, text=True, timeout=120)

    def test_the_whole_flow(self):
        """The whole flow: seed build, up, status --json, kubectl, down, status, destroy.

        They are separate runs that see each other through the runtime's state.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.run_jdub - Run jdub as a process.
            self.assertTrue
            json.loads - parses JSON text
            self.assertIn
        """
        self.assertEqual(self.run_jdub("--version").stdout, "jdub 0.1.0\n")
        self.assertEqual(self.run_jdub("up").returncode, 1)
        self.assertEqual(self.run_jdub("seed", "build").returncode, 0)
        done = self.run_jdub("up", "--profile", "A")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertTrue(done.stdout.rstrip().endswith("cluster ready"))
        self.assertEqual(json.loads(self.run_jdub("status", "--json").stdout)["state"], "running")
        self.assertIn("Ready", self.run_jdub("kubectl", "get", "nodes").stdout)
        self.assertEqual(self.run_jdub("down").returncode, 0)
        stopped = self.run_jdub("status")
        self.assertEqual((stopped.returncode, "state: stopped" in stopped.stdout), (1, True))
        self.assertEqual(self.run_jdub("destroy", "--purge", "--yes").returncode, 0)
        self.assertEqual(self.run_jdub("frobnicate").returncode, 2)

    @unittest.skipIf(os.name == "nt", "the sh wrapper is for macOS and Linux; jdub.cmd is checked in test_repo_rules")
    def test_the_sh_wrapper(self):
        """The wrapper finds Python and its own folder, and passes the words on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_jdub - Run jdub as a process.
            self.assertEqual
        """
        done = self.run_jdub("--version", wrapper=True)
        self.assertEqual((done.returncode, done.stdout), (0, "jdub 0.1.0\n"))
        self.assertEqual(self.run_jdub("--runtime", "fake", "status", wrapper=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
