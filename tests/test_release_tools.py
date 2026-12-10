"""The tools file of a release: gathered once, packed the same way every time, carried by the release and read by the checker as the installer will read it."""
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from unittest import mock

from tests import release_support as rs
from jdub import VERSION, JdubError, toolbox
from jdub.release import SUMS, TOOLS, build, check, tools_part

ALPHA, BETA = b"alpha program bytes", b"beta program bytes"
URLS = {"https://example.test/alpha": ALPHA, "https://example.test/beta": BETA}
HASH = {name: hashlib.sha256(body).hexdigest() for name, body in (("alpha", ALPHA), ("beta", BETA))}
LOCK = (f"alpha|v1.0|https://example.test/alpha|{HASH['alpha']}|-\n" f"beta|v2.0|https://example.test/beta|{HASH['beta']}|-\n")
PYTHON_LOCK = "ruff==1.0.0\ncheckov==2.0.0\n"


class Pip:
    """A stand-in for pip download: it writes a wheel for each line it is given, and one more for the tool that needs another."""

    def __init__(self, code: int = 0, skip: str = "") -> None:
        """Remember how it behaves.

        Inputs:
            code: the exit code to answer with.
            skip: a tool that is given no wheel.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.code, self.skip = code, skip
        self.calls: List[List[str]] = []

    def __call__(self, argv: List[str], **kwargs: Any) -> "subprocess.CompletedProcess[str]":
        """Write the wheels the command asks for into the folder it names.

        Inputs:
            argv: the command.
            kwargs: ignored.
        Returns:
            What a finished command gives back.
        Calls:
            self.calls.append
            subprocess.CompletedProcess
            Path - builds a filesystem path
        """
        self.calls.append(list(argv))
        if self.code:
            return subprocess.CompletedProcess(argv, self.code, "", "no matching distribution")
        dest = Path(argv[argv.index("--dest") + 1])
        for spec in argv[argv.index("--dest") + 2:]:
            name, version = spec.split("==")
            if name != self.skip:
                (dest / f"{name}-{version}-py3-none-any.whl").write_bytes(f"wheel of {spec}".encode())
            if name == "checkov":
                (dest / "dep-1.0-cp310-cp310-manylinux2014_x86_64.whl").write_bytes(b"a wheel that checkov needs")
        return subprocess.CompletedProcess(argv, 0, "", "")


def fetch(url: str, dest: Path) -> None:
    """Stand in for the download: write the bytes of the address.

    Inputs:
        url: the address.
        dest: the file to write.
    Returns:
        Nothing.
    Calls:
        None.
    """
    dest.write_bytes(URLS[url])


def without_ruff(members: Dict[str, bytes]) -> None:
    """Take the wheel of ruff out of the members of a tools file, and out of its TOOLS.json too.

    Inputs:
        members: the members, name to bytes; they are changed.
    Returns:
        Nothing.
    Calls:
        json.loads - parses JSON text
        json.dumps - writes JSON text
    """
    members.pop("wheels/ruff-1.0.0-py3-none-any.whl")
    info = json.loads(members["TOOLS.json"])
    info["wheels"].pop("ruff-1.0.0-py3-none-any.whl")
    members["TOOLS.json"] = json.dumps(info).encode()


def anywhere(name: str) -> Optional[str]:
    """Stand in for finding a program on the path: every Python is found.

    Inputs:
        name: the program.
    Returns:
        Where it would be.
    Calls:
        None.
    """
    return f"/usr/bin/{name}"


class Fixture(rs.Case):
    """A lab whose lock files pin two small programs and two Python tools."""

    def setUp(self) -> None:
        """Write the lock files into the lab and let this computer count as the kind the tools are for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.addCleanup
            Pip - A stand-in for pip download: it writes a wheel for each line it is given, and one more for the tool that needs another.
        """
        super().setUp()
        (self.lab.root / "vars" / "tools.lock").write_text(LOCK, encoding="utf-8")
        (self.lab.root / "vars" / "tools-python.lock").write_text(PYTHON_LOCK, encoding="utf-8")
        patcher = mock.patch.object(toolbox, "supported", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.pip = Pip()

    def gather(self, name: str = "tools-out", wanted: Optional[List[str]] = None) -> Path:
        """Gather the tools into a folder of the lab.

        Inputs:
            name: the folder.
            wanted: the Python versions.
        Returns:
            The folder.
        Calls:
            tools_part.gather - Gather the programs of the lock file and the wheels of the Python tools into a folder, for a release to carry.
        """
        folder = self.lab.path / name
        tools_part.gather(self.lab.cfg, folder, wanted or ["3.10"], lambda line: None, fetch, self.pip, anywhere)
        return folder

    def release_with(self, folder: Path) -> Path:
        """Make a release in the lab that carries a tools folder.

        Inputs:
            folder: the tools folder.
        Returns:
            The release folder.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            build.build - Make the release folder and check it the way the installer will.
        """
        seeds = [rs.make_seed(self.lab.path / "seed", self.lock())]
        return build.build(self.lab.cfg, seeds, self.lab.path / "out", lambda line: None, commit="abc123", env={"SOURCE_DATE_EPOCH": "1764849600"}, tools=folder)

    def rewrite(self, folder: Path, change: Callable[[Dict[str, bytes]], None], links: Optional[Dict[str, str]] = None, raw: Optional[bytes] = None) -> None:
        """Change the tools file of a release folder and seal the folder again.

        Only the change is then wrong.

        Inputs:
            folder: the release folder.
            change: a function that changes the members, name to bytes.
            links: names of symbolic links to add, with what they point at.
            raw: bytes to write in place of the tools file, which is not a tar then.
        Returns:
            Nothing.
        Calls:
            TOOLS.format
            tarfile.open - opens a tar archive
            tarfile.TarInfo
            io.BytesIO
            rs.seal - Write RELEASE.json and SHA256SUMS again for a changed folder.
        """
        path = folder / TOOLS.format(version=VERSION)
        with tarfile.open(path, "r:") as old:
            members = {member.name: old.extractfile(member).read() for member in old if member.isfile()}    # type: ignore[union-attr]
        change(members)
        if raw is not None:
            path.write_bytes(raw)
        else:
            with tarfile.open(path, "w") as new:
                for name, body in members.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(body)
                    new.addfile(info, io.BytesIO(body))
                for name, target in (links or {}).items():
                    link = tarfile.TarInfo(name)
                    link.type, link.linkname = tarfile.SYMTYPE, target
                    new.addfile(link)
        rs.seal(folder)

    def problems(self, folder: Path) -> List[str]:
        """Read a release folder the way the installer does and give its problems.

        Inputs:
            folder: the release folder.
        Returns:
            The problems.
        Calls:
            check.check - Read a release folder the way the installer does.
        """
        return check.check(folder)[0]

    def mentions(self, found: List[str], *words: str) -> bool:
        """Say whether one problem holds all the words.

        Inputs:
            found: the problems.
            words: what must be in it.
        Returns:
            True when one does.
        Calls:
            None.
        """
        return any(all(word in line for word in words) for line in found)


class SettingsAndHelpers(Fixture):
    """The settings, the Python of each version, and the small functions that read names."""

    def test_the_versions_are_read_sorted_and_a_wrong_word_is_refused(self):
        """3.12 3.10 gives 3.10 3.12; nothing, a word and a Python older than 3.10 are named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            tools_part.versions
            self.subTest
            self.assertRaisesRegex
        """
        self.assertEqual(tools_part.versions({"RELEASE_TOOLS_PYTHON": "3.12 3.10 3.12"}), ["3.10", "3.12"])
        for bad in ("", "latest", "3.9", "3"):
            with self.subTest(bad=bad), self.assertRaisesRegex(JdubError, "RELEASE_TOOLS_PYTHON"):
                tools_part.versions({"RELEASE_TOOLS_PYTHON": bad})

    def test_a_version_with_no_python_on_this_computer_is_named(self):
        """The Python that runs jdub stands in for its own version; another one off the path is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            tools_part.interpreters
            self.assertRaisesRegex
        """
        here = f"{sys.version_info[0]}.{sys.version_info[1]}"
        self.assertEqual(tools_part.interpreters([here], lambda name: None), {here: sys.executable})
        with self.assertRaisesRegex(JdubError, "python3.99 is not on this computer"):
            tools_part.interpreters(["3.99"], lambda name: None)

    def test_the_tools_are_split_into_the_groups_they_are_installed_in(self):
        """The shared environment is one group and each large tool is a group of its own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tools_part.groups
            self.assertEqual
        """
        found = tools_part.groups({"ruff": "ruff==1", "checkov": "checkov==2", "yamllint": "yamllint==3"})
        self.assertEqual(found, [["ruff==1", "yamllint==3"], ["checkov==2"]])
        self.assertEqual(tools_part.groups({"checkov": "checkov==2"}), [["checkov==2"]])
        self.assertEqual(tools_part.groups({}), [])

    def test_a_wheel_is_found_by_the_name_and_version_of_its_file(self):
        """Case, dashes and dots in the project name do not matter; another version is not a match.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            tools_part.without_wheel
        """
        names = ["PyYAML-6.0.4-cp310-cp310-manylinux_2_17_x86_64.whl", "ruff-0.17.6-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl", "not-a-wheel.txt"]
        self.assertEqual(tools_part.without_wheel({"pyyaml": "pyyaml==6.0.4", "ruff": "ruff==0.17.6"}, names), [])
        self.assertEqual(tools_part.without_wheel({"ruff": "ruff==0.17.5", "ruamel.yaml": "ruamel.yaml==1"}, names), ["ruff==0.17.5", "ruamel.yaml==1"])

    def test_pip_is_asked_for_binary_wheels_of_the_platforms_of_the_programs_only(self):
        """No wheel is built here, the destination is named and the lines come last.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tools_part.pip_command
            Path - builds a filesystem path
            self.assertEqual
            self.assertIn
        """
        argv = tools_part.pip_command("python3.11", ["a==1", "b==2"], Path("/x/wheels"))
        self.assertEqual(argv[:4], ["python3.11", "-m", "pip", "download"])
        self.assertIn("--only-binary=:all:", argv)
        self.assertEqual([argv[i + 1] for i, word in enumerate(argv) if word == "--platform"], list(tools_part.PLATFORMS))
        self.assertEqual(argv[-4:], ["--dest", "/x/wheels", "a==1", "b==2"])


class GatherTests(Fixture):
    """Gathering the programs and the wheels into a folder."""

    def test_each_program_is_kept_by_its_hash_and_tools_json_describes_everything(self):
        """The folder holds downloads/HASH, the wheels and TOOLS.json with the hash and size of each.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            self.assertEqual
            HASH.values
            json.loads - parses JSON text
            hashlib.sha256 - hashes bytes with SHA-256
            LOCK.encode
        """
        folder = self.gather()
        self.assertEqual(sorted(path.name for path in (folder / "downloads").iterdir()), sorted(HASH.values()))
        info = json.loads((folder / "TOOLS.json").read_text(encoding="utf-8"))
        self.assertEqual((info["schemaVersion"], info["jdub"], info["python"]), (1, VERSION, ["3.10"]))
        self.assertEqual(info["programs"]["alpha"], {"tag": "v1.0", "sha256": HASH["alpha"], "bytes": len(ALPHA)})
        self.assertEqual(sorted(info["wheels"]), ["checkov-2.0.0-py3-none-any.whl", "dep-1.0-cp310-cp310-manylinux2014_x86_64.whl", "ruff-1.0.0-py3-none-any.whl"])
        self.assertEqual(info["locks"]["vars/tools.lock"], hashlib.sha256(LOCK.encode()).hexdigest())
        self.assertEqual(info["wheels"]["ruff-1.0.0-py3-none-any.whl"]["sha256"], hashlib.sha256(b"wheel of ruff==1.0.0").hexdigest())

    def test_pip_runs_for_each_version_and_each_group_by_the_python_of_that_version(self):
        """Two versions and two groups make four runs, and the shared tools come before the large one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            self.assertEqual
        """
        self.gather(wanted=["3.10", "3.12"])
        self.assertEqual([(call[0], call[call.index("--dest") + 2:]) for call in self.pip.calls],
                         [("/usr/bin/python3.10", ["ruff==1.0.0"]), ("/usr/bin/python3.10", ["checkov==2.0.0"]),
                          ("/usr/bin/python3.12", ["ruff==1.0.0"]), ("/usr/bin/python3.12", ["checkov==2.0.0"])])

    def test_a_download_that_is_not_the_pinned_file_is_refused_and_removed(self):
        """The hash of the lock file decides; the file that came is not kept.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            tools_part.gather
            self.assertEqual
        """
        def wrong(url: str, dest: Path) -> None:
            """Write other bytes than the lock file pins.

            Inputs:
                url: the address.
                dest: the file to write.
            Returns:
                Nothing.
            Calls:
                None.
            """
            dest.write_bytes(b"something else")

        with self.assertRaisesRegex(JdubError, "alpha came with the hash"):
            tools_part.gather(self.lab.cfg, self.lab.path / "bad", ["3.10"], lambda line: None, wrong, self.pip, anywhere)
        self.assertEqual([path.name for path in (self.lab.path / "bad" / "downloads").iterdir()], [])

    def test_a_second_gathering_downloads_nothing_again_and_drops_what_is_no_longer_pinned(self):
        """A program that is there is kept, and a file of an earlier lock or a half download is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            tools_part.gather
            self.fail
            self.assertEqual
            HASH.values
            self.assertFalse
        """
        folder = self.gather()
        (folder / "downloads" / ("f" * 64)).write_bytes(b"an earlier lock")
        (folder / "downloads" / (HASH["alpha"] + ".part")).write_bytes(b"half")
        seen: List[str] = []
        tools_part.gather(self.lab.cfg, folder, ["3.10"], seen.append, lambda url, dest: self.fail("downloaded again"), self.pip, anywhere)
        self.assertEqual(sorted(path.name for path in (folder / "downloads").iterdir()), sorted(HASH.values()))
        self.assertFalse([line for line in seen if line.startswith("getting")])

    def test_a_folder_that_holds_other_files_is_not_taken_for_a_tools_folder(self):
        """It is not emptied or filled: the name of a folder with files in it and no TOOLS.json is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            tools_part.gather
            self.assertEqual
        """
        mine = self.lab.path / "mine"
        mine.mkdir()
        (mine / "photo.jpg").write_bytes(b"x")
        with self.assertRaisesRegex(JdubError, "not a tools folder"):
            tools_part.gather(self.lab.cfg, mine, ["3.10"], lambda line: None, fetch, self.pip, anywhere)
        self.assertEqual([path.name for path in mine.iterdir()], ["photo.jpg"])

    def test_pip_failing_and_a_tool_without_a_wheel_are_named(self):
        """The words pip ended with are shown, and a pinned tool that no wheel is for is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            tools_part.gather
            Pip - A stand-in for pip download: it writes a wheel for each line it is given, and one more for the tool that needs another.
        """
        with self.assertRaisesRegex(JdubError, "pip could not get the wheels of ruff==1.0.0 for Python 3.10: no matching distribution"):
            tools_part.gather(self.lab.cfg, self.lab.path / "a", ["3.10"], lambda line: None, fetch, Pip(code=1), anywhere)
        with self.assertRaisesRegex(JdubError, "pip left no wheel of ruff==1.0.0"):
            tools_part.gather(self.lab.cfg, self.lab.path / "b", ["3.10"], lambda line: None, fetch, Pip(skip="ruff"), anywhere)

    def test_a_computer_that_is_not_linux_on_x86_64_does_not_gather(self):
        """Wheels follow the markers of the computer that gathers them, so only Linux on x86-64 does it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.assertRaisesRegex
            self.gather - Gather the tools into a folder of the lab.
        """
        with mock.patch.object(toolbox, "supported", return_value=False), self.assertRaisesRegex(JdubError, "Linux with an x86-64 processor"):
            self.gather()

    def test_lock_files_that_pin_nothing_stop_the_gathering(self):
        """An empty list of tools is a mistake to say, not a tools file with nothing in it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.gather - Gather the tools into a folder of the lab.
        """
        (self.lab.root / "vars" / "tools.lock").write_text("# empty\n", encoding="utf-8")
        (self.lab.root / "vars" / "tools-python.lock").write_text("# empty\n", encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "pin no tool"):
            self.gather()


class InspectAndPack(Fixture):
    """Reading a tools folder before a release is made from it, and the one file that is made."""

    def test_a_folder_that_was_just_gathered_passes(self):
        """It says what TOOLS.json says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            self.assertEqual
            tools_part.inspect
            json.loads - parses JSON text
        """
        folder = self.gather()
        self.assertEqual(tools_part.inspect(folder, self.lab.cfg), json.loads((folder / "TOOLS.json").read_text(encoding="utf-8")))

    def test_every_difference_is_listed_in_one_error(self):
        """A changed lock, a damaged download, a loose wheel, a lost wheel and a version of another JDUB.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertRaises
            tools_part.inspect
            self.assertIn
        """
        folder = self.gather()
        (self.lab.root / "vars" / "tools-python.lock").write_text(PYTHON_LOCK + "yamllint==1.0.0\n", encoding="utf-8")
        (folder / "downloads" / HASH["alpha"]).write_bytes(b"damaged")
        (folder / "wheels" / "stray-1.0-py3-none-any.whl").write_bytes(b"x")
        (folder / "downloads" / ("d" * 64)).write_bytes(b"x")
        (folder / "wheels" / "dep-1.0-cp310-cp310-manylinux2014_x86_64.whl").unlink()
        made = json.loads((folder / "TOOLS.json").read_text(encoding="utf-8"))
        made["jdub"] = "0.0.1"
        (folder / "TOOLS.json").write_text(json.dumps(made), encoding="utf-8")
        with self.assertRaises(JdubError) as caught:
            tools_part.inspect(folder, self.lab.cfg)
        said = str(caught.exception)
        for word in ("gathered by JDUB 0.0.1", "another vars/tools-python.lock", "the download of alpha v1.0 is missing", "downloads holds " + "d" * 64, "wheels holds stray-1.0",
                     "the wheel dep-1.0-cp310-cp310-manylinux2014_x86_64.whl is missing", "there is no wheel of yamllint==1.0.0", "jdub release tools"):
            self.assertIn(word, said)

    def test_a_folder_with_no_tools_json_is_not_a_tools_folder(self):
        """The error says how to make one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            tools_part.inspect
        """
        with self.assertRaisesRegex(JdubError, "no readable TOOLS.json .make one with 'jdub release tools'"):
            tools_part.inspect(self.lab.path, self.lab.cfg)

    def test_the_tools_file_is_the_same_bytes_every_time_and_holds_three_kinds_of_file(self):
        """TOOLS.json first, then the downloads and the wheels in order, each a plain file of the given time.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            tools_part.inspect
            tools_part.pack
            self.assertEqual
            tarfile.open - opens a tar archive
            HASH.values
            self.assertTrue
        """
        folder = self.gather()
        info = tools_part.inspect(folder, self.lab.cfg)
        one, two = self.lab.path / "one.tar", self.lab.path / "two.tar"
        tools_part.pack(folder, info, one, 1764849600)
        tools_part.pack(folder, info, two, 1764849600)
        self.assertEqual(one.read_bytes(), two.read_bytes())
        with tarfile.open(one) as bundle:
            members = bundle.getmembers()
        self.assertEqual([member.name for member in members],
                         ["TOOLS.json"] + [f"downloads/{digest}" for digest in sorted(HASH.values())] + [f"wheels/{name}" for name in sorted(info["wheels"])])
        self.assertTrue(all(member.isfile() and member.mode == 0o644 and member.mtime == 1764849600 and (member.uid, member.gid, member.uname) == (0, 0, "") for member in members))

    def test_a_tools_file_bigger_than_a_file_of_the_release_may_be_is_refused(self):
        """The limit of RELEASE_PART_MIB applies: the tools file is one file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            tools_part.inspect
            self.assertRaisesRegex
            tools_part.add
        """
        folder = self.gather()
        info = tools_part.inspect(folder, self.lab.cfg)
        with self.assertRaisesRegex(JdubError, "raise RELEASE_PART_MIB"):
            tools_part.add(folder, info, self.lab.path, 1024, 0, lambda line: None)


class ReleaseTests(Fixture):
    """A release that carries the tools, and the checker that reads them."""

    def test_the_release_holds_the_tools_file_and_describes_it(self):
        """RELEASE.json names it with its hash, its Pythons and each lock file's hash; SHA256SUMS lists it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            self.manifest - Read the manifest of a release folder.
            self.assertEqual
            TOOLS.format
            hashlib.sha256 - hashes bytes with SHA-256
            PYTHON_LOCK.encode
            self.assertIn
            self.problems
        """
        out = self.release_with(self.gather())
        entry = self.manifest(out)["tools"]
        self.assertEqual((entry["name"], entry["python"], entry["programs"], entry["wheels"]), (TOOLS.format(version=VERSION), ["3.10"], 2, 3))
        self.assertEqual(entry["locks"]["vars/tools-python.lock"], hashlib.sha256(PYTHON_LOCK.encode()).hexdigest())
        self.assertIn(f"{entry['sha256']}  {entry['name']}", (out / SUMS).read_text(encoding="utf-8"))
        self.assertEqual(self.problems(out), [])

    def test_a_release_built_without_tools_says_so(self):
        """The manifest has no tools entry, the release is fine, and a note says what that means.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.assertIsNone
            self.manifest - Read the manifest of a release folder.
            check.check
            self.assertEqual
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
            self.assertFalse
            TOOLS.format
        """
        out = self.made()
        self.assertIsNone(self.manifest(out)["tools"])
        problems, notes = check.check(out)
        self.assertEqual(problems, [])
        self.assertTrue(self.mentions(notes, "no tools file", "jdub release tools"))
        self.assertFalse((out / TOOLS.format(version=VERSION)).exists())

    def test_the_same_tools_and_the_same_time_make_the_same_tools_file(self):
        """A release can be made again and the tools file is the same file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            self.release_with - Make a release in the lab that carries a tools folder.
            TOOLS.format
            self.assertEqual
        """
        folder = self.gather()
        first = (self.release_with(folder) / TOOLS.format(version=VERSION)).read_bytes()
        second = (self.release_with(folder) / TOOLS.format(version=VERSION)).read_bytes()
        self.assertEqual(first, second)

    def test_a_tools_folder_that_does_not_fit_stops_the_build_before_anything_is_made(self):
        """The release folder of an earlier build is not touched when the tools are wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.gather - Gather the tools into a folder of the lab.
            self.made - Make a release in the lab.
            self.assertRaisesRegex
            self.release_with - Make a release in the lab that carries a tools folder.
            self.assertEqual
        """
        folder = self.gather()
        (folder / "downloads" / HASH["beta"]).write_bytes(b"damaged")
        out = self.made()
        before = sorted(path.name for path in out.iterdir())
        with self.assertRaisesRegex(JdubError, "the tools in .* cannot go into this release"):
            self.release_with(folder)
        self.assertEqual(sorted(path.name for path in out.iterdir()), before)

    def test_a_damaged_tools_file_does_not_match_its_hash(self):
        """One byte changed and nothing sealed again: the list of hashes says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            TOOLS.format
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
            self.problems
        """
        out = self.release_with(self.gather())
        path = out / TOOLS.format(version=VERSION)
        body = bytearray(path.read_bytes())
        body[-10] ^= 0xFF
        path.write_bytes(bytes(body))
        self.assertTrue(self.mentions(self.problems(out), TOOLS.format(version=VERSION), "does not match its hash"))

    def test_what_is_wrong_inside_the_tools_file_is_found_though_the_hashes_are_right(self):
        """Each of these is sealed again, so that only the change is wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.dumps - writes JSON text
            json.loads - parses JSON text
            self.subTest
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            self.rewrite - Change the tools file of a release folder and seal the folder again.
            self.problems
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
        """
        stray = "wheels/stray-1.0-py3-none-any.whl"
        other = {"jdub": "0.0.1"}
        cases = [
            ("a program that is not there", lambda m: m.pop(f"downloads/{HASH['alpha']}"), ("does not hold the download of alpha v1.0",)),
            ("a download that is not the file of its name", lambda m: m.update({f"downloads/{HASH['alpha']}": b"other"}), ("is not the file with that hash",)),
            ("a download no program asks for", lambda m: m.update({f"downloads/{'e' * 64}": b"x"}), ("which no program of the lock file has",)),
            ("a wheel TOOLS.json does not list", lambda m: m.update({stray: b"x"}), ("holds the wheel stray-1.0-py3-none-any.whl",)),
            ("a wheel that is not the file described", lambda m: m.update({"wheels/ruff-1.0.0-py3-none-any.whl": b"other"}), ("ruff-1.0.0-py3-none-any.whl", "or is not the file it describes")),
            ("a Python tool that has no wheel", without_ruff, ("holds no wheel of ruff==1.0.0",)),
            ("a file of another kind", lambda m: m.update({"notes.txt": b"x"}), ("notes.txt", "which a tools file does not have")),
            ("no TOOLS.json", lambda m: m.pop("TOOLS.json"), ("holds no readable TOOLS.json",)),
            ("a TOOLS.json of another version", lambda m: m.update({"TOOLS.json": json.dumps({**json.loads(m["TOOLS.json"]), **other}).encode()}), ("gathered by JDUB 0.0.1",)),
            ("a TOOLS.json for other locks", lambda m: m.update({"TOOLS.json": json.dumps({**json.loads(m["TOOLS.json"]), "locks": {"vars/tools.lock": "0" * 64}}).encode()}),
             ("is not what RELEASE.json says of the tools file",)),
        ]
        for label, change, words in cases:
            with self.subTest(label):
                out = self.release_with(self.gather())
                self.rewrite(out, change)
                found = self.problems(out)
                self.assertTrue(self.mentions(found, *words), (label, found))

    def test_a_tools_file_that_cannot_be_read_and_one_with_a_link_in_it(self):
        """A file that is no tar, and a link, which a tools file never holds.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            self.rewrite - Change the tools file of a release folder and seal the folder again.
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
            self.problems
        """
        out = self.release_with(self.gather())
        self.rewrite(out, lambda members: None, raw=b"this is not a tar archive at all" * 40)
        self.assertTrue(self.mentions(self.problems(out), "cannot be read as a tar archive"))
        out = self.release_with(self.gather())
        self.rewrite(out, lambda members: None, links={"wheels/link.whl": "/etc/passwd"})
        self.assertTrue(self.mentions(self.problems(out), "wheels/link.whl", "which is not a file"))

    def test_tools_of_another_lock_than_the_program_carries_are_found(self):
        """The program archive holds other lock files than the tools file was gathered for, or none.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            self.manifest - Read the manifest of a release folder.
            rs.replace_program - Replace the program archive of a release by one with chosen entries, and seal the folder.
            PYTHON_LOCK.encode
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
            self.problems
        """
        out = self.release_with(self.gather())
        top = self.manifest(out)["program"]["folder"]
        rs.replace_program(out, {f"{top}/vars/tools.lock": b"# changed\n", f"{top}/vars/tools-python.lock": PYTHON_LOCK.encode()})
        self.assertTrue(self.mentions(self.problems(out), "gathered for another vars/tools.lock than the one in the program archive"))
        rs.replace_program(out, {})
        self.assertTrue(self.mentions(self.problems(out), "the program archive has no vars/tools.lock"))

    def test_a_manifest_that_names_the_tools_wrongly_is_refused(self):
        """The name, the lock hashes and the Python versions must be those of a release of this version.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.release_with - Make a release in the lab that carries a tools folder.
            self.gather - Gather the tools into a folder of the lab.
            self.manifest - Read the manifest of a release folder.
            self.subTest
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertTrue
            self.mentions - Say whether one problem holds all the words.
            check.shape
        """
        out = self.release_with(self.gather())
        made = self.manifest(out)
        for field, value in (("name", "tools.tar"), ("sha256", ""), ("locks", []), ("python", "3.10")):
            with self.subTest(field=field):
                changed = json.loads(json.dumps(made))
                changed["tools"][field] = value
                self.assertTrue(self.mentions(check.shape(changed), "describes the tools file as"))


if __name__ == "__main__":
    unittest.main()
