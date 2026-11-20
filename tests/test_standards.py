"""The data of the apps page and the standards page is sound, the pages are what it makes, and the check finds each mistake it exists for."""
import json
import re
import unittest

from tests import support
from jdub import JdubError
from jdub.lint import standards
from jdub.standards import check, data as source, pages, verify

REPO = support.REPO
DATA = REPO / "docs" / "data"
PARTS = ("vars", "docs", "pipelines")
FAMILIES = ["ac", "at", "au", "ca", "cm", "cp", "ia", "ir", "ma", "mp", "pe", "pl", "ps", "ra", "sa", "sc", "si", "sr"]
OVERCLAIMS = ("fedramp compliant", "fedramp-compliant", "fedramp authorized", "fedramp-authorized", "fedramp authorised", "is compliant", "are compliant",
              "fully compliant", "meets all", "satisfies all", "certified by")


def raw(name):
    """Read one data file of the repository, with no help from the program that checks it.

    Inputs:
        name: the short name of the file: apps, fedramp, links, nist, dod or iso.
    Returns:
        What the file holds.
    Calls:
        json.loads - parses JSON text
    """
    return json.loads((DATA / source.FILES[name]).read_text(encoding="utf-8"))


def load(root, name):
    """Read one data file of a copy of the repository.

    Inputs:
        root: the repository folder of the copy.
        name: the short name of the file.
    Returns:
        What the file holds.
    Calls:
        json.loads - parses JSON text
    """
    return json.loads((root / "docs" / "data" / source.FILES[name]).read_text(encoding="utf-8"))


def edit(lab, name, change):
    """Change a data file of a lab: read it, let a function change what it holds, and write it back.

    Inputs:
        lab: the lab.
        name: the short name of the file.
        change: a function that takes what the file holds and changes it in place.
    Returns:
        Nothing.
    Calls:
        load - Read one data file of a copy of the repository.
        json.dumps - writes JSON text
    """
    value = load(lab.root, name)
    change(value)
    (lab.root / "docs" / "data" / source.FILES[name]).write_text(json.dumps(value, indent=1) + "\n", encoding="utf-8", newline="\n")


def pick(rows, test):
    """Give the first row that a test accepts.

    Inputs:
        rows: the rows.
        test: a function that says whether a row is the one.
    Returns:
        The row.
    Calls:
        None.
    """
    return next(row for row in rows if test(row))


def mentions(found, *words):
    """Pick the problems that hold every one of the words.

    Inputs:
        found: the lines a check gave.
        words: pieces of text that must all be in a line.
    Returns:
        The lines that hold them.
    Calls:
        None.
    """
    return [line for line in found if all(word in line for word in words)]


def claims(text):
    """Find the phrases that claim a system is compliant, authorised or validated.

    Inputs:
        text: a page or the data behind it.
    Returns:
        The phrases of OVERCLAIMS that the text holds, in any case.
    Calls:
        None.
    """
    return [phrase for phrase in OVERCLAIMS if phrase in text.lower()]


