"""Signing a release and making the key: cosign is replaced by a stand-in that signs with OpenSSL, so what JDUB asks of it and does with its answer is what is tested."""
import subprocess
import unittest
from pathlib import Path

from tests import release_support as rs
from jdub import JdubError
from jdub.release import KEY, SIGNATURE, SUMS, check, sign


class FakeCosign:
    """A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL."""

    def __init__(self, private=None, refuse=0, junk=False):
        """Say how it behaves.

        Inputs:
            private: the private key (a PEM file) it signs with.
            refuse: how many calls to sign-blob it answers with an error before it works.
            junk: True makes it write something that is not a signature.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.private, self.refuse, self.junk, self.calls = private, refuse, junk, []

    def __call__(self, argv, **more):
        """Answer one call.

        Inputs:
            argv: the program and its words.
            more: the options of subprocess.run.
        Returns:
            The answer, as subprocess.run gives it.
        Calls:
            self.calls.append
            subprocess.CompletedProcess
            Path - builds a filesystem path
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
        """
        self.calls.append((list(argv), more))
        if "sign-blob" in argv:
            if self.refuse > 0:
                self.refuse -= 1
                return subprocess.CompletedProcess(argv, 1, "", "first line\nError: this flag is not known")
            out = Path(argv[argv.index("--output-signature") + 1])
            if self.junk:
                out.write_text("bm90IGEgc2lnbmF0dXJl\n", encoding="utf-8")
            else:
                rs.sign_with(out.parent, self.private)
            return subprocess.CompletedProcess(argv, 0, "", "")
        if "generate-key-pair" in argv and self.private != "refuse":
            rs.make_keys(Path(more["cwd"]))
        return subprocess.CompletedProcess(argv, 0 if self.private != "refuse" else 1, "", "" if self.private != "refuse" else "Error: no entropy")


class FindTests(rs.Case):
    """Where cosign is."""

    def test_the_path_first_then_the_folder_of_the_pipeline_tools_then_an_error(self):
        """The path wins, then the folder `jdub ci tools cosign` fills, then an error that names that command.

        The folder is CI_HOME/bin.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            sign.find - Find cosign: on the path, else where `jdub ci tools cosign` puts it.
            self.assertRaisesRegex
        """
        on_path, kept = self.lab.path / "bin", self.lab.path / "home" / "bin"
        for folder in (on_path, kept):
            folder.mkdir(parents=True)
            (folder / "cosign").write_text("#!/bin/sh\n", encoding="utf-8")
            (folder / "cosign").chmod(0o755)
        self.assertEqual(sign.find(self.lab.cfg, {"PATH": str(on_path), "CI_HOME": str(self.lab.path / "home")}), str(on_path / "cosign"))
        self.assertEqual(sign.find(self.lab.cfg, {"PATH": "", "CI_HOME": str(self.lab.path / "home")}), str(kept / "cosign"))
        with self.assertRaisesRegex(JdubError, "jdub ci tools cosign"):
            sign.find(self.lab.cfg, {"PATH": "", "CI_HOME": str(self.lab.path / "nowhere")})


class SignBase(rs.Case):
    """A release with a key, and an environment that finds a cosign."""

    def setUp(self):
        """Make a release that carries a key, with a cosign on the path.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
        """
        super().setUp()
        self.keys = self.lab.path / "keys"
        self.out = self.made(RELEASE_PUBLIC_KEY=str(rs.make_keys(self.keys)))
        (self.lab.path / "bin").mkdir()
        (self.lab.path / "bin" / "cosign").write_text("#!/bin/sh\n", encoding="utf-8")
        (self.lab.path / "bin" / "cosign").chmod(0o755)
        self.env = {"PATH": str(self.lab.path / "bin"), "COSIGN_PRIVATE_KEY": "the text of the key", "COSIGN_PASSWORD": "pw"}

    def sign(self, fake, env=None):
        """Sign the release with a stand-in cosign.

        Inputs:
            fake: the stand-in.
            env: the environment (default: the one of the test).
        Returns:
            The lines shown.
        Calls:
            sign.sign - Sign SHA256SUMS of a release and check the signature the way a computer with no network will.
        """
        lines = []
        sign.sign(self.lab.cfg, self.out, env or self.env, lines.append, fake)
        return lines


@unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it is what checks the signature")
class SignTests(SignBase):
    """What JDUB asks of cosign, and what it does with the answer."""

    def test_the_list_is_signed_with_the_key_from_the_environment_and_no_log(self):
        """cosign is given the key by name, the file to write and the flags that keep it off the network.

        The result checks out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.sign - Sign the release with a stand-in cosign.
            self.assertEqual
            self.assertIn
            check.check - Read a release folder the way the installer does.
        """
        fake = FakeCosign(self.keys / "cosign.key")
        lines = self.sign(fake)
        argv, more = fake.calls[0]
        self.assertEqual(argv[:4], [str(self.lab.path / "bin" / "cosign"), "sign-blob", "--yes", "--key"])
        self.assertEqual(argv[4], "env://COSIGN_PRIVATE_KEY")
        self.assertIn("--tlog-upload=false", argv)
        self.assertIn("--use-signing-config=false", argv)
        self.assertEqual(argv[-1], str(self.out / SUMS))
        self.assertEqual(more["env"]["COSIGN_PRIVATE_KEY"], "the text of the key")
        self.assertEqual(check.check(self.out, require=True)[0], [])
        self.assertIn("signed", lines[0])

    def test_an_older_cosign_that_does_not_know_the_first_flags_is_asked_again_with_fewer(self):
        """The second form has only the flag that matters.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.sign - Sign the release with a stand-in cosign.
            self.assertEqual
            self.assertNotIn
            self.assertIn
            check.check
        """
        fake = FakeCosign(self.keys / "cosign.key", refuse=1)
        self.sign(fake)
        self.assertEqual(len(fake.calls), 2)
        self.assertNotIn("--use-signing-config=false", fake.calls[1][0])
        self.assertIn("--tlog-upload=false", fake.calls[1][0])
        self.assertEqual(check.check(self.out, require=True)[0], [])

    def test_a_cosign_that_cannot_sign_gives_its_last_line(self):
        """Both forms refused: the error names the last line of what cosign said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.sign - Sign the release with a stand-in cosign.
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.assertFalse
        """
        with self.assertRaisesRegex(JdubError, "cosign could not sign: Error: this flag is not known"):
            self.sign(FakeCosign(self.keys / "cosign.key", refuse=2))
        self.assertFalse((self.out / SIGNATURE).exists())

    def test_a_signature_that_openssl_does_not_accept_is_taken_away_and_named(self):
        """Junk and a signature by another key are refused and not left behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.sign - Sign the release with a stand-in cosign.
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.assertFalse
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
        """
        with self.assertRaisesRegex(JdubError, "public half of COSIGN_PRIVATE_KEY"):
            self.sign(FakeCosign(junk=True))
        self.assertFalse((self.out / SIGNATURE).exists())
        rs.make_keys(self.lab.path / "other")
        with self.assertRaisesRegex(JdubError, "taken away again"):
            self.sign(FakeCosign(self.lab.path / "other" / "cosign.key"))
        self.assertFalse((self.out / SIGNATURE).exists())


class SignRefusalTests(SignBase):
    """What stops the signing before cosign is asked."""

    def test_a_folder_with_no_list_or_no_key_and_an_environment_with_no_secret_are_refused(self):
        """Each says what is missing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.assertRaisesRegex
            self.sign - Sign the release with a stand-in cosign.
            self.assertEqual
        """
        fake = FakeCosign()
        with self.assertRaisesRegex(JdubError, "COSIGN_PRIVATE_KEY is not set"):
            self.sign(fake, {"PATH": self.env["PATH"]})
        (self.out / KEY).unlink()
        with self.assertRaisesRegex(JdubError, "cosign.pub is not there"):
            self.sign(fake)
        (self.out / SUMS).unlink()
        with self.assertRaisesRegex(JdubError, "SHA256SUMS is not there"):
            self.sign(fake)
        self.assertEqual(fake.calls, [])


@unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and the stand-in makes the key with it")
class KeygenTests(rs.Case):
    """Making the key pair."""

    def setUp(self):
        """Give the test a cosign on the path, a place for the keys and a place for the public half.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            None.
        """
        super().setUp()
        (self.lab.path / "bin").mkdir()
        (self.lab.path / "bin" / "cosign").write_text("#!/bin/sh\n", encoding="utf-8")
        (self.lab.path / "bin" / "cosign").chmod(0o755)
        self.env = {"PATH": str(self.lab.path / "bin")}
        self.where, self.public = self.lab.path / "mine", self.lab.root / "release" / KEY

    def keygen(self, fake, env=None, ask=lambda prompt: "typed-password"):
        """Make the pair with a stand-in.

        Inputs:
            fake: the stand-in cosign.
            env: the environment (default: the path only).
            ask: what answers the password question.
        Returns:
            The lines of what to do next.
        Calls:
            sign.keygen - Make the key pair that signs releases.
        """
        return sign.keygen(self.lab.cfg, self.where, self.public, env or self.env, lambda line: None, ask, fake)

    def test_the_pair_is_made_in_a_folder_only_you_can_open_and_the_public_half_is_copied(self):
        """The private key stays, the public key is copied for releases, and the steps give the fingerprint.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.keygen - Make the pair with a stand-in.
            self.assertEqual
            self.public.read_bytes
            self.assertTrue
            self.where.stat
            check.fingerprint - Name a public key by the SHA-256 of its file.
        """
        fake = FakeCosign()
        lines = self.keygen(fake)
        self.assertEqual((self.where / "cosign.pub").read_bytes(), self.public.read_bytes())
        self.assertTrue((self.where / "cosign.key").is_file())
        self.assertEqual(self.where.stat().st_mode & 0o777, 0o700)
        self.assertTrue(any(check.fingerprint(self.public)[:16] in line for line in lines))
        self.assertEqual(fake.calls[0][1]["env"]["COSIGN_PASSWORD"], "typed-password")
        self.assertEqual(fake.calls[0][1]["cwd"], str(self.where))

    def test_a_password_in_the_environment_is_not_asked_for_again(self):
        """COSIGN_PASSWORD answers the question.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.keygen - Make the pair with a stand-in.
            self.fail
            self.assertEqual
        """
        fake = FakeCosign()
        self.keygen(fake, {**self.env, "COSIGN_PASSWORD": "from-the-environment"}, ask=lambda prompt: self.fail("it asked"))
        self.assertEqual(fake.calls[0][1]["env"]["COSIGN_PASSWORD"], "from-the-environment")

    def test_an_existing_key_an_empty_password_and_a_cosign_that_fails_are_refused(self):
        """Nothing is overwritten, nothing is made with no password, and a failure says why.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            self.keygen - Make the pair with a stand-in.
            FakeCosign - A stand-in for cosign that keeps what it was asked and does what a real one does, with OpenSSL.
            self.assertFalse
            self.public.exists
        """
        with self.assertRaisesRegex(JdubError, "password must not be empty"):
            self.keygen(FakeCosign(), ask=lambda prompt: "")
        with self.assertRaisesRegex(JdubError, "Error: no entropy"):
            self.keygen(FakeCosign("refuse"))
        self.assertFalse(self.public.exists())
        self.keygen(FakeCosign())
        with self.assertRaisesRegex(JdubError, "already exists"):
            self.keygen(FakeCosign())


if __name__ == "__main__":
    unittest.main()
