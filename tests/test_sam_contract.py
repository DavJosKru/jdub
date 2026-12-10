"""The contract with SAM: SAM's own code that calls `jdub` is started against this repository's command, and what it reads is what is printed.

SAM's helm (core/jdub/helm.py) and its guides page (core/jdub/docs.py) are run in a separate process, with the real `jdub` command and the fake
container runtime, so that no container runtime, cluster or network is needed. The tests are skipped when SAM's repository is not found next to
this one (set SAM_REPO to its folder). They do not prove that a real cluster comes up: that is the acceptance run (docs/dev/M1.md).
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests import support
from jdub import VERSION, cli, profile

REPO = support.REPO
JDUB = REPO / "jdub"
ACTIONS = ["version", "up", "pipeline", "down", "up", "destroy", "docs", "test"]

DRIVER = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.environ["SAM_REPO"])
from core.jdub import docs, helm, settings

plan = json.loads(sys.argv[1])
env = dict(os.environ)
cfg = settings.load_settings(env=env, files=[])
out = {"command": cfg["JDUB_COMMAND"], "calls": [], "words": {a: helm.words(a, cfg, "PROJECT") for a in helm.SETTINGS}}
for action in plan["actions"]:
    got = helm.call(action, cfg, project=plan["project"] if action == "test" else "", env=env)
    out["calls"].append({"action": action, "ok": got.ok, "text": got.text, "value": got.value, "more": got.more, "data": got.data, "later": getattr(got, "later", False)})
out["state"] = helm.state(cfg, env)
if plan.get("page"):
    folder = docs.installed(cfg, env)
    out["folder"] = str(folder or "")
    out["gathered"] = docs.gather([folder], Path(plan["gathered"]), int(cfg["JDUB_DOCS_MAX_KB"])) if folder else 0
    page = docs.ensure(cfg, env)
    out["page"] = str(page or "")
print(json.dumps(out))
'''


def find_sam():
    """Find SAM's repository: SAM_REPO, or a folder next to this one.

    Inputs:
        None.
    Returns:
        The folder, or None when it is not found.
    Calls:
        os.environ.get - reads an environment variable
        Path - builds a filesystem path
    """
    names = [os.environ.get("SAM_REPO", "")] + [str(REPO.parent / name) for name in ("samaratin", "sam")]
    for name in names:
        if name and (Path(name) / "core" / "jdub" / "helm.py").is_file():
            return Path(name)
    return None


SAM = find_sam()
SKIP = "SAM's repository was not found next to this one (set SAM_REPO to its folder)" if SAM is None else ("SAM's helm runs where SAM runs, which is not Windows" if os.name == "nt" else "")


def environment(lab, home):
    """Make the environment of a command: the lab's settings and root, and an empty home.

    Inputs:
        lab: the lab.
        home: a folder to be the home folder.
    Returns:
        The environment.
    Calls:
        None.
    """
    env = dict(os.environ)
    for name in [k for k in env if k.startswith(("JDUB_", "SAM_"))]:
        del env[name]
    env.update(lab.env)
    env.update(JDUB_ROOT=str(lab.root), HOME=str(home), PYTHONDONTWRITEBYTECODE="1", SAM_REPO=str(SAM))
    return env


def jdub(env, *words):
    """Run the real jdub command with some words, and wait for it.

    Inputs:
        env: the environment.
        words: the words after jdub.
    Returns:
        The finished process, with its output as text.
    Calls:
        subprocess.run - runs an outside command and waits
    """
    return subprocess.run(["sh", str(JDUB), *words], env=env, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)


def launcher(folder):
    """Make the program SAM is told to call: a script that runs the repository's own command.

    It works whether or not the command is marked as a program.

    Inputs:
        folder: where to put it.
    Returns:
        Its path.
    Calls:
        None.
    """
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "jdub"
    path.write_text(f'#!/bin/sh\nexec sh "{JDUB}" "$@"\n', encoding="utf-8", newline="\n")
    path.chmod(0o755)
    return path


def from_sam(env, tmp, page=False):
    """Run SAM's helm, in its own process, through every action in ACTIONS, and give what it concluded.

    Inputs:
        env: the environment (it names the command SAM calls).
        tmp: a folder to work in.
        page: True also builds SAM's guides page of JDUB's guides.
    Returns:
        What the driver printed: the command, one verdict for each call, SAM's words for each action, and its line about the command.
    Calls:
        launcher - Make the program SAM is told to call: a script that runs the repository's own command.
        subprocess.run - runs an outside command and waits
        json.dumps - writes JSON text
        AssertionError
        json.loads - parses JSON text
    """
    (tmp / "app").mkdir(exist_ok=True)
    plan = {"actions": ACTIONS, "project": str(tmp / "app"), "page": page, "gathered": str(tmp / "gathered")}
    run = dict(env, SAM_JDUB_COMMAND=str(launcher(tmp / "bin")), SAM_DOCS_DIR=str(SAM / "docs"), SAM_BROWSER_DIR=str(tmp / "browser"))
    done = subprocess.run([sys.executable, "-I", "-B", "-c", DRIVER, json.dumps(plan)], env=run, cwd=str(SAM), capture_output=True, text=True, timeout=300)
    if done.returncode != 0:
        raise AssertionError(f"SAM's helm could not be run:\n{done.stderr}")
    return json.loads(done.stdout.strip().splitlines()[-1])


@unittest.skipIf(SKIP, SKIP)
class ContractTests(unittest.TestCase):
    """What SAM's buttons read from the command, with a seed on the machine."""

    @classmethod
    def setUpClass(cls):
        """Make a lab, run the command by hand through a cluster's life, then run SAM's helm through it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            cls.addClassCleanup
            cls.home.mkdir
            environment - Make the environment of a command: the lab's settings and root, and an empty home.
            cls.lab.cli
            jdub - Run the real jdub command with some words, and wait for it.
            from_sam - Run SAM's helm, in its own process, through every action in ACTIONS, and give what it concluded.
            cls.call.setdefault
        """
        cls.lab = support.Lab(support.ALL)
        cls.addClassCleanup(cls.lab.close)
        cls.home = cls.lab.path / "home"
        cls.home.mkdir()
        cls.env = environment(cls.lab, cls.home)
        code, out, err = cls.lab.cli("seed", "build")
        assert code == 0, (out, err)
        (cls.lab.path / "app").mkdir()
        steps = [("version", ["--version"]), ("docs", ["docs", "--path"]), ("pipeline", ["open", "pipeline", "--print"]),
                 ("test", ["test", "run", "--project", str(cls.lab.path / "app"), "--json"]), ("unknown", ["frobnicate"]),
                 ("up", ["up", "--profile", "A"]), ("up again", ["up", "--profile", "A"]), ("status", ["status", "--json"]),
                 ("down", ["down"]), ("status stopped", ["status", "--json"]), ("up after down", ["up", "--profile", "A"]),
                 ("destroy", ["destroy"]), ("status gone", ["status", "--json"])]
        cls.raw = {name: jdub(cls.env, *words) for name, words in steps}
        cls.sam = from_sam(cls.env, cls.lab.path, page=True)
        cls.call = {}
        for found in cls.sam["calls"]:
            cls.call.setdefault(found["action"], []).append(found)

    def test_the_version_line(self):
        """--version prints 'jdub X' on one line, and SAM shows it beside the buttons.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertTrue
        """
        done = self.raw["version"]
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, f"jdub {VERSION}\n", ""))
        self.assertEqual(self.call["version"][0]["value"], f"jdub {VERSION}")
        self.assertTrue(self.call["version"][0]["ok"])
        self.assertEqual(self.sam["state"], f"jdub {VERSION} · {self.sam['command']}")

    def test_up_prints_progress_and_ends_with_cluster_ready(self):
        """'up' exits 0 and says what it does, and its last line is 'cluster ready'.

        Doing it again is no error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertGreater
            self.assertTrue
        """
        for name in ("up", "up again", "up after down"):
            done = self.raw[name]
            lines = done.stdout.splitlines()
            self.assertEqual((done.returncode, done.stderr), (0, ""), name)
            self.assertEqual(lines[-1], "cluster ready", name)
            self.assertGreater(len(lines), 3, name)
            self.assertTrue(lines[0].startswith("profile: "), lines[0])
        for found in self.call["up"]:
            self.assertEqual((found["ok"], found["text"]), (True, "The local cluster is ready."))

    def test_stop_and_tear_down_end_with_exit_0_and_the_state_follows(self):
        """'down' keeps the data and 'destroy' removes the cluster; 'status --json' follows.

        It says running, stopped and absent in turn.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            self.assertEqual
        """
        states = [json.loads(self.raw[name].stdout)["state"] for name in ("status", "status stopped", "status gone")]
        self.assertEqual(states, ["running", "stopped", "absent"])
        self.assertEqual([self.raw[name].returncode for name in ("status", "status stopped", "status gone")], [0, 1, 1])
        for name in ("down", "destroy"):
            self.assertEqual((self.raw[name].returncode, self.raw[name].stderr), (0, ""))
        self.assertEqual((self.call["down"][0]["ok"], self.call["down"][0]["text"]), (True, "The cluster is stopped; its data is kept."))
        self.assertEqual((self.call["destroy"][0]["ok"], self.call["destroy"][0]["text"]), (True, "The cluster is torn down."))

    def test_the_status_is_one_json_document(self):
        """'status --json' prints exactly one JSON object with what a program needs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            self.assertIn
            self.assertEqual
            self.assertIsInstance
        """
        data = json.loads(self.raw["status"].stdout)
        for key in ("cluster", "profile", "state", "ready", "serving", "nodes", "services", "kubeconfig", "seed", "version", "milestone"):
            self.assertIn(key, data)
        self.assertEqual((data["profile"], data["version"]), ("standard", VERSION))
        self.assertIsInstance(data, dict)
        self.assertEqual(self.raw["status"].stderr, "")

    def test_docs_path_prints_the_folder_of_guides_on_its_first_line(self):
        """The first line is a folder that exists and holds the guides; it is the only line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            Path - builds a filesystem path
            self.assertTrue
        """
        done = self.raw["docs"]
        lines = done.stdout.splitlines()
        self.assertEqual((done.returncode, len(lines)), (0, 1))
        self.assertEqual(Path(lines[0]), self.lab.root / "docs")
        self.assertTrue(Path(lines[0]).is_dir())
        found = self.call["docs"][0]
        self.assertEqual((found["ok"], found["value"]), (True, lines[0]))

    def test_sam_takes_every_guide_and_builds_its_page_from_them(self):
        """Every top-level guide has a name and size SAM accepts, and SAM's page has a page for each.

        The page loads nothing from outside. A guide may name an address, as the apps and standards pages do for the documents they rest on,
        and SAM marks every such link with class "ext"; only a link is allowed to leave, never a script, image, style or font.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreater
            self.assertEqual
            Path - builds a filesystem path
            self.assertTrue
            re.search - finds a pattern in text
            self.assertIsNotNone
            json.loads - parses JSON text
            self.assertIn
            self.assertNotRegex
            re.findall - lists every pattern match
        """
        guides = sorted(p.stem for p in (self.lab.root / "docs").glob("*.md"))
        self.assertGreater(len(guides), 10)
        self.assertEqual(self.sam["folder"], str(self.lab.root / "docs"))
        self.assertEqual(self.sam["gathered"], len(guides))
        page = Path(self.sam["page"])
        self.assertTrue(page.is_file(), self.sam["page"])
        html = page.read_text(encoding="utf-8")
        found = re.search(r'<script type="application/json" id="manifest">(.*?)</script>', html, re.S)
        self.assertIsNotNone(found)
        listed = json.loads(found.group(1))["order"]
        for name in guides:
            self.assertIn(name, listed)
        self.assertIn("OVERVIEW", listed)
        self.assertNotRegex(html, r'\bsrc\s*=\s*"https?:')
        self.assertNotRegex(html, r'url\(\s*["\']?https?:|@import\s+["\']?https?:')
        links = re.findall(r'<a\b[^>]*\bhref\s*=\s*"https?:[^>]*>', html)
        self.assertEqual(len(re.findall(r'\bhref\s*=\s*"https?:', html)), len(links), "an address is used by something other than a link")
        for tag in links:
            self.assertIn('class="ext"', tag)

    def test_what_is_not_built_yet_is_said_in_one_line(self):
        """'open pipeline' and 'test run' end with 69 and give one error line with command and milestone.

        They print nothing else. 69 is what SAM reads as "this JDUB does not have that yet": it says so in plain words and does not take it
        for a failure of the cluster or of the app.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertTrue
            self.assertIn
            self.assertFalse
        """
        for name, word, milestone in (("pipeline", "open", "M2"), ("test", "test", "M9")):
            done = self.raw[name]
            lines = done.stderr.splitlines()
            self.assertEqual((done.returncode, done.stdout, len(lines)), (69, "", 1), name)
            self.assertTrue(lines[0].startswith(f"jdub: {word} failed: "), lines[0])
            self.assertIn(f"milestone {milestone}", lines[0])
        found = self.call["pipeline"][0]
        self.assertFalse(found["ok"])
        self.assertTrue(found["later"], "SAM reads the exit status as a command of a later milestone")
        self.assertTrue(found["text"].startswith("This JDUB does not have that yet: the pipeline arrives with milestone M2"), found["text"])
        self.assertTrue(found["value"].startswith("the pipeline arrives with milestone M2"), "the reason, without the words 'jdub: open failed: '")
        found = self.call["test"][0]
        self.assertFalse(found["ok"])
        self.assertTrue(found["later"], "an app test that JDUB does not have yet is not an app that failed")
        self.assertTrue(found["text"].startswith("This JDUB does not have that yet: testing an app on the cluster arrives with milestone M9"), found["text"])
        for name in ("up", "docs", "version"):
            self.assertFalse(any(call["later"] for call in self.call[name]), f"{name} is built, so it is never said to be of a later milestone")

    def test_an_unknown_command_exits_with_2(self):
        """A command that does not exist ends with 2 and the usage is on the error output.

        It is not an error of a cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertIn
        """
        done = self.raw["unknown"]
        self.assertEqual((done.returncode, done.stdout), (2, ""))
        self.assertIn("usage: jdub", done.stderr)

    def test_every_word_sam_gives_the_command_is_one_the_command_understands(self):
        """SAM's words for each button parse with jdub's own parser, so a rename on either side is caught here.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cli.make_parser
            self.assertTrue
            contextlib.redirect_stdout
            io.StringIO
            self.assertRaises
        """
        words = self.sam["words"]
        self.assertEqual(sorted(words), ["destroy", "docs", "down", "pipeline", "test", "up", "version"])
        parser = cli.make_parser()
        for action, given in words.items():
            self.assertTrue(given, f"SAM has no words for {action}")
            if action == "version":
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    parser.parse_args(given)
                self.assertEqual(caught.exception.code, 0)
                continue
            args = parser.parse_args(given)
            self.assertEqual(args.command, given[0], action)
        self.assertEqual(parser.parse_args(words["up"]).profile, "standard")
        self.assertEqual(profile.ALIASES["A"], "standard", "a SAM made before the rename still asks for A")
        self.assertEqual(parser.parse_args(["up", "--profile", "A"]).profile, "A")
        self.assertTrue(parser.parse_args(words["pipeline"]).show)
        self.assertEqual(parser.parse_args(words["test"]).project, "PROJECT")
        self.assertTrue(parser.parse_args(words["test"]).json)
        self.assertTrue(parser.parse_args(words["docs"]).path)

    def test_sam_calls_the_command_it_was_told_to_call(self):
        """SAM_JDUB_COMMAND is the one place that names the program, and SAM follows it.

        It is set in the person's own file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        self.assertEqual(self.sam["command"], str(self.lab.path / "bin" / "jdub"))

    def test_the_pipeline_is_the_one_sam_has(self):
        """The file of the shared pipeline is the one SAM has now.

        Line ends do not count.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        for name in ("pipeline.env",):
            theirs = (SAM / "vars" / name).read_bytes().replace(b"\r\n", b"\n")
            mine = (REPO / "pipelines" / "shared" / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(mine, theirs, f"SAM's {name} has changed: take it over by copying it into pipelines/shared, update pipelines/definition.yaml "
                                           "for any new job, run python3 scripts/pin_pipeline.py, and read the difference in Git")

    def test_the_style_scripts_are_the_ones_sam_has(self):
        """The three scripts that check the style are the ones SAM has now.

        Line ends do not count.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        for name in ("codecheck.py", "commentscan.py", "docscan.py"):
            theirs = (SAM / "scripts" / name).read_bytes().replace(b"\r\n", b"\n")
            mine = (REPO / "scripts" / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(mine, theirs, f"SAM's scripts/{name} has changed: take it over by copying it, then write its hash in scripts/FROM_SAM.txt")


@unittest.skipIf(SKIP, SKIP)
class WithoutTheSeedTests(unittest.TestCase):
    """What SAM reads when 'up' cannot work, because this machine has no seed."""

    @classmethod
    def setUpClass(cls):
        """Make a lab, run the command by hand through a cluster's life, then run SAM's helm through it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            cls.addClassCleanup
            cls.home.mkdir
            environment - Make the environment of a command: the lab's settings and root, and an empty home.
            jdub - Run the real jdub command with some words, and wait for it.
            from_sam - Run SAM's helm, in its own process, through every action in ACTIONS, and give what it concluded.
        """
        cls.lab = support.Lab(support.ALL)
        cls.addClassCleanup(cls.lab.close)
        cls.home = cls.lab.path / "home"
        cls.home.mkdir()
        cls.env = environment(cls.lab, cls.home)
        cls.raw = jdub(cls.env, "up", "--profile", "A")
        cls.status = jdub(cls.env, "status", "--json")
        cls.sam = from_sam(cls.env, cls.lab.path)

    def test_the_failure_is_one_line_that_names_the_next_command(self):
        """The failure is one line that says the machine lacks the seed and names 'jdub seed build'.

        Progress stays on standard output.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.raw.stderr.splitlines
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        lines = self.raw.stderr.splitlines()
        self.assertEqual((self.raw.returncode, len(lines)), (1, 1), self.raw.stderr)
        self.assertTrue(lines[0].startswith("jdub: up failed: this machine does not have what a cluster is made from"), lines[0])
        self.assertIn("jdub seed build", lines[0])
        self.assertIn("profile: ", self.raw.stdout)

    def test_sam_shows_that_line_in_its_own_words(self):
        """SAM's status line for the button is its sentence, then the first line the command said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertFalse
            self.assertTrue
        """
        first = self.sam["calls"][1]
        self.assertEqual(first["action"], "up")
        self.assertFalse(first["ok"])
        self.assertTrue(first["text"].startswith("jdub could not bring the local cluster up: jdub: up failed: this machine does not have"), first["text"])

    def test_nothing_was_made(self):
        """Nothing is created on a machine that cannot make the cluster, and the status says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            self.assertEqual
            self.assertFalse
        """
        data = json.loads(self.status.stdout)
        self.assertEqual(data["state"], "absent")
        self.assertFalse(data["seed"]["ready"])


class NotInstalledTests(unittest.TestCase):
    """What the person is told when SAM cannot find the command."""

    def test_the_repository_shows_where_sam_looks_for_it(self):
        """The wrapper that SAM runs exists in both forms, and the contract names where to put it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.assertIn
        """
        self.assertTrue((REPO / "jdub").is_file())
        self.assertTrue((REPO / "jdub.cmd").is_file())
        text = (REPO / "docs" / "WITH_SAM.md").read_text(encoding="utf-8")
        self.assertIn("SAM_JDUB_COMMAND", text)


if __name__ == "__main__":
    unittest.main()
