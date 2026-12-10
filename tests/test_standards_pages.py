"""The figures and lists on the two pages are worked out again from the data by another route, so a fault in the page writer shows."""
import json
import re
import unittest
from collections import Counter

from tests import support
from jdub.standards import data as source

REPO = support.REPO
PLACES = ("standard", "local-dev", "DSOP", "development", "staging", "production", "OPS", "PIPE")
LABELS = {"on": "On by default", "opt": "Off unless switched on", "job": "Pipeline jobs", "prod": "Production only"}
START = {"L": "Low", "M": "Moderate", "H": "High", "-": "none of the three"}


def raw(name):
    """Read one data file of the repository.

    Inputs:
        name: the short name of the file: apps, fedramp, links, nist, dod or iso.
    Returns:
        What the file holds.
    Calls:
        json.loads - parses JSON text
    """
    return json.loads((REPO / "docs" / "data" / source.FILES[name]).read_text(encoding="utf-8"))


def page(leaf):
    """Read one of the two pages.

    Inputs:
        leaf: APPS.md or STANDARDS.md.
    Returns:
        The lines of the page.
    Calls:
        None.
    """
    return (REPO / "docs" / leaf).read_text(encoding="utf-8").splitlines()


def printed(control):
    """Write a control id as NIST prints it.

    Inputs:
        control: the id in OSCAL form, such as ac-2.1.
    Returns:
        For example AC-2(1).
    Calls:
        None.
    """
    base, _, enhancement = control.partition(".")
    return base.upper() + (f"({enhancement})" if enhancement else "")


def has(lines, text):
    """Say whether a line of the page is exactly the text.

    Inputs:
        lines: the lines of the page.
        text: the line.
    Returns:
        True when it is there.
    Calls:
        None.
    """
    return text in lines


def starts(lines, text):
    """Say whether a line of the page begins with the text.

    Inputs:
        lines: the lines of the page.
        text: the start of a line.
    Returns:
        True when one does.
    Calls:
        None.
    """
    return any(line.startswith(text) for line in lines)


