"""The tools of a customer, from the tools file of a release: no network, every program by its hash, the wheels by theirs, and a clear word when it cannot be done."""
import hashlib
import io
import json
import sys
import tarfile
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from unittest import mock

from tests import support
from tests.test_ci_tools import Fake
from jdub import JdubError, toolbox
from jdub.release import MANIFEST

ALPHA, BETA = b"#!/bin/sh\necho alpha\n", b"#!/bin/sh\necho beta\n"
WHEEL = "ruff-1.0.0-py3-none-any.whl"
HERE = f"{sys.version_info[0]}.{sys.version_info[1]}"
NAME = "jdub-0.1.0-tools.tar"


def sha(body: bytes) -> str:
    """Hash bytes.

    Inputs:
        body: the bytes.
    Returns:
        The SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
    """
    return hashlib.sha256(body).hexdigest()


class Pip(Fake):
    """The fake outside world, which also looks at the wheels folder when pip is asked to install from it."""

    def __init__(self, folder: Path) -> None:
        """Make the fake and an empty list of what pip saw.

        Inputs:
            folder: where the fake downloads are kept.
        Returns:
            Nothing.
        Calls:
            None.
        """
        super().__init__(folder)
        self.wheels_seen: List[str] = []

    def run(self, argv: List[str], **_ignored: object) -> "Any":
        """Write the words down, and when pip is told where the wheels are, write down which wheels are there.

        Inputs:
            argv: the program and its arguments.
            _ignored: the options of the real start.
        Returns:
            A finished process.
        Calls:
            Path - builds a filesystem path
        """
        if "--find-links" in argv:
            self.wheels_seen = sorted(path.name for path in Path(argv[argv.index("--find-links") + 1]).iterdir())
        return super().run(argv, **_ignored)


class Case(unittest.TestCase):
    """A release folder with a tools file in it, made by hand, and a computer with nothing installed."""

    def setUp(self) -> None:
        """Make the lab, the lock files, the tools file, the release folder and the computer's tools folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Pip - The fake outside world, which also looks at the wheels folder when pip is asked to install from it.
            mock.patch
            sha - Hash bytes.
            self.release.mkdir
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
        """
        self.lab = support.Lab(parts=("vars",))
        self.addCleanup(self.lab.close)
        self.fake = Pip(self.lab.path)
        self.home = self.lab.path / "tools"
        self.env = {"CI_HOME": str(self.home)}
        self.lines: List[str] = []
        for patch in (mock.patch("jdub.toolbox.supported", return_value=True), mock.patch("jdub.toolbox.subprocess.run", self.fake.run)):
            patch.start()
            self.addCleanup(patch.stop)
        vars_ = self.lab.root / "vars"
        (vars_ / "tools.lock").write_text(f"alpha|v1|https://example.test/alpha|{sha(ALPHA)}|-\nbeta|v2|https://example.test/beta|{sha(BETA)}|-\n", encoding="utf-8")
        (vars_ / "tools-python.lock").write_text("ruff==1.0.0\n", encoding="utf-8")
        self.release = self.lab.path / "release"
        self.release.mkdir()
        self.members: Dict[str, bytes] = {f"downloads/{sha(ALPHA)}": ALPHA, f"downloads/{sha(BETA)}": BETA, f"wheels/{WHEEL}": b"the wheel of ruff"}
        self.info: Dict[str, Any] = {"schemaVersion": 1, "jdub": "0.1.0", "python": [HERE], "programs": {}, "wheels": {WHEEL: {"sha256": sha(b"the wheel of ruff"), "bytes": 17}},
                                     "locks": {name: sha((vars_ / name.split("/")[1]).read_bytes()) for name in (toolbox.LOCK, toolbox.PYTHON_LOCK)}}
        self.write_release()

    def write_release(self, manifest: Optional[Dict[str, Any]] = None) -> None:
        """Write the tools file and RELEASE.json into the release folder from this test's members.

        Inputs:
            manifest: what RELEASE.json says; by default it names the tools file.
        Returns:
            Nothing.
        Calls:
            tarfile.open - opens a tar archive
            json.dumps - writes JSON text
            tarfile.TarInfo
            io.BytesIO
        """
        with tarfile.open(self.release / NAME, "w") as bundle:
            for name, body in {"TOOLS.json": json.dumps(self.info).encode(), **self.members}.items():
                info = tarfile.TarInfo(name)
                info.size = len(body)
                bundle.addfile(info, io.BytesIO(body))
        made = {"tools": {"name": NAME}} if manifest is None else manifest
        (self.release / MANIFEST).write_text(json.dumps(made), encoding="utf-8")

    def install(self, source: object, names: Optional[List[str]] = None) -> int:
        """Run `jdub tools install --from SOURCE`.

        Inputs:
            source: what --from names.
            names: the tools to install; none means all of them.
        Returns:
            What the command returned.
        Calls:
            toolbox.command - Do what `jdub tools ACTION` asks.
        """
        return toolbox.command(self.lab.cfg, "install", names or [], str(source), False, self.env, self.lines.append)

    def refused(self, source: object, words: str, names: Optional[List[str]] = None) -> None:
        """Say that the install is refused with an error that holds the words.

        Inputs:
            source: what --from names.
            words: a pattern the error must match.
            names: the tools to install.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.install - Run `jdub tools install --from SOURCE`.
        """
        with self.assertRaisesRegex(JdubError, words):
            self.install(source, names)


