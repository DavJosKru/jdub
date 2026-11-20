"""The two scripts of the standards data: one writes the pages from the data, the other makes the extract of NIST's catalog from files carried in."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import support

REPO = support.REPO
PARTS = ("vars", "docs", "pipelines", "scripts", "src")
CONTROLS = {"ac": ("Access Control", [("ac-1", "Policy and Procedures", []), ("ac-2", "Account Management", ["ac-2.1", "ac-2.2"]), ("ac-3", "Access Enforcement", ["ac-3.1"]),
                                      ("ac-4", "Information Flow Enforcement", [])]),
            "pm": ("Program Management", [("pm-1", "Program Plan", [])])}
LOW, MODERATE, HIGH = ["ac-1", "ac-2"], ["ac-1", "ac-2", "ac-2.1"], ["ac-1", "ac-2", "ac-2.1", "ac-2.2"]


def control(name, title, props=None):
    """Make one control the way NIST's catalog writes it.

    Inputs:
        name: the id, such as ac-2.1.
        title: the title.
        props: the properties of the control, such as a status.
    Returns:
        The control as a dictionary.
    Calls:
        None.
    """
    return {"id": name, "title": title, "props": props or []}


def catalog(version="5.2.0"):
    """Make a small catalog: two families, seven controls, one of them withdrawn.

    Inputs:
        version: the version the catalog says it is.
    Returns:
        What a catalog file holds.
    Calls:
        CONTROLS.items
        control - Make one control the way NIST's catalog writes it.
    """
    groups = []
    for family, (title, rows) in CONTROLS.items():
        top = []
        for name, words, subs in rows:
            body = control(name, words)
            body["controls"] = [control(sub, f"Enhancement {sub}", [{"name": "status", "value": "withdrawn"}] if sub == "ac-3.1" else []) for sub in subs]
            top.append(body)
        groups.append({"id": family, "title": title, "controls": top})
    return {"catalog": {"metadata": {"version": version, "last-modified": "2026-10-22T10:00:00.000000+00:00"}, "groups": groups}}


def profile(ids, version="5.2.0"):
    """Make a baseline profile that includes the given controls.

    Inputs:
        ids: the ids it includes.
        version: the version the profile says it is.
    Returns:
        What a profile file holds.
    Calls:
        None.
    """
    return {"profile": {"metadata": {"version": version}, "imports": [{"href": "catalog.json", "include-controls": [{"with-ids": list(ids)}]}]}}


class Folder(unittest.TestCase):
    """A folder with the files of NIST's catalog, and a way to run the extract script on it."""

    def setUp(self):
        """Write the small catalog and its three profiles into a new folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            self.addCleanup
            Path - builds a filesystem path
            self.write - Write the catalog and the three profiles, each of which a test may change.
        """
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.write()

    def write(self, base=None, low=None, moderate=None, high=None):
        """Write the catalog and the three profiles, each of which a test may change.

        Inputs:
            base: the catalog; the small one when not given.
            low: the profile of the low baseline.
            moderate: the profile of the moderate baseline.
            high: the profile of the high baseline.
        Returns:
            Nothing.
        Calls:
            json.dumps - writes JSON text
            catalog - Make a small catalog: two families, seven controls, one of them withdrawn.
            profile - Make a baseline profile that includes the given controls.
        """
        (self.folder / "profiles").mkdir(exist_ok=True)
        (self.folder / "catalog.json").write_text(json.dumps(base or catalog()), encoding="utf-8")
        for name, body in (("LOW", low or profile(LOW)), ("MODERATE", moderate or profile(MODERATE)), ("HIGH", high or profile(HIGH))):
            (self.folder / "profiles" / f"NIST_SP-800-53_rev5_{name}-baseline_profile.json").write_text(json.dumps(body), encoding="utf-8")

    def run_script(self, *words):
        """Run the extract script on the catalog and profiles, with the given words after the paths.

        Inputs:
            words: what to put after the three paths, such as --read and a day.
        Returns:
            The exit code, what it printed, and the path of the output file.
        Calls:
            subprocess.run - runs an outside command and waits
        """
        out = self.folder / "extract.json"
        done = subprocess.run([sys.executable, str(REPO / "scripts" / "build_nist_extract.py"), str(self.folder / "catalog.json"), str(self.folder / "profiles"), str(out), *words],
                              capture_output=True, text=True, timeout=120, cwd=self.folder)
        return done.returncode, done.stdout, out


