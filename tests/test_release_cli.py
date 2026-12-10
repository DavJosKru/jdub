"""The command `jdub release`: its words reach the build, the signer and the checker, and a copy without the release build says so in words."""
import sys
import unittest
from pathlib import Path
from unittest import mock

from tests import release_support as rs
import jdub.release as package
from jdub.release import KEY, SUMS, build, check, publish, sign, tools_part

EPOCH = "1764849600"


class Command(rs.Case):
    """A small repository, a seed that fits its lock, and the command as the command line runs it."""

    def seed(self) -> str:
        """Make the seed folder for the lab's lock.

        Inputs:
            None.
        Returns:
            Its path, as the command line takes it.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
        """
        return str(rs.make_seed(self.lab.path / "seed", self.lock()))

    def run_release(self, *argv: str, **env: str):
        """Run `jdub release` in the lab, with a build time that does not change.

        Inputs:
            argv: the words after `release`.
            env: settings for this one run.
        Returns:
            (the exit status, what it printed, what it printed as an error).
        Calls:
            self.lab.cli
        """
        return self.lab.cli("release", *argv, SOURCE_DATE_EPOCH=EPOCH, HOME=str(self.lab.path / "home"), **env)


class BuildAndCheckTests(Command):
    """Making a release folder and reading it."""

    def test_build_makes_the_folder_the_settings_name_and_says_what_to_do_next(self):
        """No --out: vars/release.env says release-out, in the repository folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.seed
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, out, err = self.run_release("build", "--seed", self.seed())
        self.assertEqual(code, 0, out + err)
        self.assertTrue((self.lab.root / "release-out" / SUMS).is_file())
        self.assertIn("the release is in", out)
        self.assertIn("jdub release check", out)

    def test_build_goes_where_you_say_and_a_setting_in_the_environment_replaces_a_line(self):
        """--out names the folder, and RELEASE_PART_MIB in the environment changes the size of a part.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertTrue
            self.assertFalse
        """
        seed = rs.make_seed(self.lab.path / "big", self.lock(), pad=120000)
        code, out, err = self.run_release("build", "--seed", str(seed), "--out", str(self.lab.path / "mine"), RELEASE_PART_MIB="0.05")
        self.assertEqual(code, 0, out + err)
        self.assertTrue(any(".part" in path.name for path in (self.lab.path / "mine").iterdir()))
        self.assertFalse((self.lab.root / "release-out").exists())

    def test_build_for_a_version_the_tag_does_not_name_is_refused_and_makes_nothing(self):
        """The tag says 9.9.9 and this copy is another version: status 1, the reason, and no folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.seed
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        code, out, err = self.run_release("build", "--seed", self.seed(), "--expect-version", "v9.9.9")
        self.assertEqual(code, 1)
        self.assertIn("the release is for version 9.9.9", err)
        self.assertFalse((self.lab.root / "release-out").exists())

    def test_check_says_whether_a_release_may_be_installed_by_its_exit_status(self):
        """A whole release gives 0 and one that must not be installed gives 1.

        That is so with a signature required and with a file changed; each problem is named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
        """
        out = self.made()
        code, text, err = self.run_release("check", str(out))
        self.assertEqual((code, "this release checks out" in text), (0, True), text + err)
        code, text, err = self.run_release("check", str(out), "--require-signature")
        self.assertEqual((code, "problem:" in text, "do not install it" in text), (1, True, True), text + err)
        with (out / "jdub-setup.sh").open("ab") as handle:
            handle.write(b"\n# changed\n")
        self.assertEqual(self.run_release("check", str(out))[0], 1)

    def test_check_of_something_that_is_not_a_folder_is_an_error_in_words(self):
        """The message says to name the release folder or to build one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.run_release("check", str(self.lab.path / "nothing"))
        self.assertEqual(code, 1)
        self.assertIn("is not a folder", err)
        self.assertIn("jdub release build", err)

    @unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it makes the keys and checks the signature")
    def test_check_compares_the_fingerprint_you_give_with_the_key_of_the_folder(self):
        """The first 16 digits of the right key pass; another fingerprint is a problem.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            self.made - Make a release in the lab.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
            check.fingerprint
            self.assertEqual
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertIn
        """
        keys = self.lab.path / "keys"
        pub = rs.make_keys(keys)
        out = self.made(RELEASE_PUBLIC_KEY=str(pub))
        rs.sign_with(out, keys / "cosign.key")
        right = check.fingerprint(pub)[:16]
        self.assertEqual(self.run_release("check", str(out), "--fingerprint", right, "--require-signature")[0], 0)
        code, text, err = self.run_release("check", str(out), "--fingerprint", "0123456789abcdef")
        self.assertEqual(code, 1, text + err)
        self.assertIn("fingerprint", text)


class KeyAndSignTests(Command):
    """Naming the key, and the words of sign and keygen reaching the signer."""

    def test_fingerprint_names_the_key_in_both_lengths_and_says_to_publish_it_apart(self):
        """A file named on the command line, then the file vars/release.env names.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check.fingerprint
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        pub = self.lab.path / "mine.pub"
        pub.write_text("a public key\n", encoding="utf-8")
        whole = check.fingerprint(pub)
        code, out, err = self.run_release("fingerprint", str(pub))
        self.assertEqual(code, 0, out + err)
        self.assertIn(f"{pub}: {whole[:16]}", out)
        self.assertIn(f"in full: {whole}", out)
        self.assertIn("publish it apart from the release", out)
        (self.lab.root / "release").mkdir()
        (self.lab.root / "release" / KEY).write_text("a public key\n", encoding="utf-8")
        self.assertIn(whole[:16], self.run_release("fingerprint")[1])

    def test_fingerprint_without_a_key_says_how_to_make_one(self):
        """The message names `jdub release keygen`.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.run_release("fingerprint")
        self.assertEqual(code, 1)
        self.assertIn("jdub release keygen", err)

    def test_sign_is_given_the_folder_you_name_or_the_one_the_settings_name(self):
        """The signer gets the folder, the environment and a way to show lines.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.assertEqual
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertTrue
        """
        with mock.patch.object(sign, "sign") as signer:
            self.assertEqual(self.run_release("sign", str(self.lab.path / "here"))[0], 0)
            self.assertEqual(self.run_release("sign")[0], 0)
        named, default = (call.args for call in signer.call_args_list)
        self.assertEqual((named[1], default[1]), (self.lab.path / "here", self.lab.root / "release-out"))
        self.assertTrue(callable(named[3]))

    def test_publish_is_given_the_folder_the_tag_and_the_repository_and_says_where_it_went(self):
        """The folder, tag and repository you name reach publish, and the address is printed.

        With nothing named, the folder is the one the settings name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        with mock.patch.object(publish, "publish", return_value="https://example.test/r") as putter:
            code, out, err = self.run_release("publish", str(self.lab.path / "here"), "--tag", "v1.2.3", "--repo", "o/r")
            self.assertEqual(self.run_release("publish")[0], 0)
        named, default = (call.args[:3] for call in putter.call_args_list)
        self.assertEqual((named, default), ((self.lab.path / "here", "v1.2.3", "o/r"), (self.lab.root / "release-out", "", "")))
        self.assertIn("published: https://example.test/r", out)

    def test_keygen_is_given_your_folder_or_one_in_your_home_and_the_place_releases_look_for_the_key(self):
        """The private half goes where you say, else to .jdub-release-keys in the home.

        The public half goes where RELEASE_PUBLIC_KEY says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.assertEqual
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
        """
        with mock.patch.object(sign, "keygen") as maker:
            self.assertEqual(self.run_release("keygen", str(self.lab.path / "keys"))[0], 0)
            self.assertEqual(self.run_release("keygen")[0], 0)
        named, default = (call.args for call in maker.call_args_list)
        self.assertEqual((named[1], default[1]), (self.lab.path / "keys", self.lab.path / "home" / sign.KEY_FOLDER))
        self.assertEqual(named[2], self.lab.root / "release" / KEY)


