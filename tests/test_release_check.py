"""Reading a release folder: a whole one is accepted, and every kind of damage is named and refused instead of installed."""
import base64
import json
import unittest
from unittest import mock

from tests import release_support as rs
from jdub import VERSION
from jdub.release import KEY, MANIFEST, SIGNATURE, SUMS, check

HASH = "a" * 64


class SumsTests(unittest.TestCase):
    """The list of hashes."""

    def test_good_lines_are_read_with_either_marker(self):
        """A hash, a space, a space or a star, and a file name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check.parse_sums - Read a list of hashes in the form `sha256sum -c` reads.
            self.assertEqual
        """
        found, problems = check.parse_sums(f"{HASH}  one.bin\n{'b' * 64} *two.bin\n")
        self.assertEqual((found, problems), ({"one.bin": HASH, "two.bin": "b" * 64}, []))

    def test_every_kind_of_bad_line_is_a_problem_of_its_own(self):
        """Bad hashes, names that leave the folder, a repeat and a wrong gap are each a problem.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check.parse_sums - Read a list of hashes in the form `sha256sum -c` reads.
            self.assertEqual
            self.assertIn
        """
        lines = ["short  x.bin", f"{'A' * 64}  up.bin", f"{HASH}  ../escape", f"{HASH}  /abs", f"{HASH}  SHA256SUMS", f"{HASH}  dup.bin", f"{'b' * 64}  dup.bin", f"{HASH}   three.bin"]
        found, problems = check.parse_sums("\n".join(lines) + "\n")
        self.assertEqual(found, {"dup.bin": HASH})
        self.assertEqual(len(problems), 7)
        self.assertIn("SHA256SUMS names dup.bin twice", problems)


class FolderTests(rs.Case):
    """What is in the folder, and whether it is what the list and the manifest say."""

    def found(self, problems, text):
        """Assert that one of the problems says something.

        Inputs:
            problems: what check gave.
            text: the words to look for.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
        """
        self.assertTrue(any(text in problem for problem in problems), f"{text!r} is in none of {problems}")

    def test_a_whole_release_has_no_problem_and_says_what_it_is_not(self):
        """No problem; the notes say that it is not signed and that its images are not scanned.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check.check - Read a release folder the way the installer does.
            self.made - Make a release in the lab.
            self.assertEqual
            self.found - Assert that one of the problems says something.
        """
        problems, notes = check.check(self.made())
        self.assertEqual(problems, [])
        self.found(notes, "not signed")
        self.found(notes, "seed amd64: the images are the projects' own")

    def test_a_folder_with_no_list_is_not_a_release(self):
        """Nothing else is read without SHA256SUMS.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            check.check - Read a release folder the way the installer does.
            self.found - Assert that one of the problems says something.
            self.assertEqual
        """
        problems, notes = check.check(self.lab.path)
        self.found(problems, "SHA256SUMS is not in")
        self.assertEqual((len(problems), notes), (1, []))

    def test_a_changed_file_a_missing_file_and_an_extra_file_are_each_named(self):
        """Three folders, three problems.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.found - Assert that one of the problems says something.
            check.check - Read a release folder the way the installer does.
        """
        changed = self.made(name="changed")
        (changed / "jdub-setup.sh").write_text("#!/bin/sh\necho evil\n", encoding="utf-8")
        self.found(check.check(changed)[0], "jdub-setup.sh does not match its hash")
        missing = self.made(name="missing")
        (missing / f"jdub-{VERSION}.tar.gz").unlink()
        self.found(check.check(missing)[0], f"jdub-{VERSION}.tar.gz is listed in SHA256SUMS and is not there")
        extra = self.made(name="extra")
        (extra / "extra.txt").write_text("x", encoding="utf-8")
        self.found(check.check(extra)[0], "extra.txt is in the folder and a release does not have it")

    def test_a_list_with_a_bad_line_is_named(self):
        """The line number says where.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.found - Assert that one of the problems says something.
            check.check - Read a release folder the way the installer does.
        """
        out = self.made()
        number = len((out / SUMS).read_text(encoding="utf-8").splitlines()) + 1
        with (out / SUMS).open("a", encoding="utf-8") as handle:
            handle.write("not a line\n")
        self.found(check.check(out)[0], f"line {number} is not of the form")

    def test_a_manifest_that_cannot_be_read_is_of_another_schema_or_misses_a_field_is_named(self):
        """Each is one problem, and nothing is read from a manifest that is not right.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            self.found - Assert that one of the problems says something.
            check.check - Read a release folder the way the installer does.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            self.manifest - Read the manifest of a release folder.
        """
        out = self.made()
        (out / MANIFEST).write_text("{not json", encoding="utf-8")
        rs.relist(out)
        self.found(check.check(out)[0], "RELEASE.json is missing or cannot be read")
        out = self.made()
        self.write_manifest(out, {"schemaVersion": 2})
        self.found(check.check(out)[0], "not a manifest of schema version 1")
        out = self.made()
        made = self.manifest(out)
        del made["seeds"]
        self.write_manifest(out, made)
        self.found(check.check(out)[0], "RELEASE.json has no seeds")
        out = self.made()
        made = self.manifest(out)
        made["program"]["name"] = "other.tar.gz"
        self.write_manifest(out, made)
        self.found(check.check(out)[0], "names the program other.tar.gz")

    def test_a_manifest_shaped_wrongly_inside_is_a_problem_and_not_a_crash(self):
        """A part with no name and a seed with no files are told, not raised.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            self.found - Assert that one of the problems says something.
            check.check - Read a release folder the way the installer does.
        """
        out = self.made()
        made = self.manifest(out)
        made["seeds"][0]["files"]["images.tar"]["parts"] = [{}]
        self.write_manifest(out, made)
        self.found(check.check(out)[0], "is not shaped as the manifest of a release is")
        out = self.made(name="two")
        made = self.manifest(out)
        made["seeds"][0]["files"] = None
        self.write_manifest(out, made)
        self.found(check.check(out)[0], "RELEASE.json lacks a field that every release has")

    def test_a_key_the_manifest_does_not_describe_and_one_it_describes_that_is_not_there(self):
        """Both directions are problems.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            self.found - Assert that one of the problems says something.
            check.check - Read a release folder the way the installer does.
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
        """
        out = self.made()
        (out / KEY).write_text("key", encoding="utf-8")
        rs.relist(out)
        self.found(check.check(out)[0], "cosign.pub is in the folder and RELEASE.json does not describe it")
        other = self.made(name="other")
        made = self.manifest(other)
        made["key"] = {"name": KEY, "sha256": HASH, "bytes": 1}
        self.write_manifest(other, made)
        self.found(check.check(other)[0], "describes the key cosign.pub, and it is not in the folder")


