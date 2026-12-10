"""The installer, run with real bash in a throwaway home: what it checks, what it changes, and what it refuses before it has changed anything."""
import hashlib
import os
import re
import shutil
import subprocess
import unittest
from typing import Dict, List, Optional, Tuple
from unittest import mock

from tests import release_support as rs
from jdub import VERSION
from jdub.release import KEY, SUMS

OPEN = "--allow-unsigned"
STUB = r"""#!/bin/sh
# stands in for the program: writes down what it is asked, and keeps a marker once the seed is loaded
printf '%s|%s\n' "$*" "$JDUB_CONFIG_DIR" >> "$JDUB_TEST_LOG"
case "$1 $2" in
    "seed status") [ -f "$JDUB_STATE_DIR/loaded" ] ;;
    "seed load")
        for one in "$3"/*; do printf 'file %s %s\n' "${one##*/}" "$( (sha256sum "$one" 2>/dev/null || shasum -a 256 "$one") | cut -d' ' -f1)" >> "$JDUB_TEST_LOG"; done
        mkdir -p "$JDUB_STATE_DIR" && : > "$JDUB_STATE_DIR/loaded" ;;
    *) printf 'jdub %s\n' "$*" ;;
esac
"""
TOOLS = "bash tar gzip awk cut sed mktemp sha256sum shasum python3 uname grep tr base64 head cat wc ln mv rm rmdir mkdir chmod cp date df readlink dirname".split()
ON_UNIX = unittest.skipUnless(os.name == "posix" and rs.have("bash") and rs.have("tar") and rs.have("gzip"), "the installer needs a Unix shell, tar and gzip")


