"""The programs that the code starts but does not download are on one list, so that the toolbox image, the kit and a runner carry every one."""
import ast
import unittest
from pathlib import Path
from typing import Dict, List

from tests import support

ROOT = support.REPO
LIST = ROOT / "vars" / "host-programs.env"
RUNNERS = {"call", "run", "Popen", "check_output", "check_call"}      # the calls that start a program: the first word of the list they are given
FINDERS = {"which", "need"}                                           # the calls that look for a program: the name they are given
# Programs that the code reaches without writing their name as a string: the Python it runs in, and an engine that is chosen from a pair of names.
INDIRECT = {"python3": "the Python that runs jdub (sys.executable)", "podman": "the choice between docker and podman in cli.py"}


def parse(path: Path) -> Dict[str, List[str]]:
    """Read a list of `name=a|b|c` lines, without the comments.

    Inputs:
        path: the file.
    Returns:
        Each name with the parts after it, split at the bars.
    Calls:
        None.
    """
    out: Dict[str, List[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, _, rest = line.partition("=")
        out[name.strip()] = [part.strip() for part in rest.split("|")]
    return out


def started(source: str) -> Dict[str, int]:
    """Find the programs that a piece of Python starts or looks for, when it names them as plain words.

    Inputs:
        source: the text of a Python file.
    Returns:
        Each program with the line of the first call that names it.
    Calls:
        ast.walk - visits every node of a tree
        ast.parse - parses Python source into a tree
    """
    found: Dict[str, int] = {}
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        call = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        word = None
        if call in FINDERS and node.args:
            word = node.args[0]
        elif call in RUNNERS and node.args and isinstance(node.args[0], ast.List) and node.args[0].elts:
            word = node.args[0].elts[0]
        if isinstance(word, ast.Constant) and isinstance(word.value, str):
            found.setdefault(word.value, node.lineno)
    return found


class HostProgramTests(unittest.TestCase):
    """The list of the programs that the system holds, held against the code and the guide."""

    def setUp(self):
        """Read the list, the list of downloaded tools and every program the code of JDUB starts.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            parse - Read a list of `name=a|b|c` lines, without the comments.
            started - Find the programs that a piece of Python starts or looks for, when it names them as plain words.
            self.code.setdefault
        """
        self.host = parse(LIST)
        self.tools = set(parse(ROOT / "vars" / "tools.env"))
        self.code: Dict[str, str] = {}
        for path in sorted((ROOT / "src" / "jdub").rglob("*.py")):
            for name, line in started(path.read_text(encoding="utf-8")).items():
                self.code.setdefault(name, f"{path.relative_to(ROOT).as_posix()}:{line}")

    def test_every_line_says_where_what_and_which_package(self):
        """Each line has three parts and a package for each family of system an image may be made from.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertGreaterEqual
            self.host.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        self.assertGreaterEqual(len(self.host), 8)
        for name, parts in self.host.items():
            self.assertEqual(len(parts), 3, f"{name}: the line is name=where|what|packages")
            self.assertTrue(all(parts), f"{name}: a part is empty")
            for family in ("apt ", "dnf ", "apk "):
                self.assertIn(family, parts[2], f"{name}: the packages do not name {family.strip()}")

    def test_no_program_is_on_both_lists(self):
        """A program that JDUB downloads is not also asked of the system.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        self.assertEqual(sorted(set(self.host) & self.tools), [])

    def test_every_program_the_code_starts_is_on_a_list(self):
        """A program the code starts or looks for is a downloaded tool or on the list of the system's programs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.code.items - Give one setting as a list of items separated by commas, each trimmed.
            self.assertEqual
        """
        missing = {name: where for name, where in self.code.items() if name not in self.host and name not in self.tools}
        self.assertEqual(missing, {}, "start of a program that vars/host-programs.env and vars/tools.env do not list: add it to the right one")

    def test_every_line_is_a_program_the_code_uses(self):
        """A line of the list is a program the code starts, or one of the two it reaches in another way.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertIn
        """
        unused = sorted(name for name in self.host if name not in self.code and name not in INDIRECT)
        self.assertEqual(unused, [], "a line of vars/host-programs.env that no code starts: take it out")
        for name in INDIRECT:
            self.assertIn(name, self.host, f"{name} is reached through {INDIRECT[name]} and must be on the list")

    def test_the_scan_of_the_code_sees_what_it_should(self):
        """The scan finds a program however the code names it, and finds the ones known to be needed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            started - Find the programs that a piece of Python starts or looks for, when it names them as plain words.
            self.assertIn
        """
        sample = 'import shutil, subprocess\nshutil.which("alpha")\nsubprocess.run(["beta", "-x"])\nctx.call(["gamma"])\nctx.need("delta")\nrun(["zeta"])\nx = f(["eta"])\n'
        self.assertEqual(sorted(started(sample)), ["alpha", "beta", "delta", "gamma", "zeta"])
        for name in ("zstd", "docker", "git", "bash", "openssl", "gh", "gitleaks", "grype", "cosign"):
            self.assertIn(name, self.code, f"the scan of the code does not see {name}, which it must")

    def test_the_guide_names_every_program(self):
        """The page for the people who build JDUB names each program of the list, so page and file agree.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        page = (ROOT / "docs" / "dev" / "TOOLS.md").read_text(encoding="utf-8")
        self.assertIn("vars/host-programs.env", page)
        for name in self.host:
            self.assertIn(f"`{name}`", page, f"docs/dev/TOOLS.md does not name {name}")


if __name__ == "__main__":
    unittest.main()