class AppsPageTests(unittest.TestCase):
    """The apps page against the apps file."""

    def setUp(self):
        """Read the data and the page.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository.
            page - Read one of the two pages.
        """
        self.data, self.lines = {name: raw(name) for name in source.FILES}, page("APPS.md")
        self.apps = self.data["apps"]["apps"]
        self.text = "\n".join(self.lines)

    def test_the_opening_counts_the_apps_by_state(self):
        """The opening says how many programs are in each state, with the counted figures.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Counter
            self.assertIn
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
        """
        count = Counter(row["state"] for row in self.apps)
        self.assertIn(f"Of the {len(self.apps)} programs below, {count['built']} run in the first milestone", self.text)
        self.assertIn(f"{count['in-sam']} are defined in SAM's pipeline", self.text)
        self.assertIn(f"{count['partly']} are partly built and {count['designed']} are design only", self.text)
        for state in ("built", "in-sam", "partly", "designed"):
            self.assertTrue(has(self.lines, f"| `{state}` | {count[state]} | " + self.data["apps"]["states"][state] + " |"), state)

    def test_the_opening_says_on_which_days_the_addresses_were_opened(self):
        """The opening gives the day most addresses were opened and names the ones opened on another day.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Counter
            self.assertTrue
            self.assertEqual
            self.assertIn
        """
        months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

        def say(iso):
            """Write a date as the pages do.

            Inputs:
                iso: a date as 2026-11-16.
            Returns:
                For example 16 Nov 2026.
            Calls:
                None.
            """
            year, month, date = iso.split("-")
            return f"{int(date)} {months[int(month) - 1]} {year}"

        web = {row["id"]: row for row in self.data["links"]["links"] if row["kind"] == "web"}
        used = {name for row in self.apps + self.data["apps"]["brought"] for name in row["links"] if name in web}
        days = Counter(web[name]["read"] for name in used)
        main = max(days, key=lambda one: (days[one], one))
        sentence = next(line for line in self.lines if line.startswith("Every address below was opened on "))
        self.assertTrue(sentence.startswith(f"Every address below was opened on {say(main)}"), sentence)
        self.assertEqual(sentence.count("except"), 1 if len(days) > 1 else 0, sentence)
        for later in sorted(set(days) - {main}):
            late = sorted(web[name]["name"] for name in used if web[name]["read"] == later)
            self.assertIn(f"which {'were' if len(late) > 1 else 'was'} opened on {say(later)}", sentence)
            for one in late:
                self.assertIn(one, sentence)

    def test_each_level_lists_its_apps_with_the_counts_of_what_is_built(self):
        """Each mark of each level lists its apps in file order, with how many and how many are built.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lines.index
            LABELS.items
            self.assertEqual
        """
        for place in PLACES:
            start = self.lines.index(f"### Level {place}")
            block = self.lines[start:start + 12]
            for mark, label in LABELS.items():
                rows = [row for row in self.apps if row["where"].get(place) == mark]
                built = sum(1 for row in rows if row["state"] == "built")
                want = f"- **{label} ({len(rows)}; {built} built today):** " + ", ".join(row["name"] for row in rows)
                self.assertEqual(any(line == want for line in block), bool(rows), (place, mark))

    def test_each_app_has_a_row_in_each_of_the_three_tables_of_its_group(self):
        """Each app's row in the three tables says what the data says.

        That is what and why, licence and levels, and controls and links.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
            starts - Say whether a line of the page begins with the text.
            printed - Write a control id as NIST prints it.
            self.assertIsNotNone
            self.assertIn
        """
        links = {row["id"]: row for row in self.data["links"]["links"]}
        for row in self.apps:
            name = f"| **{row['name']}** | "
            self.assertTrue(has(self.lines, f"{name}{row['what']} | {row['why']} |"), row["id"])
            marks = " | ".join(row["where"].get(place, "") for place in PLACES)
            self.assertTrue(starts(self.lines, f"{name}{row['licence']} | `{row['state']}` | {marks} |"), row["id"])
            cites = f"{name}{', '.join(printed(c) for c in row['nist'])} | {', '.join(row['iso']) or '-'} | {'; '.join(row['dod']) or '-'} | `{row['fit']}` | "
            line = next((each for each in self.lines if each.startswith(cites)), None)
            self.assertIsNotNone(line, row["id"])
            for ident in row["links"]:
                entry = links[ident]
                self.assertIn(f"[{entry['name']}]({entry['url'] if entry['kind'] == 'web' else entry['path']})", line, f"{row['id']}: {ident}")

    def test_every_group_has_its_heading_and_its_rows_and_no_app_is_in_two(self):
        """Each group has its heading, and its first table has one row for each of its apps.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            self.lines.index
            self.assertEqual
        """
        total = 0
        for group in self.data["apps"]["groups"]:
            self.assertIn(f"### {group['title']}", self.lines)
            start = self.lines.index(f"### {group['title']}")
            table = self.lines[start + 4:]
            body = []
            for line in table[2:]:
                if not line.startswith("| **"):
                    break
                body.append(line)
            want = [row for row in self.apps if row["group"] == group["id"]]
            self.assertEqual(len(body), len(want), group["id"])
            total += len(want)
        self.assertEqual(total, len(self.apps))

    def test_the_appendix_has_one_row_for_each_control_that_is_cited_and_says_how_many(self):
        """The counts and the rows of the NIST table are the numbers of distinct controls the apps name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
            printed - Write a control id as NIST prints it.
            self.assertEqual
            re.match - matches a pattern at the start of text
        """
        nist = {name for row in self.apps for name in row["nist"]}
        iso = {name for row in self.apps for name in row["iso"]}
        dod = {name for row in self.apps for name in row["dod"]}
        self.assertIn(f"{len(nist)} controls of NIST SP 800-53 Rev 5, {len(iso)} controls of ISO/IEC 27002:2022 and {len(dod)} activities of the DoD guidebook are cited above.", self.text)
        catalog = self.data["nist"]["controls"]
        for name in nist:
            owners = ", ".join(row["name"] for row in self.apps if name in row["nist"])
            self.assertTrue(has(self.lines, f"| {printed(name)} | {catalog[name][0]} | {START[catalog[name][1]]} | {owners} |"), name)
        self.assertEqual(sum(1 for line in self.lines if re.match(r"^\| [A-Z]{2}-\d+(\(\d+\))? \| ", line)), len(nist))


