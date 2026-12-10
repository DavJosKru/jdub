"""The pipeline's tool installer: a program is downloaded once, checked against the hash of its lock file and put where the jobs find it, and Python tools get environments."""
import hashlib
import subprocess
import tarfile
import unittest
import zipfile
from pathlib import Path
from typing import List
from unittest import mock

from tests import support
from jdub import JdubError, toolbox
from jdub.ci import tools

PROGRAM = b"#!/bin/sh\necho the program\n"


def digest(path: Path) -> str:
    """Hash a file as the lock files do.

    Inputs:
        path: the file.
    Returns:
        Its SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Fake:
    """The outside world of the installer: downloads that are files on this computer, and a pip that only writes down what it was asked."""

    def __init__(self, folder: Path) -> None:
        """Make the downloads: the same program in a tar archive, a zip and as it is.

        Inputs:
            folder: where the downloads are kept.
        Returns:
            Nothing.
        Calls:
            tarfile.open - opens a tar archive
            zipfile.ZipFile - opens a zip archive
        """
        self.asked: List[str] = []
        self.ran: List[List[str]] = []
        self.venv_ok = True
        self.files = {"https://example.test/prog.tar.gz": folder / "prog.tar.gz", "https://example.test/prog.zip": folder / "prog.zip",
                      "https://example.test/prog": folder / "prog"}
        inner = folder / "inner"
        inner.write_bytes(PROGRAM)
        with tarfile.open(self.files["https://example.test/prog.tar.gz"], "w:gz") as bundle:
            bundle.add(inner, arcname="pkg/prog")
        with zipfile.ZipFile(self.files["https://example.test/prog.zip"], "w") as bundle:
            bundle.write(inner, "pkg/prog")
        self.files["https://example.test/prog"].write_bytes(PROGRAM)

    def get(self, url: str, dest: Path) -> None:
        """Stand in for the download: copy the file that the address stands for.

        Inputs:
            url: the address.
            dest: where to write it.
        Returns:
            Nothing.
        Calls:
            self.asked.append
        """
        self.asked.append(url)
        dest.write_bytes(self.files[url].read_bytes())

    def run(self, argv: List[str], **_ignored: object) -> "subprocess.CompletedProcess[str]":
        """Stand in for starting a program: write the words down and make the folders venv would make.

        Inputs:
            argv: the program and its arguments.
            _ignored: the options of the real start, which this one does not need.
        Returns:
            A finished process: it failed when the environment was to be made and venv_ok is false.
        Calls:
            self.ran.append
            subprocess.CompletedProcess
            Path - builds a filesystem path
        """
        self.ran.append([str(word) for word in argv])
        if "venv" in argv:
            if not self.venv_ok:
                return subprocess.CompletedProcess(argv, 1, "", "no ensurepip")
            made = Path(argv[-1]) / "bin"
            made.mkdir(parents=True, exist_ok=True)
            (made / "pip").write_text("", encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, "", "")


class InstallTests(unittest.TestCase):
    """What installing does."""

    def setUp(self):
        """Make a repository with lock files, a folder for the tools and the fake outside world.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Fake - The outside world of the installer: downloads that are files on this computer, and a pip that only writes down what it was asked.
            mock.patch
        """
        self.lab = support.Lab(parts=("vars",))
        self.addCleanup(self.lab.close)
        self.fake = Fake(self.lab.path)
        self.home = self.lab.path / "tools"
        self.env = {"CI_HOME": str(self.home)}
        self.lines: List[str] = []
        patch = mock.patch("jdub.toolbox.supported", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)

    def lock(self, *rows: str, python: str = "") -> None:
        """Write the lock files of the repository.

        Inputs:
            rows: lines of the lock file of programs.
            python: the text of the lock file of Python tools.
        Returns:
            Nothing.
        Calls:
            None.
        """
        folder = self.lab.root / "vars"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "tools.lock").write_text("\n".join(rows) + "\n", encoding="utf-8")
        (folder / "tools-python.lock").write_text(python, encoding="utf-8")

    def row(self, name: str, url: str, inner: str, sha: str = "") -> str:
        """Write a line of the lock file for one of the fake downloads.

        Inputs:
            name: the program.
            url: the address of the download.
            inner: where the program is inside it.
            sha: the hash to write (default: the real one of the download).
        Returns:
            The line.
        Calls:
            digest - Hash a file as the lock files do.
        """
        return "|".join([name, "v1", url, sha or digest(self.fake.files[url]), inner])

    def install(self, *names: str) -> int:
        """Install tools with the fake outside world.

        Inputs:
            names: the tools.
        Returns:
            What install returned.
        Calls:
            tools.install - Install the tools that are named.
        """
        return tools.install(self.lab.cfg, list(names), self.env, self.lines.append, get=self.fake.get, run=self.fake.run)

    def test_a_program_is_downloaded_checked_unpacked_and_made_runnable(self):
        """A tar archive, a zip and a bare file each end up as a program the jobs can start.

        A stamp beside each one says which download it came from.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.row - Write a line of the lock file for one of the fake downloads.
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
            digest - Hash a file as the lock files do.
            self.assertIn
        """
        urls = {"tarred": "https://example.test/prog.tar.gz", "zipped": "https://example.test/prog.zip", "bare": "https://example.test/prog"}
        self.lock(self.row("tarred", urls["tarred"], "pkg/prog"), self.row("zipped", urls["zipped"], "pkg/prog"), self.row("bare", urls["bare"], "-"))
        self.assertEqual(self.install("tarred", "zipped", "bare"), 0, self.lines)
        for name, url in urls.items():
            program = self.home / "bin" / name
            self.assertEqual(program.read_bytes(), PROGRAM)
            self.assertTrue(program.stat().st_mode & 0o100, f"{name} can be started")
            self.assertEqual((self.home / "bin" / f".{name}.sha256").read_text(encoding="utf-8").strip(), digest(self.fake.files[url]))
        self.assertIn("getting tarred v1", self.lines)

    def test_a_second_install_downloads_nothing_and_a_kept_download_is_used_again(self):
        """A program that is there is left alone, and a taken-away one is made again from the kept download.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.row - Write a line of the lock file for one of the fake downloads.
            self.assertEqual
            self.install - Install tools with the fake outside world.
        """
        self.lock(self.row("tarred", "https://example.test/prog.tar.gz", "pkg/prog"))
        self.assertEqual(self.install("tarred"), 0)
        self.assertEqual(self.install("tarred"), 0)
        self.assertEqual(len(self.fake.asked), 1)
        (self.home / "bin" / "tarred").unlink()
        (self.home / "bin" / ".tarred.sha256").unlink()
        self.assertEqual(self.install("tarred"), 0)
        self.assertEqual(len(self.fake.asked), 1)
        self.assertEqual((self.home / "bin" / "tarred").read_bytes(), PROGRAM)

    def test_a_download_with_another_hash_is_removed_and_nothing_is_installed(self):
        """A download that is not the one the lock file names is removed, and nothing is installed.

        The job gets 127 and the line says what the hash was.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.row - Write a line of the lock file for one of the fake downloads.
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
            self.assertFalse
        """
        self.lock(self.row("tarred", "https://example.test/prog.tar.gz", "pkg/prog", sha="0" * 64))
        self.assertEqual(self.install("tarred"), 127)
        self.assertTrue(any("came with the hash" in line and "0" * 64 in line for line in self.lines), self.lines)
        self.assertFalse((self.home / "bin" / "tarred").exists())
        self.assertEqual(list((self.home / "downloads").glob("*")), [])

    def test_a_tool_that_is_in_no_lock_file_is_refused_and_so_is_a_bad_line(self):
        """An unknown name ends with 127, and a bad lock line is an error that names the file.

        A lock line is name|tag|url|sha256|path.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
            self.assertRaisesRegex
            toolbox.read_lock
        """
        self.lock()
        self.assertEqual(self.install("nothing"), 127)
        self.assertTrue(any("'nothing' is not a tool of the lock files" in line for line in self.lines), self.lines)
        (self.lab.root / "vars" / "bad.lock").write_text("only|three|fields\n", encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "bad.lock has a line that is not name|tag|url|sha256|path"):
            toolbox.read_lock(self.lab.root / "vars" / "bad.lock")

    def test_only_https_and_file_addresses_are_downloaded_and_a_failure_is_one_line(self):
        """Only https and file addresses are fetched, and a failure is one line with the address.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            tools.fetch - Download a file.
            self.assertEqual
        """
        with self.assertRaisesRegex(JdubError, "is not an https address"):
            tools.fetch("http://example.test/x", self.lab.path / "x")
        source = self.lab.path / "source"
        source.write_bytes(b"abc")
        tools.fetch(source.as_uri(), self.lab.path / "copy")
        self.assertEqual((self.lab.path / "copy").read_bytes(), b"abc")
        with self.assertRaisesRegex(JdubError, "the download of file://.*nowhere failed"):
            tools.fetch((self.lab.path / "nowhere").as_uri(), self.lab.path / "copy2")

    def test_python_tools_share_one_environment_and_the_large_ones_get_their_own(self):
        """Small Python tools share one environment, checkov gets its own, and a second install runs nothing.

        The large one is linked into bin, where the jobs look for programs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
            self.assertIn
        """
        self.lock(python="# the tools\nyamllint==1.38.0\nruff==0.17.5\ncheckov==3.4.5\n")
        self.assertEqual(self.install("python"), 0, self.lines)
        pips = [argv[-1] for argv in self.fake.ran if argv[0].endswith("/pip")]
        self.assertEqual(sorted(pips), ["ruff==0.17.5", "yamllint==1.38.0"])
        self.assertEqual(len([argv for argv in self.fake.ran if "venv" in argv]), 1)
        self.assertEqual(self.install("python"), 0)
        self.assertEqual(len(self.fake.ran), 3)
        self.assertEqual(self.install("checkov"), 0)
        self.assertTrue((self.home / "venv-checkov" / "bin" / "pip").is_file())
        self.assertTrue((self.home / "bin" / "checkov").is_symlink())
        self.assertIn(["--disable-pip-version-check", "--no-input", "--quiet", "checkov==3.4.5"], [argv[2:] for argv in self.fake.ran if argv[0].endswith("/pip")])

    def test_a_python_that_cannot_make_environments_says_what_to_install(self):
        """When venv fails the job gets 127 and the line names the package of Ubuntu and Debian that holds it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
        """
        self.lock(python="ruff==0.17.5\n")
        self.fake.venv_ok = False
        self.assertEqual(self.install("python"), 127)
        self.assertTrue(any("python3-venv" in line for line in self.lines), self.lines)

    def test_a_computer_that_is_not_linux_on_x86_64_is_told_so_before_a_download(self):
        """Another kind of computer gets one line and 127, and no download is started.

        The programs of the lock files are built for Linux on x86-64.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lock - Write the lock files of the repository.
            self.row - Write a line of the lock file for one of the fake downloads.
            mock.patch
            self.assertEqual
            self.install - Install tools with the fake outside world.
            self.assertTrue
        """
        self.lock(self.row("tarred", "https://example.test/prog.tar.gz", "pkg/prog"))
        with mock.patch("jdub.toolbox.supported", return_value=False):
            self.assertEqual(self.install("tarred"), 127)
        self.assertEqual(self.fake.asked, [])
        self.assertTrue(any("built for Linux on x86-64" in line for line in self.lines), self.lines)

    def test_the_folder_of_the_tools_is_ci_home_or_the_cache_folder(self):
        """CI_HOME wins, then the cache folder of the person (XDG_CACHE_HOME), then ~/.cache.

        In the cache folders the name is jdub-ci.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            toolbox.home
            Path - builds a filesystem path
            Path.home
        """
        self.assertEqual(toolbox.home(self.lab.cfg, {"CI_HOME": "/somewhere/else"}), Path("/somewhere/else"))
        self.assertEqual(toolbox.home(self.lab.cfg, {"XDG_CACHE_HOME": "/cache"}), Path("/cache/jdub-ci"))
        self.assertEqual(toolbox.home(self.lab.cfg, {}), Path.home() / ".cache" / "jdub-ci")

    def test_the_lock_files_of_the_repository_name_every_program_and_tool_the_jobs_use(self):
        """Every tool that a job asks for is in a lock file.

        A program has a 64 digit hash and an https address.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            toolbox.locked
            self.assertIn
            self.assertTrue
        """
        cfg = support.repo_settings()
        programs, pythons = toolbox.locked(cfg)
        for name in ("gitleaks", "shellcheck", "opengrep", "syft", "grype", "cosign", "nuclei"):
            self.assertIn(name, programs)
            self.assertTrue(programs[name].url.startswith("https://") and len(programs[name].sha256) == 64, name)
        for name in ("ruff", "yamllint", "checkov"):
            self.assertIn(name, pythons)
            self.assertTrue(pythons[name].startswith(f"{name}=="), name)


if __name__ == "__main__":
    unittest.main()
