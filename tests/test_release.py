"""The release build: the program archive is the same bytes every time, a big seed is cut into parts, and a seed that does not fit is refused."""
import datetime
import json
import tarfile
import unittest
from pathlib import Path
from unittest import mock

from tests import release_support as rs
from tests import support
from jdub import VERSION, JdubError
from jdub.release import BUILDING, KEY, MANIFEST, SUMS, build, check

NOW = datetime.datetime(2026, 12, 4, 12, 0, 0, tzinfo=datetime.timezone.utc)


Base = rs.Case


class SettingsTests(Base):
    """The lines of vars/release.env, and what the build says when one is not right."""

    def test_the_settings_are_the_lines_of_the_file_and_the_environment_replaces_one(self):
        """The lines are read, a variable of the same name replaces one, and another name changes nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build.conf - Read the settings of the release build from vars/release.env.
            self.assertEqual
            self.assertNotIn
        """
        found = build.conf(self.lab.cfg, {})
        self.assertEqual((found["RELEASE_OUT"], found["RELEASE_PART_MIB"]), ("release-out", "1"))
        self.assertEqual(build.conf(self.lab.cfg, {"RELEASE_PART_MIB": "5", "OTHER": "x"})["RELEASE_PART_MIB"], "5")
        self.assertNotIn("OTHER", build.conf(self.lab.cfg, {"OTHER": "x"}))

    def test_a_missing_file_gives_no_settings_and_the_build_says_which_it_needs(self):
        """With no file the build names the settings it needs; with a file that lacks one it names that one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.settings_for - Read vars/release.env and make sure that what the build needs is in it and makes sense.
            self.assertEqual
            build.conf - Read the settings of the release build from vars/release.env.
        """
        (self.lab.root / "vars" / "release.env").write_text("RELEASE_OUT=x\n", encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "RELEASE_PART_MIB, RELEASE_INCLUDE, RELEASE_INSTALLER"):
            build.settings_for(self.lab.cfg, {})
        (self.lab.root / "vars" / "release.env").unlink()
        self.assertEqual(build.conf(self.lab.cfg, {}), {})

    def test_a_part_size_that_is_not_a_number_of_mib_is_refused(self):
        """Words, zero and a size under a kibibyte stop the build; a fraction is fine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.assertRaisesRegex
            build.settings_for - Read vars/release.env and make sure that what the build needs is in it and makes sense.
            self.assertEqual
        """
        for bad in ("big", "0", "0.0001", ""):
            with self.subTest(bad=bad), self.assertRaisesRegex(JdubError, "RELEASE_PART_MIB"):
                build.settings_for(self.lab.cfg, {"RELEASE_PART_MIB": bad})
        self.assertEqual(build.settings_for(self.lab.cfg, {"RELEASE_PART_MIB": "0.5"})[1], 524288)

    def test_a_missing_installer_is_named(self):
        """The installer the settings name has to be there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.settings_for - Read vars/release.env and make sure that what the build needs is in it and makes sense.
        """
        with self.assertRaisesRegex(JdubError, "installer/nowhere.sh"):
            build.settings_for(self.lab.cfg, {"RELEASE_INSTALLER": "installer/nowhere.sh"})


