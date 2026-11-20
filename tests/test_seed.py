"""The seed: what `jdub seed build` and `jdub seed load` do, and that a damaged or moved thing is refused instead of used."""
import datetime
import hashlib
import json
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from tests import support
from jdub import JdubError, seed
from jdub.lock import Lock
from jdub.runtime_fake import FAKE_AIRGAP, fake_download

NOW = datetime.datetime(2026, 11, 14, 19, 30, 0, tzinfo=datetime.timezone.utc)
ARCHIVE = "k3s-airgap-images-amd64.tar.zst"


def build(lab, rt, fetch=fake_download):
    """Build a seed in a lab and keep the lines shown.

    Inputs:
        lab: the lab.
        rt: its runtime.
        fetch: the download.
    Returns:
        (the seed folder, the lines shown, the lock).
    Calls:
        Lock.read
        seed.build
    """
    lines, lock = [], Lock.read(lab.cfg)
    return seed.build(lab.cfg, rt, lock, lines.append, fetch, lambda: NOW), lines, lock


class BuildTests(unittest.TestCase):
    """The builder's one job."""

    def setUp(self):
        """Make a lab with an empty machine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.rt = self.lab.runtime(seeded=False)

    def test_a_first_build_makes_everything_and_pins_it(self):
        """A first build makes the archive, the system images and a manifest whose hashes are right.

        The lock now has digests and the k3s hash.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build - Build a seed in a lab and keep the lines shown.
            self.assertEqual
            seed.seed_dir
            json.loads - parses JSON text
            hashlib.sha256 - hashes bytes with SHA-256
            Lock.read
            self.assertTrue
            self.assertIn
        """
        out, lines, _ = build(self.lab, self.rt)
        self.assertEqual(out, seed.seed_dir(self.lab.cfg))
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["SEED.json", "images.tar", ARCHIVE])
        self.assertEqual((out / ARCHIVE).read_bytes(), FAKE_AIRGAP)
        manifest = json.loads((out / "SEED.json").read_text(encoding="utf-8"))
        self.assertEqual((manifest["created"], manifest["arch"], manifest["schemaVersion"]), ("2026-11-14T19:30:00Z", "amd64", 1))
        for name, data in manifest["files"].items():
            self.assertEqual(data["sha256"], hashlib.sha256((out / name).read_bytes()).hexdigest())
            self.assertEqual(data["bytes"], (out / name).stat().st_size)
        saved = Lock.read(self.lab.cfg)
        self.assertTrue(all(saved.entry(k)["digest"].startswith("sha256:") for k in saved.keys()))
        self.assertEqual(saved.file("k3s-airgap")["sha256"]["amd64"], hashlib.sha256(FAKE_AIRGAP).hexdigest())
        self.assertEqual(manifest["images"]["k3s"]["digest"], saved.entry("k3s")["digest"])
        self.assertIn("pulling " + saved.image("k3s"), lines)
        self.assertTrue(any(l.startswith("recorded the digest of k3s: sha256:") for l in lines))
        self.assertTrue(lines[-1].startswith(f"the seed is in {out}"))

    def test_the_manifest_and_the_lines_say_what_was_not_done_to_the_images(self):
        """The seed records that its images were pinned and nothing more, and says so on screen.

        Nobody should take it for a seed that went through the release gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build - Build a seed in a lab and keep the lines shown.
            json.loads - parses JSON text
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        out, lines, _ = build(self.lab, self.rt)
        manifest = json.loads((out / "SEED.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["assurance"], {"pinned_by_digest": True, "signatures_checked": False, "scanned": False, "hardened": False,
                                                 "evidence": False, "release_gate": "milestone M8"})
        self.assertIn(seed.SAYING, lines)
        self.assertTrue(lines[-1].startswith("the seed is in "))

    def test_a_second_build_pulls_by_digest(self):
        """Once pinned, the pull names the digest and no new digest is recorded.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build - Build a seed in a lab and keep the lines shown.
            self.assertTrue
            self.assertFalse
        """
        build(self.lab, self.rt)
        _, lines, _ = build(self.lab, self.rt)
        self.assertTrue(any(l.startswith("pulling docker.io/rancher/k3s@sha256:") for l in lines))
        self.assertFalse(any("recorded the digest" in l for l in lines))

    def test_a_moved_tag_is_refused(self):
        """When a pull gives another digest than the lock pins, nothing is accepted quietly.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            build - Build a seed in a lab and keep the lines shown.
            Lock.read
            self.assertRaises
            self.assertIn
        """
        build(self.lab, self.rt)
        lock = Lock.read(self.lab.cfg)
        lock.set_digest("registry", "sha256:" + "0" * 64)
        lock.save()
        with self.assertRaises(JdubError) as caught:
            build(self.lab, self.rt)
        self.assertIn("the tag was moved or the lock is wrong", str(caught.exception))

    def test_a_bad_download_is_removed(self):
        """A file whose hash is not the one the release lists is deleted, and the error says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            fake_download
            self.assertRaises
            build - Build a seed in a lab and keep the lines shown.
            self.assertIn
            self.assertFalse
            seed.seed_dir
        """
        def bad(url, dest, emit):
            """Download the real thing, then claim another hash for the archive."""
            got = fake_download(url, dest, emit)
            return got if url.endswith(".txt") else "f" * 64
        with self.assertRaises(JdubError) as caught:
            build(self.lab, self.rt, bad)
        self.assertIn("it was removed", str(caught.exception))
        self.assertFalse((seed.seed_dir(self.lab.cfg) / ARCHIVE).exists())

    def test_a_release_that_does_not_list_the_file(self):
        """Without a hash from the release the download cannot be checked, so it is not made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Path - builds a filesystem path
            fake_download
            self.assertRaises
            build - Build a seed in a lab and keep the lines shown.
            self.assertIn
        """
        def other(url, dest, emit):
            """Write a hash list that names another file."""
            if url.endswith(".txt"):
                Path(dest).write_text("0" * 64 + "  something-else.tar\n", encoding="utf-8")
                return "x"
            return fake_download(url, dest, emit)
        with self.assertRaises(JdubError) as caught:
            build(self.lab, self.rt, other)
        self.assertIn(f"does not list {ARCHIVE}", str(caught.exception))

    def test_a_pinned_hash_that_differs(self):
        """The hash in the lock is the one that counts, and a release that changed under it is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Lock.read
            self.assertRaises
            build - Build a seed in a lab and keep the lines shown.
            self.assertIn
        """
        lock = Lock.read(self.lab.cfg)
        lock.file("k3s-airgap")["sha256"]["amd64"] = "1" * 64
        lock.save()
        with self.assertRaises(JdubError) as caught:
            build(self.lab, self.rt)
        self.assertIn("differs from the one pinned", str(caught.exception))

    def test_the_download_uses_the_release_and_the_processor(self):
        """The addresses are made from the lock's release and this machine's processor.

        The + of the release is written %2B.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            fake_download
            build - Build a seed in a lab and keep the lines shown.
            Lock.read
            self.assertEqual
        """
        self.lab.cfg.values["JDUB_ARCH"] = "arm64"
        asked = []
        def note(url, dest, emit):
            """Remember the address and download."""
            asked.append(url)
            return fake_download(url, dest, emit)
        build(self.lab, self.rt, note)
        release = Lock.read(self.lab.cfg).file("k3s-airgap")["release"].replace("+", "%2B")
        self.assertEqual(asked, [f"https://github.com/k3s-io/k3s/releases/download/{release}/sha256sum-arm64.txt",
                                 f"https://github.com/k3s-io/k3s/releases/download/{release}/k3s-airgap-images-arm64.tar.zst"])