class DataTests(unittest.TestCase):
    """The data in the repository, read without the program that checks it."""

    def test_the_six_files_are_there_with_the_schemas_the_program_knows(self):
        """Each file has its schema name, and the folder holds no other data file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            source.SCHEMAS.items
            self.assertEqual
            raw - Read one data file of the repository, with no help from the program that checks it.
            DATA.glob
            source.FILES.values
        """
        for name, schema in source.SCHEMAS.items():
            self.assertEqual(raw(name)["schema"], schema, name)
        self.assertEqual(sorted(p.name for p in DATA.glob("*.json")), sorted(source.FILES.values()))

    def test_the_data_has_no_problems_and_the_pages_are_what_it_makes(self):
        """The check finds nothing in the data, and both pages are exactly what the data makes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            source.load - Read the six data files.
            self.assertEqual
            verify.problems - Check the data files.
            pages.stale - Name the pages in docs that are not what the data makes.
            verify.everything - Check the data, and when it is sound, the two pages.
        """
        data = source.load(REPO)
        self.assertEqual(verify.problems(REPO, data), [])
        self.assertEqual(pages.stale(REPO, data), [])
        self.assertEqual(verify.everything(REPO), [])

    def test_every_app_has_a_reason_a_control_a_link_and_a_level(self):
        """Each row says what and why in sentences and names a control, a link and a level.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertGreater
            self.assertTrue
        """
        rows = raw("apps")["apps"]
        self.assertGreater(len(rows), 50)
        for row in rows:
            self.assertTrue(row["what"].endswith(".") and row["why"].endswith("."), row["id"])
            for key in ("nist", "links", "where", "licence", "name"):
                self.assertTrue(row[key], f"{row['id']} has no {key}")

    def test_every_cited_control_is_in_the_catalog_and_none_is_withdrawn(self):
        """A NIST control that an app or a family names is in Rev 5, and ISO and DoD names are in their lists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertGreater
            self.assertIn
            self.assertNotEqual
        """
        catalog, apps, book = raw("nist")["controls"], raw("apps")["apps"], raw("fedramp")
        cited = [name for row in apps for name in row["nist"]] + [name for row in book["families"] for key in ("helps", "stays") for name in row[key]]
        self.assertGreater(len(set(cited)), 100)
        for name in cited:
            self.assertIn(name, catalog, name)
            self.assertNotEqual(catalog[name][1], "W", f"{name} is withdrawn")
        iso, dod = raw("iso")["controls"], raw("dod")["phases"]
        for row in apps:
            for name in row["iso"]:
                self.assertIn(name, iso, f"{row['id']}: {name}")
            for entry in row["dod"]:
                phase, _, activity = entry.partition(": ")
                self.assertIn(activity, dod.get(phase, []), f"{row['id']}: {entry}")

    def test_the_catalog_extract_counts_agree_with_themselves(self):
        """The baseline sizes are what the controls count, and the extract is Rev 5.2.0 in 20 families.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertEqual
            self.assertTrue
            re.fullmatch - matches a pattern against the whole text
        """
        nist = raw("nist")
        levels = [level for _, level in nist["controls"].values()]
        counted = {"low": levels.count("L"), "moderate": levels.count("L") + levels.count("M"), "high": levels.count("L") + levels.count("M") + levels.count("H")}
        self.assertEqual(nist["baseline_sizes"], counted)
        self.assertEqual(counted, {"low": 149, "moderate": 287, "high": 370})
        self.assertEqual((nist["version"], len(nist["families"])), ("5.2.0", 20))
        self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", nist["source_sha256"]))
        self.assertEqual({name: raw("fedramp")["baselines"]["nist"][name] for name in counted}, counted)

    def test_the_eighteen_families_are_the_ones_the_baselines_draw_on(self):
        """The 18 families are the ones the baselines draw on, in NIST's order and with its names.

        Program management and privacy have no control in any baseline, so they are not among them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertEqual
            self.assertNotIn
        """
        nist, rows = raw("nist"), raw("fedramp")["families"]
        self.assertEqual([row["id"] for row in rows], FAMILIES)
        for row in rows:
            self.assertEqual(row["name"], nist["families"][row["id"]])
        drawn = {name.split("-")[0] for name, (_, level) in nist["controls"].items() if level in "LMH"}
        self.assertEqual(sorted(drawn), FAMILIES)
        self.assertNotIn("pm", drawn)
        self.assertNotIn("pt", drawn)

    def test_a_family_says_what_provides_what_stays_and_what_it_rests_on(self):
        """A family that stays names no JDUB piece; every other one names its pieces and controls.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertIn
            self.assertTrue
            self.assertFalse
            self.assertEqual
        """
        apps = {row["id"] for row in raw("apps")["apps"]}
        for row in raw("fedramp")["families"]:
            self.assertIn(row["verdict"], ("provides", "partly", "stays"), row["id"])
            self.assertTrue(set(row["jdub"]) <= apps, row["id"])
            self.assertFalse(set(row["helps"]) & set(row["stays"]), row["id"])
            self.assertTrue(row["provides"] and row["left"] and row["evidence"] and row["links"], row["id"])
            if row["verdict"] == "stays":
                self.assertEqual((row["jdub"], row["helps"]), ([], []), row["id"])
            else:
                self.assertTrue(row["jdub"] and row["helps"], row["id"])

    def test_every_link_was_opened_and_each_one_is_used(self):
        """A web link is https and says when it was opened, a guide link has its guide, none is unused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertTrue
            re.fullmatch - matches a pattern against the whole text
            self.assertEqual
            source.walk_links - Collect the link ids that data files name.
        """
        data = {name: raw(name) for name in source.FILES}
        rows = data["links"]["links"]
        for row in rows:
            if row["kind"] == "web":
                self.assertTrue(row["url"].startswith("https://") and row["opened"] is True and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["read"]), row["id"])
                self.assertTrue(row["title"].strip(), row["id"])
            else:
                self.assertTrue((REPO / "docs" / row["path"]).is_file(), row["id"])
        self.assertEqual(sorted(source.walk_links(data)), sorted(row["id"] for row in rows))

    def test_the_walker_reads_every_key_that_holds_a_link_id_at_any_depth(self):
        """Single ids under link and nist_link and lists under links and also are read; other words are not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            source.walk_links - Collect the link ids that data files name.
        """
        data = {"apps": {"a": [{"link": "one", "deep": {"nist_link": "two", "links": ["three"], "also": ["four", "five"], "name": "six"}}], "links": "not a list"}}
        self.assertEqual(source.walk_links(data, ("apps",)), {"one", "two", "three", "four", "five"})
        self.assertEqual(source.walk_links({"apps": {}, "fedramp": {"x": {"link": "only"}}}, ("fedramp",)), {"only"})

    def test_the_apps_that_sams_pipeline_runs_name_jobs_of_the_pinned_file(self):
        """A row in the state in-sam names jobs that the pinned pipeline defines, and no other row names any.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            source.jobs - Read the jobs of the pinned shared pipeline.
            self.assertGreater
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertTrue
            self.assertFalse
        """
        pipeline = source.jobs(REPO)
        self.assertGreater(len(pipeline), 10)
        for row in raw("apps")["apps"]:
            if row["state"] == "in-sam":
                self.assertTrue(row["jobs"] and set(row["jobs"]) <= set(pipeline), row["id"])
            else:
                self.assertFalse(row.get("jobs"), row["id"])

    def test_both_pages_say_designed_not_tested_before_anything_else(self):
        """Each page opens with the words that say nothing was tried or assessed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        for leaf in ("APPS.md", "STANDARDS.md"):
            opening = (REPO / "docs" / leaf).read_text(encoding="utf-8").split("\n## ")[0]
            self.assertIn("**Designed, not tested.**", opening, leaf)
            self.assertIn("assessed", opening, leaf)

    def test_the_pages_name_every_app_and_every_family(self):
        """Each app is on the apps page in bold, and each family has a section on the standards page.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository, with no help from the program that checks it.
            self.assertIn
        """
        apps_page = (REPO / "docs" / "APPS.md").read_text(encoding="utf-8")
        standards_page = (REPO / "docs" / "STANDARDS.md").read_text(encoding="utf-8")
        for row in raw("apps")["apps"]:
            self.assertIn(f"**{row['name']}**", apps_page, row["id"])
        for row in raw("fedramp")["families"]:
            self.assertIn(f"### {row['id'].upper()}: {row['name']}", standards_page)

    def test_nothing_claims_that_a_system_is_compliant(self):
        """No page or data file claims compliance, and the guard finds a claim when one is there.

        The list of phrases is short on purpose. It catches what is easiest to type by mistake and does not replace reading the page. Words about FIPS are
        not in it, because the pages use them to say that no claim is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            claims - Find the phrases that claim a system is compliant, authorised or validated.
            DATA.glob
        """
        self.assertEqual(claims("JDUB is FedRAMP authorized and fully compliant."), ["fedramp authorized", "fully compliant"])
        self.assertEqual(claims("A platform is not authorized by itself."), [])
        for path in [REPO / "docs" / "APPS.md", REPO / "docs" / "STANDARDS.md"] + sorted(DATA.glob("*.json")):
            self.assertEqual(claims(path.read_text(encoding="utf-8")), [], path.name)


class PlantedTests(unittest.TestCase):
    """A mistake planted in a copy of the data is found, and what is found names the row and the mistake."""

    def setUp(self):
        """Make a copy of the guides, the data and the pinned pipeline.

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

    def found(self):
        """Run the check on the copy.

        Inputs:
            None.
        Returns:
            The problems of the data, or of the pages when the data is sound.
        Calls:
            verify.everything - Check the data, and when it is sound, the two pages.
        """
        return verify.everything(self.root)

    def test_a_clean_copy_has_no_problems(self):
        """Before anything is planted there is nothing to find, so the tests below mean something.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.found - Run the check on the copy.
        """
        self.assertEqual(self.found(), [])

    def test_a_control_that_is_not_in_the_catalog_is_found(self):
        """An app that names ZZ-99 is reported with the app and the id.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            load - Read one data file of a copy of the repository.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        edit(self.lab, "apps", lambda book: book["apps"][0]["nist"].append("zz-99"))
        name = load(self.root, "apps")["apps"][0]["id"]
        self.assertEqual(self.found(), [f"app {name}: the control zz-99 is not in NIST's catalog"])

    def test_a_withdrawn_control_is_found(self):
        """A control that Rev 5.2.0 withdrew cannot be cited.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        gone = next(name for name, (_, level) in load(self.root, "nist")["controls"].items() if level == "W")
        edit(self.lab, "apps", lambda book: book["apps"][0]["nist"].append(gone))
        name = load(self.root, "apps")["apps"][0]["id"]
        self.assertEqual(self.found(), [f"app {name}: the control {gone} is withdrawn"])

    def test_an_app_with_nothing_to_refer_to_is_found(self):
        """A row with no control, link, reason or level is reported with the field that is empty.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
            self.found - Run the check on the copy.
            self.assertEqual
        """
        name = load(self.root, "apps")["apps"][0]["id"]
        for key in ("nist", "links", "why", "where", "what"):
            before = load(self.root, "apps")["apps"][0][key]
            empty = [] if isinstance(before, list) else {} if isinstance(before, dict) else ""
            edit(self.lab, "apps", lambda book, key=key, empty=empty: book["apps"][0].__setitem__(key, empty))
            self.assertIn(f"app {name}: {key} is missing", self.found(), key)
            edit(self.lab, "apps", lambda book, key=key, before=before: book["apps"][0].__setitem__(key, before))
        self.assertEqual(self.found(), [])

    def test_a_sentence_without_a_full_stop_is_found(self):
        """What and why are sentences; one that stops without a full stop is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            load - Read one data file of a copy of the repository.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        edit(self.lab, "apps", lambda book: book["apps"][0].__setitem__("why", book["apps"][0]["why"].rstrip(".")))
        name = load(self.root, "apps")["apps"][0]["id"]
        self.assertEqual(self.found(), [f"app {name}: why must be a sentence that ends with a full stop"])

    def test_a_link_that_is_not_in_the_list_is_found(self):
        """A link id that links.json lacks is reported where an app or the FedRAMP file uses it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            self.found - Run the check on the copy.
        """
        edit(self.lab, "apps", lambda book: book["apps"][0]["links"].append("no-such-link"))
        self.assertEqual(len(mentions(self.found(), "the link no-such-link is")), 2)
        edit(self.lab, "apps", lambda book: book["apps"][0]["links"].remove("no-such-link"))
        edit(self.lab, "fedramp", lambda book: book["facts"][0].__setitem__("link", "also-missing"))
        self.assertEqual(len(mentions(self.found(), "also-missing")), 2)

    def test_a_link_that_nothing_uses_is_found(self):
        """A link kept in the list and cited nowhere is reported, so that the list does not grow stale.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        extra = {"id": "orphan", "name": "An orphan", "kind": "web", "url": "https://example.org/x", "title": "x", "opened": True, "read": "2026-11-16"}
        edit(self.lab, "links", lambda book: book["links"].append(extra))
        self.assertEqual(self.found(), ["the link orphan is in docs/data/links.json and nothing uses it"])

    def test_a_link_nobody_opened_is_found(self):
        """A web link needs the day it was opened, a title and an https address with no bar or bracket.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            self.found - Run the check on the copy.
        """
        first = load(self.root, "links")["links"][0]
        for change, words in ((lambda row: row.update(opened=False), "was opened"), (lambda row: row.pop("read"), "was opened"),
                              (lambda row: row.update(title=" "), "the title the page gave is missing"), (lambda row: row.update(url="http://example.org/x"), "must be https"),
                              (lambda row: row.update(name="a|b"), "holds a bracket or a bar")):
            before = dict(first)
            edit(self.lab, "links", lambda book, change=change: change(book["links"][0]))
            self.assertEqual(len(mentions(self.found(), f"link {first['id']}:", words)), 1, words)
            edit(self.lab, "links", lambda book, before=before: book["links"][0].clear() or book["links"][0].update(before))
        self.assertEqual(self.found(), [])

    def test_a_guide_link_to_a_page_that_is_not_there_is_found(self):
        """A link of the kind doc must go to a file in docs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            pick - Give the first row that a test accepts.
            load - Read one data file of a copy of the repository.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        edit(self.lab, "links", lambda book: pick(book["links"], lambda row: row["kind"] == "doc").__setitem__("path", "NOWHERE.md"))
        name = pick(load(self.root, "links")["links"], lambda row: row["kind"] == "doc")["id"]
        self.assertEqual(self.found(), [f"link {name}: the guide NOWHERE.md is not in docs"])

    def test_the_jobs_of_a_row_must_be_real_and_only_for_the_rows_that_have_them(self):
        """A job the pinned pipeline lacks, an in-sam row with no job and a job on another row are reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            pick - Give the first row that a test accepts.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        rows = load(self.root, "apps")["apps"]
        sam, other = pick(rows, lambda row: row["state"] == "in-sam"), pick(rows, lambda row: row["state"] == "designed")
        edit(self.lab, "apps", lambda book: pick(book["apps"], lambda row: row["id"] == sam["id"])["jobs"].append("not-a-job"))
        self.assertEqual(self.found(), [f"app {sam['id']}: the job not-a-job is not in the pinned pipeline"])
        edit(self.lab, "apps", lambda book: pick(book["apps"], lambda row: row["id"] == sam["id"]).pop("jobs"))
        self.assertEqual(self.found(), [f"app {sam['id']}: a row that SAM's pipeline runs today must name its jobs"])
        edit(self.lab, "apps", lambda book: pick(book["apps"], lambda row: row["id"] == sam["id"]).__setitem__("jobs", sam["jobs"]))
        edit(self.lab, "apps", lambda book: pick(book["apps"], lambda row: row["id"] == other["id"]).__setitem__("jobs", sam["jobs"]))
        self.assertEqual(self.found(), [f"app {other['id']}: only a row that SAM's pipeline defines may name jobs"])

    def test_an_iso_control_or_a_dod_activity_that_is_not_in_the_lists_is_found(self):
        """A control of ISO 27002 or an activity of the DoD guidebook that the list lacks is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        name = load(self.root, "apps")["apps"][0]["id"]
        edit(self.lab, "apps", lambda book: book["apps"][0]["iso"].append("A.99.99"))
        self.assertEqual(self.found(), [f"app {name}: the ISO control A.99.99 is not in the list"])
        edit(self.lab, "apps", lambda book: book["apps"][0]["iso"].remove("A.99.99"))
        edit(self.lab, "apps", lambda book: book["apps"][0]["dod"].append("Plan: Invented activity"))
        self.assertEqual(self.found(), [f"app {name}: the DoD activity 'Plan: Invented activity' is not in the guidebook list"])

    def test_a_word_outside_the_vocabulary_is_found(self):
        """A state, fit, group or level that the file does not define is reported, and so is a wrong schema.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            self.found - Run the check on the copy.
        """
        name = load(self.root, "apps")["apps"][0]["id"]
        for key, bad in (("state", "running"), ("fit", "guarantees"), ("group", "nothing")):
            before = load(self.root, "apps")["apps"][0][key]
            edit(self.lab, "apps", lambda book, key=key, bad=bad: book["apps"][0].__setitem__(key, bad))
            self.assertEqual(len(mentions(self.found(), f"app {name}: {key} '{bad}' is not one of")), 1, key)
            edit(self.lab, "apps", lambda book, key=key, before=before: book["apps"][0].__setitem__(key, before))
        edit(self.lab, "apps", lambda book: book["apps"][0]["where"].update({"Z": "on"}))
        self.assertEqual(self.found(), [f"app {name}: Z=on is not a level with a mark"])
        edit(self.lab, "apps", lambda book: book["apps"][0]["where"].pop("Z"))
        edit(self.lab, "apps", lambda book: book.__setitem__("schema", "jdub-apps/2"))
        self.assertEqual(self.found(), ["docs/data/apps.json: the schema is 'jdub-apps/2', not 'jdub-apps/1'"])

    def test_a_family_that_names_a_control_that_is_wrong_is_found(self):
        """A family's control that is unknown, of another family, withdrawn or in both lists is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            pick - Give the first row that a test accepts.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            self.found - Run the check on the copy.
        """
        gone = next(name for name, (_, level) in load(self.root, "nist")["controls"].items() if level == "W" and name.startswith("ac-"))
        for key in ("helps", "stays"):
            for bad, words in (("ac-9999", "is not in NIST's catalog"), ("si-4", "is not of the family AC"), (gone, "is withdrawn")):
                edit(self.lab, "fedramp", lambda book, key=key, bad=bad: pick(book["families"], lambda row: row["id"] == "ac")[key].append(bad))
                self.assertEqual(len(mentions(self.found(), f"family AC {key}: the control {bad}", words)), 1, (key, bad))
                edit(self.lab, "fedramp", lambda book, key=key, bad=bad: pick(book["families"], lambda row: row["id"] == "ac")[key].remove(bad))
        both = load(self.root, "fedramp")["families"][0]["helps"][0]
        edit(self.lab, "fedramp", lambda book: book["families"][0]["stays"].append(both))
        self.assertEqual(self.found(), ["family AC: a control cannot be both something JDUB helps with and something that stays"])

    def test_a_family_whose_verdict_does_not_fit_its_pieces_is_found(self):
        """A family that stays names no piece or control; one that is provided or partly provided names both.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            pick - Give the first row that a test accepts.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        rows = load(self.root, "fedramp")["families"]
        stays, partly, app = pick(rows, lambda row: row["verdict"] == "stays"), pick(rows, lambda row: row["verdict"] == "partly"), load(self.root, "apps")["apps"][0]["id"]
        edit(self.lab, "fedramp", lambda book: pick(book["families"], lambda row: row["id"] == stays["id"])["jdub"].append(app))
        self.assertEqual(self.found(), [f"family {stays['id'].upper()}: a family that stays with the operator names no JDUB piece and no control JDUB helps with"])
        edit(self.lab, "fedramp", lambda book: pick(book["families"], lambda row: row["id"] == stays["id"])["jdub"].clear())
        edit(self.lab, "fedramp", lambda book: pick(book["families"], lambda row: row["id"] == partly["id"])["helps"].clear())
        self.assertEqual(self.found(), [f"family {partly['id'].upper()}: a family that JDUB provides or partly provides names its pieces and the controls it helps with"])

    def test_a_family_that_is_missing_or_misnamed_or_names_an_unknown_app_is_found(self):
        """The families must be there in order with NIST's names, and their pieces must be apps.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
            self.found - Run the check on the copy.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
        """
        edit(self.lab, "fedramp", lambda book: book["families"][0]["jdub"].append("no-such-app"))
        self.assertIn("family AC: no-such-app is not an app of docs/data/apps.json", self.found())
        edit(self.lab, "fedramp", lambda book: book["families"][0]["jdub"].remove("no-such-app"))
        edit(self.lab, "fedramp", lambda book: book["families"][0].__setitem__("name", "Access"))
        self.assertEqual(self.found(), ["family AC: the name is not the one NIST gives"])
        edit(self.lab, "fedramp", lambda book: book["families"][0].__setitem__("name", "Access Control"))
        edit(self.lab, "fedramp", lambda book: book["families"].pop())
        self.assertEqual(len(mentions(self.found(), "the families must be AC, AT, AU", "in that order")), 1)

    def test_the_figures_of_the_baselines_are_counted_again(self):
        """A baseline size that its controls do not add up to, or that the FedRAMP file changes, is reported.

        So is a FedRAMP baseline that is smaller than NIST's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
            self.found - Run the check on the copy.
            self.assertEqual
        """
        edit(self.lab, "nist", lambda book: book["baseline_sizes"].__setitem__("low", 150))
        self.assertIn("docs/data/nist-800-53r5.json: the low baseline says 150 and its controls count 149", self.found())
        edit(self.lab, "nist", lambda book: book["baseline_sizes"].__setitem__("low", 149))
        edit(self.lab, "fedramp", lambda book: book["baselines"]["nist"].__setitem__("high", 371))
        self.assertEqual(self.found(), ["docs/data/fedramp.json: the NIST high baseline is 371 and NIST's file counts 370"])
        edit(self.lab, "fedramp", lambda book: book["baselines"]["nist"].__setitem__("high", 370))
        edit(self.lab, "fedramp", lambda book: book["baselines"]["fedramp_rev5"].__setitem__("moderate", 200))
        self.assertEqual(self.found(), ["docs/data/fedramp.json: FedRAMP's moderate baseline must be a number at least as big as NIST's 287"])

    def test_the_key_indicators_the_levels_and_the_days_must_be_whole(self):
        """46 indicators in 10 themes, the four impact levels in order and a table of days with three columns.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertEqual
            self.found - Run the check on the copy.
            load - Read one data file of a copy of the repository.
        """
        edit(self.lab, "fedramp", lambda book: book["ksi"][0].__setitem__("count", book["ksi"][0]["count"] + 1))
        self.assertEqual(self.found(), ["docs/data/fedramp.json: the key indicators must be 46 in 10 themes"])
        edit(self.lab, "fedramp", lambda book: book["ksi"][0].__setitem__("count", book["ksi"][0]["count"] - 1))
        edit(self.lab, "fedramp", lambda book: book["il"].pop(2))
        self.assertEqual(self.found(), ["docs/data/fedramp.json: the impact levels must be IL2, IL4, IL5, IL6"])
        edit(self.lab, "fedramp", lambda book: book.__setitem__("il", load(REPO, "fedramp")["il"]))
        edit(self.lab, "fedramp", lambda book: book["vdr"]["rows"][0].append(1))
        self.assertEqual(self.found(), ["docs/data/fedramp.json: the table of days needs three columns and a positive number of days in each row"])

    def test_a_standard_whose_version_differs_from_its_file_is_found(self):
        """The version the standards table gives for NIST must be the version of the extract of the catalog.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            pick - Give the first row that a test accepts.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        edit(self.lab, "fedramp", lambda book: pick(book["standards"], lambda row: row["id"] == "nist").__setitem__("version", "Rev 4"))
        self.assertEqual(self.found(), ["standard nist: the version 'Rev 4' does not say 5.2.0, which is the version of its data file"])

    def test_an_assessor_item_with_a_state_that_is_not_defined_is_found(self):
        """Each item says today, sam or design; any other word is reported with the start of the item.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            load - Read one data file of a copy of the repository.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        edit(self.lab, "fedramp", lambda book: book["assessor"][0].__setitem__("state", "done"))
        name = load(self.root, "fedramp")["assessor"][0]["what"][:30]
        self.assertEqual(self.found(), [f"assessor item {name!r}: the state must be one of today, sam, design"])

    def test_a_file_that_cannot_be_read_or_has_the_wrong_shape_is_an_error_with_its_name(self):
        """Broken JSON names the file; a file of the wrong shape says so.

        A file with a part missing, or a list where an object belongs, is of the wrong shape.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            verify.everything - Check the data, and when it is sound, the two pages.
            self.assertIn
            self.lab.close
            self.setUp - Make a copy of the guides, the data and the pinned pipeline.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
        """
        path = self.root / "docs" / "data" / "links.json"
        path.write_text("{ not json", encoding="utf-8")
        with self.assertRaises(JdubError) as caught:
            verify.everything(self.root)
        self.assertIn("docs/data/links.json cannot be read", str(caught.exception))
        self.lab.close()
        self.setUp()
        edit(self.lab, "apps", lambda book: book.pop("groups"))
        with self.assertRaises(JdubError) as caught:
            verify.everything(self.root)
        self.assertIn("docs/data holds a file of the wrong shape", str(caught.exception))
        (self.root / "docs" / "data" / "dod-devsecops.json").write_text("[]\n", encoding="utf-8")
        with self.assertRaises(JdubError) as caught:
            verify.everything(self.root)
        self.assertIn("docs/data holds a file of the wrong shape", str(caught.exception))

    def test_a_copy_without_the_data_has_nothing_to_check(self):
        """A repository that does not have docs/data is not an error: the check has nothing to look at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            shutil.rmtree - deletes a folder tree
            self.assertFalse
            source.present - Say whether the repository has the data of the standards pages at all.
            self.assertEqual
            self.found - Run the check on the copy.
        """
        import shutil
        shutil.rmtree(self.root / "docs" / "data")
        self.assertFalse(source.present(self.root))
        self.assertEqual(self.found(), [])

    def test_a_page_that_was_edited_by_hand_or_not_made_again_is_found(self):
        """A page that differs from what the data makes, or is gone, is reported with the way to put it right.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.found - Run the check on the copy.
            self.lab.close
            self.setUp - Make a copy of the guides, the data and the pinned pipeline.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
        """
        page = self.root / "docs" / "APPS.md"
        page.write_text(page.read_text(encoding="utf-8") + "\nA line added by hand.\n", encoding="utf-8", newline="\n")
        self.assertEqual(self.found(), ["docs/APPS.md is not what the data in docs/data makes: write it again with scripts/gen_standards.py, and do not edit it by hand"])
        page.unlink()
        self.assertEqual(self.found(), ["docs/APPS.md is missing: the data makes it, and the page script writes it (scripts/gen_standards.py)"])
        self.lab.close()
        self.setUp()
        edit(self.lab, "apps", lambda book: book["apps"][0].__setitem__("what", "A different sentence than the page has."))
        self.assertEqual(len(self.found()), 1)
        self.assertIn("docs/APPS.md is not what the data", self.found()[0])

    def test_the_lint_check_gives_the_problems_as_lines_and_a_broken_file_as_one_line(self):
        """The lint check gives what verify gives, and an unreadable file becomes one line, not a crash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            standards.check - Check the data files of docs/data and the two pages made from them.
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
        """
        self.assertEqual((standards.NAME, standards.check(self.lab.cfg)), ("standards", []))
        edit(self.lab, "apps", lambda book: book["apps"][0]["nist"].append("zz-99"))
        self.assertEqual(len(standards.check(self.lab.cfg)), 1)
        (self.root / "docs" / "data" / "iso27002-2022.json").write_text("nope", encoding="utf-8")
        found = standards.check(self.lab.cfg)
        self.assertEqual(len(found), 1)
        self.assertIn("docs/data/iso27002-2022.json cannot be read", found[0])

    def test_the_command_line_shows_the_check_and_its_verdict(self):
        """'jdub lint standards' prints ok on the copy, and FAIL with exit code 1 once a control is made up.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.lab.cli
            edit - Change a data file of a lab: read it, let a function change what it holds, and write it back.
            self.assertIn
        """
        self.assertEqual(self.lab.cli("lint", "standards"), (0, "ok   standards\nlint: OK\n", ""))
        edit(self.lab, "apps", lambda book: book["apps"][0]["nist"].append("zz-99"))
        code, out, _ = self.lab.cli("lint", "standards")
        self.assertEqual(code, 1)
        self.assertIn("FAIL standards", out)
        self.assertIn("the control zz-99 is not in NIST's catalog", out)

    def test_every_word_of_the_vocabulary_is_one_the_pages_explain(self):
        """The places, marks, states and fits that the program knows are the ones the apps file explains.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            load - Read one data file of a copy of the repository.
            self.assertEqual
        """
        book = load(self.root, "apps")
        for key, words in (("places", check.PLACES), ("marks", check.MARKS), ("states", check.STATES), ("fits", check.FITS)):
            self.assertEqual(sorted(book[key]), sorted(words), key)


if __name__ == "__main__":
    unittest.main()