class ArchiveTests(rs.Case):
    """The program archive."""

    top = f"jdub-{VERSION}"

    def problems(self, entries=None, links=None, **more):
        """Replace the program archive of a new release and read the release.

        Inputs:
            entries: the entries of the new archive.
            links: its symbolic links.
            more: arguments of replace_program.
        Returns:
            The problems.
        Calls:
            self.made - Make a release in the lab.
            rs.replace_program - Replace the program archive of a release by one with chosen entries, and seal the folder.
            check.check - Read a release folder the way the installer does.
        """
        out = self.made()
        rs.replace_program(out, entries or {}, links, **more)
        return check.check(out)[0]

    def test_a_good_archive_of_other_files_is_accepted(self):
        """The helper makes archives the checker accepts, so the failures below are the checker's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.problems - Replace the program archive of a new release and read the release.
        """
        self.assertEqual(self.problems({f"{self.top}/README.md": b"x", f"{self.top}/src": None}), [])

    def test_entries_outside_the_one_folder_are_refused(self):
        """Another folder, a way up and an absolute name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.assertTrue
            self.problems - Replace the program archive of a new release and read the release.
        """
        for name in ("evil/file", f"{self.top}/../x", "/etc/passwd"):
            with self.subTest(name=name):
                self.assertTrue(any("outside its one folder" in text for text in self.problems({name: b"x"})), name)

    def test_a_link_is_refused(self):
        """A program archive holds files and folders only.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.problems - Replace the program archive of a new release and read the release.
        """
        self.assertTrue(any("a link or a device" in text for text in self.problems(links={f"{self.top}/link": "/etc"})))

    def test_no_runnable_jdub_the_wrong_version_inside_and_the_wrong_count_are_named(self):
        """A missing command, the wrong version inside and the wrong file count are named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.problems - Replace the program archive of a new release and read the release.
            self.made - Make a release in the lab.
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            check.check - Read a release folder the way the installer does.
        """
        self.assertTrue(any("no runnable" in text for text in self.problems({f"{self.top}/src/jdub/__init__.py": f'VERSION = "{VERSION}"\n'.encode()}, keep_jdub=False)))
        self.assertTrue(any("program of version 9.9.9" in text for text in self.problems({f"{self.top}/src/jdub/__init__.py": b'VERSION = "9.9.9"\n'})))
        self.assertTrue(any("program of version none" in text for text in self.problems({f"{self.top}/jdub": b"x"}, keep_jdub=False)))
        out = self.made()
        made = self.manifest(out)
        made["program"]["files"] = 99
        self.write_manifest(out, made)
        self.assertTrue(any("holds 160 files and RELEASE.json says 99" in text or "files and RELEASE.json says 99" in text for text in check.check(out)[0]))

    def test_something_that_is_not_an_archive_is_named(self):
        """Bytes that are not a tar.gz.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            rs.seal - Write RELEASE.json and SHA256SUMS again for a changed folder.
            self.assertTrue
            check.check - Read a release folder the way the installer does.
        """
        out = self.made()
        (out / f"jdub-{VERSION}.tar.gz").write_bytes(b"not an archive")
        rs.seal(out)
        self.assertTrue(any("cannot be read as a tar.gz archive" in text for text in check.check(out)[0]))


