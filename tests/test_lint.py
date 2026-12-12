"""The checks of 'jdub lint': each passes on the repository as it is, and each finds the mistake it exists for when one is planted in a copy."""
import ast
import json
import subprocess
import sys
import unittest

from tests import support
from jdub import JdubError, kinds, lint, profile
from jdub.lint import airgap, docs, names, neutral, pin, schemas

BANNED = ["Big" + " Bang", "Big" + "Bang", "big" + "bang", "twist" + "cli", "Twist" + "lock", "Prisma" + " Cloud", "prisma" + "cloud"]
# The other AI assistants and coding agents, written in pieces so that this file does not hold them either.
ASSISTANTS = ["Clau" + "de", "Anthro" + "pic", "Open" + "Code", "open" + "code", "Open" + "AI", "Chat" + "GPT", "chat" + " gpt", "Co" + "pilot",
              "co" + "-pilot", "Gem" + "ini", "Co" + "dex", "As" + "Decided", "as" + "decided", "One" + "Dev", "Let" + "ta", "Deep" + "Seek"]


def plant(lab, rel, text):
    """Write a file into a lab, making its folder.

    Inputs:
        lab: the lab.
        rel: the path from the repository folder.
        text: what it holds.
    Returns:
        The path.
    Calls:
        None.
    """
    path = lab.root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def change(lab, rel, old, new):
    """Replace a piece of text in a file of a lab, which must be there exactly once.

    Inputs:
        lab: the lab.
        rel: the path from the repository folder.
        old: the text to replace.
        new: what to put in its place.
    Returns:
        Nothing.
    Calls:
        None.
    """
    path = lab.root / rel
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{rel} has {text.count(old)} of {old!r}"
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def mentions(problems, *words):
    """Pick the problems that hold every one of the words.

    Inputs:
        problems: the lines a check gave.
        words: pieces of text that must all be in a line.
    Returns:
        The lines that hold them.
    Calls:
        None.
    """
    return [line for line in problems if all(word in line for word in words)]