class DownloadTests(unittest.TestCase):
    """The download itself, on files that are on this computer."""

    def setUp(self):
        """Make a lab for its folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)

    def test_download_hashes_and_shows_progress(self):
        """The hash is of what arrived, and the lines say how far it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            seed.download
            self.assertEqual
            hashlib.sha256 - hashes bytes with SHA-256
            self.assertTrue
        """
        source = self.lab.path / "big.bin"
        source.write_bytes(b"x" * (3 * 1024 * 1024))
        lines = []
        got = seed.download(source.as_uri(), self.lab.path / "copy.bin", lines.append)
        self.assertEqual(got, hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual((self.lab.path / "copy.bin").read_bytes(), source.read_bytes())
        self.assertTrue(lines and lines[-1] == "downloading copy.bin: 100%")

    def test_a_failed_download_names_the_way_round(self):
        """Without internet the error says where a seed is built, instead of a traceback.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            urllib.error.URLError
            self.assertRaises
            seed.download
            self.assertIn
        """
        with mock.patch("jdub.seed.urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
            with self.assertRaises(JdubError) as caught:
                seed.download("https://example.invalid/x", self.lab.path / "x", print)
        self.assertIn("A seed is built on a machine with internet", str(caught.exception))

    def test_sha256_of_a_file(self):
        """Read in pieces, equal to hashing it whole.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            seed.sha256_file
            hashlib.sha256 - hashes bytes with SHA-256
        """
        path = self.lab.path / "f"
        path.write_bytes(b"abc" * 500000)
        self.assertEqual(seed.sha256_file(path), hashlib.sha256(b"abc" * 500000).hexdigest())

    def test_wanted_sum(self):
        """A sha256sum list: binary-mode stars, capitals and other files' lines are handled.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            seed.wanted_sum
        """
        text = f"AA{'b' * 62}  other\n{'C' * 64} *{ARCHIVE}\n"
        self.assertEqual(seed.wanted_sum(text, ARCHIVE), "c" * 64)
        self.assertEqual(seed.wanted_sum(text, "missing"), "")
        self.assertEqual(seed.wanted_sum("", ARCHIVE), "")


class NamesTests(unittest.TestCase):
    """Where things are, and what they are called."""

    def setUp(self):
        """Make a lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)

    def test_archive_names_follow_the_processor(self):
        """amd64 and arm64 each have one; anything else is an error that names the setting.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            seed.airgap_name
            self.assertRaises
            self.assertIn
        """
        self.assertEqual(seed.airgap_name(self.lab.cfg), ARCHIVE)
        self.lab.cfg.values["JDUB_ARCH"] = "aarch64"
        self.assertEqual(seed.airgap_name(self.lab.cfg), "k3s-airgap-images-arm64.tar.zst")
        self.lab.cfg.values["JDUB_ARCH"] = "riscv64"
        with self.assertRaises(JdubError) as caught:
            seed.airgap_name(self.lab.cfg)
        self.assertIn("JDUB_ARCH", str(caught.exception))

    def test_seed_folder(self):
        """JDUB_SEED_DIR wins, with ~ expanded; otherwise it is inside the state folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            seed.seed_dir
            self.lab.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
            seed.airgap_path
        """
        self.assertEqual(seed.seed_dir(self.lab.cfg), self.lab.cfg.state_dir() / "seed")
        self.lab.cfg.values["JDUB_SEED_DIR"] = str(self.lab.path / "elsewhere")
        self.assertEqual(seed.seed_dir(self.lab.cfg), self.lab.path / "elsewhere")
        self.assertEqual(seed.airgap_path(self.lab.cfg), self.lab.path / "elsewhere" / ARCHIVE)