class Setup(rs.Case):
    """A release in a lab, a throwaway home, and a way to run the installer in it."""

    def setUp(self) -> None:
        """Make the lab with a stand-in program, and name the folders of a throwaway home.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.small_repo - Write a small repository into a lab: the program in miniature and the settings of a build.
            self.home.mkdir
            self.tmp.mkdir
        """
        super().setUp()
        rs.small_repo(self.lab, jdub=STUB)
        self.home, self.log, self.tmp = self.lab.path / "home", self.lab.path / "calls.log", self.lab.path / "tmp"
        self.home.mkdir()
        self.tmp.mkdir()
        self.prefix, self.bin, self.config, self.state = (self.lab.path / name for name in ("prog", "bin", "config", "state"))

    def env(self, path: Optional[str] = None, **more: str) -> Dict[str, str]:
        """Say what the installer and the command it writes may see.

        A home of their own and nothing of this computer's settings.

        Inputs:
            path: the folders to find programs in (default: this computer's).
            more: further variables.
        Returns:
            The environment.
        Calls:
            None.
        """
        return {"PATH": path or os.environ["PATH"], "HOME": str(self.home), "TMPDIR": str(self.tmp), "JDUB_STATE_DIR": str(self.state), "JDUB_TEST_LOG": str(self.log), "LC_ALL": "C", **more}

    def run_setup(self, folder, *args: str, path: Optional[str] = None, where: bool = True, **more: str) -> Tuple[int, str]:
        """Run the installer that is in a release folder.

        Inputs:
            folder: the release folder.
            args: options for the installer, after the ones this adds.
            path: the folders to find programs in.
            where: False leaves --prefix, --bin and --config to their defaults.
            more: further variables for the environment.
        Returns:
            (the exit status, what it said).
        Calls:
            subprocess.run - runs an outside command and waits
            self.env - Say what the installer and the command it writes may see.
        """
        words = ["bash", str(folder / "jdub-setup.sh")]
        words += ["--prefix", str(self.prefix), "--bin", str(self.bin), "--config", str(self.config)] if where else []
        done = subprocess.run(words + ["--arch", "amd64", *args], env=self.env(path, **more), capture_output=True, text=True, timeout=120, cwd=str(self.lab.path), check=False)
        return done.returncode, done.stderr + done.stdout

    def calls(self) -> List[str]:
        """Read what the stand-in program was asked.

        Inputs:
            None.
        Returns:
            One line for each call, and a line for each seed file it was given.
        Calls:
            self.log.read_text
            self.log.exists
        """
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def seed_files(self) -> Dict[str, str]:
        """Say which files the stand-in was given to load, and what each hashed to.

        Inputs:
            None.
        Returns:
            File name to SHA-256.
        Calls:
            self.calls - Read what the stand-in program was asked.
        """
        return {line.split()[1]: line.split()[2] for line in self.calls() if line.startswith("file ")}

    def nothing_changed(self) -> None:
        """Assert that nothing was made.

        No program, no command, no configuration, no seed, nothing in the home and no temporary file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertFalse
            self.assertEqual
            self.home.iterdir
            self.tmp.iterdir
            self.calls - Read what the stand-in program was asked.
        """
        for folder in (self.prefix, self.bin, self.config, self.state):
            self.assertFalse(folder.exists(), f"{folder} was made")
        self.assertEqual((list(self.home.iterdir()), list(self.tmp.iterdir()), self.calls()), ([], [], []))

    def damage(self, out, pick: str) -> str:
        """Add a line to one file of a release folder, so that it is no longer the file that was listed.

        Inputs:
            out: the release folder.
            pick: a pattern for the file name.
        Returns:
            The name of the file.
        Calls:
            None.
        """
        target = next(out.glob(pick))
        with target.open("ab") as handle:
            handle.write(b"\n# changed\n")
        return target.name

    def signed(self, name: str = "out", **env: str):
        """Make a release that carries a key made by OpenSSL and is signed with it.

        Inputs:
            name: the folder to make.
            env: settings for the build.
        Returns:
            The release folder; the keys are in the lab's keys folder.
        Calls:
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            self.made - Make a release in the lab.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
        """
        keys = self.lab.path / "keys"
        pub = rs.make_keys(keys) if not keys.exists() else keys / KEY
        out = self.made(name=name, RELEASE_PUBLIC_KEY=str(pub), **env)
        rs.sign_with(out, keys / "cosign.key")
        return out

    def print_of(self, out) -> str:
        """Give the fingerprint of the key in a release folder: the SHA-256 of the file.

        Inputs:
            out: the release folder.
        Returns:
            64 hex digits.
        Calls:
            hashlib.sha256 - hashes bytes with SHA-256
        """
        return hashlib.sha256((out / KEY).read_bytes()).hexdigest()

    def limited_path(self) -> str:
        """Make a folder that holds only the programs the installer needs.

        There is no OpenSSL in it and no container runtime.

        Inputs:
            None.
        Returns:
            The folder, to use as the whole PATH.
        Calls:
            shutil.which - finds a program on PATH
        """
        folder = self.lab.path / "limited"
        folder.mkdir(exist_ok=True)
        for tool in TOOLS:
            found = shutil.which(tool)
            if found and not (folder / tool).exists():
                (folder / tool).symlink_to(found)
        return str(folder)


