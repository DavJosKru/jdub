"""The renderer: what it writes is read back by JDUB, is the same every time and is written safely, and the command says what it did."""
import hashlib
import json
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from tests import support
from jdub import JdubError, yamlish
from jdub.fleet import data
from jdub.fleet.render import emit, files, plan
from jdub.fleet.render.model import Plan

AWKWARD = ["1.10", "yes", "No", "ON", "a: b", "# x", "", " lead", "trail ", "10.0.0.1", "*.prod.example.test", "{ref}", "true", "null", "~", "0123", "tab\tx", "café",
           "a,b", "a b", "-x", "@x", "https://x.example/y", "10.42.0.0/16", "ops", "jdub.io/edge", "1h", "1:30", "2001-01-01"]
SHAPES = [{"a": 1, "b": "x", "c": [1, 2, 3], "d": {"e": True, "f": None, "g": [], "h": {}}}, {"list": [{"name": "a", "ports": [443, 6443], "nested": {"k": "v"}}, {"name": "b"}]},
          {"s": AWKWARD}, {"1.10": "k", "on": 1, "plain-key": 2, "jdub.io/network": "isolate"}, {"deep": {"a": {"b": {"c": [{"x": {"y": [1, 2]}}]}}}},
          {"f": 1.5, "n": -3, "z": 0}, {"long": list(range(60))}]
KINDS = {"programs": 225, "firewall": 18, "dns": 17, "front-door": 15, "tunnels": 7, "cluster.yaml": 5, "nodes.tfvars.json": 5, "policies": 5}


def docs():
    """Read the rules and make fresh copies of the two samples.

    Inputs:
        None.
    Returns:
        (the rules, fleet.yaml, segments.yaml).
    Calls:
        support.fleet_samples - Read the two sample files of the fleet as they are.
        data.load
        support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
    """
    fleet, seg, _ = support.fleet_samples()
    return data.load(support.repo_settings()), fleet, seg


def kind(path):
    """Say what kind of file a rendered path is.

    Inputs:
        path: the path below the folder.
    Returns:
        The word the test counts by: the folder it is in, or its own name for a file of a cluster.
    Calls:
        None.
    """
    parts = path.split("/")
    return "tunnels" if parts[0] == "tunnels" else parts[2]


class EmitTests(unittest.TestCase):
    """What the emitter writes is read back as the value it was, whatever the strings in it look like."""

    def test_what_it_writes_reads_back_as_the_value_it_was(self):
        """What the emitter writes reads back as the value it was.

        Mappings, lists, empty ones, booleans, nulls, numbers and awkward strings all read back equal, comments and all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.assertEqual
            yamlish.loads
            emit.dump
        """
        for value in SHAPES:
            with self.subTest(value=str(value)[:60]):
                self.assertEqual(yamlish.loads(emit.dump(value, "made by a test\n\nsecond line")), value)

    def test_a_string_that_a_reader_could_take_for_something_else_is_quoted(self):
        """A string that a reader could take for something else is quoted.

        A number, an address, a boolean of the older kind and anything with a colon is quoted, and a plain word is not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            emit.word
        """
        want = {"yes": '"yes"', "Off": '"Off"', "1.10": '"1.10"', "10.0.0.1": '"10.0.0.1"', "0123": '"0123"', "a: b": '"a: b"', "# x": '"# x"', "": '""', "ops": "ops",
                "a b": "a b", "jdub.io/edge": "jdub.io/edge", "https://x": '"https://x"', "trail ": '"trail "', "-x": '"-x"'}
        for text, quoted in want.items():
            self.assertEqual(emit.word(text), quoted, text)

    def test_the_older_readers_of_yaml_agree_when_one_is_at_hand(self):
        """Where PyYAML is installed, it reads every awkward string as the same string.

        Where PyYAML is installed, which follows the older rules, it reads every awkward string as the same string.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.skipTest
            self.assertEqual
            yaml.safe_load
            emit.dump
        """
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed here")
        for value in SHAPES:
            self.assertEqual(yaml.safe_load(emit.dump(value)), value)

    def test_a_short_list_is_on_one_line_and_a_long_one_is_not(self):
        """A list of a few scalars is written in brackets on one line; sixty numbers are written one to a line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            emit.dump
            self.assertGreater
        """
        self.assertIn("p: [1, 2]\n", emit.dump({"p": [1, 2]}))
        self.assertGreater(len(emit.dump({"p": list(range(60))}).splitlines()), 60)

    def test_json_is_indented_and_ends_with_a_line_end_and_a_value_it_cannot_write_is_refused(self):
        """JSON has two-space indents and a line end, and what it cannot write is refused.

        The JSON has two-space indents and a line end, and a value of no known kind or a list in a list is a mistake of JDUB.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            emit.dump_json
            self.assertRaises
            emit.scalar
            emit.block
        """
        self.assertEqual(emit.dump_json({"a": [1]}), '{\n  "a": [\n    1\n  ]\n}\n')
        with self.assertRaises(TypeError):
            emit.scalar(object())
        with self.assertRaises(TypeError):
            emit.block([[1, [2, {"x": 1}]]], 0)