class SeedTests(rs.Case):
    """The seeds in a release."""

    def problems(self, edit, pad=0):
        """Change a release and read it.

        Inputs:
            edit: a function that is given the folder and the manifest and returns the manifest to write (or None to leave it).
            pad: extra bytes in the images, so that they come in parts.
        Returns:
            The problems.
        Calls:
            self.made - Make a release in the lab.
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.manifest - Read the manifest of a release folder.
            self.write_manifest - Write the manifest of a release folder and list the files again.
            check.check - Read a release folder the way the installer does.
        """
        out = self.made(seeds=[rs.make_seed(self.lab.path / "seed", self.lock(), pad=pad)], RELEASE_PART_MIB="0.05")
        made = edit(out, self.manifest(out))
        if made is not None:
            self.write_manifest(out, made)
        return check.check(out)[0]

    def test_a_seed_json_that_is_not_json_or_is_for_another_family_or_version_is_named(self):
        """The copy of SEED.json must read, and say the same family and version as the manifest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            json.dumps - writes JSON text
            self.assertTrue
            self.problems - Change a release and read it.
        """
        def broken(out, made):
            """Write a SEED.json that is not JSON.

            Inputs:
                out: the release folder.
                made: the manifest.
            Returns:
                None, so that the manifest is left as it is.
            Calls:
                rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            """
            (out / made["seeds"][0]["manifest"]["name"]).write_text("{", encoding="utf-8")
            rs.relist(out)

        def other(out, made):
            """Write a SEED.json for another processor family and version.

            Inputs:
                out: the release folder.
                made: the manifest.
            Returns:
                None, so that the manifest is left as it is.
            Calls:
                rs.relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
            """
            (out / made["seeds"][0]["manifest"]["name"]).write_text(json.dumps({"arch": "arm64", "jdub": "0.0.1", "files": {}}), encoding="utf-8")
            rs.relist(out)

        self.assertTrue(any("has no readable" in text for text in self.problems(broken)))
        found = self.problems(other)
        self.assertTrue(any("was built for arm64 by JDUB 0.0.1" in text for text in found), found)

    def test_parts_in_the_wrong_order_a_wrong_whole_hash_and_a_wrong_seed_json_hash_are_named(self):
        """Parts in the wrong order, a wrong whole hash and a wrong SEED.json hash are named.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            self.problems - Change a release and read it.
        """
        def swapped(out, made):
            """Give the parts of the images in another order.

            Inputs:
                out: the release folder.
                made: the manifest.
            Returns:
                The manifest.
            Calls:
                None.
            """
            made["seeds"][0]["files"]["images.tar"]["parts"].reverse()
            return made

        def whole(out, made):
            """Give the images another hash for the whole.

            Inputs:
                out: the release folder.
                made: the manifest.
            Returns:
                The manifest.
            Calls:
                None.
            """
            made["seeds"][0]["files"]["images.tar"]["sha256"] = HASH
            return made

        def manifest_hash(out, made):
            """Give SEED.json another hash.

            Inputs:
                out: the release folder.
                made: the manifest.
            Returns:
                The manifest.
            Calls:
                None.
            """
            made["seeds"][0]["manifest"]["sha256"] = HASH
            return made

        self.assertTrue(any("do not join into the file" in text for text in self.problems(swapped, pad=120000)))
        self.assertTrue(any("do not join into the file" in text for text in self.problems(whole)))
        self.assertTrue(any("is not the file RELEASE.json describes" in text for text in self.problems(manifest_hash)))