@ON_UNIX
class LookTests(Setup):
    """Looking, options, and the places the program goes."""

    def test_check_only_looks_and_changes_nothing(self):
        """Exit 0, the plan in words, and not a file made anywhere.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        code, text = self.run_setup(self.made(), "--check", OPEN)
        self.assertEqual(code, 0, text)
        self.assertIn(f"Ready: version {VERSION} can be set up here (seed for amd64: yes). Nothing was changed.", text)
        self.nothing_changed()

    def test_an_unsigned_release_is_refused_unless_it_is_allowed(self):
        """A release with no signature stops with the way round it named, and goes on with --allow-unsigned.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        out = self.made()
        code, text = self.run_setup(out)
        self.assertEqual(code, 1, text)
        self.assertIn("SHA256SUMS is not signed", text)
        self.assertIn("Nothing on this computer was changed.", text)
        self.nothing_changed()
        self.assertEqual(self.run_setup(out, "--check", OPEN)[0], 0)

    def test_the_places_default_to_the_home_folder(self):
        """The program, the command and the configuration go under the home.

        The PATH is said to lack the command's folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, text = self.run_setup(self.made(), OPEN, "--no-seed", where=False)
        self.assertEqual(code, 0, text)
        self.assertTrue((self.home / ".local/share/jdub/current/jdub").is_file())
        self.assertIn("made by jdub-setup.sh", (self.home / ".local/bin/jdub").read_text(encoding="utf-8"))
        self.assertTrue((self.home / ".config/jdub/README.md").is_file())
        self.assertIn(".local/bin is not on your PATH", text)

    def test_an_option_it_does_not_know_is_status_2_and_help_is_status_0(self):
        """Unknown option and missing value: 2. Help: 0, and it prints the header of the script.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.nothing_changed - Assert that nothing was made.
        """
        out = self.made()
        for args, wanted, said in ((("--frobnicate",), 2, "I do not know the option --frobnicate"), (("--prefix",), 2, "--prefix needs a value"), (("--help",), 0, "Usage: bash jdub-setup.sh")):
            with self.subTest(args=args):
                code, text = self.run_setup(out, *args)
                self.assertEqual((code, said in text), (wanted, True), text)
        self.nothing_changed()

    def test_a_prefix_that_is_the_whole_disk_or_the_home_folder_is_refused_for_both_jobs(self):
        """Installing into / or into the home, and removing from them, stop before anything is touched.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        out = self.made()
        for where in ("/", str(self.home)):
            for job in (OPEN, "--remove"):
                with self.subTest(prefix=where, job=job):
                    code, text = self.run_setup(out, job, "--prefix", where)
                    self.assertEqual(code, 1, text)
                    self.assertIn("is not a folder this program may fill or empty", text)
        self.nothing_changed()


