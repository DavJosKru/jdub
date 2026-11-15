"""The rules of the repository itself: the style checker passes, Python 3.10 is enough, the wrappers are right, and the copies from SAM are untouched."""
import ast
import hashlib
import re
import subprocess
import sys
import unittest

from tests import run_all, support
from jdub import lint, settings

REPO = support.REPO
PYTHON_FOLDERS = ("src", "scripts", "tests")
NEWER_TYPING = {"Self", "override", "LiteralString", "Never", "assert_never", "assert_type", "reveal_type", "Required", "NotRequired", "Unpack",
                "TypeVarTuple", "dataclass_transform"}
NEWER_WORDS = ("tomllib", "StrEnum", "ExceptionGroup", "TaskGroup", "itertools.batched", "datetime.UTC", "from datetime import UTC")


def python_files():
    """List the Python files of the repository that are its own code.

    Inputs:
        None.
    Returns:
        The paths under src, scripts and tests, sorted.
    Calls:
        None.
    """
    return sorted(p for folder in PYTHON_FOLDERS for p in (REPO / folder).rglob("*.py") if "__pycache__" not in p.parts)


class StyleTests(unittest.TestCase):
    """SAM's style rules, with SAM's own checker."""

    def test_the_style_checker_passes(self):
        """A plain run of the checker prints 'codecheck: OK'.

        Every file is within its size, every function is documented and every Calls section is current.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            subprocess.run - runs an outside command and waits
            self.assertEqual
        """
        done = subprocess.run([sys.executable, str(REPO / "scripts" / "codecheck.py")], cwd=REPO, capture_output=True, text=True, timeout=300)
        self.assertEqual(done.stdout.strip().splitlines()[-1:], ["codecheck: OK"], done.stdout[-3000:] + done.stderr[-1000:])
        self.assertEqual(done.returncode, 0)

    def test_the_limit_is_the_one_of_sam(self):
        """A file may hold 500 lines of code, and every kind of file follows the docstring rules.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.read_env
            self.assertEqual
        """
        values = settings.read_env(REPO / "vars" / "codestyle.env")
        self.assertEqual(values["MAX_CODE_LINES"], "500")
        self.assertEqual(values["DOCS_REQUIRED"].split(), ["*.py", "*.sh", "*.js"])
        self.assertEqual(values["DOCS_EXEMPT"], "")

    def test_the_copies_from_sam_are_untouched(self):
        """Each script taken over from SAM has the hash written down when it was taken over.

        Line ends do not count.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
        """
        listed = [line.split() for line in (REPO / "scripts" / "FROM_SAM.txt").read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
        self.assertEqual(sorted(name for _, name in listed), ["scripts/codecheck.py", "scripts/commentscan.py", "scripts/docscan.py"])
        for digest, name in listed:
            data = (REPO / name).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, f"{name} was changed by hand: take the new one over from SAM and write its hash in scripts/FROM_SAM.txt")

    def test_every_test_file_is_in_the_runner_and_the_other_way_round(self):
        """tests/run_all.py lists each tests/test_*.py once, and names no file that is not there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        there = sorted(f"tests/{p.name}" for p in (REPO / "tests").glob("test_*.py"))
        self.assertEqual(sorted(run_all.FILES), there)
        self.assertEqual(len(run_all.FILES), len(set(run_all.FILES)))

    def test_the_checks_pass_on_the_repository_itself(self):
        """'jdub lint' finds nothing in the repository as it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lint.run
            settings.load
            self.assertEqual
        """
        lines = []
        code = lint.run(settings.load(REPO, env={}, home=REPO / "nowhere"), [], lines.append)
        self.assertEqual((code, lines[-1]), (0, "lint: OK"), "\n".join(lines))


class PythonTests(unittest.TestCase):
    """Python 3.10 is the oldest the code asks for, and the program prints only what every terminal can show."""

    def test_the_code_reads_as_python_3_10(self):
        """No file uses a grammar that is newer than 3.10, and none imports a name that arrived later.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            python_files - List the Python files of the repository that are its own code.
            self.assertGreater
            ast.parse - parses Python source into a tree
            ast.walk - visits every node of a tree
            self.assertFalse
            self.fail
            self.assertNotIn
        """
        files = python_files()
        self.assertGreater(len(files), 40)
        for path in files:
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text, feature_version=(3, 10))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module == "typing":
                    later = NEWER_TYPING & {alias.name for alias in node.names}
                    self.assertFalse(later, f"{path.relative_to(REPO)} imports {sorted(later)} from typing, which Python 3.10 does not have")
                if isinstance(node, ast.Attribute) and node.attr == "UTC" and isinstance(node.value, ast.Name) and node.value.id == "datetime":
                    self.fail(f"{path.relative_to(REPO)} uses datetime.UTC, which Python 3.10 does not have")
            if path.name != "test_repo_rules.py":
                for word in NEWER_WORDS:
                    self.assertNotIn(word, text, f"{path.relative_to(REPO)} uses {word}, which Python 3.10 does not have")

    def test_the_program_holds_only_ascii(self):
        """What the program prints is plain ASCII, so that no console of any language shows a wrong character.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        for path in sorted((REPO / "src").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            bad = sorted({c for c in text if ord(c) > 127})
            self.assertEqual(bad, [], f"{path.relative_to(REPO)} holds {bad}")

    def test_no_python_file_has_a_carriage_return(self):
        """The checkout has LF everywhere in the code, whatever the machine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            python_files - List the Python files of the repository that are its own code.
            self.assertNotIn
        """
        for path in python_files():
            self.assertNotIn(b"\r", path.read_bytes(), str(path.relative_to(REPO)))

    def test_every_setting_the_code_names_is_in_the_file_and_every_line_of_the_file_is_used(self):
        """Nothing is built into the code and no line of vars/jdub.env is dead.

        JDUB_ROOT is the one name read before the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            settings.read_env
            self.assertEqual
        """
        used = set()
        for path in (REPO / "src").rglob("*.py"):
            used |= set(re.findall(r'"(JDUB_[A-Z0-9_]+)"', path.read_text(encoding="utf-8")))
        declared = set(settings.read_env(REPO / "vars" / "jdub.env"))
        self.assertEqual(used - declared, {"JDUB_ROOT"})
        self.assertEqual(declared - used, set())

    def test_every_line_of_the_settings_file_says_what_it_does(self):
        """A setting without a comment on its own line is a setting nobody can understand.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.match - matches a pattern at the start of text
            self.assertRegex
            self.assertGreater
        """
        count = 0
        for number, line in enumerate((REPO / "vars" / "jdub.env").read_text(encoding="utf-8").splitlines(), 1):
            if re.match(r"^[A-Z][A-Z0-9_]*=", line):
                count += 1
                self.assertRegex(line, r"#\s*\S.{8,}", f"vars/jdub.env:{number} has no comment")
        self.assertGreater(count, 20)


class WrapperTests(unittest.TestCase):
    """The two ways to start jdub: a script for Linux, macOS and WSL, and a batch file for Windows."""

    def test_the_script_is_a_plain_shell_script_with_unix_line_ends(self):
        """It starts with the shell line, has no carriage return, and runs the program that sits beside it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.assertNotIn
            self.assertIn
        """
        data = (REPO / "jdub").read_bytes()
        self.assertTrue(data.startswith(b"#!/bin/sh\n"))
        self.assertNotIn(b"\r", data)
        text = data.decode("utf-8")
        self.assertIn("-m jdub", text)
        self.assertIn("$root/src", text)
        self.assertIn("JDUB_ROOT=${JDUB_ROOT:-$root}", text)
        self.assertIn("exec", text)

    def test_the_batch_file_has_windows_line_ends_and_returns_the_exit_code_outside_brackets(self):
        """Every line ends with CR LF, and the exit code is handed on by lines of their own.

        %errorlevel% inside brackets would be read too early.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertFalse
            self.assertIn
        """
        data = (REPO / "jdub.cmd").read_bytes()
        self.assertEqual(data.count(b"\r\n"), data.count(b"\n"), "a line of jdub.cmd does not end with CR LF")
        lines = data.decode("utf-8").splitlines()
        self.assertEqual([l for l in lines if "errorlevel" in l].count("exit /b %errorlevel%"), 2)
        self.assertFalse([l for l in lines if l.rstrip().endswith("(") or l.strip() == ")"], "a bracketed block hides %errorlevel% from the line after it")
        text = "\n".join(lines)
        self.assertIn("-m jdub", text)
        self.assertIn("%root%\\src", text)
        self.assertIn("if not defined JDUB_ROOT", text)

    def test_the_repository_says_how_lines_end(self):
        """.gitattributes gives LF for everything, CRLF for the batch files, and leaves the archives alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        rules = [l.split() for l in (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        found = {r[0]: r[1:] for r in rules}
        self.assertEqual(found["*"], ["text=auto", "eol=lf"])
        self.assertEqual(found["*.cmd"], ["text", "eol=crlf"])
        for kind in ("*.png", "*.zip", "*.zst", "*.tar"):
            self.assertEqual(found[kind], ["binary"])

    def test_what_a_cluster_and_a_check_make_stays_out_of_git(self):
        """Reports, the state folder, seeds and Python's caches are ignored.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        lines = {l.strip() for l in (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()}
        for entry in ("__pycache__/", "*.pyc", "ci-out/", ".jdub/", "seed-out/", "*.tar", "*.tar.zst"):
            self.assertIn(entry, lines)


if __name__ == "__main__":
    unittest.main()