class Base(unittest.TestCase):
    """A lab that holds every part of the repository a check looks at."""

    def setUp(self):
        """Make the lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(support.ALL)
        self.addCleanup(self.lab.close)
        self.cfg = self.lab.cfg


class HelperTests(Base):
    """What the checks share: which files are looked at, and how the answer is shown."""

    def test_star_stays_in_a_folder_and_double_star_crosses_folders(self):
        """A pattern's * stops at a slash, ** does not, and ? is one letter.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            lint.matches
            self.assertFalse
        """
        self.assertTrue(lint.matches("src/jdub/a.py", "src/jdub/*.py"))
        self.assertFalse(lint.matches("src/jdub/nodes/a.py", "src/jdub/*.py"))
        self.assertTrue(lint.matches("core/a/b/c.md", "core/**"))
        self.assertTrue(lint.matches("a1", "a?"))
        self.assertFalse(lint.matches("a/", "a?"))
        self.assertFalse(lint.matches("xa.py", "a.py"))
        self.assertTrue(lint.matches("a.py", "a.py"))
        self.assertFalse(lint.matches("aXpy", "a.py"))

    def test_files_skips_what_no_check_enters(self):
        """The folders LINT_SKIP_DIRS names, and files whose kind is not text, are left out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            lint.relative
            lint.files
            self.assertNotIn
            self.assertIn
            self.assertEqual
        """
        plant(self.lab, "ci-out/x.md", "# x\n")
        plant(self.lab, ".git/x.md", "# x\n")
        plant(self.lab, "src/x.bin", "x")
        plant(self.lab, "jdub", "#!/bin/sh\n")
        found = [lint.relative(self.cfg, p) for p in lint.files(self.cfg)]
        self.assertNotIn("ci-out/x.md", found)
        self.assertNotIn(".git/x.md", found)
        self.assertNotIn("src/x.bin", found)
        self.assertIn("jdub", found)
        self.assertIn("pipelines/shared/PINNED", found)
        self.assertEqual(found, sorted(found))
        every = [lint.relative(self.cfg, p) for p in lint.files(self.cfg, suffixes=False)]
        self.assertIn("src/x.bin", every)
        self.assertNotIn("ci-out/x.md", every)

    def test_files_keeps_only_what_the_patterns_name(self):
        """Patterns narrow the list, and a pattern that names nothing gives nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lint.relative
            lint.files
            self.assertIn
            self.assertTrue
            self.assertEqual
        """
        found = [lint.relative(self.cfg, p) for p in lint.files(self.cfg, ["vars/*.env"])]
        self.assertIn("vars/jdub.env", found)
        self.assertTrue(all(f.startswith("vars/") and f.endswith(".env") for f in found))
        self.assertEqual(lint.files(self.cfg, ["nothing/**"]), [])

    def test_relative_writes_slashes(self):
        """A path is shown from the repository folder, with / between folders.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            lint.relative
        """
        self.assertEqual(lint.relative(self.cfg, self.lab.root / "docs" / "dev" / "M1.md"), "docs/dev/M1.md")

    def test_config_needs_its_file(self):
        """Without vars/lint.env, or with an empty one, the error names it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            lint.config
            plant - Write a file into a lab, making its folder.
            self.assertRaises
        """
        self.assertIn("LINT_SKIP_DIRS", lint.config(self.cfg))
        plant(self.lab, "vars/lint.env", "# nothing here\n")
        with self.assertRaises(JdubError) as caught:
            lint.config(self.cfg)
        self.assertIn("vars/lint.env", str(caught.exception))
        (self.lab.root / "vars" / "lint.env").unlink()
        with self.assertRaises(JdubError):
            lint.config(self.cfg)

    def test_the_checks_come_in_a_fixed_order(self):
        """The seven checks have the names the guides use, in the order they run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            lint.checks
        """
        self.assertEqual(list(lint.checks()), ["neutral", "airgap", "names", "docs", "schemas", "pin", "standards"])

    def test_run_shows_one_line_for_each_check_and_a_verdict(self):
        """A clean repository gives ok lines and 'lint: OK'; a problem gives FAIL, the problem and a count.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            lint.run
            lint.checks
            plant - Write a file into a lab, making its folder.
            self.assertIn
            self.assertTrue
        """
        lines = []
        self.assertEqual(lint.run(self.cfg, [], lines.append), 0)
        self.assertEqual(lines, [f"ok   {name}" for name in lint.checks()] + ["lint: OK"])
        plant(self.lab, "vars/odd.env", "X=" + BANNED[3] + "\n")
        lines = []
        self.assertEqual(lint.run(self.cfg, [], lines.append), 1)
        self.assertIn("FAIL names", lines)
        self.assertIn("ok   neutral", lines)
        self.assertEqual(lines[-1], "lint: 1 problem(s)")
        self.assertTrue(any(l.startswith("     vars/odd.env:1:") for l in lines))

    def test_run_can_take_some_checks_only(self):
        """Naming checks runs those and no others; an unknown name is an error that lists the real ones.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            lint.run
            self.assertRaises
            self.assertIn
        """
        lines = []
        self.assertEqual(lint.run(self.cfg, ["pin", "names"], lines.append), 0)
        self.assertEqual(lines, ["ok   names", "ok   pin", "lint: OK"])
        with self.assertRaises(JdubError) as caught:
            lint.run(self.cfg, ["names", "nope"], lines.append)
        self.assertIn("there is no check called nope", str(caught.exception))
        self.assertIn("neutral, airgap, names, docs, schemas, pin, standards", str(caught.exception))

    def test_the_command_line_runs_it(self):
        """'jdub lint' exits 0 on a clean copy, and 1 when a check finds something.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli
            self.assertEqual
            self.assertTrue
            plant - Write a file into a lab, making its folder.
            self.assertIn
        """
        code, out, err = self.lab.cli("lint")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith("lint: OK\n"))
        plant(self.lab, "docs/GETTING_STARTED.md", "# Getting started\n\n[gone](gone.md)\n")
        code, out, _ = self.lab.cli("lint", "docs")
        self.assertEqual(code, 1)
        self.assertIn("FAIL docs", out)
        self.assertIn("the link gone.md goes nowhere", out)
        code, out, err = self.lab.cli("lint", "unknown")
        self.assertEqual(code, 1)
        self.assertIn("there is no check called unknown", err)


class NeutralTests(Base):
    """No cloud provider is named above the adapters."""

    def test_the_repository_is_neutral(self):
        """Nothing in the files above the adapters names a provider.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            neutral.check
        """
        self.assertEqual(neutral.check(self.cfg), [])

    def test_a_provider_word_is_found_with_its_place(self):
        """A line that names a provider is reported with the file, the line number and the word, in any case.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            neutral.check
            self.assertEqual
            self.assertTrue
        """
        plant(self.lab, "src/jdub/extra.py", 'x = 1\nregion = "Azure"\n')
        problems = neutral.check(self.cfg)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("src/jdub/extra.py:2: names a provider (Azure)"), problems[0])

    def test_every_provider_word_of_the_settings_is_looked_for(self):
        """Each word LINT_PROVIDER_WORDS names is found, whole words only.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lint.config
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            neutral.check
        """
        for word in lint.config(self.cfg)["LINT_PROVIDER_WORDS"].split():
            plant(self.lab, "src/jdub/extra.py", f"x = '{word}'\n")
            self.assertEqual(len(neutral.check(self.cfg)), 1, word)
        plant(self.lab, "src/jdub/extra.py", "laws = 'draws and eksa and gkex and a vpcs'\n")
        self.assertEqual(neutral.check(self.cfg), [])

    def test_an_adapter_may_name_its_provider(self):
        """The folder of the adapters is not looked at, because the provider's words belong there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            neutral.check
        """
        plant(self.lab, "src/jdub/nodes/cloud.py", "x = 'aws ec2 vpc'\n")
        self.assertEqual(neutral.check(self.cfg), [])

    def test_the_charts_the_defaults_and_the_cluster_modules_are_looked_at(self):
        """The charts, the Terragrunt units, the defaults and the cluster and bootstrap modules are neutral.

        Other modules (the ones that make nodes on one provider) are not looked at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            neutral.check
            self.assertEqual
        """
        shipped = "iac/shipped/"
        plant(self.lab, shipped + "charts/notes.md", "# Notes\n\nruns on vsphere\n")
        plant(self.lab, shipped + "terragrunt/notes.md", "# Notes\n\nruns on hetzner\n")
        plant(self.lab, shipped + "defaults/notes.md", "# Notes\n\nruns on gcp\n")
        plant(self.lab, shipped + "modules/cluster-ha/main.tf", "# azure\n")
        plant(self.lab, shipped + "modules/bootstrap-node/main.tf", "# openstack\n")
        plant(self.lab, shipped + "modules/nodes-aws/main.tf", "# aws\n")
        problems = neutral.check(self.cfg)
        self.assertEqual(sorted(p.split(":")[0] for p in problems),
                         [shipped + name for name in ("charts/notes.md", "defaults/notes.md", "modules/bootstrap-node/main.tf",
                                                      "modules/cluster-ha/main.tf", "terragrunt/notes.md")])


class AirgapTests(Base):
    """Only the builder uses the network, and an image's tag does not move."""

    def lock(self, edit):
        """Change bundles/lock.json in the lab.

        Inputs:
            edit: a function that changes the parsed file.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            json.dumps - writes JSON text
        """
        path = self.lab.root / "bundles" / "lock.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        edit(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_the_repository_never_goes_online_except_to_build_a_seed(self):
        """Nothing is wrong, and the builder really is the one file that imports a network module.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            airgap.check
            ast.parse - parses Python source into a tree
            self.assertIn
            airgap.imports
        """
        self.assertEqual(airgap.check(self.cfg), [])
        tree = ast.parse((self.lab.root / "src" / "jdub" / "seed.py").read_text(encoding="utf-8"))
        self.assertIn("urllib.request", airgap.imports(tree))

    def test_imports_are_listed_as_dotted_names(self):
        """Both ways of importing a module give its dotted name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ast.parse - parses Python source into a tree
            self.assertEqual
            airgap.imports
        """
        tree = ast.parse("import a.b\nfrom c import d\nfrom e.f import g as h\nimport json\n")
        self.assertEqual(airgap.imports(tree), ["a.b", "c", "c.d", "e.f", "e.f.g", "json"])

    def test_a_network_import_outside_the_builder_is_found(self):
        """One problem for the file, naming the modules and the file that may use them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            airgap.check
            self.assertEqual
            self.assertIn
        """
        plant(self.lab, "src/jdub/leak.py", "import urllib.request\nimport socket\nfrom http.client import HTTPConnection\n")
        problems = airgap.check(self.cfg)
        self.assertEqual(len(problems), 1)
        self.assertIn("src/jdub/leak.py: uses the network (http.client, socket, urllib.request)", problems[0])
        self.assertIn("only src/jdub/ci/tools.py, src/jdub/seed.py may", problems[0])

    def test_importing_the_module_from_its_package_is_found_too(self):
        """'from urllib import request' is the same thing as 'import urllib.request'.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            airgap.check
        """
        plant(self.lab, "src/jdub/nodes/leak.py", "from urllib import request\n")
        self.assertEqual(len(mentions(airgap.check(self.cfg), "src/jdub/nodes/leak.py")), 1)

    def test_the_scripts_are_looked_at_too(self):
        """A script of the repository may not use the network either.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            airgap.check
        """
        plant(self.lab, "scripts/fetch.py", "import ssl\n")
        self.assertEqual(len(mentions(airgap.check(self.cfg), "scripts/fetch.py", "ssl")), 1)

    def test_other_modules_are_fine(self):
        """A module that only sounds like a network one is not reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            airgap.check
        """
        plant(self.lab, "src/jdub/fine.py", "import urllib.parse\nimport json\nimport socketserver_not_a_module\n")
        self.assertEqual(airgap.check(self.cfg), [])

    def test_a_tag_that_can_move_is_not_a_pin(self):
        """latest, an empty tag and a missing tag are each reported with the image's key.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Change bundles/lock.json in the lab.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            airgap.check
        """
        for value in ("latest", ""):
            self.lock(lambda d, v=value: d["images"]["registry"].update(tag=v))
            self.assertEqual(len(mentions(airgap.check(self.cfg), "the image registry has no fixed tag")), 1, value)
        self.lock(lambda d: d["images"]["registry"].pop("tag"))
        self.assertEqual(len(mentions(airgap.check(self.cfg), "the image registry has no fixed tag")), 1)

    def test_an_unreadable_lock_is_a_problem_not_a_crash(self):
        """A lock that is not JSON, or is gone, is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            airgap.check
        """
        plant(self.lab, "bundles/lock.json", "{ not json")
        self.assertEqual(len(mentions(airgap.check(self.cfg), "bundles/lock.json cannot be read")), 1)
        (self.lab.root / "bundles" / "lock.json").unlink()
        self.assertEqual(len(mentions(airgap.check(self.cfg), "bundles/lock.json cannot be read")), 1)