@ON_UNIX
class InstallTests(Setup):
    """Putting the program and the seed in place, and taking the program away."""

    def test_install_puts_the_program_the_command_and_the_seed_in_place(self):
        """The program, the command, the configuration folder and the seed are all in place.

        The versioned folder, the current link, the marker and the seed the stand-in was given are each looked at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertTrue
            os.access
            os.readlink
            self.manifest - Read the manifest of a release folder.
            self.assertIn
            self.seed_files - Say which files the stand-in was given to load, and what each hashed to.
            self.calls - Read what the stand-in program was asked.
            self.state.glob
            self.tmp.iterdir
        """
        out = self.made()
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 0, text)
        self.assertTrue(os.access(self.prefix / f"jdub-{VERSION}" / "jdub", os.X_OK))
        self.assertEqual(os.readlink(self.prefix / "current"), f"jdub-{VERSION}")
        self.assertTrue((self.prefix / f".installed-{VERSION}").read_text(encoding="utf-8").startswith(self.manifest(out)["program"]["sha256"]))
        self.assertTrue((self.config / "README.md").is_file())
        self.assertIn(f"JDUB {VERSION} is installed.", text)
        made = self.manifest(out)["seeds"][0]
        wanted = {name: item["sha256"] for name, item in made["files"].items()}
        self.assertEqual(self.seed_files(), {**wanted, "SEED.json": made["manifest"]["sha256"]})
        self.assertTrue(any(line.startswith(f"seed load {self.state}/incoming.") and line.endswith(f"|{self.config}") for line in self.calls()))
        self.assertEqual(list(self.state.glob("incoming.*")) + list(self.tmp.iterdir()), [])

    def test_a_second_run_changes_nothing_and_loads_the_seed_once(self):
        """The marker is not rewritten, the seed is not loaded again, and each is said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.calls - Read what the stand-in program was asked.
        """
        out = self.made()
        self.run_setup(out, OPEN)
        marker = self.prefix / f".installed-{VERSION}"
        before = marker.read_text(encoding="utf-8")
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 0, text)
        self.assertIn("is already in", text)
        self.assertIn("the seed is already loaded", text)
        self.assertEqual(marker.read_text(encoding="utf-8"), before)
        self.assertEqual(sum(line.startswith("seed load") for line in self.calls()), 1)

    def test_without_the_seed_a_later_run_loads_it(self):
        """--no-seed leaves the seed alone and says so.

        The next run, without it, loads the seed and finds the program already there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        out = self.made()
        code, text = self.run_setup(out, OPEN, "--no-seed")
        self.assertEqual(code, 0, text)
        self.assertIn("the seed was left alone", text)
        self.assertFalse((self.state / "loaded").exists())
        code, text = self.run_setup(out, OPEN)
        self.assertEqual((code, (self.state / "loaded").exists()), (0, True), text)
        self.assertIn("is already in", text)

    def test_a_seed_in_parts_is_joined_and_loaded_whole(self):
        """The stand-in is given one images file whose hash is that of the file before it was cut.

        The parts are left in the folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.made - Make a release in the lab.
            self.assertTrue
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.seed_files - Say which files the stand-in was given to load, and what each hashed to.
            hashlib.sha256 - hashes bytes with SHA-256
        """
        seed = rs.make_seed(self.lab.path / "big", self.lock(), pad=120000)
        out = self.made(seeds=[seed], RELEASE_PART_MIB="0.05")
        self.assertTrue(any(".part" in path.name for path in out.iterdir()))
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 0, text)
        self.assertEqual(self.seed_files()["images.tar"], hashlib.sha256((seed / "images.tar").read_bytes()).hexdigest())
        self.assertTrue(any(".part" in path.name for path in out.iterdir()))

    def test_no_seed_for_this_processor_is_a_note_and_the_program_is_installed(self):
        """arm64 against an amd64 seed.

        The program is put in, the note names what the release has, and no seed is loaded.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertIn
            self.assertTrue
            self.calls - Read what the stand-in program was asked.
        """
        code, text = self.run_setup(self.made(), OPEN, "--arch", "arm64")
        self.assertEqual(code, 0, text)
        self.assertIn("has no seed for arm64 (it has: amd64)", text)
        self.assertTrue((self.prefix / "current" / "jdub").exists())
        self.assertEqual([line for line in self.calls() if line.startswith("seed load")], [])

    def test_a_release_with_no_seed_at_all_says_so_and_does_not_list_nothing(self):
        """A release of the program alone is installed with a note that it carries no seed.

        The note must not say that the release has a seed for some other family, with an empty list after it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertIn
            self.assertNotIn
            self.calls - Read what the stand-in program was asked.
        """
        code, text = self.run_setup(self.made(seeds=[]), OPEN)
        self.assertEqual(code, 0, text)
        self.assertIn("this release carries no seed", text)
        self.assertNotIn("(it has:)", text)
        self.assertEqual([line for line in self.calls() if line.startswith("seed load")], [])

    def test_the_command_keeps_your_configuration_where_you_said_and_lets_the_environment_win(self):
        """The command sets JDUB_CONFIG_DIR to the folder of --config, unless one is already set.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.subTest
            subprocess.run - runs an outside command and waits
            self.env - Say what the installer and the command it writes may see.
            self.assertEqual
            self.calls - Read what the stand-in program was asked.
        """
        self.run_setup(self.made(), OPEN, "--no-seed")
        for given, wanted in ((None, str(self.config)), ("/elsewhere", "/elsewhere")):
            with self.subTest(given=given):
                more = {"JDUB_CONFIG_DIR": given} if given else {}
                done = subprocess.run([str(self.bin / "jdub"), "hello"], env=self.env(**more), capture_output=True, text=True, check=False)
                self.assertEqual((done.stdout, self.calls()[-1]), ("jdub hello\n", f"hello|{wanted}"))

    def test_folder_names_with_spaces_and_quotes_are_kept_whole(self):
        """A folder called it's here/prog dir works, in the install and in the command it writes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            subprocess.run - runs an outside command and waits
            self.env - Say what the installer and the command it writes may see.
            self.calls - Read what the stand-in program was asked.
        """
        odd = self.lab.path / "it's here"
        code, text = self.run_setup(self.made(), OPEN, "--no-seed", "--prefix", str(odd / "prog dir"), "--bin", str(odd / "bin dir"), "--config", str(odd / "config dir"))
        self.assertEqual(code, 0, text)
        done = subprocess.run([str(odd / "bin dir" / "jdub"), "x"], env=self.env(), capture_output=True, text=True, check=False)
        self.assertEqual((done.stdout, self.calls()[-1]), ("jdub x\n", f"x|{odd / 'config dir'}"))

    def test_a_newer_version_is_put_beside_the_old_one_and_your_configuration_stays(self):
        """Two versions stand side by side, with current pointing at the newer.

        The old one is still there and the configuration is untouched; then remove takes both.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            mock.patch
            rs.release - Make a release in a lab, the way `jdub release build` does, with nothing from the real world in it.
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.assertEqual
            os.readlink
            self.assertTrue
            self.assertFalse
            self.prefix.exists
        """
        self.run_setup(self.made(), OPEN, "--no-seed")
        (self.config / "mine.yaml").write_text("mine: true\n", encoding="utf-8")
        (self.lab.root / "src/jdub/__init__.py").write_text('VERSION = "0.1.1"\n', encoding="utf-8")
        with mock.patch("jdub.release.build.VERSION", "0.1.1"):
            newer = rs.release(self.lab, "newer", seeds=[rs.make_seed(self.lab.path / "newer-seed", self.lock(), version="0.1.1")])
        code, text = self.run_setup(newer, OPEN, "--no-seed")
        self.assertEqual(code, 0, text)
        self.assertEqual(os.readlink(self.prefix / "current"), "jdub-0.1.1")
        self.assertTrue((self.prefix / f"jdub-{VERSION}" / "jdub").exists())
        self.assertEqual((self.config / "mine.yaml").read_text(encoding="utf-8"), "mine: true\n")
        self.assertEqual(self.run_setup(newer, "--remove")[0], 0)
        self.assertFalse(self.prefix.exists())

    def test_remove_takes_only_what_it_made_and_keeps_the_rest(self):
        """The command and the installed versions go.

        A folder it did not make, your configuration and the seed stay.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.prefix.iterdir
            self.assertTrue
            self.assertIn
        """
        out = self.made()
        self.run_setup(out, OPEN)
        (self.prefix / "jdub-9.9.9").mkdir()
        (self.config / "mine.yaml").write_text("mine: true\n", encoding="utf-8")
        code, text = self.run_setup(out, "--remove")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.bin / "jdub").exists(), False)
        self.assertEqual(sorted(path.name for path in self.prefix.iterdir()), ["jdub-9.9.9"])
        self.assertTrue((self.config / "mine.yaml").exists() and (self.state / "loaded").exists())
        self.assertIn("kept: your configuration", text)

    def test_a_command_that_is_not_ours_is_left_alone_by_install_and_by_remove(self):
        """A jdub in the command folder that the installer did not write stops the install.

        It stays when the program is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bin.mkdir
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.assertFalse
            self.prefix.exists
        """
        self.bin.mkdir()
        (self.bin / "jdub").write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
        out = self.made()
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 1, text)
        self.assertIn("was not made by this program", text)
        self.assertFalse(self.prefix.exists())
        code, text = self.run_setup(out, "--remove")
        self.assertEqual(code, 0, text)
        self.assertEqual((self.bin / "jdub").read_text(encoding="utf-8"), "#!/bin/sh\necho mine\n")


@ON_UNIX
class RefusalTests(Setup):
    """Everything wrong with a folder is found, named and refused before the first change."""

    def test_a_changed_file_is_named_and_nothing_is_changed(self):
        """The program, the manifest, the installer itself and a seed file, each with a line added.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.made - Make a release in the lab.
            self.damage - Add a line to one file of a release folder, so that it is no longer the file that was listed.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        for number, pick in enumerate(("jdub-*.tar.gz", "RELEASE.json", "jdub-setup.sh", "*seed-amd64.images.tar*")):
            with self.subTest(pick=pick):
                out = self.made(name=f"out{number}")
                name = self.damage(out, pick)
                code, text = self.run_setup(out, OPEN)
                self.assertEqual(code, 1, text)
                self.assertIn("do not match SHA256SUMS", text)
                self.assertIn(name, text)
                self.nothing_changed()

    def test_a_missing_file_a_missing_list_a_bad_name_and_an_unlisted_installer_are_refused(self):
        """Each is its own refusal, in words, with nothing changed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        gone, nolist, escape, unlisted = (self.made(name=name) for name in ("gone", "nolist", "escape", "unlisted"))
        next(gone.glob("*seed-amd64.images.tar*")).unlink()
        (nolist / SUMS).unlink()
        (escape / SUMS).write_text((escape / SUMS).read_text(encoding="utf-8") + f"{'a' * 64}  ../escape\n", encoding="utf-8")
        lines = (unlisted / SUMS).read_text(encoding="utf-8").splitlines(True)
        (unlisted / SUMS).write_text("".join(line for line in lines if not line.endswith("  jdub-setup.sh\n")), encoding="utf-8")
        for out, said in ((gone, "do not match SHA256SUMS"), (nolist, "SHA256SUMS is not in"), (escape, "not a plain file name"), (unlisted, "jdub-setup.sh is not listed in SHA256SUMS")):
            with self.subTest(said=said):
                code, text = self.run_setup(out, OPEN)
                self.assertEqual(code, 1, text)
                self.assertIn(said, text)
                self.nothing_changed()

    def test_archives_that_reach_outside_their_folder_or_hold_a_link_are_refused(self):
        """A path with .., an absolute path, a path elsewhere and a link each stop the setup.

        Nothing is unpacked before it stops.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.made - Make a release in the lab.
            rs.replace_program - Replace the program archive of a release by one with chosen entries, and seal the folder.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        top = f"jdub-{VERSION}"
        cases = (({"../evil": b"x"}, {}, f"outside {top}"), ({"/tmp/jdub-evil": b"x"}, {}, f"outside {top}"), ({"elsewhere/file": b"x"}, {}, f"outside {top}"),
                 ({}, {f"{top}/link": "/etc/passwd"}, "a link or a device"))
        for number, (entries, links, said) in enumerate(cases):
            with self.subTest(entries=list(entries), links=list(links)):
                out = self.made(name=f"out{number}")
                rs.replace_program(out, entries, links)
                code, text = self.run_setup(out, OPEN)
                self.assertEqual(code, 1, text)
                self.assertIn("is not one JDUB made", text)
                self.assertIn(said, text)
                self.nothing_changed()

    def test_seed_files_that_are_not_what_the_manifest_says_stop_the_seed_and_keep_the_program(self):
        """The program is in, the stop says that running again continues, and no half-made seed is left behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.assertTrue
            self.state.glob
            self.tmp.iterdir
        """
        out = self.made()
        made = self.manifest(out)
        name = sorted(made["seeds"][0]["files"])[0]
        made["seeds"][0]["files"][name]["sha256"] = "0" * 64
        self.write_manifest(out, made)
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 1, text)
        self.assertIn(f"the parts of {name} do not join into the file the release describes", text)
        self.assertIn("running this again continues from here", text)
        self.assertTrue((self.prefix / f"jdub-{VERSION}" / "jdub").exists())
        self.assertEqual(list(self.state.glob("incoming.*")) + list(self.state.glob("loaded")) + list(self.tmp.iterdir()), [])


