"""The release of this very repository: built, set up by the real installer in a throwaway home, and the program that was set up is run."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import release_support as rs
from jdub import VERSION, settings
from jdub.release import build

REPO = rs.REPO


@unittest.skipUnless(os.name == "posix" and rs.have("bash") and rs.have("tar") and rs.have("gzip"), "the installer needs a Unix shell, tar and gzip")
class RealProgramTests(unittest.TestCase):
    """One release of the real repository, set up once, and what the set-up program does."""

    @classmethod
    def setUpClass(cls) -> None:
        """Build the release of the repository, set it up in a throwaway home and keep what the installer said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            cls.home.mkdir
            settings.load - Read the settings: vars/jdub.env, then the files and the environment, each over the one before.
            rs.make_seed - Make a seed folder by hand that fits a lock.
            mock.patch
            build.build - Make the release folder and check it the way the installer will.
            subprocess.run - runs an outside command and waits
        """
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.home, cls.prefix, cls.bin = root / "home", root / "prog", root / "bin"
        cls.home.mkdir()
        cls.env = {"PATH": os.environ["PATH"], "HOME": str(cls.home), "TMPDIR": str(root), "JDUB_STATE_DIR": str(root / "state"), "JDUB_RUNTIME": "fake", "LC_ALL": "C"}
        cfg = settings.load(REPO, env={"JDUB_STATE_DIR": cls.env["JDUB_STATE_DIR"]}, home=cls.home)
        seed = rs.make_seed(root / "seed", REPO / "bundles" / "lock.json")
        with mock.patch("jdub.release.build.git", return_value=""):
            cls.out = build.build(cfg, [seed], root / "out", lambda line: None, commit="abc123", env={"SOURCE_DATE_EPOCH": "1764849600", "RELEASE_PUBLIC_KEY": str(root / "none")})
        cls.setup = subprocess.run(["bash", str(cls.out / "jdub-setup.sh"), "--allow-unsigned", "--no-seed", "--prefix", str(cls.prefix), "--bin", str(cls.bin), "--config", str(root / "config")],
                                   env=cls.env, capture_output=True, text=True, timeout=170, check=False)
        cls.program = cls.prefix / f"jdub-{VERSION}"

    @classmethod
    def tearDownClass(cls) -> None:
        """Remove the throwaway home and everything made in it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cls.tmp.cleanup - Remove whatever the run made, quietly, so that a failure half way leaves nothing behind.
        """
        cls.tmp.cleanup()

    def jdub(self, *words: str):
        """Run the installed command.

        Inputs:
            words: the words after jdub.
        Returns:
            (the exit status, what it printed and what it printed as an error).
        Calls:
            subprocess.run - runs an outside command and waits
        """
        done = subprocess.run([str(self.bin / "jdub"), *words], env=self.env, capture_output=True, text=True, timeout=170, check=False)
        return done.returncode, done.stdout + done.stderr

    def test_the_installer_set_the_program_up(self):
        """Status 0, the version said, and the command is the one the installer wrote.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        self.assertEqual(self.setup.returncode, 0, self.setup.stderr)
        self.assertIn(f"JDUB {VERSION} is installed.", self.setup.stderr)
        self.assertTrue((self.program / "jdub").is_file())

    def test_the_installed_program_says_its_version_and_finds_its_guides(self):
        """--version names the version, and `docs --path` names a folder that holds the guide to installing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.jdub - Run the installed command.
            self.assertEqual
            self.assertIn
            self.assertTrue
            Path - builds a filesystem path
        """
        code, text = self.jdub("--version")
        self.assertEqual(code, 0, text)
        self.assertIn(VERSION, text)
        code, text = self.jdub("docs", "--path")
        self.assertEqual(code, 0, text)
        self.assertTrue((Path(text.strip()) / "INSTALLATION.md").is_file(), text)

    def test_the_installed_program_checks_its_own_configuration_and_fleet(self):
        """`config check` and `fleet check` pass on what was carried.

        The person has no configuration of their own yet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.jdub - Run the installed command.
            self.assertEqual
        """
        for words in (("config", "check"), ("fleet", "check")):
            with self.subTest(words=words):
                code, text = self.jdub(*words)
                self.assertEqual(code, 0, text)

    def test_the_installed_program_passes_its_own_lint(self):
        """`lint` reads the carried tree and finds nothing wrong with it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.jdub - Run the installed command.
            self.assertEqual
        """
        code, text = self.jdub("lint")
        self.assertEqual(code, 0, text)

    def test_the_pipeline_and_the_release_build_are_left_out_and_say_so(self):
        """Those two are for the people who build JDUB.

        The folders are not there, and the commands say why in words.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertFalse
            self.jdub - Run the installed command.
            self.assertEqual
        """
        for left_out in ("src/jdub/ci", "src/jdub/release", "vars/ci.env", "vars/release.env"):
            self.assertFalse((self.program / left_out).exists(), left_out)
        code, text = self.jdub("ci", "list")
        self.assertEqual((code, "does not carry the pipeline" in text), (1, True), text)
        code, text = self.jdub("release", "check", ".")
        self.assertEqual((code, "does not carry the release build" in text), (1, True), text)

    def test_nothing_of_the_builders_own_configuration_is_carried(self):
        """The folder of your own files holds its README pages and nothing else.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        carried = [path for path in (self.program / "iac" / "config").rglob("*") if path.is_file() and path.name != "README.md"]
        self.assertEqual(carried, [])


if __name__ == "__main__":
    unittest.main()