class InstallTests(Case):
    """Putting the tools in place from a release folder or its tools file."""

    def test_a_release_folder_gives_every_program_by_its_hash_and_the_network_is_not_used(self):
        """The programs are made runnable, the tools file is named in a line, and no download is asked for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            AssertionError
            self.assertEqual
            self.install
            self.assertTrue
            self.assertIn
        """
        with mock.patch("jdub.ci.tools.fetch", side_effect=AssertionError("the network was used")):
            self.assertEqual(self.install(self.release), 0, self.lines)
        self.assertEqual((self.home / "bin" / "alpha").read_bytes(), ALPHA)
        self.assertEqual((self.home / "bin" / "beta").read_bytes(), BETA)
        self.assertTrue((self.home / "bin" / "alpha").stat().st_mode & 0o100)
        self.assertIn(f"tools: from {self.release / NAME}", self.lines)
        self.assertEqual(self.fake.asked, [])

    def test_the_tools_file_can_be_named_itself(self):
        """A path to the file works as well as the folder that holds it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.install
            self.assertTrue
            self.assertFalse
        """
        self.assertEqual(self.install(self.release / NAME, ["beta"]), 0, self.lines)
        self.assertTrue((self.home / "bin" / "beta").is_file())
        self.assertFalse((self.home / "bin" / "alpha").exists())

    def test_the_python_tools_come_from_wheels_that_are_taken_out_and_removed_again(self):
        """pip uses no index and looks in a folder that holds the wheel, which is gone afterwards.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.install
            self.assertIn
            self.assertFalse
            Path - builds a filesystem path
        """
        self.assertEqual(self.install(self.release, ["ruff"]), 0, self.lines)
        pip = [call for call in self.fake.ran if "--find-links" in call][0]
        self.assertIn("--no-index", pip)
        self.assertEqual(self.fake.wheels_seen, [WHEEL])
        self.assertFalse(Path(pip[pip.index("--find-links") + 1]).exists())

    def test_the_wheels_are_not_taken_out_when_no_python_tool_is_to_be_installed(self):
        """Only programs are asked for: pip is not started and no wheels folder is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.install
            self.assertFalse
        """
        self.assertEqual(self.install(self.release, ["alpha"]), 0)
        self.assertEqual([call for call in self.fake.ran if "pip" in call[0]], [])
        self.assertFalse((self.home / "wheels-from-release").exists())

    def test_what_is_in_place_already_is_not_taken_out_again(self):
        """A second install of the same tools starts nothing and makes no wheels folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.install
            self.fake.ran.clear
            self.lines.clear
        """
        self.assertEqual(self.install(self.release), 0, self.lines)
        self.fake.ran.clear()
        self.lines.clear()
        self.assertEqual(self.install(self.release), 0, self.lines)
        self.assertEqual((self.fake.ran, [line for line in self.lines if line.startswith(("getting", "installing"))]), ([], []))

    def test_a_kept_download_that_is_not_the_file_of_its_name_is_got_again(self):
        """A file under the name of a hash is trusted only when it has that hash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            sha - Hash bytes.
            self.assertEqual
            self.install
        """
        (self.home / "downloads").mkdir(parents=True)
        (self.home / "downloads" / sha(ALPHA)).write_bytes(b"swapped by someone")
        self.assertEqual(self.install(self.release, ["alpha"]), 0, self.lines)
        self.assertEqual((self.home / "bin" / "alpha").read_bytes(), ALPHA)
        self.assertEqual((self.home / "downloads" / sha(ALPHA)).read_bytes(), ALPHA)


    def test_a_download_that_fails_half_way_leaves_no_partial_file_behind(self):
        """Whatever the way to get a file raises, the half of it that was written is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            OSError
            toolbox.read_lock
            self.assertRaisesRegex
            toolbox.keep
            self.assertEqual
        """
        def broken(_url: str, dest: Path) -> None:
            """Write half a file and lose the connection.

            Inputs:
                _url: the address, which is not used.
                dest: where the file is written.
            Returns:
                Nothing; it always fails.
            Calls:
                None.
            """
            dest.write_bytes(b"half of it")
            raise OSError("the connection was reset")

        tool = toolbox.read_lock(self.lab.root / "vars" / "tools.lock")["alpha"]
        with self.assertRaisesRegex(OSError, "reset"):
            toolbox.keep(tool, self.home, self.lines.append, broken)
        self.assertEqual(list((self.home / "downloads").iterdir()), [])