class ToolsTests(Command):
    """Gathering the scanners for a release, and handing them to the build."""

    def test_tools_is_given_the_folder_you_name_or_the_one_the_settings_name_and_the_python_versions(self):
        """The gatherer gets the folder, the Python versions of vars/release.env and a way to show lines.

        The last line says how many programs and wheels there are and what to run next.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        info = {"programs": {"alpha": {}, "beta": {}}, "wheels": {"ruff-1.0.0-py3-none-any.whl": {}}, "python": ["3.10", "3.11"]}
        mine = self.lab.path / "mine"
        with mock.patch.object(tools_part, "gather", return_value=info) as gatherer:
            code, out, err = self.run_release("tools", str(mine))
            self.assertEqual(self.run_release("tools")[0], 0)
        named, default = (call.args for call in gatherer.call_args_list)
        self.assertEqual((code, named[1], default[1]), (0, mine, self.lab.root / "tools-out"), out + err)
        self.assertEqual((named[2], callable(named[3])), (["3.10", "3.11", "3.12"], True))
        self.assertIn(f"the tools are in {mine}: 2 programs and 1 wheels for Python 3.10 3.11", out)
        self.assertIn(f"jdub release build --tools {mine}", out)

    def test_tools_without_the_python_versions_in_the_settings_says_what_the_file_should_list(self):
        """A line that is not a list of versions is one line of error, and nothing is gathered.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        with mock.patch.object(tools_part, "gather") as gatherer:
            code, out, err = self.run_release("tools", RELEASE_TOOLS_PYTHON="three.ten")
        self.assertEqual(code, 1)
        self.assertIn("RELEASE_TOOLS_PYTHON is 'three.ten'", err)
        gatherer.assert_not_called()

    def test_build_hands_the_tools_folder_to_the_build_and_without_one_hands_none(self):
        """--tools names the folder, and a build without it carries no tools.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.assertEqual
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.seed
        """
        with mock.patch.object(build, "build") as maker:
            self.assertEqual(self.run_release("build", "--seed", self.seed(), "--tools", str(self.lab.path / "gathered"))[0], 0)
            self.assertEqual(self.run_release("build", "--seed", self.seed())[0], 0)
        with_tools, without = (call.kwargs["tools"] for call in maker.call_args_list)
        self.assertEqual((with_tools, without), (self.lab.path / "gathered", None))


class RefusalTests(Command):
    """A copy of JDUB that is a release does not carry the release build."""

    def test_a_copy_without_the_release_build_says_so_and_names_the_installer(self):
        """The import fails, and the command says in one line why and what to run instead.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            mock.patch.object
            self.run_release - Run `jdub release` in the lab, with a build time that does not change.
            self.assertEqual
            self.assertIn
        """
        with mock.patch.dict(sys.modules, {"jdub.release.cli": None}), mock.patch.object(package, "cli", create=True):
            del package.cli
            code, out, err = self.run_release("check", "anywhere")
        self.assertEqual(code, 1)
        self.assertIn("does not carry the release build", err)
        self.assertIn("jdub-setup.sh", err)


if __name__ == "__main__":
    unittest.main()
