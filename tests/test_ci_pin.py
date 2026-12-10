"""jdub ci pin: the newest release of each tool is looked up, the hash of what is downloaded is recorded, and the two lock files are written whole or not at all."""
import hashlib
import unittest
from pathlib import Path
from typing import Dict, List, Mapping, Set
from unittest import mock

from tests import support
from jdub import JdubError, toolbox
from jdub.ci import pin, tools

ARCHIVE = b"an archive"
BINARY = b"a binary"
ENV = """# the tools
alpha=latest|https://github.com/o/alpha/releases/download/{tag}/alpha_{version}_linux.tar.gz|alpha-{tag}/alpha
beta=latest|https://example.test/beta-{version}||o/beta
# a tool that is held where it is
gamma=v1.0.0|https://github.com/o/gamma/releases/download/{tag}/gamma
delta=latest|pypi
epsilon=2.5.1|pypi
"""


def sha(data: bytes) -> str:
    """Hash bytes as the lock files do.

    Inputs:
        data: the bytes.
    Returns:
        The SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
    """
    return hashlib.sha256(data).hexdigest()


class Fake:
    """The internet of a pin: the tags that GitHub says, the releases that PyPI says, the files that can be downloaded and the addresses that fail."""

    def __init__(self) -> None:
        """Say what the world holds: the tags, the releases of PyPI and the files that can be downloaded.

        alpha 2.0.0 and beta 3.1 are the latest, gamma is held, and delta has a release for each Python.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.tags: Dict[str, str] = {"o/alpha": "v2.0.0", "o/beta": "v3.1", "o/gamma": "v9.9.9"}
        self.pypi: Dict[str, Mapping[str, object]] = {"delta": {"releases": {"1.0": [{"requires_python": ">=3.8"}], "1.2": [{"requires_python": ">=3.9"}],
                                                                              "1.10": [{"requires_python": ">=3.10"}], "2.0": [{"requires_python": ">=3.11"}]}}}
        self.files: Dict[str, bytes] = {"https://github.com/o/alpha/releases/download/v2.0.0/alpha_2.0.0_linux.tar.gz": ARCHIVE,
                                        "https://example.test/beta-3.1": BINARY, "https://github.com/o/gamma/releases/download/v1.0.0/gamma": BINARY}
        self.bad: Set[str] = set()
        self.asked: List[str] = []
        self.slept: List[float] = []

    def final_url(self, url: str) -> str:
        """Stand in for the page of the latest release: say where it would end.

        Inputs:
            url: https://github.com/OWNER/NAME/releases/latest.
        Returns:
            The page of the tag, or an answer without a tag for a repository that is not known.
        Calls:
            self.asked.append
            JdubError
        """
        self.asked.append(url)
        if url in self.bad:
            raise JdubError("no")
        repo = url.removeprefix("https://github.com/").removesuffix("/releases/latest")
        return f"https://github.com/{repo}/releases/tag/{self.tags[repo]}" if repo in self.tags else f"https://github.com/{repo}/releases"

    def json(self, url: str) -> Mapping[str, object]:
        """Stand in for the API of GitHub and the JSON of PyPI.

        Inputs:
            url: the address.
        Returns:
            What it says.
        Calls:
            self.asked.append
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        self.asked.append(url)
        if url in self.bad:
            raise JdubError("no")
        if url.startswith("https://pypi.org/pypi/"):
            return self.pypi[url.split("/")[4]]
        repo = url.removeprefix("https://api.github.com/repos/").removesuffix("/releases/latest")
        return {"tag_name": self.tags[repo]}

    def download(self, url: str, dest: Path) -> None:
        """Stand in for a download.

        Inputs:
            url: the address.
            dest: where to write it.
        Returns:
            Nothing.
        Calls:
            self.asked.append
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        self.asked.append(url)
        if url in self.bad or url not in self.files:
            raise JdubError(f"the download of {url} failed")
        dest.write_bytes(self.files[url])

    def net(self) -> "pin.Net":
        """Make the network of a pin out of these stand-ins.

        Inputs:
            None.
        Returns:
            The network; waiting only writes the seconds down.
        Calls:
            pin.Net - What pinning asks of the network: the real one is in jdub/ci/tools.py, and a test gives its own.
        """
        return pin.Net(self.final_url, self.json, self.download, self.slept.append)


class PinTests(unittest.TestCase):
    """What pinning writes, and what it does when the world does not answer."""

    def setUp(self):
        """Make a repository with a list of wanted tools and no lock yet, and the fake internet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Fake - The internet of a pin: the tags that GitHub says, the releases that PyPI says, the files that can be downloaded and the addresses that fail.
        """
        self.lab = support.Lab(parts=("vars",))
        self.addCleanup(self.lab.close)
        self.vars = self.lab.root / "vars"
        (self.vars / "tools.lock").unlink()
        (self.vars / "tools-python.lock").unlink()
        (self.vars / "tools.env").write_text(ENV, encoding="utf-8")
        self.world = Fake()
        self.lines: List[str] = []

    def pin(self, *names: str) -> int:
        """Pin with the fake internet.

        Inputs:
            names: the tools to pin (none: all).
        Returns:
            What pin returned.
        Calls:
            pin.pin - Write vars/tools.lock and vars/tools-python.lock from vars/tools.env.
            self.world.net - Make the network of a pin out of these stand-ins.
        """
        return pin.pin(self.lab.cfg, list(names), self.lines.append, self.world.net())

    def locks(self) -> List[str]:
        """Read what is in the two lock files.

        Inputs:
            None.
        Returns:
            The lines of the lock of programs, then the lines of the lock of Python tools.
        Calls:
            None.
        """
        return ((self.vars / "tools.lock").read_text(encoding="utf-8").splitlines() + (self.vars / "tools-python.lock").read_text(encoding="utf-8").splitlines())

    def row(self, name: str, tag: str, url: str, data: bytes, inner: str) -> str:
        """Write the line that the lock file has for a program.

        Inputs:
            name: the program.
            tag: its tag.
            url: its address.
            data: what the address serves.
            inner: where the program is inside.
        Returns:
            name|tag|address|hash|inner.
        Calls:
            sha - Hash bytes as the lock files do.
        """
        return "|".join([name, tag, url, sha(data), inner])

    def test_the_newest_release_of_each_tool_is_locked_with_the_hash_of_its_download(self):
        """A tool wanted as latest gets the newest tag and the hash of the file at the address that tag makes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.pin - Pin with the fake internet.
            self.locks - Read what is in the two lock files.
            self.row - Write the line that the lock file has for a program.
            self.assertIn
        """
        self.assertEqual(self.pin(), 0)
        alpha = "https://github.com/o/alpha/releases/download/v2.0.0/alpha_2.0.0_linux.tar.gz"
        self.assertEqual(self.locks(), [pin.HEADER, pin.COLUMNS, self.row("alpha", "v2.0.0", alpha, ARCHIVE, "alpha-v2.0.0/alpha"),
                                        self.row("beta", "v3.1", "https://example.test/beta-3.1", BINARY, "-"),
                                        self.row("gamma", "v1.0.0", "https://github.com/o/gamma/releases/download/v1.0.0/gamma", BINARY, "-"),
                                        pin.HEADER, "delta==1.10", "epsilon==2.5.1"])
        self.assertIn("pin: wrote vars/tools.lock (3 programs) and vars/tools-python.lock (2 Python tools)", self.lines)

    def test_what_it_writes_is_what_the_installer_reads(self):
        """What pin writes is what the installer reads: the same tags, hashes and versions.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            toolbox.locked - Read both lock files of JDUB's tools.
            self.assertEqual
            sha - Hash bytes as the lock files do.
        """
        self.pin()
        programs, pythons = toolbox.locked(self.lab.cfg)
        self.assertEqual(list(programs), ["alpha", "beta", "gamma"])
        self.assertEqual((programs["alpha"].tag, programs["alpha"].sha256, programs["alpha"].inner), ("v2.0.0", sha(ARCHIVE), "alpha-v2.0.0/alpha"))
        self.assertEqual(programs["beta"].inner, "-")
        self.assertEqual(pythons, {"delta": "delta==1.10", "epsilon": "epsilon==2.5.1"})

    def test_a_tag_that_was_typed_is_held_and_is_not_asked_of_github(self):
        """A tag that was typed is held, and GitHub is not asked for the newest.

        gamma has v1.0.0 in the file: GitHub says v9.9.9 is the newest, and the lock keeps v1.0.0.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.assertIn
            self.locks - Read what is in the two lock files.
            self.assertFalse
        """
        self.pin()
        self.assertIn("gamma|v1.0.0|https://github.com/o/gamma/releases/download/v1.0.0/gamma|", "\n".join(self.locks()))
        self.assertFalse(any("o/gamma" in asked and "releases/latest" in asked for asked in self.world.asked))

    def test_a_release_that_is_locked_already_is_not_downloaded_again(self):
        """A second pin changes no byte of the files and downloads nothing, whatever happens at the vendors.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.locks - Read what is in the two lock files.
            self.world.asked.clear
            self.assertEqual
            self.assertFalse
        """
        self.pin()
        before = self.locks()
        self.world.asked.clear()
        self.assertEqual(self.pin(), 0)
        self.assertEqual(self.locks(), before)
        self.assertFalse(any(asked in self.world.files for asked in self.world.asked))

    def test_a_newer_release_takes_the_place_of_the_locked_one(self):
        """A latest that moved replaces the row (new tag, address and hash), and only that tool is downloaded.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.world.asked.clear
            self.assertEqual
            self.assertIn
            self.row - Write the line that the lock file has for a program.
            self.locks - Read what is in the two lock files.
        """
        self.pin()
        self.world.tags["o/beta"] = "v4.0"
        self.world.files["https://example.test/beta-4.0"] = b"a newer binary"
        self.world.asked.clear()
        self.assertEqual(self.pin(), 0)
        self.assertIn(self.row("beta", "v4.0", "https://example.test/beta-4.0", b"a newer binary", "-"), self.locks())
        self.assertEqual([asked for asked in self.world.asked if asked in self.world.files], ["https://example.test/beta-4.0"])

    def test_naming_a_tool_pins_only_that_one(self):
        """Naming a tool pins only that one; the lines of the others stay as they are.

        That holds even when a newer release of the others exists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.locks - Read what is in the two lock files.
            self.assertEqual
            self.assertTrue
        """
        self.pin()
        before = self.locks()
        self.world.tags["o/beta"] = "v4.0"
        self.world.tags["o/alpha"] = "v3.0.0"
        self.world.files["https://example.test/beta-4.0"] = b"newer"
        self.assertEqual(self.pin("beta"), 0)
        after = self.locks()
        self.assertEqual([line for line in after if not line.startswith("beta|")], [line for line in before if not line.startswith("beta|")])
        self.assertTrue(any(line.startswith("beta|v4.0|") for line in after))

    def test_a_name_that_is_not_in_the_list_is_refused_and_says_what_is(self):
        """A name that is not in vars/tools.env is refused and the names that are there are listed.

        Nothing is written.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.pin - Pin with the fake internet.
            self.assertFalse
        """
        with self.assertRaisesRegex(JdubError, "zeta is not in vars/tools.env: it holds alpha, beta, gamma, delta, epsilon"):
            self.pin("zeta")
        self.assertFalse((self.vars / "tools.lock").exists())

    def test_the_api_of_github_answers_when_the_page_of_the_latest_release_does_not(self):
        """The lookup by the redirect fails three times, so the API of GitHub gives the tag.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.world.bad.add
            self.assertEqual
            self.pin - Pin with the fake internet.
            self.assertIn
            self.assertTrue
            self.locks - Read what is in the two lock files.
        """
        self.world.bad.add("https://github.com/o/alpha/releases/latest")
        self.assertEqual(self.pin(), 0)
        self.assertIn("https://api.github.com/repos/o/alpha/releases/latest", self.world.asked)
        self.assertTrue(any(line.startswith("alpha|v2.0.0|") for line in self.locks()))

    def test_a_lookup_is_tried_again_with_a_longer_wait_each_time_and_then_given_up(self):
        """A lookup that fails is tried again with longer waits, three times in all, and then given up.

        One that fails twice and then answers is used.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            JdubError
            self.assertEqual
            pin.attempt - Try a lookup or a download up to TRIES times, waiting longer each time, and raise the last failure.
            self.world.net - Make the network of a pin out of these stand-ins.
            self.world.slept.clear
            self.assertRaises
        """
        calls: List[str] = []

        def flaky(argument: str) -> str:
            """Fail twice, then answer.

            Inputs:
                argument: what it is given.
            Returns:
                The argument.
            Calls:
                calls.append
                JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            """
            calls.append(argument)
            if len(calls) < 3:
                raise JdubError("not yet")
            return argument

        self.assertEqual(pin.attempt(self.world.net(), flaky, "x"), "x")
        self.assertEqual(self.world.slept, [2.0, 4.0])
        self.world.slept.clear()
        calls.clear()
        with self.assertRaises(JdubError):
            pin.attempt(self.world.net(), lambda argument: (_ for _ in ()).throw(JdubError("never")), "y")
        self.assertEqual(self.world.slept, [2.0, 4.0])

    def test_a_tool_that_cannot_be_looked_up_keeps_its_locked_release_and_is_lost_without_one(self):
        """A lookup that fails leaves the locked release; with none locked nothing is written.

        Pin says which tool was lost.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.locks - Read what is in the two lock files.
            self.world.bad.update
            self.lines.clear
            self.assertEqual
            self.assertTrue
            self.assertIn
            self.assertFalse
        """
        self.pin()
        before = self.locks()
        self.world.bad.update({"https://github.com/o/alpha/releases/latest", "https://api.github.com/repos/o/alpha/releases/latest"})
        self.world.tags["o/beta"] = "v4.0"
        self.world.files["https://example.test/beta-4.0"] = b"newer"
        self.lines.clear()
        self.assertEqual(self.pin(), 0)
        self.assertTrue(any("alpha: could not look up the latest release of o/alpha; the locked release stays" in line for line in self.lines))
        self.assertEqual([line for line in self.locks() if line.startswith("alpha|")], [line for line in before if line.startswith("alpha|")])
        (self.vars / "tools.lock").unlink()
        self.lines.clear()
        self.assertEqual(self.pin(), 1)
        self.assertIn("pin: the lock files are NOT written, because alpha could not be resolved (see above)", self.lines)
        self.assertFalse((self.vars / "tools.lock").exists())

    def test_a_download_that_fails_is_an_error_for_a_tag_that_was_typed_and_not_for_latest(self):
        """A latest that cannot be downloaded keeps the locked one; a typed tag has no other.

        Then nothing is written and the old files stay.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.locks - Read what is in the two lock files.
            self.world.bad.add
            self.assertEqual
            ENV.replace
            self.lines.clear
            self.assertTrue
            self.vars.iterdir
        """
        self.pin()
        before = self.locks()
        self.world.tags["o/beta"] = "v4.0"
        self.world.files["https://example.test/beta-4.0"] = b"newer"
        self.world.bad.add("https://example.test/beta-4.0")
        self.assertEqual(self.pin(), 0)
        self.assertEqual(self.locks(), before)
        (self.vars / "tools.env").write_text(ENV.replace("gamma=v1.0.0", "gamma=v1.0.1"), encoding="utf-8")
        self.lines.clear()
        self.assertEqual(self.pin(), 1)
        self.assertTrue(any("ERROR gamma" in line and "you pinned v1.0.1" in line for line in self.lines))
        self.assertEqual(self.locks(), before)
        self.assertEqual([path.name for path in self.vars.iterdir() if path.name.endswith(".new")], [])

    def test_the_python_tool_is_the_newest_that_installs_on_the_oldest_python(self):
        """A Python tool is the newest release that installs on 3.10; a typed version is taken as it is.

        delta has 2.0 for Python 3.11 and up, so the lock has 1.10.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin with the fake internet.
            self.assertIn
            self.locks - Read what is in the two lock files.
            self.assertNotIn
        """
        self.pin()
        self.assertIn("delta==1.10", self.locks())
        self.assertIn("epsilon==2.5.1", self.locks())
        self.assertNotIn("https://pypi.org/pypi/epsilon/json", self.world.asked)

    def test_the_command_pins_with_the_network_it_is_given(self):
        """jdub ci pin runs it, shows the table and the line of what was written, and exits 0.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.world.net - Make the network of a pin out of these stand-ins.
            self.lab.cli
            self.assertEqual
            self.assertIn
        """
        with mock.patch("jdub.ci.pin.real_net", return_value=self.world.net()):
            code, out, err = self.lab.cli("ci", "pin", "beta")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("pin: wrote vars/tools.lock (3 programs) and vars/tools-python.lock (2 Python tools)", out)
        self.assertIn("beta    latest    v3.1  (new)", out)


class EnvTests(unittest.TestCase):
    """Reading the list of the tools that are wanted."""

    def read(self, text: str) -> List["pin.Want"]:
        """Read a list given as text.

        Inputs:
            text: the lines of vars/tools.env.
        Returns:
            The tools.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            pin.read_env - Read vars/tools.env.
        """
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tools.env"
            path.write_text(text, encoding="utf-8")
            return pin.read_env(path)

    def test_a_line_has_a_name_a_version_an_address_and_optionally_a_path_and_a_repository(self):
        """Comments and empty lines are skipped, and the fields that are not written are empty.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.read - Read a list given as text.
            pin.Want - One line of vars/tools.env: name=version|address|path|repository.
        """
        self.assertEqual(self.read(ENV)[:2], [pin.Want("alpha", "latest", "https://github.com/o/alpha/releases/download/{tag}/alpha_{version}_linux.tar.gz", "alpha-{tag}/alpha", ""),
                                              pin.Want("beta", "latest", "https://example.test/beta-{version}", "", "o/beta")])
        self.assertEqual(self.read("\n  # nothing\n"), [])

    def test_a_bad_line_is_refused_with_its_number(self):
        """A bad line is an error that names the line: no equals sign, no address, five fields, a name twice.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.assertRaisesRegex
            self.read - Read a list given as text.
        """
        for text, why in (("# c\nalpha latest https://x", "line 2: write name=version"), ("alpha=latest", "line 1: write name=version"),
                          ("alpha=latest|https://x|a|b|c", "line 1: write name=version"), ("=latest|https://x", "line 1: write name=version"),
                          ("a=latest|https://x\na=latest|https://y", "line 2: a is there twice")):
            with self.subTest(text=text), self.assertRaisesRegex(JdubError, why):
                self.read(text)

    def test_the_list_of_the_repository_and_its_lock_files_name_the_same_tools(self):
        """vars/tools.env and the lock files name the same tools, so a lock file is never older than the list.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            pin.read_env - Read vars/tools.env.
            toolbox.locked - Read both lock files of JDUB's tools.
            self.assertEqual
        """
        lab = support.Lab(parts=("vars",))
        self.addCleanup(lab.close)
        wanted = pin.read_env(support.REPO / pin.ENV)
        programs, pythons = toolbox.locked(lab.cfg)
        self.assertEqual(sorted(want.name for want in wanted), sorted([*programs, *pythons]))
        self.assertEqual(sorted(want.name for want in wanted if want.address == "pypi"), sorted(pythons))


class VersionTests(unittest.TestCase):
    """Reading releases: tags, numbers and the Pythons that a release lets in."""

    def test_a_tag_gives_its_version(self):
        """A leading v goes, and so does everything up to the last v that starts a number.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.release_number - Take the version out of a tag: v1.2 and docker-v29.9.2 give 1.2 and 29.9.2, and a tag with no v is its own version.
        """
        for tag, version in (("v8.30.1", "8.30.1"), ("docker-v29.9.2", "29.9.2"), ("2.0.0", "2.0.0"), ("v1", "1"), ("release-1.2", "release-1.2")):
            self.assertEqual(pin.release_number(tag), version, tag)

    def test_the_tag_goes_into_an_address_and_a_path(self):
        """{tag}, {version} and {minor} are replaced, wherever they are.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.fill - Put a tag into an address or a path.
        """
        self.assertEqual(pin.fill("https://x/{tag}/a_{version}_{minor}.tgz", "v1.11.5"), "https://x/v1.11.5/a_1.11.5_1.11.tgz")
        self.assertEqual(pin.fill("plain", "v1"), "plain")

    def test_a_text_of_pythons_lets_in_what_it_allows(self):
        """Each kind of clause is judged for Python 3.10, and a text that cannot be read lets nothing in.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.allows - Say whether a Requires-Python text lets a Python of this version in.
        """
        python = (3, 10)
        cases = {">=3.9": True, ">=3.10": True, ">=3.11": False, ">=3.8,<4": True, ">=3.8, <3.10": False, "~=3.8": True, "~=3.8.1": False, "~=3.10": True,
                 "!=3.0.*,>=3.5": True, "==3.10.*": True, "==3.9.*": False, "!=3.10.*": False, "": True, ">3.9": True, "<=3.10": True, "==3.10": True,
                 ">=3.5.*": False, "garbage": False, ">=": False}
        for spec, expected in cases.items():
            self.assertEqual(pin.allows(spec, python), expected, spec)

    def test_the_newest_stable_release_that_fits_wins(self):
        """The newest stable release that fits wins; 1.10 beats 1.9 by number.

        A pre-release, a yanked release, a release with no files and one that needs a newer Python do not count.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            pin.newest - Find the newest stable release of a PyPI package that installs on the oldest Python of JDUB.
            self.assertIn
        """
        releases = {"1.9": [{"requires_python": ">=3.8"}], "1.10": [{"requires_python": ">=3.9"}], "1.10.1.dev1": [{}], "1.11": [{"requires_python": ">=3.9", "yanked": True}],
                    "1.12rc1": [{}], "1.13": [], "2.0": [{"requires_python": ">=3.11"}], "weird": [{}], "1.2": [{}]}
        self.assertEqual(pin.newest(releases, "3.10"), "1.10")
        self.assertEqual(pin.newest(releases, "3.11"), "2.0")
        self.assertEqual(pin.newest({"1.0": [{"requires_python": ">=4"}]}, "3.10"), "")
        self.assertEqual(pin.newest({"1.0": [{"requires_python": ">=3.9"}, {"requires_python": ">=3.5.*"}]}, "3.10"), "1.0")
        self.assertIn(pin.newest({"3.10": [{}], "3.10.0": [{}]}, "3.10"), ("3.10", "3.10.0"))
        self.assertEqual(pin.newest({}, "3.10"), "")


class LookupTests(unittest.TestCase):
    """The two lookups that use the network: only https, and the token goes only to GitHub."""

    def reply(self, url: str, body: bytes = b"{}") -> mock.MagicMock:
        """Make what urlopen gives: a context that knows where it ended and what it said.

        Inputs:
            url: the address the answer came from.
            body: what it said.
        Returns:
            The stand-in.
        Calls:
            mock.MagicMock
        """
        answer = mock.MagicMock()
        answer.__enter__.return_value = answer
        answer.geturl.return_value = url
        answer.read.return_value = body
        return answer

    def test_only_https_is_asked(self):
        """An address that is not https is refused before anything is sent.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.assertRaisesRegex
            tools.final_url - Follow the redirects of an address and say where they end.
            tools.json_of - Fetch an address that answers with JSON.
        """
        with mock.patch("urllib.request.urlopen") as opened:
            with self.assertRaisesRegex(JdubError, "not an https address"):
                tools.final_url("http://github.com/o/a/releases/latest")
            with self.assertRaisesRegex(JdubError, "not an https address"):
                tools.json_of("file:///etc/passwd")
        opened.assert_not_called()

    def test_the_redirect_is_followed_and_a_failure_says_so(self):
        """final_url gives where the answer came from; a network error names the address.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.reply - Make what urlopen gives: a context that knows where it ended and what it said.
            self.assertEqual
            tools.final_url - Follow the redirects of an address and say where they end.
            OSError
            self.assertRaisesRegex
        """
        with mock.patch("urllib.request.urlopen", return_value=self.reply("https://github.com/o/a/releases/tag/v1.2")):
            self.assertEqual(tools.final_url("https://github.com/o/a/releases/latest"), "https://github.com/o/a/releases/tag/v1.2")
        with mock.patch("urllib.request.urlopen", side_effect=OSError("down")), self.assertRaisesRegex(JdubError, "lookup of https://github.com/o/a/releases/latest failed: down"):
            tools.final_url("https://github.com/o/a/releases/latest")

    def test_the_token_goes_to_the_api_of_github_and_nowhere_else(self):
        """With GITHUB_TOKEN set, api.github.com gets it as a bearer token and PyPI does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            mock.patch
            self.reply - Make what urlopen gives: a context that knows where it ended and what it said.
            self.assertEqual
            tools.json_of - Fetch an address that answers with JSON.
        """
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t0ken"}), mock.patch("urllib.request.urlopen", return_value=self.reply("x", b'{"tag_name": "v1"}')) as opened:
            self.assertEqual(tools.json_of("https://api.github.com/repos/o/a/releases/latest"), {"tag_name": "v1"})
            tools.json_of("https://pypi.org/pypi/a/json")
        sent = [call.args[0].get_header("Authorization") for call in opened.call_args_list]
        self.assertEqual(sent, ["Bearer t0ken", None])

    def test_an_answer_that_is_not_a_json_object_or_not_json_is_an_error(self):
        """A list, text that is not JSON and a network error each become a message that names the address.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.reply - Make what urlopen gives: a context that knows where it ended and what it said.
            self.assertRaisesRegex
            tools.json_of - Fetch an address that answers with JSON.
            OSError
        """
        with mock.patch("urllib.request.urlopen", return_value=self.reply("x", b"[1]")), self.assertRaisesRegex(JdubError, "did not answer with a JSON object"):
            tools.json_of("https://pypi.org/pypi/a/json")
        with mock.patch("urllib.request.urlopen", return_value=self.reply("x", b"<html>")), self.assertRaisesRegex(JdubError, "lookup of https://pypi.org/pypi/a/json failed"):
            tools.json_of("https://pypi.org/pypi/a/json")
        with mock.patch("urllib.request.urlopen", side_effect=OSError("down")), self.assertRaisesRegex(JdubError, "failed: down"):
            tools.json_of("https://pypi.org/pypi/a/json")


if __name__ == "__main__":
    unittest.main()