class PlanTests(unittest.TestCase):
    """The samples make the files that were planned, and what is in them is clean, readable and the same every time."""

    def setUp(self):
        """Build the plan of the samples.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            docs - Read the rules and make fresh copies of the two samples.
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
        """
        self.rules, self.fleet, self.seg = docs()
        self.plan = plan.build(self.rules, self.fleet, self.seg)

    def test_the_samples_make_the_files_that_were_planned(self):
        """The plan holds the number of files of each kind that the design says, for five clusters.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            Counter
            kind - Say what kind of file a rendered path is.
        """
        self.assertEqual(Counter(kind(path) for path in self.plan.files), Counter(KINDS))
        self.assertEqual(len(self.plan.files), 297)
        self.assertEqual(self.plan.warnings, [])

    def test_every_file_is_clean_ascii_text_with_one_line_end_at_the_end(self):
        """Every file is clean ASCII text with one line end at the end.

        No file has a tab, a carriage return, a space at the end of a line, a character outside ASCII or an empty last line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan.files.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertTrue
            self.assertNotIn
            self.assertFalse
        """
        for path, text in self.plan.files.items():
            self.assertTrue(text.isascii() and text.endswith("\n") and not text.endswith("\n\n"), path)
            self.assertNotIn("\t", text, path)
            self.assertNotIn("\r", text, path)
            self.assertFalse([line for line in text.splitlines() if line != line.rstrip()], path)

    def test_every_yaml_and_json_file_reads_back(self):
        """Each .yaml file is read by JDUB's own reader and each .json file by the JSON reader.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan.files.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertIsInstance
            yamlish.loads
            json.loads - parses JSON text
        """
        for path, text in self.plan.files.items():
            if path.endswith(".yaml"):
                self.assertIsInstance(yamlish.loads(text), dict, path)
            elif path.endswith(".json"):
                self.assertIsInstance(json.loads(text), dict, path)

    def test_the_same_files_make_the_same_plan_every_time(self):
        """Two builds give the same text for every path, and the same manifest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
            docs - Read the rules and make fresh copies of the two samples.
            self.assertEqual
            files.manifest
        """
        again = plan.build(*docs())
        self.assertEqual(self.plan.files, again.files)
        self.assertEqual(files.manifest(self.plan.files), files.manifest(again.files))

    def test_a_path_cannot_leave_the_folder_or_be_added_twice(self):
        """The plan refuses an absolute path, a path with two dots, a backslash and a path it has.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Plan - The files a render writes, by path, and the warnings it has for the person who reads them.
            self.assertRaises
        """
        one = Plan()
        one.add("a/b.txt", "x\n")
        for bad in ("a/b.txt", "/etc/x", "a/../x", "a\\x"):
            with self.assertRaises(ValueError, msg=bad):
                one.add(bad, "y\n")

    def test_a_program_that_runs_has_a_file_and_one_that_is_off_has_none(self):
        """A program that runs has a file, a paused one says so, and a disabled one has none.

        A paused program has a file that says so, a disabled one has none, and the files are those of the state each cluster has.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            docs - Read the rules and make fresh copies of the two samples.
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
            self.assertEqual
            yamlish.loads
            self.assertNotIn
        """
        rules, fleet, seg = docs()
        fleet["modules"]["thanos"]["clusters"] = {"prod": "paused"}
        fleet["modules"]["tempo"]["default"] = "disabled"
        got = plan.build(rules, fleet, seg).files
        self.assertEqual(yamlish.loads(got["clusters/prod/programs/thanos.yaml"])["state"], "paused")
        self.assertEqual(yamlish.loads(got["clusters/dev/programs/thanos.yaml"])["state"], "enabled")
        self.assertEqual([path for path in got if path.endswith("/tempo.yaml")], [])
        self.assertNotIn("clusters/dev/programs/gitlab.yaml", got)

    def test_a_secret_stays_the_reference_it_is(self):
        """The settings that name a secret are written as a reference and nothing else.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.loads
            self.assertEqual
        """
        got = yamlish.loads(self.plan.files["clusters/dsop/programs/defectdojo.yaml"])["settings"]
        self.assertEqual(got, {"adminUser": "admin", "adminPassword": {"ref": "defectdojo-admin"}})

    def test_an_overlay_is_reported_as_not_applied_and_an_ipv6_network_is_refused(self):
        """An overlay is reported as not applied, and an IPv6 network is refused.

        An overlay is a warning that says what it would patch, and an IPv6 range stops the render with a reason.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            docs - Read the rules and make fresh copies of the two samples.
            self.assertEqual
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
            self.assertRaises
            self.assertIn
        """
        rules, fleet, seg = docs()
        fleet["overlays"] = [{"name": "tweak", "target": "clusters/dev/programs/istio.yaml", "reason": "a test"}]
        self.assertEqual(plan.build(rules, fleet, seg).warnings, ["overlay tweak is not applied: overlays are not built yet (it patches clusters/dev/programs/istio.yaml: a test)"])
        seg["network"]["range"] = "fd00::/48"
        with self.assertRaises(JdubError) as bad:
            plan.build(rules, fleet, seg)
        self.assertIn("IPv6", str(bad.exception))