class ExtractTests(Folder):
    """The script that makes docs/data/nist-800-53r5.json from the files NIST publishes."""

    def test_it_says_for_each_control_the_lowest_baseline_that_holds_it(self):
        """L is the lowest baseline, M and H follow, a control in none is -, and a withdrawn control is W.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            json.loads - parses JSON text
            self.assertEqual
        """
        code, said, out = self.run_script("--read", "2026-11-16")
        made = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(code, 0, said)
        self.assertEqual(made["controls"], {"ac-1": ["Policy and Procedures", "L"], "ac-2": ["Account Management", "L"], "ac-2.1": ["Enhancement ac-2.1", "M"],
                                            "ac-2.2": ["Enhancement ac-2.2", "H"], "ac-3": ["Access Enforcement", "-"], "ac-3.1": ["Enhancement ac-3.1", "W"],
                                            "ac-4": ["Information Flow Enforcement", "-"], "pm-1": ["Program Plan", "-"]})
        self.assertEqual(made["families"], {"ac": "Access Control", "pm": "Program Management"})
        self.assertEqual(made["baseline_sizes"], {"low": 2, "moderate": 3, "high": 4})
        self.assertEqual((made["schema"], made["version"], made["last_modified"], made["read"]), ("jdub-nist/1", "5.2.0", "2026-10-22", "2026-11-16"))
        self.assertEqual(said, "8 controls in 2 families; baselines {'low': 2, 'moderate': 3, 'high': 4}; " + f"{len(out.read_text(encoding='utf-8'))} bytes\n")

    def test_it_says_which_file_the_extract_was_made_from(self):
        """The output holds the hash and size of the catalog file and the addresses NIST publishes at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            json.loads - parses JSON text
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
            self.assertTrue
        """
        _, _, out = self.run_script()
        made, raw = json.loads(out.read_text(encoding="utf-8")), (self.folder / "catalog.json").read_bytes()
        self.assertEqual((made["source_sha256"], made["source_bytes"]), (hashlib.sha256(raw).hexdigest(), len(raw)))
        self.assertTrue(made["source"].startswith("https://") and made["source"].endswith("rev5_catalog.json"))
        self.assertEqual(sorted(made["profiles"]), ["high", "low", "moderate"])
        self.assertTrue(all(url.startswith("https://") and "baseline_profile.json" in url for url in made["profiles"].values()))

    def test_the_output_is_the_same_each_time_and_has_one_control_to_a_line(self):
        """Two runs give the same bytes, so that a change in NIST's catalog shows as lines of a difference.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            re.match - matches a pattern at the start of text
            self.assertTrue
        """
        _, _, out = self.run_script("--read", "2026-11-16")
        first = out.read_bytes()
        self.run_script("--read", "2026-11-16")
        self.assertEqual(out.read_bytes(), first)
        lines = first.decode("utf-8").splitlines()
        self.assertEqual(sum(1 for line in lines if re.match(r'^  "[a-z]{2}-[0-9.]+": \[', line)), 8)
        self.assertTrue(first.endswith(b"\n") and b"\r" not in first)

    def test_without_a_day_it_writes_the_day_it_was_run(self):
        """The day read is a day in the form 2026-11-16 when the words do not give one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertRegex
            json.loads - parses JSON text
        """
        _, _, out = self.run_script()
        self.assertRegex(json.loads(out.read_text(encoding="utf-8"))["read"], r"^\d{4}-\d{2}-\d{2}$")

    def test_a_profile_of_another_version_stops_it_and_writes_nothing(self):
        """A profile of another version than the catalog is named with both versions.

        Nothing is written.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write - Write the catalog and the three profiles, each of which a test may change.
            profile - Make a baseline profile that includes the given controls.
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            self.assertFalse
        """
        self.write(high=profile(HIGH, version="5.1.1"))
        code, said, out = self.run_script()
        self.assertEqual((code, said), (1, "cannot make the extract: the high profile is version 5.1.1 and the catalog is 5.2.0\n"))
        self.assertFalse(out.exists())

    def test_baselines_that_do_not_nest_stop_it(self):
        """Every control of Low must be in Moderate, and every one of Moderate in High.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write - Write the catalog and the three profiles, each of which a test may change.
            profile - Make a baseline profile that includes the given controls.
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        self.write(low=profile(["ac-1", "ac-4"]))
        code, said, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("the baselines do not nest", said)
        self.assertFalse(out.exists())

    def test_a_baseline_that_holds_what_the_catalog_lacks_stops_it(self):
        """An id in a profile that the catalog lacks is reported: the files do not belong together.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write - Write the catalog and the three profiles, each of which a test may change.
            profile - Make a baseline profile that includes the given controls.
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            self.assertIn
        """
        self.write(high=profile(HIGH + ["zz-9"]))
        code, said, _ = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("a baseline holds ids that the catalog does not: ['zz-9']", said)

    def test_a_baseline_that_holds_a_withdrawn_control_stops_it(self):
        """A withdrawn control in a baseline is a mistake of the files, and nothing is written.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write - Write the catalog and the three profiles, each of which a test may change.
            profile - Make a baseline profile that includes the given controls.
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        more = ["ac-3.1"]
        self.write(low=profile(LOW + more), moderate=profile(MODERATE + more), high=profile(HIGH + more))
        code, said, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("a baseline holds a withdrawn control", said)
        self.assertFalse(out.exists())

    def test_a_file_that_is_missing_or_not_json_stops_it(self):
        """A catalog or profile that is missing or is not JSON ends with a line saying no extract was made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the extract script with the catalog, the profiles and a place for the output, and then the given words.
            self.assertEqual
            self.assertTrue
            self.setUp
        """
        (self.folder / "profiles" / "NIST_SP-800-53_rev5_LOW-baseline_profile.json").unlink()
        code, said, _ = self.run_script()
        self.assertEqual(code, 1)
        self.assertTrue(said.startswith("cannot make the extract: "), said)
        self.setUp()
        (self.folder / "catalog.json").write_text("not json", encoding="utf-8")
        code, said, _ = self.run_script()
        self.assertEqual(code, 1)
        self.assertTrue(said.startswith("cannot make the extract: "), said)

    def test_the_wrong_number_of_words_shows_what_it_does_and_exits_2(self):
        """Without the three paths, or with a word it does not know, it prints how it is used.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            subprocess.run - runs an outside command and waits
            self.assertEqual
            self.assertIn
        """
        for words in ([], ["a", "b"], ["a", "b", "c", "--now"]):
            done = subprocess.run([sys.executable, str(REPO / "scripts" / "build_nist_extract.py"), *words], capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 2, words)
            self.assertIn("never fetches them", done.stdout)

    def test_it_never_reaches_for_the_network(self):
        """The script reads local files only: it imports nothing that opens a connection.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertEqual
        """
        text = (REPO / "scripts" / "build_nist_extract.py").read_text(encoding="utf-8")
        imports = set(re.findall(r"^(?:from|import) ([a-z_.]+)", text, re.M))
        self.assertEqual(imports, {"__future__", "datetime", "hashlib", "json", "sys", "pathlib", "typing"})