class ListingTests(Base):
    """Which files the program archive holds."""

    def test_the_include_list_minus_the_exclude_list_and_none_of_your_own_files(self):
        """The pipeline and the release build are left out, and so are your files under iac/config.

        Your files are named, and the README pages of that folder are carried.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build.listing - List the files of the program archive.
            build.conf - Read the settings of the release build from vars/release.env.
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        files, own = build.listing(self.lab.cfg, build.conf(self.lab.cfg, {}))
        for name in ("jdub", "jdub.cmd", "README.md", "src/jdub/__init__.py", "src/jdub/cli.py", "iac/config/README.md", "iac/config/overlays/README.md",
                     "docs/README.md", "bundles/lock.json", "vars/jdub.env"):
            self.assertIn(name, files)
        for name in ("src/jdub/ci/__init__.py", "src/jdub/release/__init__.py", "vars/release.env", "vars/ci.env", "iac/config/all.yaml"):
            self.assertNotIn(name, files)
        self.assertEqual(own, ["iac/config/all.yaml"])
        self.assertEqual(files, sorted(files))

    def test_caches_and_big_archives_never_go_in(self):
        """A bytecode cache, a stray tar and a .part file are skipped wherever they are.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build.listing - List the files of the program archive.
            build.conf - Read the settings of the release build from vars/release.env.
            self.assertFalse
        """
        for name in ("bundles/images.tar", "bundles/k3s.tar.zst", "docs/x.part", "docs/.DS_Store"):
            (self.lab.root / name).write_text("x", encoding="utf-8")
        files, _ = build.listing(self.lab.cfg, build.conf(self.lab.cfg, {}))
        self.assertFalse([name for name in files if name.endswith((".pyc", ".tar", ".zst", ".part", ".DS_Store"))])
        self.assertFalse([name for name in files if "__pycache__" in name])

    def test_a_link_is_refused_and_so_is_a_name_that_is_not_there(self):
        """The archive carries files only; a name of the include list that does not exist is an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.listing - List the files of the program archive.
            build.conf - Read the settings of the release build from vars/release.env.
        """
        (self.lab.root / "src" / "jdub" / "link.py").symlink_to("cli.py")
        with self.assertRaisesRegex(JdubError, "src/jdub/link.py is a link"):
            build.listing(self.lab.cfg, build.conf(self.lab.cfg, {}))
        (self.lab.root / "src" / "jdub" / "link.py").unlink()
        with self.assertRaisesRegex(JdubError, "RELEASE_INCLUDE names nowhere"):
            build.listing(self.lab.cfg, build.conf(self.lab.cfg, {"RELEASE_INCLUDE": "jdub nowhere"}))


class ProgramTests(Base):
    """The program archive."""

    def archive(self, name="a.tar.gz", epoch=1000):
        """Write the archive of the lab's files.

        Inputs:
            name: its file name in the lab.
            epoch: the time of every entry.
        Returns:
            Its path.
        Calls:
            build.listing - List the files of the program archive.
            build.conf - Read the settings of the release build from vars/release.env.
            build.program - Write the program archive: the same bytes every time for the same files.
        """
        files, _ = build.listing(self.lab.cfg, build.conf(self.lab.cfg, {}))
        build.program(self.lab.cfg, files, VERSION, epoch, self.lab.path / name)
        return self.lab.path / name

    def test_one_folder_root_with_no_names_and_the_same_time_and_modes_everywhere(self):
        """Every entry is under jdub-VERSION, owned by nobody, made at one time, runnable only where needed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tarfile.open - opens a tar archive
            self.archive - Write the archive of the lab's files.
            self.assertTrue
            self.assertEqual
        """
        top = f"jdub-{VERSION}"
        with tarfile.open(self.archive(), "r:gz") as tar:
            members = {member.name: member for member in tar}
        self.assertTrue(all(name == top or name.startswith(top + "/") for name in members))
        self.assertTrue(all((m.uid, m.gid, m.uname, m.gname, m.mtime) == (0, 0, "", "", 1000) for m in members.values()))
        self.assertEqual((members[f"{top}/jdub"].mode, members[f"{top}/README.md"].mode, members[f"{top}/src"].mode), (0o755, 0o644, 0o755))

    def test_the_compression_carries_no_name_and_no_time(self):
        """The gzip header says nothing about when or where the archive was made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.archive - Write the archive of the lab's files.
            self.assertEqual
        """
        head = self.archive().read_bytes()[:10]
        self.assertEqual((head[3], head[4:8]), (0, b"\0\0\0\0"))

    def test_the_same_files_make_the_same_bytes_and_a_change_makes_other_bytes(self):
        """Twice the same, and different when a file, or the time given, differs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.archive - Write the archive of the lab's files.
            self.assertEqual
            self.assertNotEqual
        """
        first = self.archive("one.tar.gz").read_bytes()
        self.assertEqual(first, self.archive("two.tar.gz").read_bytes())
        self.assertNotEqual(first, self.archive("three.tar.gz", epoch=2000).read_bytes())
        (self.lab.root / "README.md").write_text("# changed\n", encoding="utf-8")
        self.assertNotEqual(first, self.archive("four.tar.gz").read_bytes())

    def test_a_shell_script_is_runnable_and_a_text_file_is_not(self):
        """Modes come from the name, not from the files on this computer.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tarfile.open - opens a tar archive
            self.archive - Write the archive of the lab's files.
            self.assertEqual
        """
        (self.lab.root / "src" / "run.sh").write_text("#!/bin/sh\n", encoding="utf-8")
        (self.lab.root / "src" / "run.sh").chmod(0o600)
        with tarfile.open(self.archive(), "r:gz") as tar:
            self.assertEqual((tar.getmember(f"jdub-{VERSION}/src/run.sh").mode, tar.getmember(f"jdub-{VERSION}/src/jdub/cli.py").mode), (0o755, 0o644))


class CutTests(Base):
    """A file that is too big for a forge is cut into parts."""

    def cut(self, size, total, stem="x.bin"):
        """Cut a file of a given size.

        Inputs:
            size: the most bytes a part may have.
            total: the bytes of the file.
            stem: the name in the release.
        Returns:
            (the file's bytes, the whole hash, the entries, the release folder).
        Calls:
            build.cut - Copy a file into the release, whole when it fits a file of the forge and in parts when it does not.
        """
        source, out = self.lab.path / "source.bin", self.lab.path / "dest"
        out.mkdir(exist_ok=True)
        data = bytes(index % 251 for index in range(total))
        source.write_bytes(data)
        whole, entries = build.cut(source, size, out, stem)
        return data, whole, entries, out

    def test_a_file_that_fits_is_copied_whole(self):
        """One entry named as the file, with its hash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cut - Cut a file of a given size.
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
        """
        import hashlib
        data, whole, entries, out = self.cut(1000, 800)
        self.assertEqual([(e["name"], e["bytes"]) for e in entries], [("x.bin", 800)])
        self.assertEqual((whole, entries[0]["sha256"], (out / "x.bin").read_bytes()), (hashlib.sha256(data).hexdigest(),) * 2 + (data,))

    def test_a_big_file_is_cut_into_numbered_parts_that_join_into_it(self):
        """Parts of the size asked and a smaller last one; each has its hash, and they join into the whole.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.cut - Cut a file of a given size.
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
        """
        import hashlib
        data, whole, entries, out = self.cut(1000, 2500)
        self.assertEqual([(e["name"], e["bytes"]) for e in entries], [("x.bin.part01", 1000), ("x.bin.part02", 1000), ("x.bin.part03", 500)])
        self.assertEqual(b"".join((out / e["name"]).read_bytes() for e in entries), data)
        self.assertEqual([e["sha256"] for e in entries], [hashlib.sha256((out / e["name"]).read_bytes()).hexdigest() for e in entries])
        self.assertEqual(whole, hashlib.sha256(data).hexdigest())

    def test_a_file_of_exactly_the_size_stays_whole_and_twice_the_size_has_two_parts(self):
        """The edges: the size itself, twice it, and nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.cut - Cut a file of a given size.
        """
        self.assertEqual([e["name"] for e in self.cut(1000, 1000)[2]], ["x.bin"])
        self.assertEqual([e["name"] for e in self.cut(1000, 2000, "y.bin")[2]], ["y.bin.part01", "y.bin.part02"])
        self.assertEqual([(e["name"], e["bytes"]) for e in self.cut(1000, 0, "z.bin")[2]], [("z.bin", 0)])

    def test_more_parts_than_the_names_allow_is_refused(self):
        """A size so small that the part numbers run out says to raise it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.object
            self.assertRaisesRegex
            self.cut - Cut a file of a given size.
        """
        with mock.patch.object(build, "MAX_PARTS", 3), self.assertRaisesRegex(JdubError, "raise RELEASE_PART_MIB"):
            self.cut(100, 1000)


class ClearTests(Base):
    """The folder a release is made in is never someone else's folder."""

    def test_a_new_folder_an_empty_one_and_the_folder_of_an_earlier_release_are_fine(self):
        """A folder that holds a release (or a build that stopped halfway) is emptied for the new one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build.clear - Make the release folder ready: new, or the folder of an earlier release emptied.
            self.assertEqual
        """
        new = self.lab.path / "a" / "b"
        build.clear(new)
        build.clear(new)
        for marker in (MANIFEST, BUILDING):
            (new / marker).write_text("x", encoding="utf-8")
            (new / "old.bin").write_text("x", encoding="utf-8")
            build.clear(new)
            self.assertEqual(list(new.iterdir()), [])

    def test_a_folder_with_other_files_is_refused_and_keeps_them(self):
        """Naming the wrong folder with --out must not delete a person's files.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.clear - Make the release folder ready: new, or the folder of an earlier release emptied.
            self.assertTrue
        """
        (self.lab.path / "notes.txt").write_text("mine", encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "is not the folder of a release"):
            build.clear(self.lab.path)
        self.assertTrue((self.lab.path / "notes.txt").is_file())


class InspectTests(Base):
    """A seed is checked before anything is made."""

    def seed(self, **more):
        """Make a seed that fits the lab's lock.

        Inputs:
            more: arguments of make_seed.
        Returns:
            Its folder.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
        """
        return rs.make_seed(self.lab.path / "seed", self.lock(), **more)

    def inspect(self, folder):
        """Inspect a seed against the lab's lock.

        Inputs:
            folder: the seed folder.
        Returns:
            What build.inspect gives.
        Calls:
            build.inspect - Check a seed the way the installer will, before anything is made.
            Lock.read
        """
        from jdub.lock import Lock
        return build.inspect(folder, Lock.read(self.lab.cfg))

    def test_a_seed_that_fits_is_described(self):
        """Its processor family, files and assurance come back.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.inspect - Inspect a seed against the lab's lock.
            self.seed - Make a seed that fits the lab's lock.
            self.assertEqual
        """
        info = self.inspect(self.seed())
        self.assertEqual((info["arch"], sorted(info["files"]), info["assurance"]["scanned"]), ("amd64", ["images.tar", "k3s-airgap-images-amd64.tar.zst"], False))

    def test_every_way_a_seed_can_be_wrong_is_named(self):
        """Another version, other images, a damaged or missing file, or no manifest is refused with the reason.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.seed - Make a seed that fits the lab's lock.
            self.assertRaisesRegex
            self.inspect - Inspect a seed against the lab's lock.
            json.loads - parses JSON text
            self.lock
            json.dumps - writes JSON text
        """
        folder = self.seed(version="0.0.1")
        with self.assertRaisesRegex(JdubError, "built by JDUB 0.0.1"):
            self.inspect(folder)
        folder = self.seed()
        made = json.loads((folder / "SEED.json").read_text(encoding="utf-8"))
        made["images"]["k3s"]["ref"] = "docker.io/other/k3s:v0"
        lock = json.loads(self.lock().read_text(encoding="utf-8"))
        lock["images"]["k3s"]["digest"] = "sha256:" + "a" * 64
        self.lock().write_text(json.dumps(lock), encoding="utf-8")
        (folder / "SEED.json").write_text(json.dumps(made), encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "its image k3s is not the one bundles/lock.json pins"):
            self.inspect(folder)
        folder = self.seed()
        (folder / "images.tar").write_bytes(b"changed")
        with self.assertRaisesRegex(JdubError, "images.tar is missing or does not match its hash"):
            self.inspect(folder)
        (folder / "images.tar").unlink()
        with self.assertRaisesRegex(JdubError, "images.tar is missing"):
            self.inspect(folder)
        with self.assertRaisesRegex(JdubError, "is not a seed"):
            self.inspect(self.lab.path)

    def test_a_processor_family_that_could_not_be_part_of_a_file_name_is_refused(self):
        """The name is used in file names, so it is only letters, digits and underscores.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.subTest
            self.assertRaisesRegex
            self.inspect - Inspect a seed against the lab's lock.
            self.seed - Make a seed that fits the lab's lock.
        """
        for bad in ("../x", "amd 64", "AMD64", ""):
            with self.subTest(bad=bad), self.assertRaisesRegex(JdubError, "processor family"):
                self.inspect(self.seed(arch=bad))


class ProvenanceTests(Base):
    """Which source a release is made from, and the time of its archive."""

    def test_the_commit_and_whether_the_files_differ_from_it_come_from_git(self):
        """Clean is dirty False, changes True, no repository None; a commit that is named wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.assertEqual
            build.provenance - Say which source the release was made from.
        """
        def answers(status):
            """Make the answers of Git for a repository.

            Inputs:
                status: what `git status --porcelain` says.
            Returns:
                A stand-in for build.git.
            Calls:
                None.
            """
            table = {("rev-parse", "--is-inside-work-tree"): "true", ("rev-parse", "HEAD"): "cafe", ("status", "--porcelain"): status}
            return lambda cfg, *argv: table.get(argv, "")
        with mock.patch("jdub.release.build.git", answers("")):
            self.assertEqual(build.provenance(self.lab.cfg, ""), {"commit": "cafe", "dirty": False})
        with mock.patch("jdub.release.build.git", answers(" M src/x.py")):
            self.assertEqual(build.provenance(self.lab.cfg, "beef"), {"commit": "beef", "dirty": True})
        self.assertEqual(build.provenance(self.lab.cfg, ""), {"commit": "unknown", "dirty": None})

    def test_the_time_of_the_archive_is_the_given_one_else_the_commit_else_now(self):
        """SOURCE_DATE_EPOCH first, then the time of the last commit, then the clock.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            build.stamp - Choose the time given to every entry of the program archive.
            NOW.timestamp
            mock.patch
        """
        self.assertEqual(build.stamp(self.lab.cfg, {"SOURCE_DATE_EPOCH": "123"}, lambda: NOW), 123)
        self.assertEqual(build.stamp(self.lab.cfg, {"SOURCE_DATE_EPOCH": "soon"}, lambda: NOW), int(NOW.timestamp()))
        with mock.patch("jdub.release.build.git", return_value="1700000000"):
            self.assertEqual(build.stamp(self.lab.cfg, {}, lambda: NOW), 1700000000)


class BuildTests(Base):
    """The whole build."""

    def test_a_release_holds_what_it_says_and_checks_out(self):
        """The folder holds the program, the seed in parts, the installer, the manifest and the list.

        The manifest agrees with the folder, and the checker finds nothing wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            build.build - Make the release folder and check it the way the installer will.
            self.assertEqual
            json.loads - parses JSON text
            self.assertTrue
            check.check - Read a release folder the way the installer does.
            self.assertIn
        """
        seed = rs.make_seed(self.lab.path / "seed", self.lock(), pad=120000)
        lines = []
        out = build.build(self.lab.cfg, [seed], self.lab.path / "out", lines.append, f"v{VERSION}", "abc123", {"RELEASE_PART_MIB": "0.05", "SOURCE_DATE_EPOCH": "1764849600"}, lambda: NOW)
        names = sorted(path.name for path in out.iterdir())
        self.assertEqual(names, sorted(["RELEASE.json", "SHA256SUMS", "jdub-setup.sh", f"jdub-{VERSION}.tar.gz", f"jdub-{VERSION}-seed-amd64.SEED.json",
                                        f"jdub-{VERSION}-seed-amd64.images.tar.part01", f"jdub-{VERSION}-seed-amd64.images.tar.part02",
                                        f"jdub-{VERSION}-seed-amd64.images.tar.part03", f"jdub-{VERSION}-seed-amd64.k3s-airgap-images-amd64.tar.zst"]))
        made = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual((made["version"], made["created"], made["source"], made["key"]), (VERSION, "2026-12-04T12:00:00Z", {"commit": "abc123", "dirty": None}, None))
        self.assertEqual([len(item["parts"]) for item in made["seeds"][0]["files"].values()], [3, 1])
        self.assertTrue(all(path.stat().st_size <= 52428 for path in out.iterdir() if path.is_file()))
        self.assertEqual((out / "jdub-setup.sh").stat().st_mode & 0o777, 0o755)
        self.assertEqual(check.check(out)[0], [])
        self.assertIn("note: seed amd64", "\n".join(lines))
        self.assertTrue(lines[-1].startswith(f"the release is in {out}: 9 files"))
        self.assertEqual([line.split("  ")[1] for line in (out / SUMS).read_text(encoding="utf-8").splitlines()], [n for n in names if n != "SHA256SUMS"])

    def test_the_public_key_is_carried_and_named_and_without_one_the_release_has_none(self):
        """A key file where the settings say goes into the release with its fingerprint; no file, no key.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            self.assertFalse
            json.loads - parses JSON text
            self.assertEqual
            check.fingerprint - Name a public key by the SHA-256 of its file.
        """
        plain = self.made(name="plain")
        self.assertFalse((plain / KEY).exists())
        (self.lab.root / "release").mkdir()
        (self.lab.root / "release" / KEY).write_text("-----BEGIN PUBLIC KEY-----\nabc\n-----END PUBLIC KEY-----\n", encoding="utf-8")
        keyed = self.made(name="keyed")
        made = json.loads((keyed / MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(made["key"]["fingerprint"], check.fingerprint(keyed / KEY))
        self.assertEqual(made["key"]["name"], KEY)

    def test_a_release_with_no_seed_is_the_program_alone_and_says_so(self):
        """The folder has no seed files and the checker says that a cluster needs one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.made - Make a release in the lab.
            check.check - Read a release folder the way the installer does.
            self.assertEqual
            self.assertTrue
        """
        out = self.made(seeds=[])
        problems, notes = check.check(out)
        self.assertEqual(problems, [])
        self.assertEqual(sorted(path.name for path in out.iterdir()), sorted(["RELEASE.json", "SHA256SUMS", "jdub-setup.sh", f"jdub-{VERSION}.tar.gz"]))
        self.assertTrue(any(note.startswith("no seed") for note in notes))

    def test_two_seeds_make_one_release_and_two_of_one_family_are_refused(self):
        """One seed for each processor family, in the order of their names.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.made - Make a release in the lab.
            self.assertEqual
            json.loads - parses JSON text
            self.assertRaisesRegex
        """
        amd, arm = (rs.make_seed(self.lab.path / name, self.lock(), arch=arch) for name, arch in (("amd", "amd64"), ("arm", "arm64")))
        out = self.made(seeds=[arm, amd])
        self.assertEqual([item["arch"] for item in json.loads((out / MANIFEST).read_text(encoding="utf-8"))["seeds"]], ["amd64", "arm64"])
        with self.assertRaisesRegex(JdubError, "same processor family"):
            self.made(name="again", seeds=[amd, amd])

    def test_the_tag_must_say_the_version_of_the_program(self):
        """A tag of another version stops the build before a file is made; a v in front is fine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.build - Make the release folder and check it the way the installer will.
            self.assertFalse
        """
        with self.assertRaisesRegex(JdubError, "version 9.9.9"):
            build.build(self.lab.cfg, [], self.lab.path / "no", lambda line: None, "v9.9.9", env={})
        self.assertFalse((self.lab.path / "no").exists())
        for tag in (VERSION, f"v{VERSION}"):
            build.build(self.lab.cfg, [], self.lab.path / "yes", lambda line: None, tag, env={})

    def test_the_same_input_makes_the_same_files(self):
        """Two builds with the same time make the same archive, the same parts and the same manifest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            build.build - Make the release folder and check it the way the installer will.
            self.assertEqual
        """
        seed = rs.make_seed(self.lab.path / "seed", self.lock(), pad=3000)
        one, two = (build.build(self.lab.cfg, [seed], self.lab.path / name, lambda line: None, commit="abc", env={"SOURCE_DATE_EPOCH": "5"}, now=lambda: NOW) for name in ("one", "two"))
        self.assertEqual({p.name: p.read_bytes() for p in one.iterdir()}, {p.name: p.read_bytes() for p in two.iterdir()})

    def test_a_folder_of_something_else_is_never_emptied(self):
        """Naming a folder with other files in it stops the build, and the files are still there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.build - Make the release folder and check it the way the installer will.
            self.assertTrue
        """
        (self.lab.path / "keep").mkdir()
        (self.lab.path / "keep" / "notes.txt").write_text("mine", encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "is not the folder of a release"):
            build.build(self.lab.cfg, [], self.lab.path / "keep", lambda line: None, env={})
        self.assertTrue((self.lab.path / "keep" / "notes.txt").is_file())

    def test_a_build_that_stopped_halfway_is_replaced_by_the_next_one(self):
        """The marker it leaves says the folder is its own; the next build starts clean.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            mock.patch.object
            RuntimeError
            self.assertRaises
            build.build - Make the release folder and check it the way the installer will.
            self.assertTrue
            self.assertFalse
            self.assertEqual
            check.check - Read a release folder the way the installer does.
        """
        seed, out = rs.make_seed(self.lab.path / "seed", self.lock()), self.lab.path / "out"
        with mock.patch.object(build, "pack_seed", side_effect=RuntimeError("the disk went away")), self.assertRaises(RuntimeError):
            build.build(self.lab.cfg, [seed], out, lambda line: None, env={})
        self.assertTrue((out / BUILDING).is_file())
        build.build(self.lab.cfg, [seed], out, lambda line: None, env={})
        self.assertFalse((out / BUILDING).exists())
        self.assertEqual(check.check(out)[0], [])

    def test_a_seed_that_does_not_fit_stops_the_build_before_the_folder_is_touched(self):
        """A seed of another version is refused, and the folder named is not made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            rs.make_seed - Make a seed folder by hand that fits a lock.
            self.lock
            self.assertRaisesRegex
            build.build - Make the release folder and check it the way the installer will.
            self.assertFalse
        """
        seed = rs.make_seed(self.lab.path / "seed", self.lock(), version="0.0.1")
        with self.assertRaisesRegex(JdubError, "cannot go into this release"):
            build.build(self.lab.cfg, [seed], self.lab.path / "out", lambda line: None, env={})
        self.assertFalse((self.lab.path / "out").exists())

    def test_the_files_of_yours_that_were_left_out_are_counted_in_what_it_says(self):
        """The line about the program tells how many of your own files under iac/config stayed behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build.build - Make the release folder and check it the way the installer will.
            self.assertIn
        """
        lines = []
        build.build(self.lab.cfg, [], self.lab.path / "out", lines.append, env={})
        self.assertIn("left out 1 of your own files under iac/config", lines[0])

    def test_a_program_archive_bigger_than_a_part_is_refused(self):
        """The program is one file; if it cannot be one file of the forge the build says to raise the size.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            build.build - Make the release folder and check it the way the installer will.
        """
        with self.assertRaisesRegex(JdubError, "raise RELEASE_PART_MIB"):
            build.build(self.lab.cfg, [], self.lab.path / "out", lambda line: None, env={"RELEASE_PART_MIB": "0.002"})


if __name__ == "__main__":
    unittest.main()