class WriterTests(unittest.TestCase):
    """A plan is written into a folder with a manifest, and nothing that is not JDUB's is touched."""

    def setUp(self):
        """Build the plan of the samples and make a folder to write into.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plan.build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
            docs - Read the rules and make fresh copies of the two samples.
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            self.addCleanup
            Path - builds a filesystem path
        """
        self.plan = plan.build(*docs())
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "out"

    def test_a_new_folder_gets_every_file_and_a_manifest_that_sha256sum_would_accept(self):
        """A new folder gets every file and a manifest that sha256sum would accept.

        Each line of the manifest is the SHA-256 of a file, two spaces and its path; the manifest does not list itself.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            files.write
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
            self.assertNotIn
        """
        diff = files.write(self.plan, self.folder)
        self.assertEqual((len(diff.added), diff.changed, diff.removed, diff.same), (298, [], [], 0))
        lines = (self.folder / files.MANIFEST).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 297)
        for line in lines:
            digest, path = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((self.folder / path).read_bytes()).hexdigest(), digest, path)
        self.assertNotIn(files.MANIFEST, [line.split("  ", 1)[1] for line in lines])

    def test_writing_again_changes_nothing_and_touches_nothing(self):
        """A second write finds every file the same and does not rewrite one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            files.write
            os.stat
            self.assertTrue
            self.assertEqual
        """
        files.write(self.plan, self.folder)
        mark = os.stat(self.folder / "clusters/dev/cluster.yaml").st_mtime_ns
        again = files.write(self.plan, self.folder)
        self.assertTrue(again.clean)
        self.assertEqual(again.same, 298)
        self.assertEqual(os.stat(self.folder / "clusters/dev/cluster.yaml").st_mtime_ns, mark)

    def test_a_file_changed_by_hand_is_found_and_put_back(self):
        """A file changed by hand is found and put back.

        A file that differs is named by the comparison and rewritten by the write; a file nobody asked for is left alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            files.write
            self.assertEqual
            files.compare
            self.assertTrue
        """
        files.write(self.plan, self.folder)
        (self.folder / "tunnels/dsop-dev.yaml").write_text("edited\n", encoding="utf-8")
        (self.folder / "mine.txt").write_text("keep me\n", encoding="utf-8")
        self.assertEqual(files.compare(self.plan, self.folder).changed, ["tunnels/dsop-dev.yaml"])
        self.assertEqual(files.write(self.plan, self.folder).changed, ["tunnels/dsop-dev.yaml"])
        self.assertTrue(files.compare(self.plan, self.folder).clean)
        self.assertEqual((self.folder / "mine.txt").read_text(encoding="utf-8"), "keep me\n")

    def test_what_an_earlier_render_wrote_and_this_one_does_not_is_taken_away(self):
        """What an earlier render wrote and this one does not is taken away.

        A file that left the plan is removed, with the folders it leaves empty; the manifest follows the plan.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            files.write
            Plan - The files a render writes, by path, and the warnings it has for the person who reads them.
            self.assertEqual
            self.assertFalse
            self.assertTrue
        """
        files.write(Plan(files={"keep.txt": "k\n", "x/y/z.txt": "z\n", "x/w.txt": "w\n"}), self.folder)
        diff = files.write(Plan(files={"keep.txt": "k\n"}), self.folder)
        self.assertEqual(diff.removed, ["x/w.txt", "x/y/z.txt"])
        self.assertFalse((self.folder / "x").exists())
        self.assertEqual((self.folder / files.MANIFEST).read_text(encoding="utf-8").count("\n"), 1)
        self.assertTrue((self.folder / "keep.txt").is_file())

    def test_a_folder_that_jdub_did_not_make_is_refused_and_an_empty_one_is_not(self):
        """A folder that JDUB did not make is refused, and an empty one is not.

        A folder with files and no manifest, and a path that is a file, are errors that say so; an empty folder is written into.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.folder.mkdir
            files.write
            Plan
            self.assertRaises
            self.assertIn
            self.assertEqual
        """
        self.folder.mkdir()
        files.write(Plan(files={"a.txt": "a\n"}), self.folder)
        other = self.folder.parent / "other"
        other.mkdir()
        (other / "notes.txt").write_text("mine\n", encoding="utf-8")
        with self.assertRaises(JdubError) as bad:
            files.write(self.plan, other)
        self.assertIn("holds files and no MANIFEST.sha256", str(bad.exception))
        with self.assertRaises(JdubError) as bad:
            files.write(self.plan, other / "notes.txt")
        self.assertIn("is not a folder", str(bad.exception))
        self.assertEqual(sorted(path.name for path in other.iterdir()), ["notes.txt"])

    def test_a_manifest_that_is_not_ours_is_not_believed(self):
        """A manifest that is not JDUB's is not believed.

        A manifest that names a path outside the folder, or has a line that is no digest and path, stops the write before anything is deleted.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.folder.mkdir
            self.assertRaises
            files.write
            Plan
            self.assertTrue
        """
        victim = self.folder.parent / "victim.txt"
        victim.write_text("do not delete\n", encoding="utf-8")
        for line in (f"{'a' * 64}  ../victim.txt", f"{'a' * 64}  /etc/passwd", "not a digest  x"):
            self.folder.mkdir(exist_ok=True)
            (self.folder / files.MANIFEST).write_text(line + "\n", encoding="utf-8")
            with self.assertRaises(JdubError):
                files.write(Plan(files={"a.txt": "a\n"}), self.folder)
            self.assertTrue(victim.is_file())

    def test_a_link_in_the_way_is_not_written_through(self):
        """A file that is really a link to somewhere else is an error, and what it points at is left as it was.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            files.write
            Plan
            os.symlink
            self.skipTest
            self.assertRaises
            self.assertEqual
        """
        files.write(Plan(files={"a.txt": "a\n"}), self.folder)
        target = self.folder.parent / "target.txt"
        target.write_text("outside\n", encoding="utf-8")
        (self.folder / "a.txt").unlink()
        try:
            os.symlink(target, self.folder / "a.txt")
        except (OSError, NotImplementedError):
            self.skipTest("links cannot be made here")
        with self.assertRaises(JdubError):
            files.write(Plan(files={"a.txt": "changed\n"}), self.folder)
        self.assertEqual(target.read_text(encoding="utf-8"), "outside\n")

    def test_the_manifest_is_written_last(self):
        """When the write stops half way, the manifest of the folder still says what the earlier render wrote.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            files.write
            Plan
            self.assertEqual
        """
        with mock.patch.object(files, "put", wraps=files.put) as put:
            files.write(Plan(files={"b.txt": "b\n", "a.txt": "a\n"}), self.folder)
        self.assertEqual([call.args[0].name for call in put.call_args_list], ["a.txt", "b.txt", files.MANIFEST])