@ON_UNIX
@unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it makes the keys and checks the signature")
class SignedTests(Setup):
    """Who signed the list of hashes, and which key the person trusts."""

    def test_a_good_signature_passes_and_the_note_says_the_key_came_with_the_files(self):
        """Exit 0, the fingerprint in the note, and the warning about a key from the folder.

        A key that came with the files proves nothing about who made them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.print_of - Give the fingerprint of the key in a release folder: the SHA-256 of the file.
        """
        out = self.signed()
        code, text = self.run_setup(out, "--check")
        self.assertEqual(code, 0, text)
        self.assertIn(f"signed with the key in this folder (fingerprint {self.print_of(out)[:16]})", text)
        self.assertIn("proves nothing about who made them", text)

    def test_the_fingerprint_you_were_given_is_compared_in_any_notation_and_a_wrong_one_stops(self):
        """Whole, its first 16 digits, and colons with capitals pass.

        Another key's fingerprint, one that is not hex and one that is too short each stop.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            self.print_of - Give the fingerprint of the key in a release folder: the SHA-256 of the file.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        out = self.signed()
        full = self.print_of(out)
        for given in (full, full[:16], ":".join(full[i:i + 2] for i in range(0, 64, 2)).upper()):
            with self.subTest(given=given[:20]):
                code, text = self.run_setup(out, "--check", "--fingerprint", given)
                self.assertEqual(code, 0, text)
                self.assertIn("signed with the key you trust", text)
        for given, said in (("0123456789abcdef", "has the fingerprint"), ("xyz", "takes hex digits"), ("abc123", "16 hex digits or more")):
            with self.subTest(given=given):
                code, text = self.run_setup(out, "--check", "--fingerprint", given)
                self.assertEqual(code, 1, text)
                self.assertIn(said, text)
        self.nothing_changed()

    def test_a_key_you_name_decides_and_the_one_in_the_folder_does_not(self):
        """A release signed by someone else's key passes alone and is refused against the key you trust.

        The right key passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            self.made - Make a release in the lab.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
        """
        stranger = rs.make_keys(self.lab.path / "stranger")
        out = self.made(RELEASE_PUBLIC_KEY=str(stranger))
        rs.sign_with(out, self.lab.path / "stranger" / "cosign.key")
        trusted = rs.make_keys(self.lab.path / "trusted")
        code, text = self.run_setup(out, "--check", "--key", str(trusted))
        self.assertEqual(code, 1, text)
        self.assertIn("does not match SHA256SUMS and the key", text)
        self.assertEqual(self.run_setup(out, "--check")[0], 0)
        good = self.signed(name="good")
        code, text = self.run_setup(good, "--check", "--key", str(self.lab.path / "keys" / KEY))
        self.assertEqual(code, 0, text)
        self.assertIn("signed with the key you trust", text)

    def test_a_changed_file_with_the_list_made_again_is_caught_by_the_signature(self):
        """The hashes agree with the files and not with the signature.

        --allow-unsigned does not excuse a signature that is wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            self.damage - Add a line to one file of a release folder, so that it is no longer the file that was listed.
            rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        out = self.signed()
        self.damage(out, "*seed-amd64.images.tar*")
        rs.relist(out)
        for args in ((), (OPEN,)):
            with self.subTest(args=args):
                code, text = self.run_setup(out, "--check", *args)
                self.assertEqual(code, 1, text)
                self.assertIn("does not match SHA256SUMS and the key", text)
        self.nothing_changed()

    def test_a_signature_without_its_key_is_refused(self):
        """A SHA256SUMS.sig in a folder that has no cosign.pub: download every file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
        """
        out = self.made()
        (out / "SHA256SUMS.sig").write_text("AAAA\n", encoding="utf-8")
        code, text = self.run_setup(out, "--check")
        self.assertEqual(code, 1, text)
        self.assertIn("the signature is here and the key is not", text)