class StatusTests(unittest.TestCase):
    """What the machine has, and the error `jdub up` gives when it lacks something."""

    def setUp(self):
        """Make a lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)

    def test_empty_machine(self):
        """Nothing is there, and `up` is told to run the builder command.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            Lock.read
            seed.status
            self.assertFalse
            self.assertEqual
            seed.describe
            self.assertRaises
            seed.require
            self.assertIn
        """
        rt, lock = self.lab.runtime(seeded=False), Lock.read(self.lab.cfg)
        state = seed.status(self.lab.cfg, rt, lock)
        self.assertFalse(state["ready"] or state["airgap"] or state["manifest"] or any(state["images"].values()))
        self.assertEqual(seed.describe(self.lab.cfg, state), f"not on this machine: k3s, registry, garage, coredns, {ARCHIVE}")
        with self.assertRaises(JdubError) as caught:
            seed.require(self.lab.cfg, rt, lock, ["k3s", "registry"])
        text = str(caught.exception)
        for part in (lock.image("k3s"), lock.image("registry"), ARCHIVE, "never downloads", "jdub seed build", "jdub seed load FOLDER"):
            self.assertIn(part, text)

    def test_complete_machine(self):
        """Everything is there: ready, nothing described, nothing required.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            Lock.read
            seed.status
            self.assertTrue
            self.assertIsNone
            seed.describe
            seed.require
        """
        rt, lock = self.lab.runtime(), Lock.read(self.lab.cfg)
        state = seed.status(self.lab.cfg, rt, lock)
        self.assertTrue(state["ready"])
        self.assertIsNone(seed.describe(self.lab.cfg, state))
        seed.require(self.lab.cfg, rt, lock, list(lock.keys()))

    def test_only_the_system_images_missing(self):
        """The error names them and not the container images that are there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            Lock.read
            seed.airgap_path
            self.assertRaises
            seed.require
            self.assertIn
            self.assertNotIn
        """
        rt, lock = self.lab.runtime(), Lock.read(self.lab.cfg)
        seed.airgap_path(self.lab.cfg).unlink()
        with self.assertRaises(JdubError) as caught:
            seed.require(self.lab.cfg, rt, lock, ["k3s"])
        self.assertIn(f"the k3s system images ({ARCHIVE})", str(caught.exception))
        self.assertNotIn(lock.image("k3s") + ",", str(caught.exception))

    def test_only_what_is_needed_is_required(self):
        """An image the cluster does not use does not stop it.

        Garage may be missing when the profile has no object store.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            Lock.read
            seed.require
            self.assertRaises
        """
        rt, lock = self.lab.runtime(), Lock.read(self.lab.cfg)
        rt.state["images"].remove(lock.image("garage"))
        seed.require(self.lab.cfg, rt, lock, ["k3s", "registry"])
        with self.assertRaises(JdubError):
            seed.require(self.lab.cfg, rt, lock, ["k3s", "garage"])


class LoadTests(unittest.TestCase):
    """Carrying a seed to a machine with no internet."""

    def setUp(self):
        """Build a seed in one lab, and make a second lab with an empty machine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            build - Build a seed in a lab and keep the lines shown.
            self.builder.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            Lock.read
        """
        self.builder = support.Lab()
        self.addCleanup(self.builder.close)
        self.folder, _, _ = build(self.builder, self.builder.runtime(seeded=False))
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.rt, self.lock, self.lines = self.lab.runtime(seeded=False), Lock.read(self.lab.cfg), []

    def load(self, source=None):
        """Load the seed into the second machine.

        Inputs:
            source: the folder, default the builder's.
        Returns:
            The folder the seed is in on the machine.
        Calls:
            seed.load
        """
        return seed.load(self.lab.cfg, self.rt, self.lock, source or self.folder, self.lines.append)

    def test_load_checks_then_loads(self):
        """Every file is checked first, then the images arrive.

        The system images and the manifest are kept where `jdub up` looks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.load - Load the seed into the second machine.
            self.assertEqual
            seed.seed_dir
            self.assertTrue
            self.rt.image_exists
            self.lock.refs - Give every image's run name.
            seed.airgap_path
            seed.status
        """
        here = self.load()
        self.assertEqual(here, seed.seed_dir(self.lab.cfg))
        self.assertEqual(self.lines[:2], ["checked images.tar", f"checked {ARCHIVE}"])
        self.assertTrue(all(self.rt.image_exists(ref) for ref in self.lock.refs().values()))
        self.assertTrue(seed.airgap_path(self.lab.cfg).is_file() and (here / "SEED.json").is_file())
        self.assertTrue(seed.status(self.lab.cfg, self.rt, self.lock)["ready"])

    def test_a_damaged_copy_loads_nothing(self):
        """One changed byte and nothing is loaded; the error says which file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            open
            self.assertRaises
            self.load - Load the seed into the second machine.
            self.assertIn
            self.assertFalse
            self.rt.image_exists
            self.lock.refs - Give every image's run name.
        """
        with open(self.folder / "images.tar", "ab") as damaged:
            damaged.write(b"x")
        with self.assertRaises(JdubError) as caught:
            self.load()
        self.assertIn("images.tar", str(caught.exception))
        self.assertIn("nothing was loaded", str(caught.exception))
        self.assertFalse(any(self.rt.image_exists(ref) for ref in self.lock.refs().values()))

    def test_a_missing_file_loads_nothing(self):
        """A seed folder that lost a file is a damaged copy too.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.load - Load the seed into the second machine.
            self.assertFalse
            self.rt.image_exists
            self.lock.refs - Give every image's run name.
        """
        (self.folder / ARCHIVE).unlink()
        with self.assertRaises(JdubError):
            self.load()
        self.assertFalse(any(self.rt.image_exists(ref) for ref in self.lock.refs().values()))

    def test_not_a_seed(self):
        """A folder without SEED.json is not one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.load - Load the seed into the second machine.
            self.assertIn
        """
        empty = self.lab.path / "empty"
        empty.mkdir()
        with self.assertRaises(JdubError) as caught:
            self.load(empty)
        self.assertIn("is not a seed", str(caught.exception))

    def test_a_seed_for_other_versions(self):
        """When the lock names images the seed does not hold, the error says which and why.

        The seed was built for other versions.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            self.load - Load the seed into the second machine.
            self.assertIn
        """
        self.lock.data["images"]["registry"]["tag"] = "9.9.9"
        with self.assertRaises(JdubError) as caught:
            self.load()
        self.assertIn("docker.io/library/registry:9.9.9", str(caught.exception))
        self.assertIn("other versions", str(caught.exception))

    def test_loading_from_the_machines_own_folder(self):
        """A seed that is already where it belongs is checked and loaded without copying a file onto itself.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.load - Load the seed into the second machine.
        """
        self.lab.cfg.values["JDUB_SEED_DIR"] = str(self.folder)
        self.assertEqual(self.load(), self.folder)


if __name__ == "__main__":
    unittest.main()