class RefusalTests(Case):
    """What is refused, and the one line that says why."""

    def test_a_release_made_without_tools_says_so(self):
        """RELEASE.json names no tools file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
        """
        self.write_release({"tools": None})
        self.refused(self.release, "made without --tools")

    def test_a_tools_file_that_is_not_there_or_is_not_a_plain_name_is_refused(self):
        """The manifest names a file the folder lacks, or a path that leaves the folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
        """
        self.write_release({"tools": {"name": "missing.tar"}})
        self.refused(self.release, "names the tools file missing.tar, and it is not in")
        self.write_release({"tools": {"name": "../" + NAME}})
        self.refused(self.release, "names the tools file")

    def test_a_folder_that_is_not_a_release_or_a_tools_folder_is_refused(self):
        """No RELEASE.json and no downloads folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused
        """
        self.refused(self.lab.path, "has no downloads folder and is not a release")

    def test_tools_gathered_for_other_lock_files_are_refused(self):
        """The hash of a lock file in TOOLS.json is not the one of this copy of JDUB.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.assertFalse
        """
        self.info["locks"][toolbox.LOCK] = "0" * 64
        self.write_release()
        self.refused(self.release, "gathered for another vars/tools.lock than the one of this copy of JDUB")
        self.assertFalse((self.home / "bin").exists())

    def test_wheels_for_other_pythons_put_the_programs_in_place_and_refuse_the_python_tools(self):
        """With no names the programs are installed first, then one line says why the Python tools were not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.assertEqual
        """
        self.info["python"] = ["3.98", "3.99"]
        self.write_release()
        self.refused(self.release, f"for Python 3.98, 3.99 and jdub is running on Python {HERE}, so the Python tools were not installed.* The programs are in place")
        self.assertEqual([(self.home / "bin" / name).read_bytes() for name in ("alpha", "beta")], [ALPHA, BETA])
        self.assertEqual((self.fake.ran, (self.home / "wheels-from-release").exists(), (self.home / "venv").exists()), ([], False, False))

    def test_naming_only_a_python_tool_for_other_pythons_changes_nothing_and_naming_only_programs_asks_nothing_of_the_python(self):
        """A Python tool alone is refused with no program installed, and a program alone installs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.assertRaises
            self.install
            self.assertNotIn
            self.assertFalse
            self.assertEqual
        """
        self.info["python"] = ["3.98"]
        self.write_release()
        with self.assertRaises(JdubError) as caught:
            self.install(self.release, ["ruff"])
        self.assertNotIn("The programs are in place", str(caught.exception))
        self.assertFalse((self.home / "bin").exists())
        self.assertEqual(self.install(self.release, ["alpha"]), 0, self.lines)

    def test_a_wheel_that_is_not_the_one_gathered_is_refused_and_nothing_is_left_behind(self):
        """The hash in TOOLS.json decides, and the wheels folder is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.assertFalse
        """
        self.members[f"wheels/{WHEEL}"] = b"a different wheel"
        self.write_release()
        self.refused(self.release, f"the wheel {WHEEL} is not the one that was gathered", ["ruff"])
        self.assertFalse((self.home / "wheels-from-release").exists())

    def test_a_wheel_that_tools_json_lists_and_the_file_lacks_is_named(self):
        """It is not skipped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
        """
        del self.members[f"wheels/{WHEEL}"]
        self.write_release()
        self.refused(self.release, f"the wheel {WHEEL} is in TOOLS.json and is not in the tools file", ["ruff"])

    def test_a_wheel_with_a_name_that_could_leave_the_folder_is_refused(self):
        """TOOLS.json cannot make the install write outside its folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.assertFalse
        """
        self.info["wheels"]["../../escape.whl"] = {"sha256": "0" * 64, "bytes": 1}
        self.write_release()
        self.refused(self.release, "not the name of a wheel", ["ruff"])
        self.assertFalse((self.lab.path / "escape.whl").exists())

    def test_a_program_the_tools_file_lacks_is_named(self):
        """The error says which one and which file it should have been.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            sha - Hash bytes.
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
        """
        del self.members[f"downloads/{sha(BETA)}"]
        self.write_release()
        self.refused(self.release, f"beta v2 is not in the tools file .it should be downloads/{sha(BETA)}", ["beta"])

    def test_a_program_in_the_tools_file_that_is_not_the_pinned_one_is_removed_and_refused(self):
        """The hash of the lock file decides, whatever the tools file says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            sha - Hash bytes.
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.assertFalse
        """
        self.members[f"downloads/{sha(BETA)}"] = b"another beta"
        self.write_release()
        self.refused(self.release, "beta came with the hash", ["beta"])
        self.assertFalse((self.home / "downloads" / sha(BETA)).exists())

    def test_a_file_that_is_not_a_tar_and_a_tar_with_no_tools_json_are_refused_in_one_line(self):
        """Neither ends in a traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused
            tarfile.open - opens a tar archive
            tarfile.TarInfo
            io.BytesIO
        """
        (self.release / NAME).write_bytes(b"this is not a tar archive" * 50)
        self.refused(self.release, "cannot be read as a tools file")
        with tarfile.open(self.release / NAME, "w") as bundle:
            info = tarfile.TarInfo("other")
            info.size = 1
            bundle.addfile(info, io.BytesIO(b"x"))
        self.refused(self.release, "holds no readable TOOLS.json")

    def cut(self, member: str, inside: int) -> None:
        """Cut the tools file short, a few bytes into a member, as a download that stopped would leave it.

        Inputs:
            member: the name of the member.
            inside: how many bytes of its data are kept.
        Returns:
            Nothing.
        Calls:
            tarfile.open - opens a tar archive
        """
        with tarfile.open(self.release / NAME) as bundle:
            where = bundle.getmember(member).offset_data + inside
        body = (self.release / NAME).read_bytes()
        (self.release / NAME).write_bytes(body[:where])

    def test_a_tools_file_cut_short_is_refused_in_one_line(self):
        """A download that stopped inside a wheel, a program or the first header is not a traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cut - Cut the tools file short, a few bytes into a member, as a download that stopped would leave it.
            self.refused
            self.assertFalse
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            sha - Hash bytes.
            self.assertEqual
        """
        self.cut(f"wheels/{WHEEL}", 4)
        self.refused(self.release, "cannot be read as a tools file", ["ruff"])
        self.assertFalse((self.home / "wheels-from-release").exists())
        self.write_release()
        self.cut(f"downloads/{sha(ALPHA)}", 4)
        self.refused(self.release, "cannot be read as a tools file", ["alpha"])
        self.assertEqual(list((self.home / "downloads").glob("*")), [])
        self.write_release()
        body = (self.release / NAME).read_bytes()
        (self.release / NAME).write_bytes(body[:100])
        self.refused(self.release, "cannot be read as a tools file")


