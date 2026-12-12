"""The jobs image-hardening and image-unauthorized, and the labels that build-image gives the image: an image made on the spot, and a fake Docker."""
import json
import os
import re
import tarfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from tests import archives, support
from tests.test_ci_image import REF, SHA, Rig
from jdub import VERSION
from jdub.ci import hardening, image, jobs, layers

SECRET = "hunter2-hunter2-hunter2"
BASE = "registry.test/ubi:9"
HASH = "sha256:" + "c" * 64
LABELS = {"org.opencontainers.image.title": "jdub-toolbox", "org.opencontainers.image.version": VERSION, "org.opencontainers.image.revision": SHA,
          "org.opencontainers.image.created": "2026-12-11T10:00:00Z", "org.opencontainers.image.base.name": BASE, "org.opencontainers.image.base.digest": HASH}
SARIF = {"image-hardening": "image-hardening.sarif", "image-unauthorized": "image-unauthorized.sarif"}


class Base(unittest.TestCase):
    """Rigs that are removed when the test ends, and the images that the jobs read."""

    def rig(self, **more: Any) -> Rig:
        """Make a rig that is removed when the test ends.

        Inputs:
            more: what Rig takes.
        Returns:
            The rig.
        Calls:
            Rig - A bench with a fake Docker on its path and the world that Docker knows: the images it has and what its commands do.
            self.addCleanup
        """
        made = Rig(**more)
        self.addCleanup(made.close)
        return made

    def made(self, path: Path, entries: Optional[Sequence[archives.Entry]] = None, **inner: Any) -> Path:
        """Save an image that was made on the spot: the usual files and labels, and what the call changes.

        Inputs:
            path: where to write the archive.
            entries: the files of its one layer, or the usual good ones.
            inner: entries of the config part of its configuration (User, Env, Labels...), over the usual ones.
        Returns:
            The path.
        Calls:
            archives.config_with - Make a configuration with other settings in its config part.
            archives.save - Write an image as an archive.
            archives.layer - Make the bytes of one layer.
        """
        config = archives.config_with(**{"Labels": LABELS, **inner})
        return archives.save(path, [archives.layer(archives.GOOD if entries is None else entries)], config)

    def leave(self, rig: Rig, entries: Optional[Sequence[archives.Entry]] = None, **inner: Any) -> Path:
        """Leave the archive that the build job leaves.

        Inputs:
            rig: the rig.
            entries: the files of the image's one layer, or the usual good ones.
            inner: entries of the config part of its configuration, over the usual ones.
        Returns:
            The path of ci-out/image.tar.
        Calls:
            self.made - Save an image that was made on the spot: the usual files and labels, and what the call changes.
        """
        return self.made(rig.ctx.out / "image.tar", entries, **inner)

    def found(self, rig: Rig, job: str) -> List[Tuple[str, str, str]]:
        """Read the report of a job.

        Inputs:
            rig: the rig.
            job: image-hardening or image-unauthorized.
        Returns:
            Each finding of its SARIF file as (rule, severity, place), in the order of the file.
        Calls:
            json.loads - parses JSON text
        """
        document = json.loads((rig.ctx.out / SARIF[job]).read_text(encoding="utf-8"))
        return [(one["ruleId"], one["properties"]["severity"], one["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]) for one in document["runs"][0]["results"]]


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class CheckTests(Base):
    """The two jobs: they read the saved image, judge it by the settings and leave a report with places and never values."""

    def test_a_good_image_passes_both_jobs_from_the_archive_and_no_engine_is_asked(self):
        """A good image has no finding, the reports are empty, and the archive is read with no Docker at all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            image.image_unauthorized - Find the files that must not be in the image, by reading its layers.
            self.found - Read the report of a job.
            self.assertIn
        """
        rig = self.rig()
        self.leave(rig)
        self.assertEqual((image.image_hardening(rig.ctx), image.image_unauthorized(rig.ctx)), (0, 0), rig.lines)
        self.assertEqual((self.found(rig, "image-hardening"), self.found(rig, "image-unauthorized")), ([], []))
        self.assertEqual((rig.verbs(), rig.probes()), ([], 0), "the layers are read in Python")
        self.assertIn("image-hardening: 0 found, 0 of them fail the job", rig.lines)
        self.assertIn("image-unauthorized: 0 found, 0 of them fail the job", rig.lines)

    def test_a_bad_image_fails_the_jobs_and_the_reports_and_the_log_say_where_and_never_what(self):
        """A bad image fails both jobs, and the reports name the places and never a value.

        Root, a setuid file, a secret in the environment and a key in a home folder: the places are written, the value is not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found - Read the report of a job.
            self.assertIn
            image.image_unauthorized - Find the files that must not be in the image, by reading its layers.
            SARIF.values
            self.assertNotIn
        """
        rig = self.rig()
        entries = list(archives.GOOD) + [("usr/bin/su", "file", 0o4755, "x"), ("root", "dir", 0o700), ("root/.ssh", "dir", 0o700), ("root/.ssh/id_rsa", "file", 0o600, SECRET)]
        self.leave(rig, entries, User=None, Env=["PATH=/usr/bin", f"API_TOKEN={SECRET}"])
        self.assertEqual(image.image_hardening(rig.ctx), 1, rig.lines)
        self.assertEqual(self.found(rig, "image-hardening"), [("image-run-as-root", "high", "config/User"), ("image-secret-env", "high", "env/API_TOKEN"), ("image-setid-file", "medium", "usr/bin/su")])
        self.assertIn("image-hardening: 3 found, 2 of them fail the job", rig.lines)
        self.assertEqual(image.image_unauthorized(rig.ctx), 1, rig.lines)
        self.assertEqual(self.found(rig, "image-unauthorized"), [("unauthorized-path", "high", "root/.ssh")])
        for name in SARIF.values():
            self.assertNotIn(SECRET, (rig.ctx.out / name).read_text(encoding="utf-8"))
        self.assertNotIn(SECRET, "\n".join(rig.lines))

    def test_the_job_fails_on_the_severity_the_setting_names_and_on_the_worse(self):
        """A finding fails the job at the severity of IMAGE_RULES_FAIL and above.

        A finding of medium fails the job when IMAGE_RULES_FAIL is medium or low, and not when it is high or critical.

        The finding is in the report whatever the setting says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found - Read the report of a job.
        """
        entries = list(archives.GOOD) + [("usr/bin/su", "file", 0o4755, "x")]
        for level, code in (("critical", 0), ("high", 0), ("medium", 1), ("low", 1), ("info", 1)):
            rig = self.rig(IMAGE_RULES_FAIL=level)
            self.leave(rig, entries)
            self.assertEqual(image.image_hardening(rig.ctx), code, level)
            self.assertEqual(self.found(rig, "image-hardening"), [("image-setid-file", "medium", "usr/bin/su")], level)

    def test_a_rule_is_made_milder_or_switched_off_and_a_list_leaves_a_path_alone(self):
        """A rule can be milder or off, and a list leaves a path alone.

        A rule that is off is not checked, a severity is the one set, and an allowed or skipped path is not a finding.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found - Read the report of a job.
        """
        rig = self.rig(IMAGE_HARDENING_SETID_FILES="off", IMAGE_HARDENING_WORLD_WRITABLE_ALLOW="srv/", IMAGE_HARDENING_SKIP="opt/vendor/", IMAGE_HARDENING_LABELS="info")
        entries = list(archives.GOOD) + [("usr/bin/su", "file", 0o4755, "x"), ("srv", "dir", 0o755), ("srv/open", "dir", 0o777), ("opt/vendor", "dir", 0o755),
                                         ("opt/vendor/tool", "file", 0o666, "x")]
        self.leave(rig, entries, Labels={})
        self.assertEqual(image.image_hardening(rig.ctx), 0, rig.lines)
        names = ("created", "revision", "title", "version")
        self.assertEqual(self.found(rig, "image-hardening"), [("image-base-not-pinned", "medium", "label/org.opencontainers.image.base.digest")]
                         + [("image-label-missing", "info", f"label/org.opencontainers.image.{name}") for name in names])

    def test_the_patterns_the_size_and_the_skipped_places_of_image_unauthorized_come_from_the_settings(self):
        """The patterns, the size and the skipped folders of the settings decide what is found.

        A file that matches a pattern or is over the size is a finding of the severity set; a skipped folder is not looked at.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_unauthorized - Find the files that must not be in the image, by reading its layers.
            self.found - Read the report of a job.
            self.assertIn
        """
        rig = self.rig(IMAGE_UNAUTHORIZED_PATHS="*.pem", IMAGE_UNAUTHORIZED_SKIP="opt/vendor/", IMAGE_UNAUTHORIZED_MAX_FILE_MB="1", IMAGE_UNAUTHORIZED_SEVERITY="medium")
        entries = list(archives.GOOD) + [("etc/key.pem", "file", 0o600, "x"), ("opt/vendor", "dir", 0o755), ("opt/vendor/other.pem", "file", 0o600, "x"),
                                         ("opt/big.bin", "file", 0o644, b"0" * 1100000), ("opt/small.bin", "file", 0o644, b"0" * 1000)]
        self.leave(rig, entries)
        self.assertEqual(image.image_unauthorized(rig.ctx), 0, rig.lines)
        self.assertEqual(self.found(rig, "image-unauthorized"), [("unauthorized-path", "medium", "etc/key.pem"), ("unauthorized-size", "medium", "opt/big.bin")])
        self.assertIn("image-unauthorized: 2 found, 0 of them fail the job", rig.lines)

    def test_without_an_archive_the_engine_saves_the_image_and_the_copy_is_removed_afterwards(self):
        """The image is asked for, saved into the tools folder, read, and the folder is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.made - Save an image that was made on the spot: the usual files and labels, and what the call changes.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found
            Path - builds a filesystem path
            self.assertFalse
        """
        rig = self.rig(world={"images": [REF]})
        rig.say(saved_from=str(self.made(rig.lab.path / "made.tar", list(archives.GOOD) + [("usr/bin/su", "file", 0o4755, "x")])))
        self.assertEqual(image.image_hardening(rig.ctx), 0, rig.lines)
        self.assertEqual(self.found(rig, "image-hardening"), [("image-setid-file", "medium", "usr/bin/su")])
        calls = rig.asked("docker")
        self.assertEqual([call[0] for call in calls], ["image", "save"])
        target = Path(calls[1][calls[1].index("-o") + 1])
        self.assertEqual((target.name, target.parent.parent, calls[1][-1]), ("image.tar", rig.lab.path / "ci-home", REF))
        self.assertFalse(target.parent.exists())
        self.assertEqual(list((rig.lab.path / "ci-home").glob("image-*")), [])

    def test_an_image_named_by_the_environment_is_read_from_the_engine_and_never_from_the_archive(self):
        """CI_IMAGE in the environment names another image, so the archive of the build job is not read.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.made - Save an image that was made on the spot: the usual files and labels, and what the call changes.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found - Read the report of a job.
        """
        other = "other.test/app:1"
        rig = self.rig(CI_IMAGE=other, world={"images": [other]})
        self.leave(rig, list(archives.GOOD) + [("usr/bin/su", "file", 0o4755, "x")])
        rig.say(saved_from=str(self.made(rig.lab.path / "made.tar")))
        self.assertEqual(image.image_hardening(rig.ctx), 0, rig.lines)
        self.assertEqual(self.found(rig, "image-hardening"), [], "the archive is of the toolbox and is not read")
        self.assertEqual([(call[0], call[-1]) for call in rig.asked("docker")], [("image", other), ("save", other)])

    def test_no_archive_and_no_engine_did_not_run_and_an_engine_without_the_image_fails_the_job(self):
        """Without Docker the job did not run; with Docker and no image it failed.

        Without Docker the job did not run (127) and a report of an earlier run is gone; with Docker and no image it failed (1).

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.assertFalse
            self.assertIn
            image.image_unauthorized - Find the files that must not be in the image, by reading its layers.
        """
        rig = self.rig(docker=False)
        (rig.ctx.out / "image-hardening.sarif").write_text("stale", encoding="utf-8")
        self.assertEqual(image.image_hardening(rig.ctx), 127)
        self.assertFalse((rig.ctx.out / "image-hardening.sarif").exists())
        self.assertIn("ci: the jobs of the image need Docker, and there is no docker on this computer (Podman is not tried)", rig.lines)
        self.assertIn("ci: there is no ci-out/image.tar to read either (the job build-image leaves it): run that job first, or run this one where Docker has the image", rig.lines)
        engine = self.rig()
        self.assertEqual(image.image_unauthorized(engine.ctx), 1)
        self.assertIn(f"ci: the engine has no image {REF} and ci-out/image.tar does not hold it: the job build-image makes it (./ci/run.sh job build-image --image)", engine.lines)

    def test_an_image_that_cannot_be_saved_or_read_fails_the_job_and_says_why(self):
        """An image that cannot be saved or read fails the job with a line that says why.

        A save that fails, a file that is not an archive and an archive that is not an image each fail the job with a line of their own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.assertIn
            image.image_unauthorized - Find the files that must not be in the image, by reading its layers.
            self.assertTrue
            tarfile.open - opens a tar archive
            archives.add - Put a file in an archive.
            self.assertFalse
        """
        failing = self.rig(world={"images": [REF], "save_fails": True})
        self.assertEqual(image.image_hardening(failing.ctx), 1)
        self.assertIn(f"ci: the image {REF} could not be saved to be read", failing.lines)
        self.assertEqual(list((failing.lab.path / "ci-home").glob("image-*")), [])
        junk = self.rig()
        junk.archive(100)
        self.assertEqual(image.image_unauthorized(junk.ctx), 1)
        self.assertTrue(any("cannot be read as an image" in line for line in junk.lines), junk.lines)
        plain = self.rig()
        with tarfile.open(plain.ctx.out / "image.tar", "w") as tar:
            archives.add(tar, "hello.txt", b"hello")
        self.assertEqual(image.image_hardening(plain.ctx), 1)
        self.assertIn("ci: this is not an image archive (it has neither manifest.json nor index.json): save the image with docker save", plain.lines)
        self.assertFalse((plain.ctx.out / "image-hardening.sarif").exists())

    def test_a_setting_that_makes_no_sense_fails_the_job_before_anything_is_read_and_names_it(self):
        """A setting that makes no sense fails the job before anything is read.

        A severity that does not exist, a size that is no number, or no rule on at all fails the job with one line, and no report is left.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        every = {f"IMAGE_HARDENING_{name}": "off" for name in ("RUN_AS_ROOT", "SETID_FILES", "WORLD_WRITABLE", "SECRETS", "BASE_PINNED", "LABELS", "HEALTHCHECK", "PRIVILEGED_PORTS")}
        cases = [(image.image_hardening, "image-hardening", {"IMAGE_HARDENING_RUN_AS_ROOT": "severe"}, "ci: IMAGE_HARDENING_RUN_AS_ROOT must be one of info, low, medium, high, critical or off (it says 'severe')"),
                 (image.image_hardening, "image-hardening", {"IMAGE_RULES_FAIL": "loud"}, "ci: IMAGE_RULES_FAIL must be one of info, low, medium, high, critical or off (it says 'loud')"),
                 (image.image_hardening, "image-hardening", every, "ci: every rule of image-hardening is off (the IMAGE_HARDENING_ settings of vars/ci.env): nothing is checked"),
                 (image.image_unauthorized, "image-unauthorized", {"IMAGE_UNAUTHORIZED_MAX_FILE_MB": "big"}, "ci: IMAGE_UNAUTHORIZED_MAX_FILE_MB must be a number of megabytes (it says 'big')"),
                 (image.image_unauthorized, "image-unauthorized", {"IMAGE_UNAUTHORIZED_SEVERITY": "bad"}, "ci: IMAGE_UNAUTHORIZED_SEVERITY must be one of info, low, medium, high, critical or off (it says 'bad')"),
                 (image.image_unauthorized, "image-unauthorized", {"IMAGE_UNAUTHORIZED_SEVERITY": "off"},
                  "ci: no rule of image-unauthorized is on (IMAGE_UNAUTHORIZED_SEVERITY, _PATHS and _MAX_FILE_MB of vars/ci.env): nothing is checked")]
        for job, name, env, said in cases:
            rig = self.rig(**env)
            self.leave(rig)
            (rig.ctx.out / SARIF[name]).write_text("stale", encoding="utf-8")
            self.assertEqual(job(rig.ctx), 1, said)
            self.assertIn(said, rig.lines)
            self.assertFalse((rig.ctx.out / SARIF[name]).exists(), said)
            self.assertEqual((rig.verbs(), rig.probes()), ([], 0), said)

    def test_the_log_lists_the_worst_first_and_cuts_a_long_list_but_the_report_has_every_finding(self):
        """Forty findings are in the log and the rest is counted; the SARIF file holds all of them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.leave - Leave the archive that the build job leaves.
            self.assertEqual
            image.image_hardening - Check the image against the hardening rules: not root, no setuid or world-writable files, no secrets, labels.
            self.found - Read the report of a job.
            self.assertIn
        """
        rig = self.rig()
        self.leave(rig, list(archives.GOOD) + [(f"srv/open{n:02}", "file", 0o666, "x") for n in range(45)])
        self.assertEqual(image.image_hardening(rig.ctx), 0, rig.lines)
        self.assertEqual(len(self.found(rig, "image-hardening")), 45)
        self.assertIn("  ... and 5 more (all of them are in the report)", rig.lines)
        self.assertIn("image-hardening: 45 found, 0 of them fail the job", rig.lines)


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class LabelTests(Base):
    """The labels that build-image gives the image, and that the rules of image-hardening read."""

    def labels(self, rig: Rig) -> Dict[str, str]:
        """Read the labels that the build was asked to put on the image.

        Inputs:
            rig: the rig.
        Returns:
            The labels of the --label options of docker build, by name.
        Calls:
            None.
        """
        build = next(call for call in rig.asked("docker") if call[0] == "build")
        return dict(word.partition("=")[::2] for at, word in enumerate(build) if at and build[at - 1] == "--label")

    def test_the_image_says_which_base_it_is_built_from_and_the_digest_the_engine_pulled(self):
        """The base is pulled, and its name and digest become labels beside the version and the date.

        The base is pulled, its digest is read from the engine, and both become labels with the version, the revision and the date.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            json.loads - parses JSON text
            self.labels - Read the labels that the build was asked to put on the image.
        """
        rig = self.rig(CI_IMAGE_BASE=BASE, world={"digests": {BASE: HASH}})
        rig.fake("git", stdout=SHA + "\n")
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        self.assertEqual([call[0] for call in rig.asked("docker")], ["pull", "image", "build", "image", "save", "run"])
        record = json.loads((rig.ctx.out / "image.json").read_text(encoding="utf-8"))
        self.assertEqual(self.labels(rig), {"org.opencontainers.image.version": VERSION, "org.opencontainers.image.revision": SHA, "org.opencontainers.image.created": record["created"],
                                            "org.opencontainers.image.base.name": BASE, "org.opencontainers.image.base.digest": HASH})

    def test_a_base_that_names_its_digest_needs_no_pull_and_the_label_is_that_digest(self):
        """With name@sha256:DIGEST in CI_IMAGE_BASE the engine is not asked about the base at all.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.labels - Read the labels that the build was asked to put on the image.
        """
        pinned = f"{BASE}@{HASH}"
        rig = self.rig(CI_IMAGE_BASE=pinned)
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        self.assertEqual(rig.verbs(), ["build", "image", "save", "run"])
        labels = self.labels(rig)
        self.assertEqual((labels["org.opencontainers.image.base.name"], labels["org.opencontainers.image.base.digest"]), (pinned, HASH))

    def test_a_base_whose_digest_is_not_known_gets_its_name_only_and_the_build_goes_on(self):
        """A base with no known digest gets its name only, and the build goes on.

        An engine that cannot pull the base, or has no digest for it, leaves the digest label out and does not fail the build.

        The rule of image-hardening that asks for the digest then says so in the report.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.labels - Read the labels that the build was asked to put on the image.
            self.assertNotIn
        """
        failing = self.rig(CI_IMAGE_BASE=BASE, world={"pull_fails": True})
        self.assertEqual(image.build_image(failing.ctx), 0, failing.lines)
        self.assertEqual(failing.verbs(), ["pull", "build", "image", "save", "run"])
        self.assertEqual(self.labels(failing)["org.opencontainers.image.base.name"], BASE)
        self.assertNotIn("org.opencontainers.image.base.digest", self.labels(failing))
        unknown = self.rig(CI_IMAGE_BASE=BASE)
        self.assertEqual(image.build_image(unknown.ctx), 0, unknown.lines)
        self.assertEqual(unknown.verbs(), ["pull", "image", "build", "image", "save", "run"])
        self.assertNotIn("org.opencontainers.image.base.digest", self.labels(unknown))

    def test_what_the_build_and_the_recipe_label_is_what_the_hardening_rules_ask_for(self):
        """The labels of the build and the recipe are the ones the hardening rules ask for.

        The labels of the build and of the recipe together leave no label missing and no base unpinned for the settings of the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            jobs.load_conf - Read the settings of the pipeline from vars/ci.env.
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.labels - Read the labels that the build was asked to put on the image.
            re.findall - lists every pattern match
            hardening.from_settings - Make the rules from the settings.
            hardening.check - Look at an image for everything the rules do not allow.
            layers.Image
            archives.config_with - Make a configuration with other settings in its config part.
        """
        base = jobs.load_conf(support.repo_settings(), {})["CI_IMAGE_BASE"]
        rig = self.rig(world={"digests": {base: HASH}})
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        labels = self.labels(rig)
        recipe = (support.REPO / "image" / "Containerfile").read_text(encoding="utf-8")
        labels.update({name: "set" for name in re.findall(r'(org\.opencontainers\.image\.[a-z.]+)="', recipe)})
        rules = hardening.from_settings(rig.ctx.conf)
        said = [one.rule for one in hardening.check(layers.Image(archives.config_with(Labels=labels), {}, ""), rules) if one.rule in ("image-label-missing", "image-base-not-pinned")]
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
