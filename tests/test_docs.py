"""The guides say what the program does: every setting and every command is in them, nothing in them is made up, and they keep their shape."""
import re
import unittest
from pathlib import Path

from tests import support
from jdub import cli, settings
from jdub.runtime_fake import USE

REPO = support.REPO
DOCS = REPO / "docs"
SAMS = {"JDUB_COMMAND", "JDUB_UP_ARGS", "JDUB_PIPELINE_ARGS", "JDUB_DOWN_ARGS", "JDUB_DESTROY_ARGS", "JDUB_TEST_ARGS", "JDUB_DOCS_ARGS", "JDUB_VERSION_ARGS"}
STEPS = ("AIRGAP", "GETTING_STARTED", "INSTALLATION", "WITH_SAM")
NO_END = {"README", "COMMANDS", "CREDITS", "ROADMAP", "TROUBLESHOOTING", "APPS", "STANDARDS"}
SHAPE = ["What you will have at the end", "What you need first", "Steps", "If it does not work"]
WORDS = {"nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "twenty-one": 21, "twenty-two": 22, "twenty-three": 23, "twenty-four": 24, "twenty-five": 25, "twenty-six": 26, "twenty-seven": 27, "twenty-eight": 28, "twenty-nine": 29, "thirty": 30, "thirty-one": 31, "thirty-two": 32, "thirty-three": 33, "thirty-four": 34, "thirty-five": 35, "thirty-six": 36}


def guides():
    """List the guides for people.

    Inputs:
        None.
    Returns:
        The paths of the Markdown files of the docs folder, sorted.
    Calls:
        DOCS.glob
    """
    return sorted(DOCS.glob("*.md"))


def record_roadmap():
    """Read the design record's roadmap section.

    Inputs:
        None.
    Returns:
        The design record's whole text, and the part of it between the roadmap heading and the documentation plan.
    Calls:
        None.
    """
    record = (DOCS / "dev" / "EVALUATION.md").read_text(encoding="utf-8")
    return record, record.split("## Roadmap: milestones, each with a test\n", 1)[1].split("\n## Documentation plan\n", 1)[0]


def file_settings():
    """Read vars/jdub.env as a person would: each name with its value and the comment on its line.

    Inputs:
        None.
    Returns:
        Name to (value, comment), in file order.
    Calls:
        re.match - matches a pattern at the start of text
    """
    found = {}
    for line in (REPO / "vars" / "jdub.env").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Z][A-Z0-9_]*)=([^#]*?)\s*(?:#\s*(.*?))?\s*$", line)
        if match:
            found[match.group(1)] = (match.group(2), match.group(3) or "")
    return found


def table(path):
    """Read the settings tables of a guide.

    Inputs:
        path: the guide.
    Returns:
        A list of (name, default, description) for each row whose first cell is a setting; 'empty' is read as an empty value.
    Calls:
        re.match - matches a pattern at the start of text
    """
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\| `(JDUB_[A-Z0-9_]+)` \| (.*?) \| (.*) \|$", line)
        if match:
            default = match.group(2).strip()
            rows.append((match.group(1), "" if default == "empty" else default.strip("`"), match.group(3).strip()))
    return rows


def commands_of(parser):
    """List the commands of jdub's parser with the options of each.

    Inputs:
        parser: the argument parser.
    Returns:
        Command to the list of its option strings.
    Calls:
        None.
    """
    group = next(a for a in parser._actions if a.dest == "command")
    return {name: [s for a in sub._actions for s in a.option_strings if s.startswith("--") and s != "--help"] for name, sub in group.choices.items()}


class SettingsTests(unittest.TestCase):
    """The guide to the settings and the file of the settings are the same thing said twice, and a test keeps them so."""

    def test_the_guide_has_every_setting_once_with_its_default_and_its_words(self):
        """Each line of the file is one row of the tables, with the same name, default and words.

        The description is the file's own comment.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table - Read the settings tables of a guide.
            file_settings - Read vars/jdub.env as a person would: each name with its value and the comment on its line.
            self.assertEqual
        """
        rows = table(DOCS / "SETTINGS.md")
        names = [name for name, _, _ in rows]
        have = file_settings()
        self.assertEqual(sorted(names), sorted(have))
        self.assertEqual(len(names), len(set(names)), "a setting is in the guide twice")
        for name, default, words in rows:
            self.assertEqual((default, words), (have[name][0], have[name][1]), name)

    def test_every_setting_a_guide_names_exists(self):
        """A guide never names a setting that is not in the file.

        SAM's own settings, which WITH_SAM names, are the only others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            file_settings - Read vars/jdub.env as a person would: each name with its value and the comment on its line.
            guides - List the guides for people.
            re.findall - lists every pattern match
            self.assertIn
        """
        known = set(file_settings()) | SAMS | {"JDUB_ROOT"}
        for path in guides() + sorted((DOCS / "dev").glob("*.md")):
            for name in re.findall(r"\bJDUB_[A-Z0-9_]+\b", path.read_text(encoding="utf-8")):
                self.assertIn(name, known, f"{path.name} names {name}, which is no setting")

    def test_the_settings_page_says_how_to_change_one(self):
        """The page says how to change a setting: in the file, or by a variable for one run.

        It gives the commands for both kinds of computer.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            file_settings - Read vars/jdub.env as a person would: each name with its value and the comment on its line.
        """
        text = (DOCS / "SETTINGS.md").read_text(encoding="utf-8")
        self.assertIn("jdub.env", text)
        self.assertIn("JDUB_UP_WAIT=600 ./jdub up", text)
        self.assertIn("set JDUB_UP_WAIT=600", text)
        for value in ("auto", "fake"):
            self.assertIn(value, file_settings()["JDUB_RUNTIME"][1])

    def test_the_file_is_read_without_a_surprise(self):
        """The settings loader reads exactly the names the guide lists, and an environment variable wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.load
            self.assertEqual
            file_settings - Read vars/jdub.env as a person would: each name with its value and the comment on its line.
        """
        cfg = settings.load(REPO, env={}, home=REPO / "nowhere")
        self.assertEqual(sorted(cfg.values), sorted(file_settings()))
        again = settings.load(REPO, env={"JDUB_UP_WAIT": "7"}, home=REPO / "nowhere")
        self.assertEqual(again.get("JDUB_UP_WAIT"), "7")


class CommandTests(unittest.TestCase):
    """The guide to the commands lists the commands the program has, and the steps use only commands that exist."""

    def test_every_command_and_option_is_in_the_commands_guide(self):
        """Each command appears as a word of its own, and each of its options is written as it is typed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            commands_of - List the commands of jdub's parser with the options of each.
            cli.make_parser
            self.assertEqual
            self.assertRegex
            self.assertIn
        """
        text = (DOCS / "COMMANDS.md").read_text(encoding="utf-8")
        found = commands_of(cli.make_parser())
        self.assertEqual(sorted(found), sorted(["up", "down", "destroy", "status", "clusters", "config", "kubectl", "measure", "seed", "accept", "lint", "ci", "tools", "release", "fleet", "docs", "open", "test"]))
        for name, options in found.items():
            self.assertRegex(text, rf"`{name}[ `\[]", f"the command {name} is not in the commands guide")
            for option in options:
                self.assertIn(option, text, f"{name} {option} is not in the commands guide")
        for option in ("--version", "--runtime"):
            self.assertIn(option, text)

    def test_the_commands_of_later_milestones_are_said_to_be_later(self):
        """The two commands that only exist for SAM's buttons are in the section that says so.

        Each is named with its milestone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            self.assertEqual
        """
        text = (DOCS / "COMMANDS.md").read_text(encoding="utf-8")
        later = text[text.index("## Commands that belong to later milestones"):]
        self.assertIn("open pipeline --print", later)
        self.assertIn("test run --project PATH --json", later)
        for word in ("M2", "M9"):
            self.assertIn(word, later)
        self.assertEqual(sorted(cli.LATER), ["open", "test"])

    def test_the_commands_in_the_steps_exist(self):
        """A line of a code block that starts with the jdub command uses a command or option that exists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            commands_of - List the commands of jdub's parser with the options of each.
            cli.make_parser
            guides - List the guides for people.
            re.findall - lists every pattern match
            re.match - matches a pattern at the start of text
            self.assertTrue
            self.assertGreater
        """
        real = set(commands_of(cli.make_parser()))
        seen = 0
        for path in guides():
            for block in re.findall(r"```[a-z]*\n(.*?)```", path.read_text(encoding="utf-8"), re.S):
                for line in block.splitlines():
                    match = re.match(r"^(?:\$ |> )?(?:\./)?jdub(?:\.cmd)?\s+(\S+)", line.strip())
                    if match:
                        seen += 1
                        word = match.group(1)
                        self.assertTrue(word in real or word.startswith("-"), f"{path.name}: '{line.strip()}' uses a command jdub does not have")
        self.assertGreater(seen, 10)

    def test_the_quick_start_is_three_commands(self):
        """The start page and the front page of the repository's guides name the same first steps.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        text = (DOCS / "GETTING_STARTED.md").read_text(encoding="utf-8")
        steps = text[text.index("\n## Steps\n"):text.index("\n## If it does not work\n")]
        at = [steps.index(step) for step in ("./jdub seed build", "./jdub up", "./jdub status")]
        self.assertEqual(at, sorted(at))

    def test_docs_path_names_the_folder_of_these_guides(self):
        """'jdub docs --path' prints the folder these files are in; the plain command lists the guides.

        Each guide is listed with its title.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_docs - Run 'jdub docs' in this process on a copy of the guides.
            self.assertEqual
            Path - builds a filesystem path
            guides - List the guides for people.
            self.assertTrue
        """
        code, shown = self.run_docs("--path")
        self.assertEqual(code, 0)
        self.assertEqual(Path(shown.splitlines()[0]), DOCS)
        self.assertEqual(len(shown.splitlines()), 1)
        code, shown = self.run_docs()
        self.assertEqual(code, 0)
        listed = shown.splitlines()[1:]
        self.assertEqual(len(listed), len(guides()))
        self.assertTrue(any(line.split()[0] == "README.md" and "JDUB guides" in line for line in listed))

    def run_docs(self, *words):
        """Run 'jdub docs' in this process on a copy of the guides.

        Inputs:
            words: more words after docs.
        Returns:
            (the exit code, what it printed, with the folder of the copy written as the real one).
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        lab = support.Lab(("vars", "bundles", "docs"))
        self.addCleanup(lab.close)
        code, out, _ = lab.cli("docs", *words)
        return code, out.replace(str(lab.root / "docs"), str(DOCS))


class ShapeTests(unittest.TestCase):
    """Every guide has the shape the guides of SAM have, and says plainly what is not measured or not built."""

    def test_every_guide_says_what_you_will_have_at_the_end(self):
        """Apart from the index and the reference pages, each guide has that heading.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            guides - List the guides for people.
            self.assertIn
        """
        for path in guides():
            if path.stem not in NO_END:
                self.assertIn("\n## What you will have at the end\n", path.read_text(encoding="utf-8"), path.name)

    def test_the_guides_with_steps_keep_the_four_parts_in_order(self):
        """What you will have, what you need first, the steps, and what to do when it does not work.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.assertEqual
        """
        for name in STEPS:
            text = (DOCS / f"{name}.md").read_text(encoding="utf-8")
            at = [text.find(f"\n## {heading}\n") for heading in SHAPE]
            self.assertTrue(all(i >= 0 for i in at), f"{name} lacks one of {SHAPE}")
            self.assertEqual(at, sorted(at), f"{name} has its parts in another order")

    def test_the_memory_figures_name_the_run_that_measured_them(self):
        """A figure in the memory guide is a real one: the guide names the run and says it is one computer.

        A row without a figure says 'not measured yet'. Every figure is also in the maintainers' table, and none is a figure the stand-in runtime prints.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreaterEqual
            re.search - finds a pattern in text
            self.assertIn
            USE.values
            re.findall - lists every pattern match
            self.assertNotIn
            self.assertRegex
        """
        text = (DOCS / "MEMORY.md").read_text(encoding="utf-8")
        notes = (DOCS / "dev" / "M1.md").read_text(encoding="utf-8")
        figures = text[text.index("## The figures"):text.index("## If the cluster does not fit")]
        rows = [line for line in figures.splitlines() if line.startswith("| ") and "---" not in line and "Measured" not in line]
        self.assertGreaterEqual(len(rows), 3)
        measured = [row for row in rows if re.search(r"\d MiB", row)]
        self.assertGreaterEqual(len(measured), 1)
        for row in rows:
            if row not in measured:
                self.assertIn("not measured yet", row)
        made_up = {f"{value} MiB" for value in USE.values()}
        for figure in re.findall(r"\d+(?:\.\d+)? MiB", figures):
            self.assertIn(figure, notes, f"{figure} is not in the maintainers' table")
            self.assertNotIn(figure, made_up, f"{figure} is a figure of the stand-in runtime")
        self.assertIn("./jdub accept", figures)
        self.assertRegex(figures, r"on \d{4}-\d{2}-\d{2}")
        self.assertIn("one computer", figures)
        self.assertIn("not measured yet", notes)

    def test_the_first_pages_name_the_run_that_passed_and_say_it_is_one_computer(self):
        """The notes, the start page, the readme and the roadmap name the same acceptance run by its date.

        They say what it does not show: the start page tells a reader to take 'you will see' as 'you should see' until it has passed on theirs, the readme says it is one computer, and the roadmap says a milestone is not done until its acceptance test has run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.search - finds a pattern in text
            self.assertIsNotNone
            self.assertIn
        """
        notes = (DOCS / "dev" / "M1.md").read_text(encoding="utf-8")
        found = re.search(r"passed on a real Docker on (\d{4}-\d{2}-\d{2})", notes)
        self.assertIsNotNone(found)
        date = found.group(1)
        start = (DOCS / "GETTING_STARTED.md").read_text(encoding="utf-8")
        roadmap = (DOCS / "ROADMAP.md").read_text(encoding="utf-8")
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        for name, page in (("the start page", start), ("the roadmap", roadmap), ("the readme", readme)):
            self.assertIn(date, page, f"{name} does not name the run of {date}")
        self.assertIn("./jdub accept", start)
        self.assertIn("Until it has passed on yours", start)
        self.assertIn("**Accepted**", roadmap)
        self.assertIn("A milestone is not done until its acceptance test has run", roadmap)
        self.assertIn("one computer", readme)

    def test_the_windows_pages_say_what_a_double_click_on_the_batch_file_does(self):
        """Four pages say that jdub.cmd wants a terminal, and what a double-click on it does.

        The pages are the readme, the start page, the installation page and the troubleshooting page. A double-click gives jdub.cmd no command, so it lists the commands and waits for a key. A person who did that and saw a window close needs to find the reason on the first page they read.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        pages = {
            "the readme": REPO / "README.md",
            "the start page": DOCS / "GETTING_STARTED.md",
            "the installation page": DOCS / "INSTALLATION.md",
            "the troubleshooting page": DOCS / "TROUBLESHOOTING.md",
        }
        for name, path in pages.items():
            text = path.read_text(encoding="utf-8")
            self.assertIn("double-click", text, f"{name} does not say what a double-click on jdub.cmd does")
            self.assertIn("jdub.cmd", text)

    def test_the_guides_for_people_leave_out_the_maintainers_words(self):
        """No guide for people names a source folder, a build step or the maintainers' notes.

        The lint check says the same.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.read_env
            self.assertGreaterEqual
            guides - List the guides for people.
            self.assertNotIn
        """
        words = [w.strip() for w in settings.read_env(REPO / "vars" / "lint.env")["LINT_DOC_FORBIDDEN"].split(",") if w.strip()]
        self.assertGreaterEqual(len(words), 8)
        for path in guides():
            text = path.read_text(encoding="utf-8")
            for word in words:
                self.assertNotIn(word, text, f"{path.name} says {word}")

    def test_the_index_has_a_line_for_every_guide(self):
        """The index's table has one row for each guide, with the guide's title as the link text.

        The second column is a question.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertEqual
            guides - List the guides for people.
        """
        index = (DOCS / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| \[([^\]]+)\]\(([A-Z_]+\.md)\) \| (.+\?) \|$", index, re.M)
        self.assertEqual(sorted(name for _, name, _ in rows), sorted(p.name for p in guides() if p.name != "README.md"))
        for title, name, _ in rows:
            first = (DOCS / name).read_text(encoding="utf-8").splitlines()[0]
            self.assertEqual(first, f"# {title}", name)


class CreditsTests(unittest.TestCase):
    """The credits name every program of the tools list once, with its licence, and say what passing a release on asks."""

    def test_every_program_of_the_tools_list_has_one_row_with_a_licence(self):
        """Every tool of the list has one row in the credits, with a known licence, and no row is extra.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertGreaterEqual
            self.assertEqual
        """
        wanted = re.findall(r"^([a-z][a-z0-9-]*)=", (REPO / "vars" / "tools.env").read_text(encoding="utf-8"), re.M)
        self.assertGreaterEqual(len(wanted), 16)
        text = (DOCS / "CREDITS.md").read_text(encoding="utf-8")
        section = text.split("## What the pipeline runs, and what a release carries\n", 1)[1].split("\n## ", 1)[0]
        rows = re.findall(r"^\| `([a-z0-9-]+)` \|.*\| (?:MIT|Apache-2\.0|BSD-3-Clause|GPL-3\.0|LGPL-2\.1)[^|]* \|$", section, re.M)
        self.assertEqual(sorted(rows), sorted(wanted))

    def test_the_credits_say_what_passing_a_release_on_asks_and_that_it_is_not_met(self):
        """The credits give the duty of the GPL and LGPL and say a release is for your own organisation.

        The duty is said in the same words in the design record, which holds the open question.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        said = " ".join((DOCS / "CREDITS.md").read_text(encoding="utf-8").split())
        record = " ".join((DOCS / "dev" / "EVALUATION.md").read_text(encoding="utf-8").split())
        for words in ("the licence text and the way to the source", "inside your own organisation"):
            self.assertIn(words, said)
        self.assertIn("the licence text and the way to the source", record)


class PlanTests(unittest.TestCase):
    """The plan is said the same way in every place that says it, and the counts in words are the counts of things."""

    def test_the_user_roadmap_and_the_design_record_list_the_same_milestones_in_order(self):
        """The table of each, the figure of the record and the list of tests name the same milestones.

        A milestone such as M1b, M1c or M1d sits between two numbers, so the order is by number and then by the letter. M0 has no test line, because it only settles the questions.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            record_roadmap - Read the design record's roadmap section.
            re.findall - lists every pattern match
            self.assertEqual
        """
        _, section = record_roadmap()
        roadmap = (DOCS / "ROADMAP.md").read_text(encoding="utf-8")
        in_record = re.findall(r"^\| (M\d+[bcd]?) \|", section, re.M)
        in_table = re.findall(r"^\| (M\d+[bcd]?) \|", roadmap.split("## What each one will test")[0], re.M)
        in_tests = re.findall(r"^- \*\*(M\d+[bcd]?)\*\*", roadmap, re.M)
        in_figure = re.findall(r'\b(M\d+[bcd]?)\["', section)
        order = sorted(in_record, key=lambda m: (int(m[1:].rstrip("bcd")), m[-1] if m[-1] in "bcd" else ""))
        self.assertEqual(in_record, order)
        self.assertEqual(in_table, in_record)
        self.assertEqual(in_tests, [m for m in in_record if m != "M0"])
        self.assertEqual(sorted(set(in_figure)), sorted(in_record))

    def test_the_counts_said_in_words_are_the_counts_of_the_milestones_and_decisions(self):
        """The counts said in words match what they count: milestones, decisions and the table of changes.

        The readme and the roadmap say how many milestones, the figure says it in digits and the index says how many decisions. The decisions run from 1 with no gap, and so does the table of changes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            record_roadmap - Read the design record's roadmap section.
            re.findall - lists every pattern match
            re.search - finds a pattern in text
            self.assertEqual
        """
        record, section = record_roadmap()
        milestones = len(re.findall(r"^\| (M\d+[bcd]?) \|", section, re.M))
        for path in (REPO / "README.md", DOCS / "ROADMAP.md"):
            said = re.search(r"built in (\w+) milestones", path.read_text(encoding="utf-8"))
            self.assertEqual(WORDS[said.group(1)], milestones, path.name)
        caption = re.search(r"\*Figure: roadmap . (\d+) milestones", record)
        self.assertEqual(int(caption.group(1)), milestones)
        decisions = []
        for first, second in re.findall(r"^## Decisions? (\d+)(?: and (\d+))?:", record, re.M):
            decisions += [int(first)] + ([int(second)] if second else [])
        self.assertEqual(decisions, list(range(1, len(decisions) + 1)))
        index = (DOCS / "dev" / "README.md").read_text(encoding="utf-8")
        said = re.search(r"the (\w+(?:-\w+)?) decisions", index)
        self.assertEqual(WORDS[said.group(1)], len(decisions))
        changes = record.split("## What I would change\n", 1)[1].split("\n## ", 1)[0]
        numbers = [int(n) for n in re.findall(r"^\| (\d+) \|", changes, re.M)]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))


if __name__ == "__main__":
    unittest.main()