class FolderTests(Case):
    """A folder laid out like the tools file: downloads, wheels and TOOLS.json."""

    def folder(self, mutate: Optional[Callable[[Path], None]] = None) -> Path:
        """Unpack the tools file of the release into a tools folder.

        Inputs:
            mutate: a change to make to the folder.
        Returns:
            The folder.
        Calls:
            tarfile.open - opens a tar archive
        """
        folder = self.lab.path / "tools-folder"
        with tarfile.open(self.release / NAME) as bundle:
            for member in bundle:
                target = folder / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(bundle.extractfile(member).read())      # type: ignore[union-attr]
        if mutate:
            mutate(folder)
        return folder

    def test_a_tools_folder_with_tools_json_installs_the_same_way(self):
        """The programs by their hashes and the wheels from the folder itself, with no scratch folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.folder - Unpack the tools file of the release into a tools folder.
            self.assertEqual
            self.install
            self.assertIn
        """
        folder = self.folder()
        self.assertEqual(self.install(folder), 0, self.lines)
        self.assertEqual((self.home / "bin" / "alpha").read_bytes(), ALPHA)
        self.assertEqual(self.fake.wheels_seen, [WHEEL])
        self.assertIn(f"tools: from {folder}", self.lines)

    def test_the_wheels_of_a_tools_folder_are_checked_against_tools_json(self):
        """A wheel that was changed, and a folder made for other lock files, are refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused
            self.folder - Unpack the tools file of the release into a tools folder.
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
        """
        self.refused(self.folder(lambda f: (f / "wheels" / WHEEL).write_bytes(b"changed")), f"the wheel {WHEEL} of TOOLS.json is not in .*or is not the one that was gathered", ["ruff"])
        self.info["locks"][toolbox.PYTHON_LOCK] = "1" * 64
        self.write_release()
        self.refused(self.folder(lambda f: None), "gathered for another vars/tools-python.lock")

    def test_a_tools_folder_for_other_pythons_gets_the_same_answer_as_a_tools_file(self):
        """The programs go in first, and the line says why the Python tools did not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.write_release - Write the tools file and RELEASE.json into the release folder from this test's members.
            self.refused
            self.folder - Unpack the tools file of the release into a tools folder.
            self.assertEqual
        """
        self.info["python"] = ["3.98"]
        self.write_release()
        self.refused(self.folder(), f"jdub is running on Python {HERE}, so the Python tools were not installed.* The programs are in place")
        self.assertEqual((self.home / "bin" / "alpha").read_bytes(), ALPHA)
        self.assertEqual(self.fake.ran, [])

    def test_an_old_style_tools_folder_with_no_tools_json_still_works(self):
        """Downloads and wheels are enough, as they were before the tools file existed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.install
            self.folder - Unpack the tools file of the release into a tools folder.
        """
        self.assertEqual(self.install(self.folder(lambda f: (f / "TOOLS.json").unlink()), ["alpha", "ruff"]), 0, self.lines)


class NamesTests(unittest.TestCase):
    """The names the program of a release and the build of a release must agree on."""

    def test_the_manifest_and_tools_json_are_named_the_same_on_both_sides(self):
        """The toolbox is in a release's program and the build is not, so each has its own copy of the name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            TOOLS.format
        """
        self.assertEqual(toolbox.RELEASE_MANIFEST, MANIFEST)
        from jdub.release import TOOLS
        self.assertEqual(TOOLS.format(version="1.2.3"), "jdub-1.2.3-tools.tar")


if __name__ == "__main__":
    unittest.main()
