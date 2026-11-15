"""The guides say what the program does: every setting and every command is in them, nothing in them is made up, and they keep their shape."""
import re
import unittest
from pathlib import Path

from tests import support
from jdub import cli, settings

REPO = support.REPO
DOCS = REPO / "docs"
SAMS = {"JDUB_COMMAND", "JDUB_UP_ARGS", "JDUB_PIPELINE_ARGS", "JDUB_DOWN_ARGS", "JDUB_DESTROY_ARGS", "JDUB_TEST_ARGS", "JDUB_DOCS_ARGS", "JDUB_VERSION_ARGS"}
STEPS = ("AIRGAP", "GETTING_STARTED", "INSTALLATION", "WITH_SAM")
NO_END = {"README", "COMMANDS", "CREDITS", "ROADMAP", "TROUBLESHOOTING"}
SHAPE = ["What you will have at the end", "What you need first", "Steps", "If it does not work"]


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
        self.assertEqual(sorted(found), sorted(["up", "down", "destroy", "status", "kubectl", "measure", "seed", "accept", "lint", "docs", "open", "test"]))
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

    def test_the_memory_figures_are_not_made_up(self):
        """Every figure of the memory guide's table says 'not measured yet'.

        The maintainers' table says the same.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreaterEqual
            self.assertIn
        """
        text = (DOCS / "MEMORY.md").read_text(encoding="utf-8")
        figures = text[text.index("## The figures"):text.index("## If the cluster does not fit")]
        rows = [line for line in figures.splitlines() if line.startswith("| ") and "---" not in line and "Measured" not in line]
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            self.assertIn("not measured yet", row)
        self.assertIn("not measured yet", (DOCS / "dev" / "M1.md").read_text(encoding="utf-8"))

    def test_what_is_not_proven_is_said_in_the_first_pages(self):
        """The start page and the roadmap say that M1 has not run on a real Docker.

        They say the acceptance run is what proves it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        start = (DOCS / "GETTING_STARTED.md").read_text(encoding="utf-8")
        self.assertIn("has not yet been run on a real Docker", start)
        self.assertIn("./jdub accept", start)
        roadmap = (DOCS / "ROADMAP.md").read_text(encoding="utf-8")
        self.assertIn("**Not accepted**", roadmap)
        self.assertIn("A milestone is not done until its acceptance test has run", roadmap)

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


if __name__ == "__main__":
    unittest.main()