@ON_UNIX
class ComputerTests(Setup):
    """What the computer must have."""

    def test_python_older_than_3_10_stops_the_setup_before_any_change(self):
        """A python3 that says it is too old is a problem, named with the version needed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        old = self.lab.path / "old"
        old.mkdir()
        (old / "python3").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        (old / "python3").chmod(0o755)
        code, text = self.run_setup(self.made(), OPEN, path=f"{old}{os.pathsep}{os.environ['PATH']}")
        self.assertEqual(code, 1, text)
        self.assertIn("Python 3.10 or newer is needed", text)
        self.nothing_changed()

    def test_the_installer_names_no_program_that_can_reach_the_network(self):
        """No line of the installer starts a downloader, a remote shell, a package manager or a socket.

        Comments are not read. The installer runs before anything has been checked, on a computer that is meant to have no internet, so what it names is what it can do.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.compile - compiles a regular expression
            self.assertIn
            self.assertEqual
        """
        reaching = re.compile(r"(^|[^\w./-])(curl|wget|nc|ncat|netcat|socat|ssh|scp|sftp|telnet|ftp|rsync|git|pip3?|npm|apt-get|apt|dnf|yum|brew|dig|nslookup|ping)([^\w.-]|$)|/dev/(tcp|udp)")
        script = (rs.REPO / "installer" / "jdub-setup.sh").read_text(encoding="utf-8")
        code = [line for line in script.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        self.assertIn("set -euo pipefail", code)
        self.assertEqual([line for line in code if reaching.search(line)], [])

    @unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it makes the keys")
    def test_without_openssl_a_signature_cannot_be_checked_and_that_is_said(self):
        """A computer with no OpenSSL refuses a signed release.

        With --allow-unsigned it goes on and says the signature was not checked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            self.subTest
            self.run_setup - Run the installer that is in a release folder.
            self.limited_path - Make a folder that holds only the programs the installer needs.
            self.assertEqual
            self.assertIn
        """
        out = self.signed()
        for args, wanted, said in (((), 1, "OpenSSL is needed to check the signature"), ((OPEN,), 0, "so the signature was not checked")):
            with self.subTest(args=args):
                code, text = self.run_setup(out, "--check", *args, path=self.limited_path())
                self.assertEqual(code, wanted, text)
                self.assertIn(said, text)


@ON_UNIX
class ToolsFileTests(Setup):
    """A release that carries the scanners says how to put them on the computer, and one that names a tools file it does not hold is refused."""

    def with_tools(self, out, name: str = f"jdub-{VERSION}-tools.tar", present: bool = True) -> None:
        """Say in RELEASE.json that the release has a tools file, and put a file of that name in the folder.

        Inputs:
            out: the release folder.
            name: the name RELEASE.json gives the tools file.
            present: False leaves the file out of the folder.
        Returns:
            Nothing. The folder is sealed again, so that only the tools file is in question.
        Calls:
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            rs.seal - Write RELEASE.json and SHA256SUMS again for a changed folder.
        """
        made = self.manifest(out)
        made["tools"] = {"name": name, "sha256": "0" * 64, "bytes": 1}
        if present:
            (out / name).write_bytes(b"the scanners, in a tar")
        self.write_manifest(out, made)
        if present:
            rs.seal(out)

    def test_a_release_with_tools_ends_with_the_line_that_installs_them_from_the_folder(self):
        """The line names the folder, quoted, and the program is installed as usual.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.with_tools - Say in RELEASE.json that the release has a tools file, and put a file of that name in the folder.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        out = self.made()
        self.with_tools(out)
        code, text = self.run_setup(out, OPEN)
        self.assertEqual(code, 0, text)
        self.assertIn(f"jdub tools install --from '{out}'", text)
        self.assertTrue((self.bin / "jdub").is_file())

    def test_a_release_without_tools_does_not_mention_them(self):
        """No line offers what the release does not hold.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_setup - Run the installer that is in a release folder.
            self.made - Make a release in the lab.
            self.assertEqual
            self.assertNotIn
        """
        code, text = self.run_setup(self.made(), OPEN)
        self.assertEqual(code, 0, text)
        self.assertNotIn("jdub tools install", text)

    def test_a_tools_file_that_is_not_in_the_folder_or_is_not_a_plain_name_is_refused_before_anything_changes(self):
        """RELEASE.json names a file the folder lacks, and a name that leaves the folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.made - Make a release in the lab.
            self.with_tools - Say in RELEASE.json that the release has a tools file, and put a file of that name in the folder.
            self.run_setup - Run the installer that is in a release folder.
            self.assertEqual
            self.assertIn
            self.nothing_changed - Assert that nothing was made.
        """
        for number, name in enumerate((f"jdub-{VERSION}-tools.tar", "../tools.tar", "a b.tar")):
            with self.subTest(name=name):
                out = self.made(name=f"out-{number}")
                self.with_tools(out, name, present=False)
                code, text = self.run_setup(out, OPEN)
                self.assertEqual(code, 1, text)
                self.assertIn("RELEASE.json names the tools file", text)
                self.nothing_changed()


if __name__ == "__main__":
    unittest.main()