class PageScriptTests(unittest.TestCase):
    """The script that writes docs/APPS.md and docs/STANDARDS.md, run on a copy of the repository."""

    def setUp(self):
        """Make a copy of the repository parts the script needs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(PARTS)
        self.addCleanup(self.lab.close)
        self.root = self.lab.root

    def run_script(self, *words):
        """Run the page script in the copy.

        Inputs:
            words: what to put after the script's name.
        Returns:
            The exit code and what it printed.
        Calls:
            subprocess.run - runs an outside command and waits
        """
        done = subprocess.run([sys.executable, str(self.root / "scripts" / "gen_standards.py"), *words], capture_output=True, text=True, timeout=120, cwd=self.root)
        return done.returncode, done.stdout

    def test_check_passes_on_the_repository_as_it_is(self):
        """--check prints 'standards: OK', exits 0 and changes nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.run_script - Run the page script in the copy.
        """
        before = {p.name: p.read_bytes() for p in (self.root / "docs").glob("*.md")}
        self.assertEqual(self.run_script("--check"), (0, "standards: OK\n"))
        self.assertEqual({p.name: p.read_bytes() for p in (self.root / "docs").glob("*.md")}, before)

    def test_check_finds_a_page_that_was_edited_and_leaves_it_alone(self):
        """--check names the page, exits 1 and does not write it again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_script - Run the page script in the copy.
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        page = self.root / "docs" / "STANDARDS.md"
        page.write_text(page.read_text(encoding="utf-8") + "by hand\n", encoding="utf-8", newline="\n")
        edited = page.read_bytes()
        code, said = self.run_script("--check")
        self.assertEqual(code, 1)
        self.assertIn("docs/STANDARDS.md is not what the data in docs/data makes", said)
        self.assertTrue(said.endswith("standards: 1 problem(s)\n"))
        self.assertEqual(page.read_bytes(), edited)

    def test_without_check_it_writes_the_pages_that_differ_and_no_other(self):
        """A wrong page is written and named, a right one is left alone, and a second run writes nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.run_script - Run the page script in the copy.
        """
        right = (self.root / "docs" / "APPS.md").read_bytes()
        (self.root / "docs" / "APPS.md").write_text("# Apps by level\n\nby hand\n", encoding="utf-8", newline="\n")
        self.assertEqual(self.run_script(), (0, "wrote docs/APPS.md\nstandards: OK\n"))
        self.assertEqual((self.root / "docs" / "APPS.md").read_bytes(), right)
        self.assertEqual(self.run_script(), (0, "standards: OK\n"))

    def test_a_problem_in_the_data_writes_nothing(self):
        """With a mistake in the data no page is written, the mistake is shown and the exit code is 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.run_script - Run the page script in the copy.
            self.assertEqual
            self.assertIn
        """
        path = self.root / "docs" / "data" / "apps.json"
        book = json.loads(path.read_text(encoding="utf-8"))
        book["apps"][0]["nist"].append("zz-99")
        path.write_text(json.dumps(book, indent=1), encoding="utf-8")
        page = self.root / "docs" / "APPS.md"
        page.write_text("# Apps by level\n\nby hand\n", encoding="utf-8", newline="\n")
        code, said = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("the control zz-99 is not in NIST's catalog", said)
        self.assertEqual(page.read_text(encoding="utf-8"), "# Apps by level\n\nby hand\n")

    def test_a_broken_file_or_no_data_or_an_unknown_word_each_has_its_own_line(self):
        """An unreadable file is named; no data, or an unknown word, each has its own line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.run_script - Run the page script in the copy.
            self.assertIn
            shutil.rmtree - deletes a folder tree
        """
        self.assertEqual(self.run_script("--write")[0], 2)
        self.assertIn("--check", self.run_script("--write")[1])
        (self.root / "docs" / "data" / "links.json").write_text("{", encoding="utf-8")
        code, said = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("docs/data/links.json cannot be read", said)
        shutil.rmtree(self.root / "docs" / "data")
        self.assertEqual(self.run_script(), (1, "docs/data/apps.json is not there: there is nothing to make the pages from\n"))


if __name__ == "__main__":
    unittest.main()