class StandardsPageTests(unittest.TestCase):
    """The standards page against the FedRAMP file and NIST's extract."""

    def setUp(self):
        """Read the data and the page.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            raw - Read one data file of the repository.
            page - Read one of the two pages.
        """
        self.data, self.lines = {name: raw(name) for name in source.FILES}, page("STANDARDS.md")
        self.book, self.catalog = self.data["fedramp"], self.data["nist"]["controls"]
        self.text = "\n".join(self.lines)

    def test_the_baseline_table_has_the_counted_figures(self):
        """Each row gives NIST's size, counted from its controls, and FedRAMP's size from its file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.catalog.values
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
        """
        levels = [level for _, level in self.catalog.values()]
        counted = {"low": levels.count("L"), "moderate": levels.count("L") + levels.count("M"), "high": levels.count("L") + levels.count("M") + levels.count("H")}
        for name in counted:
            self.assertTrue(has(self.lines, f"| {name.capitalize()} | {counted[name]} | {self.book['baselines']['fedramp_rev5'][name]} |"), name)

    def test_the_days_table_has_every_row_of_the_data(self):
        """Each row of the table of days to fix a flaw is there, with the word days after each number.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
        """
        self.assertEqual(len(self.book["vdr"]["rows"]), 4)
        for row in self.book["vdr"]["rows"]:
            self.assertTrue(has(self.lines, f"| {row[0]} | {row[1]} days | {row[2]} days | {row[3]} days |"), row[0])

    def test_the_reach_sentence_counts_what_the_pages_name_of_the_high_baseline(self):
        """The page says how many controls of NIST's High baseline are named, and the figure is counted again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.catalog.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertEqual
            self.assertIn
        """
        named = {name for row in self.book["families"] for key in ("helps", "stays") for name in row[key]} | {name for row in self.data["apps"]["apps"] for name in row["nist"]}
        baseline = [name for name, (_, level) in self.catalog.items() if level in "LMH"]
        got = sum(1 for name in baseline if name in named)
        self.assertEqual(len(baseline), 370)
        self.assertIn(f"name {got} of the {len(baseline)} controls of NIST's High baseline", self.text)

    def test_each_family_says_how_many_controls_nist_holds_and_how_many_the_page_names(self):
        """In each family's section the two numbers are counted again from NIST's extract and the lists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.catalog.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertIn
            self.assertEqual
        """
        total = 0
        for row in self.book["families"]:
            held = [name for name, (_, level) in self.catalog.items() if name.startswith(row["id"] + "-") and level in "LMH"]
            named = [name for name in row["helps"] + row["stays"] if name in held]
            total += len(held)
            self.assertIn(f"NIST's baselines hold {len(held)} controls of this family. This page names {len(named)} of them; the rest are not mapped.", self.lines)
        self.assertEqual(total, 370)

    def test_each_family_lists_each_control_with_its_title_and_the_baseline_it_starts_in(self):
        """Each control that JDUB helps with, or that stays, has a row with its title and its lowest baseline.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lines.index
            self.assertIn
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
            printed - Write a control id as NIST prints it.
        """
        for row in self.book["families"]:
            start = self.lines.index(f"### {row['id'].upper()}: {row['name']}")
            end = next((i for i in range(start + 1, len(self.lines)) if self.lines[i].startswith(("### ", "## "))), len(self.lines))
            block = self.lines[start:end]
            if row["helps"]:
                self.assertIn(f"**Controls JDUB helps with ({len(row['helps'])}):**", block)
            for name in row["helps"] + row["stays"]:
                self.assertTrue(has(block, f"| {printed(name)} | {self.catalog[name][0]} | {START[self.catalog[name][1]]} |"), (row["id"], name))

    def test_the_tables_of_assessor_items_standards_and_indicators_have_one_row_each(self):
        """One row for each assessor item, each standard and each indicator theme; the themes add up to 46.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            has - Say whether a line of the page is exactly the text.
            starts - Say whether a line of the page begins with the text.
            self.assertEqual
        """
        for item in self.book["assessor"]:
            self.assertTrue(has(self.lines, f"| {item['what']} | `{item['state']}` | {item['where']} |"), item["what"])
        for row in self.book["standards"]:
            self.assertTrue(starts(self.lines, f"| **{row['name']}** | {row['version']} | "), row["id"])
        for row in self.book["ksi"]:
            self.assertTrue(starts(self.lines, f"| {row['theme']} | {row['count']} | "), row["theme"])
        self.assertEqual(sum(row["count"] for row in self.book["ksi"]), 46)

    def test_the_sources_list_each_web_link_of_the_fedramp_data_with_its_title_and_day(self):
        """Every web address the FedRAMP data cites is listed with the title the page gave and the day opened.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            source.walk_links - Collect the link ids that data files name.
            self.assertGreater
            self.assertTrue
            starts - Say whether a line of the page begins with the text.
        """
        links = {row["id"]: row for row in self.data["links"]["links"]}
        cited = source.walk_links({"fedramp": self.book}, ("fedramp",))
        self.assertGreater(len(cited), 20)
        months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        for ident in cited:
            row = links[ident]
            if row["kind"] == "web":
                year, month, day = row["read"].split("-")
                self.assertTrue(starts(self.lines, f"- [{row['name']}]({row['url']}): the page said \"{row['title']}\". Opened on {int(day)} {months[int(month) - 1]} {year}."), ident)


if __name__ == "__main__":
    unittest.main()