class CommandTests(unittest.TestCase):
    """`jdub fleet render` checks the files, writes the folder, and says what it did with the exit code the guide promises."""

    def setUp(self):
        """Make a lab with the files the command reads.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(("vars", "schemas", "examples", "iac"))
        self.addCleanup(self.lab.close)
        self.out = self.lab.root / "ci-out" / "fleet"

    def test_render_writes_the_folder_the_setting_names_and_says_what_it_wrote(self):
        """With no folder given, render writes the folder the setting names and says what it wrote.

        With no folder and no --out the command renders the samples into JDUB_FLEET_OUT and lists the notes of the check.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        code, out, err = self.lab.cli("fleet", "render")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.splitlines()[0], f"wrote 298 files for 5 clusters into {self.out}: 298 new, 0 changed, 0 removed, 0 as they were")
        self.assertIn("  note  dev: its control plane has one member", out)
        self.assertTrue((self.out / files.MANIFEST).is_file())

    def test_check_says_whether_the_folder_is_up_to_date_and_writes_nothing(self):
        """Check says whether the folder is up to date and writes nothing.

        --check exits 1 for a folder that is missing or differs, names what differs, and exits 0 once the folder is right.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
            self.assertFalse
            self.out.exists
        """
        code, out, _ = self.lab.cli("fleet", "render", "--check")
        self.assertEqual(code, 1)
        self.assertIn("298 files for 5 clusters would go into", out)
        self.assertIn("the folder is not up to date", out)
        self.assertFalse(self.out.exists())
        self.lab.cli("fleet", "render")
        self.assertEqual(self.lab.cli("fleet", "render", "--check")[0], 0)
        (self.out / "clusters/dev/cluster.yaml").write_text("edited\n", encoding="utf-8")
        code, out, _ = self.lab.cli("fleet", "render", "--check")
        self.assertEqual(code, 1)
        self.assertIn("  ~ clusters/dev/cluster.yaml", out)

    def test_out_and_a_folder_on_the_command_line_win(self):
        """A folder named with --out or on the command line wins over the settings.

        --out names the folder to write, and a folder of two files on the command line names the files to read.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertTrue
            self.assertIn
            self.assertFalse
            self.out.exists
        """
        site = self.lab.path / "site"
        site.mkdir()
        for name in ("fleet.yaml", "segments.yaml"):
            text = (self.lab.root / "examples" / name).read_text(encoding="utf-8")
            (site / name).write_text(text.replace("ttl: 10", "ttl: 5") if name == "fleet.yaml" else text, encoding="utf-8")
        elsewhere = self.lab.path / "elsewhere"
        code, out, _ = self.lab.cli("fleet", "render", str(site), "--out", str(elsewhere))
        self.assertEqual(code, 0)
        self.assertTrue((elsewhere / "clusters/dev/dns/dev.example.test.zone.tmpl").is_file())
        self.assertIn("$TTL 5\n", (elsewhere / "clusters/dev/dns/dev.example.test.zone.tmpl").read_text(encoding="utf-8"))
        self.assertFalse(self.out.exists())

    def test_files_that_fail_the_check_write_nothing(self):
        """Files that fail the check write nothing.

        A file with a mistake is refused with the findings of the check, the exit code is 1 and no folder is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
            self.assertFalse
            self.out.exists
        """
        site = self.lab.path / "site"
        site.mkdir()
        (site / "segments.yaml").write_text((self.lab.root / "examples" / "segments.yaml").read_text(encoding="utf-8").replace("range: 10.0.0.0/16", "range: 10.42.0.0/16"), encoding="utf-8")
        (site / "fleet.yaml").write_text((self.lab.root / "examples" / "fleet.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        code, out, _ = self.lab.cli("fleet", "render", str(site))
        self.assertEqual(code, 1)
        self.assertIn("== 1 error(s): nothing was written", out)
        self.assertIn("overlaps the pods range of rke2", out)
        self.assertFalse(self.out.exists())

    def test_out_and_check_belong_to_render(self):
        """Asking `fleet check` for an output folder or a comparison is an error that names the right command.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        for extra in (["--out", "x"], ["--check"]):
            code, _, err = self.lab.cli("fleet", "check", *extra)
            self.assertEqual(code, 1)
            self.assertIn("belong to 'jdub fleet render'", err)

    def test_a_second_render_after_one_change_says_how_many_files_it_changed(self):
        """A second render after one change says how many files it changed.

        Shortening the DNS lifetime changes the 12 zones, the 5 CoreDNS files and the manifest, and nothing else.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        self.lab.cli("fleet", "render")
        path = self.lab.root / "examples" / "fleet.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("ttl: 10", "ttl: 5"), encoding="utf-8")
        code, out, _ = self.lab.cli("fleet", "render")
        self.assertEqual(code, 0)
        self.assertIn("0 new, 18 changed, 0 removed, 280 as they were", out)


if __name__ == "__main__":
    unittest.main()