@unittest.skipUnless(rs.have("openssl"), "OpenSSL is not installed, and it is what checks a signature")
class SignatureTests(rs.Case):
    """The signature and the key."""

    def signed(self, **env):
        """Make a release that carries a key made by OpenSSL and is signed with it.

        Inputs:
            env: settings for the build.
        Returns:
            The release folder.
        Calls:
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            self.made - Make a release in the lab.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
        """
        keys = self.lab.path / "keys"
        pub = rs.make_keys(keys) if not keys.exists() else keys / KEY
        out = self.made(RELEASE_PUBLIC_KEY=str(pub), **env)
        rs.sign_with(out, keys / "cosign.key")
        return out

    def test_a_good_signature_is_accepted_and_said(self):
        """No problem, a note with the key, and no problem either when a signature is required.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            check.check - Read a release folder the way the installer does.
            self.assertEqual
            self.assertTrue
        """
        out = self.signed()
        problems, notes = check.check(out, require=True)
        self.assertEqual(problems, [])
        self.assertTrue(any("signed: SHA256SUMS carries a good signature" in note for note in notes))

    def test_the_fingerprint_is_compared_whole_by_its_start_and_with_colons_and_capitals(self):
        """A person may give 16 digits or all 64, in the way they were published; a different one is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            check.fingerprint - Name a public key by the SHA-256 of its file.
            self.subTest
            self.assertEqual
            check.check - Read a release folder the way the installer does.
            self.assertTrue
        """
        out = self.signed()
        full = check.fingerprint(out / KEY)
        for given in (full, full[:16], full[:16].upper(), ":".join(full[i:i + 2] for i in range(0, 16, 2)).upper(), " ".join(full[i:i + 4] for i in range(0, 16, 4))):
            with self.subTest(given=given):
                self.assertEqual(check.check(out, given)[0], [])
        for given in ("0123456789abcdef", full[:15], "abc", "zzzzzzzzzzzzzzzz"):
            with self.subTest(given=given):
                self.assertTrue(any("do not trust this release" in text for text in check.check(out, given)[0]))

    def test_a_fingerprint_for_a_release_with_no_key_is_a_problem(self):
        """There is nothing to compare it with.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            check.check - Read a release folder the way the installer does.
            self.made - Make a release in the lab.
        """
        self.assertTrue(any("not there" in text for text in check.check(self.made(), "0123456789abcdef")[0]))

    def test_a_list_changed_after_it_was_signed_does_not_pass(self):
        """The signature is of the list as it was.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            self.assertEqual
            check.check - Read a release folder the way the installer does.
            self.assertTrue
        """
        out = self.signed()
        text = (out / SUMS).read_text(encoding="utf-8")
        (out / SUMS).write_text(text.replace("  jdub-setup.sh", "  jdub-setup.sh ", 1).replace("  jdub-setup.sh ", "  jdub-setup.sh"), encoding="utf-8")
        self.assertEqual(check.check(out)[0], [])
        with (out / SUMS).open("a", encoding="utf-8") as handle:
            handle.write(f"{HASH}  extra.bin\n")
        self.assertTrue(any("is not a signature of SHA256SUMS" in text for text in check.check(out)[0]))

    def test_a_signature_by_another_key_and_one_that_is_not_base64_and_one_without_a_key_are_named(self):
        """Each is a problem of its own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            rs.make_keys - Make an ECDSA key pair of the kind cosign makes, with OpenSSL.
            rs.sign_with - Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.
            self.assertTrue
            check.check - Read a release folder the way the installer does.
            self.made - Make a release in the lab.
            base64.b64encode
        """
        out = self.signed()
        rs.make_keys(self.lab.path / "other")
        rs.sign_with(out, self.lab.path / "other" / "cosign.key")
        self.assertTrue(any("is not a signature of SHA256SUMS made by the key" in text for text in check.check(out)[0]))
        (out / SIGNATURE).write_text("abc", encoding="utf-8")
        self.assertTrue(any("cannot be read as the base64 text cosign writes" in text for text in check.check(out)[0]))
        bare = self.made(name="bare")
        (bare / SIGNATURE).write_bytes(base64.b64encode(b"x"))
        self.assertTrue(any("the public key cosign.pub is not" in text for text in check.check(bare)[0]))

    def test_a_release_that_is_not_signed_is_a_note_and_with_the_requirement_a_problem(self):
        """A test build can be unsigned; a release cannot.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.assertEqual
            check.check - Read a release folder the way the installer does.
            self.assertTrue
        """
        out = self.made()
        self.assertEqual(check.check(out)[0], [])
        self.assertTrue(any("is not signed" in text for text in check.check(out, require=True)[0]))

    def test_no_openssl_means_the_signature_cannot_be_checked_and_that_is_said(self):
        """A computer without OpenSSL does not pretend.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.signed - Make a release that carries a key made by OpenSSL and is signed with it.
            mock.patch
            FileNotFoundError
            self.assertTrue
            check.check - Read a release folder the way the installer does.
        """
        out = self.signed()
        with mock.patch("jdub.release.check.subprocess.run", side_effect=FileNotFoundError("openssl")):
            self.assertTrue(any("openssl is not on this computer" in text for text in check.check(out)[0]))


if __name__ == "__main__":
    unittest.main()