class NamesTests(Base):
    """Words that must not appear anywhere."""

    def test_the_repository_has_none_of_them(self):
        """No file holds a banned name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            names.check
        """
        self.assertEqual(names.check(self.cfg), [])

    def test_each_banned_name_is_found_in_any_case_and_spacing(self):
        """Every spelling of the banned names is reported once, with the file and the line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            names.check
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        for word in BANNED:
            plant(self.lab, "docs/x.md", f"# x\n\nthe {word} thing\n")
            problems = names.check(self.cfg)
            self.assertEqual(len(problems), 1, word)
            self.assertTrue(problems[0].startswith("docs/x.md:3: uses a name JDUB does not use"), problems[0])
            self.assertIn("BB core", problems[0])

    def test_other_assistants_are_found_in_text_and_in_file_names(self):
        """The name of another AI assistant is reported in a line, and in the name of a file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            names.check
            self.assertEqual
            self.assertTrue
        """
        for word in ASSISTANTS:
            plant(self.lab, "docs/x.md", f"# x\n\nsee {word.upper()} and {word}\n")
            problems = names.check(self.cfg)
            self.assertEqual(len(problems), 1, word)
            self.assertTrue(problems[0].startswith("docs/x.md:3: uses a name JDUB does not use"), problems[0])
        plant(self.lab, "docs/x.md", "# x\n\nfine\n")
        plant(self.lab, f"docs/{ASSISTANTS[0].lower()}-notes.md", "# notes\n\nfine\n")
        self.assertEqual(names.check(self.cfg), [f"docs/{ASSISTANTS[0].lower()}-notes.md: is named with a name JDUB does not use"])

    def test_ordinary_words_next_to_them_are_fine(self):
        """Open code, open air and the like are not the name of an assistant.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            names.check
        """
        plant(self.lab, "docs/x.md", "# x\n\nopen code review, the open air, a decoded text, an autopilot, a pilot study, a code explorer, "
              "a gem in the sand, cod and chips, a chat with a friend, a co-operative, as decided in the meeting, one developer, someone develops it, "
              "a letter a day, deep seek and find\n")
        self.assertEqual(names.check(self.cfg), [])

    def test_bb_core_is_the_way_to_write_it(self):
        """The name the platform is written with is fine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            names.check
        """
        plant(self.lab, "docs/x.md", "# x\n\nthe BB core platform, big and bang apart, a twist on a cli, a prism of cloud\n")
        self.assertEqual(names.check(self.cfg), [])

    def test_every_kind_of_text_file_is_read(self):
        """Source, settings, pipeline files and the plain-named files are all looked at; a binary kind is not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            names.check
        """
        word = BANNED[3]
        for rel in ("src/jdub/x.py", "vars/x.env", "pipelines/x.yaml", "jdub", "PINNED", "modules/x/main.tf"):
            plant(self.lab, rel, f"# {word}\n")
        plant(self.lab, "src/x.bin", word)
        self.assertEqual(sorted(p.split(":")[0] for p in names.check(self.cfg)),
                         ["PINNED", "jdub", "modules/x/main.tf", "pipelines/x.yaml", "src/jdub/x.py", "vars/x.env"])

    def test_the_checker_does_not_hold_the_names_itself(self):
        """The file of this check is built from pieces, so the repository stays clean with the check in it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertNotIn
        """
        text = (self.lab.root / "src" / "jdub" / "lint" / "names.py").read_text(encoding="utf-8").lower()
        for word in ("big" + "bang", "big" + " bang", "twist" + "cli", "twist" + "lock", "prisma" + "cloud", "prisma" + " cloud"):
            self.assertNotIn(word, text)


class DocsTests(Base):
    """Every link works, every guide is in its index, and a guide for people does not point at source files."""

    def test_the_guides_are_in_order(self):
        """No problem is found in the guides as they are.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            docs.check
        """
        self.assertEqual(docs.check(self.cfg), [])

    def test_a_broken_link_is_found(self):
        """A link to a file that is not there is reported with the page it is on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            docs.broken_links
            self.assertEqual
        """
        plant(self.lab, "docs/README_EXTRA.md", "# Extra\n\nSee [the file](nothing.md).\n")
        problems = docs.broken_links(self.cfg)
        self.assertEqual(problems, ["docs/README_EXTRA.md: the link nothing.md goes nowhere"])

    def test_links_that_are_fine(self):
        """Links to the web, a mail address, a heading, a file, a titled link and a root path all pass.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            docs.broken_links
        """
        plant(self.lab, "docs/dev/LINKS.md", "# Links\n\n[web](https://example.org/x) [mail](mailto:a@b.c) [here](#links) "
                                            "[file](README.md#top) [titled](README.md \"the index\") [root](/docs/README.md) [up](../README.md)\n")
        self.assertEqual(docs.broken_links(self.cfg), [])

    def test_a_link_inside_a_code_block_is_an_example(self):
        """What is fenced is not a link, so an example that shows one does not fail the check.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            docs.broken_links
        """
        plant(self.lab, "docs/dev/EXAMPLE.md", "# Example\n\n```\n[a link](nowhere.md)\n```\n")
        self.assertEqual(docs.broken_links(self.cfg), [])

    def test_a_page_outside_docs_is_checked_too(self):
        """A README at the top or in another folder is read for links as well.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            docs.broken_links
        """
        plant(self.lab, "README.md", "# JDUB\n\n[guides](docs/README.md) [lost](docs/LOST.md)\n")
        plant(self.lab, "core/README.md", "# Core\n\n[up](../NOPE.md)\n")
        self.assertEqual(sorted(docs.broken_links(self.cfg)),
                         ["README.md: the link docs/LOST.md goes nowhere", "core/README.md: the link ../NOPE.md goes nowhere"])

    def test_a_missing_index_is_a_problem(self):
        """A folder of guides with no README.md has no index.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            docs.check
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
        """
        (self.lab.root / "docs" / "README.md").unlink()
        (self.lab.root / "docs" / "dev" / "README.md").unlink()
        problems = docs.check(self.cfg)
        self.assertEqual(len(mentions(problems, "is missing: it is the index of the folder")), 2)

    def test_a_guide_the_index_does_not_link_is_found(self):
        """A new page must be linked from the index of its folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            docs.check
            self.assertEqual
        """
        plant(self.lab, "docs/NEWPAGE.md", "# New page\n")
        plant(self.lab, "docs/dev/NEWNOTE.md", "# New note\n")
        problems = docs.check(self.cfg)
        self.assertEqual(problems, ["docs/README.md does not link NEWPAGE.md", "docs/dev/README.md does not link NEWNOTE.md"])

    def test_a_guide_must_have_a_name_sam_can_list(self):
        """Guide names are letters, digits, dots, dashes and underscores.

        The notes for maintainers may be named freely.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            docs.check
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
        """
        plant(self.lab, "docs/bad name.md", "# Bad\n")
        plant(self.lab, "docs/_hidden.md", "# Hidden\n")
        plant(self.lab, "docs/dev/odd name.md", "# Odd\n")
        index = self.lab.root / "docs" / "README.md"
        index.write_text(index.read_text(encoding="utf-8") + "\n[a](bad name.md) [b](_hidden.md)\n", encoding="utf-8")
        dev = self.lab.root / "docs" / "dev" / "README.md"
        dev.write_text(dev.read_text(encoding="utf-8") + "\n[o](odd%20name.md)\n", encoding="utf-8")
        problems = docs.check(self.cfg)
        self.assertEqual(len(mentions(problems, "the name must be letters, digits, dots, dashes and underscores")), 2)
        self.assertEqual(len(mentions(problems, "docs/dev/odd name.md")), 0)

    def test_the_first_line_of_a_page_is_its_title(self):
        """A page whose first line is not '# ...' is reported, in both folders.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            docs.check
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
        """
        for rel in ("docs/NOTITLE.md", "docs/dev/NOTITLE.md"):
            plant(self.lab, rel, "no title here\n")
        for rel in ("docs/README.md", "docs/dev/README.md"):
            index = self.lab.root / rel
            index.write_text(index.read_text(encoding="utf-8") + "\n[t](NOTITLE.md)\n", encoding="utf-8")
        problems = docs.check(self.cfg)
        self.assertEqual(len(mentions(problems, "the first line must be the title")), 2)

    def test_a_guide_for_people_does_not_name_source_files_or_build_steps(self):
        """Each phrase of LINT_DOC_FORBIDDEN is refused in a guide; a developer's note may use them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lint.config
            self.assertIn
            self.assertGreaterEqual
            plant - Write a file into a lab, making its folder.
            mentions - Pick the problems that hold every one of the words.
            docs.check
            self.assertEqual
        """
        phrases = [w.strip() for w in lint.config(self.cfg)["LINT_DOC_FORBIDDEN"].split(",") if w.strip()]
        self.assertIn("pip install", phrases)
        self.assertGreaterEqual(len(phrases), 8)
        index = self.lab.root / "docs" / "README.md"
        index.write_text(index.read_text(encoding="utf-8") + "\n[g](GUIDE.md)\n", encoding="utf-8")
        for phrase in phrases:
            plant(self.lab, "docs/GUIDE.md", f"# Guide\n\nRun {phrase} now.\n")
            found = mentions(docs.check(self.cfg), f"must not say '{phrase}'")
            self.assertEqual(len(found), 1, phrase)
        plant(self.lab, "docs/dev/NOTE.md", "# Note\n\nsrc/jdub and python3 and pip install\n")
        dev = self.lab.root / "docs" / "dev" / "README.md"
        dev.write_text(dev.read_text(encoding="utf-8") + "\n[n](NOTE.md)\n", encoding="utf-8")
        self.assertEqual(mentions(docs.check(self.cfg), "NOTE.md"), [])

    def test_a_phrase_is_not_split_into_its_words(self):
        """'pip install' is refused as two words together; 'pip' alone, or 'install' alone, is fine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            docs.check
            mentions - Pick the problems that hold every one of the words.
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
        """
        index = self.lab.root / "docs" / "README.md"
        index.write_text(index.read_text(encoding="utf-8") + "\n[g](GUIDE.md)\n", encoding="utf-8")
        plant(self.lab, "docs/GUIDE.md", "# Guide\n\nInstall the pip of a pipe, and clone a sheep; then install it.\n")
        self.assertEqual(docs.check(self.cfg), [])
        plant(self.lab, "docs/GUIDE.md", "# Guide\n\nUse pip install now.\n")
        self.assertEqual(len(mentions(docs.check(self.cfg), "pip install")), 1)
        change(self.lab, "vars/lint.env", "LINT_DOC_FORBIDDEN=src/,", "LINT_DOC_FORBIDDEN=alpha, beta gamma,   ,src/,")
        plant(self.lab, "docs/GUIDE.md", "# Guide\n\nalpha and beta alone.\n")
        self.assertEqual(len(mentions(docs.check(self.cfg), "'alpha'")), 1)
        self.assertEqual(mentions(docs.check(self.cfg), "'beta"), [])
        plant(self.lab, "docs/GUIDE.md", "# Guide\n\nbeta gamma together.\n")
        self.assertEqual(len(mentions(docs.check(self.cfg), "'beta gamma'")), 1)

    def test_prose_leaves_out_the_code_blocks(self):
        """The text of a page without its fenced blocks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            docs.prose
        """
        path = plant(self.lab, "docs/dev/P.md", "# P\n\nbefore\n```\ninside [a](b.md)\n```\nafter\n")
        self.assertEqual(docs.prose(path), "# P\n\nbefore\n\nafter\n")


class SchemasTests(Base):
    """The schemas are valid, and every configuration file and example follows the schema its kind names."""

    def test_the_repository_follows_its_schemas(self):
        """The schemas, the shipped defaults and the examples pass.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            schemas.check
        """
        self.assertEqual(schemas.check(self.cfg), [])

    def test_a_schema_that_is_not_json_is_reported(self):
        """The problem names the schema's file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            schemas.check
        """
        plant(self.lab, "schemas/app.schema.json", "{ nope")
        self.assertEqual(len(mentions(schemas.check(self.cfg), "schemas/app.schema.json cannot be read")), 1)
        (self.lab.root / "schemas" / "app.schema.json").unlink()
        self.assertEqual(len(mentions(schemas.check(self.cfg), "schemas/app.schema.json cannot be read")), 1)

    def test_a_broken_schema_is_an_error_that_names_it_when_a_profile_is_read(self):
        """Reading a profile with a schema that is not JSON says which schema, instead of a traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertRaises
            kinds.read_schema
            self.assertIn
            profile.load
            kinds.check_file
            self.assertEqual
        """
        plant(self.lab, "schemas/config.schema.json", "{ nope")
        with self.assertRaises(JdubError) as caught:
            kinds.read_schema(self.cfg, "config")
        self.assertIn("the schema config.schema.json cannot be read", str(caught.exception))
        with self.assertRaises(JdubError) as caught:
            profile.load(self.cfg, "standard")
        self.assertIn("config.schema.json cannot be read", str(caught.exception))
        kind, problems = kinds.check_file(self.cfg, self.lab.root / "iac" / "shipped" / "defaults" / "base.yaml")
        self.assertEqual(kind, "config")
        self.assertEqual(len(problems), 1)

    def test_a_schema_needs_a_title_and_the_type_object(self):
        """A schema without a title, or of another type, is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            schemas.check
        """
        path = self.lab.root / "schemas" / "workspace.schema.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("title")
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(len(mentions(schemas.check(self.cfg), "schemas/workspace.schema.json needs a title and type object")), 1)

    def test_a_keyword_the_checker_ignores_is_reported(self):
        """A schema keyword JDUB's checker does not understand would be skipped silently, so it is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            schemas.check
        """
        path = self.lab.root / "schemas" / "app.schema.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["patternProperties"] = {}
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(len(mentions(schemas.check(self.cfg), "schemas/app.schema.json", "'patternProperties'")), 1)

    def test_a_profile_that_breaks_its_schema_is_reported_with_its_path(self):
        """A value outside the enum is found, with the file's name in front.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            mentions - Pick the problems that hold every one of the words.
            schemas.check
            self.assertEqual
            self.assertIn
        """
        change(self.lab, "iac/shipped/defaults/base.yaml", "distribution: k3s ", "distribution: nonsense ")
        found = mentions(schemas.check(self.cfg), "iac/shipped/defaults/base.yaml: ")
        self.assertEqual(len(found), 1, found)
        self.assertIn("distribution", found[0])

    def test_a_file_without_a_kind_is_reported(self):
        """An example that does not name its kind cannot be checked, which is a problem in itself.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            mentions - Pick the problems that hold every one of the words.
            schemas.check
            self.assertEqual
            self.assertIn
        """
        plant(self.lab, "examples/odd.yaml", "schemaVersion: 1\nname: odd\n")
        found = mentions(schemas.check(self.cfg), "examples/odd.yaml: ")
        self.assertEqual(len(found), 1)
        self.assertIn("needs a line 'kind:'", found[0])

    def test_a_file_that_is_not_yaml_is_reported(self):
        """The reading error is shown with the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            schemas.check
        """
        plant(self.lab, "examples/odd.yaml", "kind: app\n\tname: odd\n")
        self.assertEqual(len(mentions(schemas.check(self.cfg), "examples/odd.yaml: ")), 1)

    def test_every_kind_needs_an_example(self):
        """A kind with no profile or example in the repository is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            schemas.check
        """
        (self.lab.root / "examples" / "app.yaml").unlink()
        self.assertEqual(schemas.check(self.cfg), ["there is no example or profile of kind app"])


class PinTests(Base):
    """The pipeline JDUB shares with SAM is the pinned one, and every one of its jobs is accounted for."""

    def test_the_pin_holds(self):
        """The files are the pinned ones, and the definition names the jobs of the shared pipeline.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.check
            pin.digests
            self.assertGreater
            pin.jobs
        """
        self.assertEqual(pin.check(self.cfg), [])
        self.assertEqual(set(pin.digests(self.cfg)), {"pipeline.env"})
        self.assertGreater(len(pin.jobs(self.cfg)), 30)
        self.assertEqual(pin.jobs(self.cfg)["ruff"], "unit-test")

    def test_a_changed_file_is_found(self):
        """A file that differs from its pin is reported with what to do.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            pin.check
            self.assertEqual
            self.assertIn
        """
        path = self.lab.root / "pipelines" / "shared" / "pipeline.env"
        path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
        found = pin.check(self.cfg)
        self.assertEqual(len(found), 1)
        self.assertIn("pipelines/shared/pipeline.env changed since it was pinned", found[0])
        self.assertIn("scripts/pin_pipeline.py", found[0])

    def test_a_file_that_was_added_or_removed_is_found(self):
        """A new file in the folder is not pinned; a pinned file that is gone is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            pin.check
            self.assertIn
            mentions - Pick the problems that hold every one of the words.
        """
        plant(self.lab, "pipelines/shared/extra.env", "A=1\n")
        self.assertEqual(pin.check(self.cfg), ["pipelines/shared/extra.env is not pinned"])
        (self.lab.root / "pipelines" / "shared" / "extra.env").unlink()
        (self.lab.root / "pipelines" / "shared" / "pipeline.env").unlink()
        found = pin.check(self.cfg)
        self.assertIn("pipelines/shared/pipeline.env is pinned and gone", found)
        self.assertEqual(len(mentions(found, "pipeline.env cannot be read", "cannot be compared")), 1, found)

    def test_a_missing_pin_file_says_how_to_make_one(self):
        """Without PINNED nothing can be compared.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            pin.check
        """
        (self.lab.root / "pipelines" / "shared" / "PINNED").unlink()
        self.assertEqual(len(mentions(pin.check(self.cfg), "PINNED is missing", "pin_pipeline.py")), 1)

    def test_writing_the_pin_accepts_what_is_there(self):
        """After a pipeline is taken over on purpose, the pin file is made from it and the check passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.check
            pin.write
            self.assertTrue
            self.assertNotIn
        """
        path = self.lab.root / "pipelines" / "shared" / "pipeline.env"
        path.write_text(path.read_text(encoding="utf-8") + "\n# taken over\n", encoding="utf-8")
        self.assertEqual(len(pin.check(self.cfg)), 1)
        written = pin.write(self.cfg)
        self.assertEqual(written, self.lab.root / "pipelines" / "shared" / "PINNED")
        self.assertEqual(pin.check(self.cfg), [])
        text = written.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# The pipeline JDUB shares with SAM, pinned"))
        self.assertEqual([l.split()[1] for l in text.splitlines() if not l.startswith("#")], ["pipeline.env"])
        self.assertNotIn("\r", text)

    def test_a_job_the_definition_does_not_list_is_found(self):
        """Every job of the shared pipeline must be taken or refused with a reason.

        So that a job SAM adds is never missed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            self.assertEqual
            pin.check
        """
        change(self.lab, "pipelines/definition.yaml", "  ruff: {use: true, stage: unit-test}\n", "")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml does not list the shared job ruff: take it, or say why not"])

    def test_a_job_the_shared_pipeline_lacks_is_found(self):
        """A job in the definition that the pipeline does not have is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            self.assertEqual
            pin.check
        """
        change(self.lab, "pipelines/definition.yaml", "  ruff: {use: true, stage: unit-test}\n",
               "  ruff: {use: true, stage: unit-test}\n  ghost: {use: true, stage: build}\n")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml lists the job ghost, which the shared pipeline does not have"])

    def test_a_job_in_another_stage_is_found(self):
        """The stage of a job in the definition must be the shared pipeline's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            self.assertEqual
            pin.check
        """
        change(self.lab, "pipelines/definition.yaml", "  ruff: {use: true, stage: unit-test}", "  ruff: {use: true, stage: sca}")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml: the job ruff is in stage sca, and the shared pipeline has it in unit-test"])

    def test_a_job_that_is_off_needs_its_reason(self):
        """A job JDUB does not run must say why.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            self.assertEqual
            pin.check
        """
        text = (self.lab.root / "pipelines" / "definition.yaml").read_text(encoding="utf-8")
        self.assertIn("e2e-sam: {use: false", text)
        line = next(l for l in text.splitlines() if l.strip().startswith("e2e-sam:"))
        change(self.lab, "pipelines/definition.yaml", line, "  e2e-sam: {use: false, stage: e2e}")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml: the job e2e-sam is off and gives no reason"])

    def test_a_shared_job_with_a_mode_or_a_when_that_does_not_exist_is_found(self):
        """A taken job may say how it runs: report or gate, and always or only when images are asked for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            change - Replace a piece of text in a file of a lab, which must be there exactly once.
            self.assertEqual
            pin.check
        """
        line = "  ruff: {use: true, stage: unit-test}"
        change(self.lab, "pipelines/definition.yaml", line, "  ruff: {use: true, stage: unit-test, mode: gate, when: image}")
        self.assertEqual(pin.check(self.cfg), [])
        change(self.lab, "pipelines/definition.yaml", "mode: gate, when: image}", "mode: loud, when: image}")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml: the job ruff has the mode 'loud' and runs when 'image': a mode is report or gate, and when is image or nothing"])
        change(self.lab, "pipelines/definition.yaml", "mode: loud, when: image}", "when: sometimes}")
        self.assertEqual(pin.check(self.cfg), ["pipelines/definition.yaml: the job ruff has the mode 'report' and runs when 'sometimes': a mode is report or gate, and when is image or nothing"])
        change(self.lab, "pipelines/definition.yaml", "when: sometimes}", "mode: off}")
        self.assertEqual(len(pin.check(self.cfg)), 1, "off is a mode of a run, and a job that is not wanted is use: false")

    def test_an_own_job_is_checked_for_its_stage_its_mode_its_files_and_its_reason(self):
        """An own job is checked for its stage, mode, files and reason.

        A job that only JDUB runs needs a stage of the shared pipeline, a mode, when image or nothing, its files and a reason, and may not be a shared job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.check
            plant - Write a file into a lab, making its folder.
            mentions - Pick the problems that hold every one of the words.
        """
        path = self.lab.root / "pipelines" / "definition.yaml"
        text = path.read_text(encoding="utf-8")
        head = text[:text.index("own:\n")]
        self.assertEqual(pin.check(self.cfg), [])
        good = "{stage: scan-image, mode: gate, when: image, artifacts: x, reason: y}"

        def found(own: str):
            """Put an own section into the definition and check the pin.

            Inputs:
                own: the lines under own:.
            Returns:
                The problems.
            Calls:
                plant - Write a file into a lab, making its folder.
                pin.check
            """
            plant(self.lab, "pipelines/definition.yaml", head + "own:\n" + own)
            return pin.check(self.cfg)

        self.assertEqual(found(f"  scan: {good}\n"), [])
        self.assertEqual(len(mentions(found(f"  ruff: {good}\n"), "the own job ruff is also a job of the shared pipeline")), 1)
        self.assertEqual(len(mentions(found("  scan: {stage: nowhere, mode: gate, artifacts: x, reason: y}\n"), "the own job scan is in stage nowhere")), 1)
        self.assertEqual(len(mentions(found("  scan: {stage: scan-image, mode: loud, artifacts: x, reason: y}\n"), "the own job scan has the mode loud")), 1)
        self.assertEqual(len(mentions(found("  scan: {stage: scan-image, mode: gate, when: sometimes, artifacts: x, reason: y}\n"), "runs when 'sometimes'")), 1)
        self.assertEqual(found("  scan: {stage: scan-image, mode: gate}\n"), ["pipelines/definition.yaml: the own job scan gives no artifacts",
                                                                              "pipelines/definition.yaml: the own job scan gives no reason"])

    def test_an_unreadable_definition_is_a_problem_not_a_crash(self):
        """A definition that is not YAML, or has no jobs, is reported.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            plant - Write a file into a lab, making its folder.
            self.assertEqual
            mentions - Pick the problems that hold every one of the words.
            pin.check
        """
        plant(self.lab, "pipelines/definition.yaml", "jobs: [\n")
        self.assertEqual(len(mentions(pin.check(self.cfg), "pipelines/definition.yaml cannot be read")), 1)
        plant(self.lab, "pipelines/definition.yaml", "schemaVersion: 1\n")
        self.assertEqual(len(mentions(pin.check(self.cfg), "pipelines/definition.yaml cannot be read")), 1)

    def test_the_script_checks_and_writes_the_pin_of_its_own_copy(self):
        """scripts/pin_pipeline.py --check exits 1 on a changed file and 0 after the pin was written.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            subprocess.run - runs an outside command and waits
            self.assertEqual
            self.assertIn
        """
        script = str(self.lab.root / "scripts" / "pin_pipeline.py")
        run = lambda *words: subprocess.run([sys.executable, script, *words], capture_output=True, text=True, timeout=60)
        self.assertEqual((run("--check").returncode, run("--check").stdout.strip()), (0, "pin: OK"))
        path = self.lab.root / "pipelines" / "shared" / "pipeline.env"
        path.write_text(path.read_text(encoding="utf-8") + "\n# taken over\n", encoding="utf-8")
        failed = run("--check")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("changed since it was pinned", failed.stdout)
        made = run()
        self.assertEqual(made.returncode, 0)
        self.assertIn("wrote", made.stdout)
        self.assertEqual(run("--check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
