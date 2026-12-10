"""The tools of a customer: the same programs by the same hashes, put in place from a folder with no network, and the command that lists them."""
import io
import json
import shutil
import subprocess
import tarfile
import unittest
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple
from unittest import mock

from tests import support
from tests.test_ci_tools import PROGRAM, Fake, digest
from jdub import JdubError, toolbox


class FolderTests(unittest.TestCase):
    """Installing from a folder of downloads, and what the command says."""

    def setUp(self):
        """Make a repository with lock files, a tools folder of a release and an empty tools folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Fake - The outside world of the installer: downloads that are files on this computer, and a pip that only writes down what it was asked.
            mock.patch
            digest - Hash a file as the lock files do.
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
        self.folder = self.lab.path / "release-tools"
        (self.folder / "downloads").mkdir(parents=True)
        self.url = "https://example.test/prog.tar.gz"
        self.sha = digest(self.fake.files[self.url])
        (self.folder / "downloads" / self.sha).write_bytes(self.fake.files[self.url].read_bytes())
        folder = self.lab.root / "vars"
        (folder / "tools.lock").write_text(f"tarred|v1|{self.url}|{self.sha}|pkg/prog\n", encoding="utf-8")
        (folder / "tools-python.lock").write_text("ruff==0.17.5\ncheckov==3.4.5\n", encoding="utf-8")

    def test_a_program_is_put_in_place_from_the_folder_and_nothing_is_downloaded(self):
        """The program of the folder is checked against the hash of the lock file and made runnable.

        No download is asked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            toolbox.from_folder - Make the way to get a program on a computer that downloads nothing: its file in the downloads of a folder.
            toolbox.locked - Read both lock files of JDUB's tools.
            self.assertEqual
            toolbox.install - Install the tools that are named.
            self.assertTrue
        """
        get = toolbox.from_folder(self.folder, toolbox.locked(self.lab.cfg)[0])
        self.assertEqual(toolbox.install(self.lab.cfg, ["tarred"], self.env, self.lines.append, get), 0, self.lines)
        self.assertEqual((self.home / "bin" / "tarred").read_bytes(), PROGRAM)
        self.assertTrue((self.home / "bin" / "tarred").stat().st_mode & 0o100)
        self.assertEqual(self.fake.asked, [])

    def test_a_folder_that_lacks_the_program_or_holds_another_file_is_refused_and_says_which(self):
        """A missing file names the program and the file it should be; a file with another hash is removed.

        Nothing is installed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            toolbox.locked - Read both lock files of JDUB's tools.
            self.assertEqual
            toolbox.install - Install the tools that are named.
            toolbox.from_folder - Make the way to get a program on a computer that downloads nothing: its file in the downloads of a folder.
            self.assertTrue
            self.lines.clear
            self.assertFalse
        """
        programs = toolbox.locked(self.lab.cfg)[0]
        (self.folder / "downloads" / self.sha).unlink()
        self.assertEqual(toolbox.install(self.lab.cfg, ["tarred"], self.env, self.lines.append, toolbox.from_folder(self.folder, programs)), 127)
        self.assertTrue(any(f"tarred v1 is not in {self.folder}" in line and f"downloads/{self.sha}" in line for line in self.lines), self.lines)
        (self.folder / "downloads" / self.sha).write_bytes(b"another file")
        self.lines.clear()
        self.assertEqual(toolbox.install(self.lab.cfg, ["tarred"], self.env, self.lines.append, toolbox.from_folder(self.folder, programs)), 127)
        self.assertTrue(any("came with the hash" in line for line in self.lines), self.lines)
        self.assertFalse((self.home / "bin" / "tarred").exists())

    def test_python_tools_come_from_the_wheels_of_the_folder_and_never_from_the_internet(self):
        """With a folder, pip uses no index and looks in the wheels folder; a folder with no wheels refuses.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            toolbox.from_folder
            toolbox.locked
            self.assertEqual
            toolbox.install - Install the tools that are named.
            self.assertTrue
            self.assertIn
        """
        get = toolbox.from_folder(self.folder, toolbox.locked(self.lab.cfg)[0])
        self.assertEqual(toolbox.install(self.lab.cfg, ["ruff"], self.env, self.lines.append, get, self.fake.run, self.folder / "wheels"), 127)
        self.assertTrue(any("has no wheels folder" in line and "ruff==0.17.5" in line for line in self.lines), self.lines)
        (self.folder / "wheels").mkdir()
        self.assertEqual(toolbox.install(self.lab.cfg, ["ruff"], self.env, self.lines.append, get, self.fake.run, self.folder / "wheels"), 0, self.lines)
        pip = [argv for argv in self.fake.ran if argv[0].endswith("/pip")][-1]
        self.assertIn("--no-index", pip)
        self.assertEqual(pip[pip.index("--find-links") + 1], str(self.folder / "wheels"))

    def test_the_command_lists_the_tools_with_their_state_and_says_where_they_are(self):
        """List shows each tool and whether it is in place (text and JSON); path names the folder for PATH.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            toolbox.install - Install the tools that are named.
            toolbox.from_folder
            toolbox.locked
            self.assertEqual
            toolbox.command - Do what `jdub tools ACTION` asks.
            json.loads - parses JSON text
        """
        toolbox.install(self.lab.cfg, ["tarred"], self.env, self.lines.append, toolbox.from_folder(self.folder, toolbox.locked(self.lab.cfg)[0]))
        shown: List[str] = []
        self.assertEqual(toolbox.command(self.lab.cfg, "list", [], "", False, self.env, shown.append), 0)
        self.assertEqual(shown[0].split(), ["tool", "version", "state"])
        self.assertEqual([line.split(None, 2) for line in shown[1:]], [["tarred", "v1", "installed"], ["ruff", "0.17.5", "not installed"], ["checkov", "3.4.5", "not installed"]])
        shown.clear()
        toolbox.command(self.lab.cfg, "list", [], "", True, self.env, shown.append)
        rows = {row["name"]: row for row in json.loads("\n".join(shown))}
        self.assertEqual(rows["tarred"], {"name": "tarred", "tag": "v1", "kind": "program", "sha256": self.sha, "installed": True})
        self.assertEqual(rows["checkov"]["kind"], "python")
        shown.clear()
        toolbox.command(self.lab.cfg, "path", [], "", False, self.env, shown.append)
        self.assertEqual(shown, [str(self.home / "bin")])

    def test_the_command_installs_from_a_folder_and_a_failure_is_an_error_with_the_reason(self):
        """Install --from puts every tool in place; a folder without downloads or a wrong name is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.assertEqual
            toolbox.command - Do what `jdub tools ACTION` asks.
            self.assertTrue
            self.assertRaisesRegex
        """
        (self.folder / "wheels").mkdir()
        with mock.patch("jdub.toolbox.subprocess.run", self.fake.run):
            self.assertEqual(toolbox.command(self.lab.cfg, "install", [], str(self.folder), False, self.env, self.lines.append), 0, self.lines)
        self.assertEqual((self.home / "bin" / "tarred").read_bytes(), PROGRAM)
        self.assertTrue((self.home / "venv-checkov" / ".checkov.installed").is_file())
        with self.assertRaisesRegex(JdubError, "has no downloads folder"):
            toolbox.command(self.lab.cfg, "install", [], str(self.lab.path / "nowhere"), False, self.env, self.lines.append)
        with self.assertRaisesRegex(JdubError, "'nothing' is not a tool of the lock files vars/tools.lock and vars/tools-python.lock"):
            toolbox.command(self.lab.cfg, "install", ["nothing"], str(self.folder), False, self.env, self.lines.append)
        with self.assertRaisesRegex(JdubError, "is not something jdub tools does"):
            toolbox.command(self.lab.cfg, "remove", [], "", False, self.env, self.lines.append)

    def test_a_copy_of_jdub_that_does_not_carry_the_pipeline_never_downloads(self):
        """Without --from the command downloads only where the downloader is, and says so where it is not.

        That is a computer that builds JDUB.

        The program of a release leaves jdub/ci out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            self.assertRaisesRegex
            toolbox.command - Do what `jdub tools ACTION` asks.
            mock.patch
            self.assertEqual
        """
        with mock.patch.dict("sys.modules", {"jdub.ci.tools": None, "jdub.ci": None}), self.assertRaisesRegex(JdubError, "never downloads: give the folder of a release with --from"):
            toolbox.command(self.lab.cfg, "install", [], "", False, self.env, self.lines.append)
        with mock.patch("jdub.ci.tools.fetch", self.fake.get):
            self.assertEqual(toolbox.command(self.lab.cfg, "install", ["tarred"], "", False, self.env, self.lines.append), 0, self.lines)
        self.assertEqual(self.fake.asked, [self.url])

    def test_the_cli_has_the_command_and_its_failure_is_one_line_with_exit_code_1(self):
        """jdub tools list prints the table; a failure is one line on the error output and exit code 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run the command line in the lab, and return its exit code and what it printed.
            self.assertEqual
            self.assertIn
            self.assertRegex
        """
        code, out, err = self.lab.cli("tools", "list", CI_HOME=str(self.home))
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("tarred", out)
        code, out, err = self.lab.cli("tools", "install", "--from", str(self.lab.path / "nowhere"), CI_HOME=str(self.home))
        self.assertEqual(code, 1)
        self.assertRegex(err, r"^jdub: tools failed: .* has no downloads folder and is not a release \(RELEASE.json is not there\): give the folder of a release\n$")


class DataFolderTests(unittest.TestCase):
    """A row of the lock file whose path ends in a slash is a folder of data, such as a scanner's templates."""

    def setUp(self):
        """Make a repository, a folder for the tools and a folder for the downloads that tests make.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.work.mkdir
            mock.patch
        """
        self.lab = support.Lab(parts=("vars",))
        self.addCleanup(self.lab.close)
        self.home = self.lab.path / "tools"
        self.env = {"CI_HOME": str(self.home)}
        self.lines: List[str] = []
        self.asked: List[str] = []
        self.files: Dict[str, Path] = {}
        self.work = self.lab.path / "made"
        self.work.mkdir()
        patch = mock.patch("jdub.toolbox.supported", return_value=True)
        patch.start()
        self.addCleanup(patch.stop)

    def make(self, name: str, members: Dict[str, str]) -> Tuple[str, str]:
        """Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.

        Inputs:
            name: the name of the file.
            members: the path of each file inside the download, and what it holds.
        Returns:
            Its address and its hash.
        Calls:
            zipfile.ZipFile - opens a zip archive
            tarfile.open - opens a tar archive
            tarfile.TarInfo
            io.BytesIO
            digest - Hash a file as the lock files do.
        """
        path = self.work / name
        if name.endswith(".zip"):
            with zipfile.ZipFile(path, "w") as bundle:
                for member, text in members.items():
                    bundle.writestr(member, text)
        else:
            with tarfile.open(path, "w:gz") as bundle:
                for member, text in members.items():
                    data = text.encode("utf-8")
                    info = tarfile.TarInfo(member)
                    info.size = len(data)
                    bundle.addfile(info, io.BytesIO(data))
        url = "https://example.test/" + name
        self.files[url] = path
        return url, digest(path)

    def lock(self, url: str, sha: str, tag: str = "v2") -> None:
        """Write the lock files: one folder of data named templates, and no Python tool.

        Inputs:
            url: where the download is.
            sha: its hash.
            tag: its version.
        Returns:
            Nothing.
        Calls:
            None.
        """
        folder = self.lab.root / "vars"
        (folder / "tools.lock").write_text(f"templates|{tag}|{url}|{sha}|tpl-1/\n", encoding="utf-8")
        (folder / "tools-python.lock").write_text("", encoding="utf-8")

    def get(self, url: str, dest: Path) -> None:
        """Stand in for the download: copy the file that the address stands for.

        Inputs:
            url: the address.
            dest: where to write it.
        Returns:
            Nothing.
        Calls:
            self.asked.append
            shutil.copyfile
        """
        self.asked.append(url)
        shutil.copyfile(self.files[url], dest)

    def install(self) -> int:
        """Install the folder of data the way the pipeline does.

        Inputs:
            None.
        Returns:
            What toolbox.install gave: 0, or 127 when it could not.
        Calls:
            toolbox.install - Install the tools that are named.
        """
        return toolbox.install(self.lab.cfg, ["templates"], self.env, self.lines.append, self.get)

    def test_a_folder_of_data_is_taken_from_a_zip_and_a_tar_without_the_path_that_leads_to_it(self):
        """Only the files under the path of the lock file come out, and the path itself is left off.

        The hash of the download is the stamp beside the folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            shutil.rmtree - deletes a folder tree
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.assertEqual
            self.install - Install the folder of data the way the pipeline does.
            Path - builds a filesystem path
            self.assertFalse
        """
        members = {"tpl-1/a.yaml": "id: a\n", "tpl-1/sub/b.yaml": "id: b\n", "other/c.yaml": "id: c\n"}
        for name in ("templates.zip", "templates.tar.gz"):
            shutil.rmtree(self.home, ignore_errors=True)
            url, sha = self.make(name, members)
            self.lock(url, sha)
            self.assertEqual(self.install(), 0, self.lines)
            data = self.home / "data" / "templates"
            self.assertEqual({str(found.relative_to(data)) for found in data.rglob("*") if found.is_file()}, {"a.yaml", str(Path("sub") / "b.yaml")}, name)
            self.assertEqual((data / "a.yaml").read_text(encoding="utf-8"), "id: a\n")
            self.assertEqual((self.home / "data" / ".templates.sha256").read_text(encoding="utf-8").strip(), sha)
            self.assertFalse((self.home / "data" / "templates.part").exists())
            self.assertFalse((self.home / "bin" / "templates").exists())

    def test_a_folder_in_place_is_not_fetched_again_and_a_new_hash_replaces_all_of_it(self):
        """A folder in place is not fetched again, and a new hash replaces all of it.

        The stamp says the folder is the right one; a file of the old folder is gone after the new one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.assertEqual
            self.install - Install the folder of data the way the pipeline does.
            self.assertTrue
        """
        url, sha = self.make("one.zip", {"tpl-1/a.yaml": "id: a\n"})
        self.lock(url, sha)
        self.assertEqual(self.install(), 0, self.lines)
        self.assertEqual(self.install(), 0, self.lines)
        self.assertEqual(self.asked, [url])
        data = self.home / "data" / "templates"
        (data / "left-behind.yaml").write_text("id: old\n", encoding="utf-8")
        newer, sha2 = self.make("two.zip", {"tpl-1/z.yaml": "id: z\n"})
        self.lock(newer, sha2, "v3")
        self.assertEqual(self.install(), 0, self.lines)
        self.assertEqual(self.asked, [url, newer])
        self.assertEqual(sorted(found.name for found in data.iterdir()), ["z.yaml"])
        self.assertTrue((self.home / "data" / ".templates.sha256").read_text(encoding="utf-8").startswith(sha2))

    def test_a_file_that_would_land_outside_the_folder_refuses_the_download_and_leaves_nothing(self):
        """A path with .. in a zip or a tar is refused, and neither the folder nor a half-made one is left.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.lines.clear
            self.assertEqual
            self.install - Install the folder of data the way the pipeline does.
            self.assertTrue
            self.assertFalse
        """
        for name in ("evil.zip", "evil.tar.gz"):
            url, sha = self.make(name, {"tpl-1/a.yaml": "id: a\n", "tpl-1/../escape.yaml": "id: escape\n"})
            self.lock(url, sha)
            self.lines.clear()
            self.assertEqual(self.install(), 127, name)
            self.assertTrue(any("would be written outside its folder" in line for line in self.lines), self.lines)
            data = self.home / "data"
            self.assertFalse((data / "templates").exists(), name)
            self.assertFalse((data / "templates.part").exists(), name)
            self.assertFalse((data / "escape.yaml").exists(), name)
            self.assertFalse((self.home / "data" / ".templates.sha256").exists(), name)

    def test_a_download_with_nothing_under_the_path_is_refused_and_says_which_path(self):
        """A row that names a folder the download lacks is the wrong download: nothing is installed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.assertEqual
            self.install - Install the folder of data the way the pipeline does.
            self.assertTrue
            self.assertFalse
        """
        url, sha = self.make("empty.tar.gz", {"other/c.yaml": "id: c\n"})
        self.lock(url, sha)
        self.assertEqual(self.install(), 127)
        self.assertTrue(any("tpl-1/ holds no file in the download of templates" in line for line in self.lines), self.lines)
        self.assertFalse((self.home / "data" / "templates").exists())

    def test_the_list_says_data_and_installed_only_while_the_folder_and_its_stamp_agree(self):
        """Kind data; installed unless the stamp is another hash or the folder is gone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.assertEqual
            toolbox.state - Say, for each tool of the lock files, which version it is and whether it is in place.
            self.install - Install the folder of data the way the pipeline does.
            shutil.rmtree - deletes a folder tree
            toolbox.command - Do what `jdub tools ACTION` asks.
        """
        url, sha = self.make("templates.zip", {"tpl-1/a.yaml": "id: a\n"})
        self.lock(url, sha)
        row = {"name": "templates", "tag": "v2", "kind": "data", "sha256": sha, "installed": False}
        self.assertEqual(toolbox.state(self.lab.cfg, self.env), [row])
        self.install()
        self.assertEqual(toolbox.state(self.lab.cfg, self.env), [{**row, "installed": True}])
        stamp = self.home / "data" / ".templates.sha256"
        stamp.write_text("0" * 64 + "\n", encoding="utf-8")
        self.assertEqual(toolbox.state(self.lab.cfg, self.env), [row])
        stamp.write_text(sha + "\n", encoding="utf-8")
        shutil.rmtree(self.home / "data" / "templates")
        self.assertEqual(toolbox.state(self.lab.cfg, self.env), [row])
        shown: List[str] = []
        toolbox.command(self.lab.cfg, "list", [], "", False, self.env, shown.append)
        self.assertEqual(shown[1].split(), ["templates", "v2", "not", "installed"])

    def test_a_release_folder_brings_the_data_with_no_download(self):
        """Install --from takes the folder of data out of the release by its hash, with no network.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a download that holds these files, a zip when the name ends in .zip and a tar otherwise.
            self.lock - Write the lock files: one folder of data named templates, and no Python tool.
            self.assertIn
            toolbox.everything - Name every tool of the lock files: the programs, the shared Python tools and the large ones.
            self.assertEqual
            toolbox.command - Do what `jdub tools ACTION` asks.
            self.assertTrue
        """
        url, sha = self.make("templates.zip", {"tpl-1/a.yaml": "id: a\n"})
        self.lock(url, sha)
        release = self.lab.path / "release-tools"
        (release / "downloads").mkdir(parents=True)
        (release / "downloads" / sha).write_bytes(self.files[url].read_bytes())
        self.assertIn("templates", toolbox.everything(self.lab.cfg))
        self.assertEqual(toolbox.command(self.lab.cfg, "install", [], str(release), False, self.env, self.lines.append), 0, self.lines)
        self.assertTrue((self.home / "data" / "templates" / "a.yaml").is_file())
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
