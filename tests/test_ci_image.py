"""JDUB's own image: the job that builds it, the jobs that scan it and the script that puts its programs there, with fake programs in place of the real ones."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

from tests import support
from tests.test_ci_jobs import Bench
from jdub import VERSION, yamlish
from jdub.ci import image, jobs, neuvector, run, table

DOCKER = '''#!@PYTHON@
import json, shutil, sys
path = "@WORLD@"
world = json.load(open(path))
argv = sys.argv[1:]
open("@CALLS@", "a").write(json.dumps(argv) + chr(10))
images = set(world["images"])
cmd = argv[0]


def save():
    world["images"] = sorted(images)
    json.dump(world, open(path, "w"))


if cmd == "info":
    if world.get("info_fails"):
        sys.stderr.write("Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?" + chr(10))
        sys.exit(1)
    print("27.3.1")
elif cmd == "pull":
    if world.get("pull_fails"):
        sys.stderr.write("Error response from daemon: pull access denied for " + argv[-1] + chr(10))
        sys.exit(1)
    images.add(argv[-1])
    print(argv[-1])
elif cmd == "image" and "{{index .RepoDigests 0}}" in argv:
    digest = world.get("digests", {}).get(argv[-1])
    if argv[-1] not in images or not digest:
        sys.stderr.write("template: :1:2: executing at <index .RepoDigests 0>: error calling index: index out of range: 0" + chr(10))
        sys.exit(1)
    print(argv[-1].partition(":")[0] + "@" + digest)
elif cmd == "image":
    if argv[-1] not in images:
        sys.stderr.write("Error: No such image: " + argv[-1] + chr(10))
        sys.exit(1)
    print("sha256:" + "ab" * 32)
elif cmd == "build":
    if world.get("build_fails"):
        sys.stderr.write("ERROR: failed to solve: process did not complete successfully" + chr(10))
        sys.exit(1)
    images.add(argv[argv.index("-t") + 1])
    print("#5 DONE 1.2s")
elif cmd == "save":
    if world.get("save_fails"):
        sys.exit(1)
    if world.get("saved_from"):
        shutil.copyfile(world["saved_from"], argv[argv.index("-o") + 1])
    else:
        open(argv[argv.index("-o") + 1], "wb").write(b"the image as a tar")
elif cmd == "load":
    for ref in world.get("loads", []):
        images.add(ref)
        print("Loaded image: " + ref)
elif cmd == "run" and "--entrypoint" in argv:
    mounts = {}
    for i, word in enumerate(argv):
        if word == "-v":
            host, _, rest = argv[i + 1].partition(":")
            mounts[rest.split(":")[0]] = host
    shutil.copyfile(mounts["/cfg/gitleaks.toml"], "@SEEN@")
    if world.get("secrets_report") is not None:
        open(mounts["/out"] + "/image-secrets.json", "w").write(world["secrets_report"])
    sys.exit(world.get("secrets_code", 0))
elif cmd == "run":
    print(world.get("says", "jdub 0.1.0"))
    sys.exit(world.get("runs", 0))
save()
'''
SHA = "0123456789abcdef0123456789abcdef01234567"
REF = "jdub-toolbox:ci"
JOBS = ["build-image", "grype", "sbom", "image-secrets", "neuvector-scan", "image-hardening", "image-unauthorized"]


class Rig(Bench):
    """A bench with a fake Docker on its path and the world that Docker knows: the images it has and what its commands do."""

    def __init__(self, docker: bool = True, world: Optional[Dict[str, Any]] = None, files: Optional[Dict[str, str]] = None, **env: str) -> None:
        """Make the bench with the recipe of the image in it, and the fake Docker.

        Inputs:
            docker: whether the fake Docker is on the path.
            world: what the fake Docker knows besides its images (info_fails, build_fails, pull_fails, save_fails, saved_from, digests, loads, says, runs, secrets_code, secrets_report).
            files: more files of the repository.
            env: the environment of the jobs.
        Returns:
            Nothing.
        Calls:
            self.world.write_text
            json.dumps - writes JSON text
            self.calls.mkdir
            DOCKER.replace
        """
        super().__init__({"image/Containerfile": "FROM scratch\n", **(files or {})}, **env)
        self.world = self.lab.path / "world.json"
        self.seen = self.lab.path / "seen.toml"
        self.world.write_text(json.dumps({"images": [], **(world or {})}), encoding="utf-8")
        self.calls.mkdir(exist_ok=True)
        if docker:
            script = DOCKER.replace("@PYTHON@", sys.executable).replace("@WORLD@", str(self.world)).replace("@CALLS@", str(self.calls / "docker")).replace("@SEEN@", str(self.seen))
            (self.bin / "docker").write_text(script, encoding="utf-8")
            (self.bin / "docker").chmod(0o755)

    def say(self, **more: Any) -> None:
        """Change what the fake Docker knows.

        Inputs:
            more: the entries of the world to set.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            self.world.read_text
            self.world.write_text
            json.dumps - writes JSON text
        """
        known = json.loads(self.world.read_text(encoding="utf-8"))
        known.update(more)
        self.world.write_text(json.dumps(known), encoding="utf-8")

    def asked(self, name: str) -> List[List[str]]:
        """List the starts of a fake program, without the question that each job asks the engine first.

        Inputs:
            name: the program.
        Returns:
            Its starts, each with its arguments; for Docker, without the starts of its info command (probes counts those).
        Calls:
            None.
        """
        return [call for call in super().asked(name) if not (name == "docker" and call[:1] == ["info"])]

    def probes(self) -> int:
        """Count the times that a job asked the engine whether it answers.

        Inputs:
            None.
        Returns:
            The number of starts of docker info.
        Calls:
            None.
        """
        return sum(1 for call in super().asked("docker") if call[:1] == ["info"])

    def verbs(self) -> List[str]:
        """List what the fake Docker was asked to do, one word for each time.

        Inputs:
            None.
        Returns:
            The first word of each of its starts.
        Calls:
            self.asked - List the starts of a fake program, without the question that each job asks the engine first.
        """
        return [call[0] for call in self.asked("docker")]

    def archive(self, size: int = 1) -> Path:
        """Leave the archive that the build job leaves.

        Inputs:
            size: how many bytes it holds.
        Returns:
            Its path.
        Calls:
            None.
        """
        path = self.ctx.out / "image.tar"
        path.write_bytes(b"x" * size)
        return path


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class BuildTests(unittest.TestCase):
    """The job build-image: the engine builds the image from the recipe, the image is started once, and it is saved for the jobs that scan it."""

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

    def test_the_image_is_built_from_the_recipe_started_once_and_saved_for_the_jobs_that_scan_it(self):
        """The image is built with the settings, checked, saved and started, and its record says what it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertIn
            json.loads - parses JSON text
            self.assertRegex
        """
        rig = self.rig()
        rig.fake("git", stdout=SHA + "\n")
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        calls = rig.asked("docker")
        base = rig.ctx.conf["CI_IMAGE_BASE"]
        self.assertEqual([call[0] for call in calls], ["pull", "image", "build", "image", "save", "run"])
        self.assertEqual(calls[:2], [["pull", "--quiet", base], ["image", "inspect", "--format", "{{index .RepoDigests 0}}", base]])
        build = calls[2]
        self.assertEqual(build[1:7], ["--pull", "--progress=plain", "-f", "image/Containerfile", "-t", REF])
        pairs = [(build[i], build[i + 1]) for i in range(len(build) - 1)]
        self.assertIn(("--build-arg", "BASE=" + rig.ctx.conf["CI_IMAGE_BASE"]), pairs)
        self.assertIn(("--build-arg", "DOCKER_CLI=" + rig.ctx.conf["CI_IMAGE_DOCKER_CLI"]), pairs)
        self.assertIn(("--label", "org.opencontainers.image.revision=" + SHA), pairs)
        self.assertIn(("--label", "org.opencontainers.image.version=" + VERSION), pairs)
        self.assertEqual(build[-1], ".")
        self.assertEqual(calls[4], ["save", "-o", str(rig.ctx.out / "image.tar"), REF])
        self.assertEqual(calls[5], ["run", "--rm", REF, "--version"])
        record = json.loads((rig.ctx.out / "image.json").read_text(encoding="utf-8"))
        self.assertEqual({key: record[key] for key in ("image", "id", "revision", "version", "archive", "base")},
                         {"image": REF, "id": "sha256:" + "ab" * 32, "revision": SHA, "version": VERSION, "archive": "image.tar", "base": rig.ctx.conf["CI_IMAGE_BASE"]})
        self.assertRegex(record["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual((rig.ctx.out / "image.tar").read_bytes(), b"the image as a tar")
        self.assertIn(f"image: {REF} is sha256:{'ab' * 32}, made from commit {SHA}; saved as ci-out/image.tar", rig.lines)

    def test_a_build_that_fails_fails_the_job_and_takes_away_what_an_earlier_run_left(self):
        """A build that fails leaves no record and no archive, and says where its log is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertFalse
            self.assertIn
        """
        rig = self.rig(world={"build_fails": True})
        (rig.ctx.out / "image.json").write_text("{}", encoding="utf-8")
        rig.archive()
        self.assertEqual(image.build_image(rig.ctx), 1)
        self.assertFalse((rig.ctx.out / "image.json").exists())
        self.assertFalse((rig.ctx.out / "image.tar").exists())
        self.assertIn(f"ci: the image {REF} was not built (the recipe is image/Containerfile; the log of the build is above)", rig.lines)
        self.assertIn("ERROR: failed to solve: process did not complete successfully", rig.lines)
        self.assertEqual(rig.verbs(), ["pull", "image", "build"])

    def test_the_archive_is_left_out_when_the_setting_says_so_and_a_save_that_fails_fails_the_job(self):
        """CI_IMAGE_ARCHIVE=false saves nothing, and an archive that cannot be written fails the job.

        The record says there is no archive.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertNotIn
            json.loads - parses JSON text
            self.assertFalse
            self.assertIn
        """
        rig = self.rig(CI_IMAGE_ARCHIVE="false")
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        self.assertNotIn("save", rig.verbs())
        self.assertEqual(json.loads((rig.ctx.out / "image.json").read_text(encoding="utf-8"))["archive"], "")
        self.assertFalse((rig.ctx.out / "image.tar").exists())
        self.assertIn(f"image: {REF} is sha256:{'ab' * 32}, made from commit unknown", rig.lines)
        failing = self.rig(world={"save_fails": True})
        self.assertEqual(image.build_image(failing.ctx), 1)
        self.assertIn(f"ci: the image {REF} could not be saved as ci-out/image.tar", failing.lines)
        self.assertFalse((failing.ctx.out / "image.json").exists())

    def test_an_image_that_does_not_answer_fails_the_job_and_stays_for_the_scans(self):
        """An image whose jdub --version does not answer fails the job, and its files stay for the scans.

        A silent image, a failing one and one that says something else do not answer.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertTrue
            self.assertIn
        """
        rig = self.rig(world={"says": "", "runs": 3})
        self.assertEqual(image.build_image(rig.ctx), 1)
        self.assertTrue((rig.ctx.out / "image.json").is_file())
        self.assertTrue((rig.ctx.out / "image.tar").is_file())
        self.assertIn(f"ci: the image {REF} was built, and jdub --version in it did not answer (status 3): its first run is above", rig.lines)
        rig.say(says="Python 3.12.1", runs=0)
        self.assertEqual(image.build_image(rig.ctx), 1)
        rig.say(says="jdub 0.1.0", runs=0)
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)

    def test_a_missing_recipe_or_a_missing_docker_stops_the_job_and_says_what_to_do(self):
        """Without docker the job did not run (127); without the recipe it failed (1) and nothing was built.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertIn
        """
        rig = self.rig(docker=False)
        self.assertEqual(image.build_image(rig.ctx), 127)
        self.assertIn("ci: the jobs of the image need Docker, and there is no docker on this computer (Podman is not tried)", rig.lines)
        rig = self.rig()
        (rig.lab.root / "image" / "Containerfile").unlink()
        self.assertEqual(image.build_image(rig.ctx), 1)
        self.assertIn("ci: image/Containerfile is missing: it is the recipe of the image (CI_IMAGE_FILE in vars/ci.env)", rig.lines)
        self.assertEqual(rig.verbs(), [])

    def test_the_settings_name_the_image_the_recipe_and_the_bases_and_an_empty_base_leaves_the_recipes_own(self):
        """The settings name the image, the recipe and the bases, and an empty base leaves the recipe's own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.build_image - Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.
            self.assertIn
            json.loads - parses JSON text
            self.assertNotIn
        """
        rig = self.rig(CI_IMAGE="registry.test/jdub:7", CI_IMAGE_FILE="other/Recipe", CI_IMAGE_BASE="base.test/os:1", CI_IMAGE_DOCKER_CLI="cli.test/docker:1",
                       world={"images": []}, files={"other/Recipe": "FROM scratch\n"})
        self.assertEqual(image.build_image(rig.ctx), 0, rig.lines)
        build = next(call for call in rig.asked("docker") if call[0] == "build")
        self.assertEqual(build[3:7], ["-f", "other/Recipe", "-t", "registry.test/jdub:7"])
        for pair in (("--build-arg", "BASE=base.test/os:1"), ("--build-arg", "DOCKER_CLI=cli.test/docker:1")):
            self.assertIn(pair, [(build[i], build[i + 1]) for i in range(len(build) - 1)])
        self.assertEqual(json.loads((rig.ctx.out / "image.json").read_text(encoding="utf-8"))["image"], "registry.test/jdub:7")
        bare = self.rig(CI_IMAGE_BASE="", CI_IMAGE_DOCKER_CLI="")
        self.assertEqual(image.build_image(bare.ctx), 0, bare.lines)
        self.assertEqual(bare.verbs(), ["build", "image", "save", "run"], "no base: nothing to pull and no label of it")
        self.assertNotIn("--build-arg", bare.asked("docker")[0])


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class ScanTests(unittest.TestCase):
    """The jobs that scan the image: Grype, Syft, Gitleaks in a container of the image, and NeuVector's scanner."""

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

    def test_grype_and_syft_read_the_archive_of_the_build_job_and_need_no_engine(self):
        """With the archive in ci-out the scanners read it and docker is not even asked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.grype - Look for known vulnerabilities in the image with Grype.
            json.loads - parses JSON text
            image.sbom - Write the bill of materials of the image, in the three formats Syft knows.
            self.assertTrue
        """
        rig = self.rig(docker=False)
        archive = rig.archive()
        rig.fake("grype", stdout='{"matches": []}')
        self.assertEqual(image.grype(rig.ctx), 0, rig.lines)
        self.assertEqual(rig.asked("grype"), [[f"docker-archive:{archive}", "-o", "json"]])
        self.assertEqual(json.loads((rig.ctx.out / "grype.json").read_text(encoding="utf-8")), {"matches": []})
        rig.fake("syft", equals=[("cyclonedx-json", "{}"), ("spdx-json", "{}"), ("syft-json", "{}")])
        self.assertEqual(image.sbom(rig.ctx), 0, rig.lines)
        argv = rig.asked("syft")[0]
        self.assertEqual(argv[:2], [f"docker-archive:{archive}", "-q"])
        self.assertEqual(argv[2::2], ["-o", "-o", "-o"])
        self.assertEqual([word.split("=")[0] for word in argv[3::2]], ["cyclonedx-json", "spdx-json", "syft-json"])
        for name in ("sbom.cdx.json", "sbom.spdx.json", "sbom.syft.json"):
            self.assertTrue((rig.ctx.out / name).is_file(), name)

    def test_without_an_archive_the_scanners_ask_the_engine_and_say_when_it_has_no_image(self):
        """Without an archive the scanners read docker:IMAGE, and an engine without the image fails the job.

        The engine is asked first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.grype - Look for known vulnerabilities in the image with Grype.
            self.assertFalse
            self.assertIn
            image.sbom - Write the bill of materials of the image, in the three formats Syft knows.
        """
        rig = self.rig(world={"images": [REF]})
        rig.fake("grype", stdout="{}")
        rig.fake("syft")
        self.assertEqual(image.grype(rig.ctx), 0, rig.lines)
        self.assertEqual(rig.asked("grype"), [[f"docker:{REF}", "-o", "json"]])
        self.assertEqual(rig.asked("docker"), [["image", "inspect", "--format", "{{.Id}}", REF]])
        rig.say(images=[])
        (rig.ctx.out / "grype.json").write_text("stale", encoding="utf-8")
        self.assertEqual(image.grype(rig.ctx), 1)
        self.assertFalse((rig.ctx.out / "grype.json").exists())
        self.assertIn(f"ci: the engine has no image {REF} and ci-out/image.tar does not hold it: the job build-image makes it (./ci/run.sh job build-image --image)", rig.lines)
        self.assertEqual(image.sbom(rig.ctx), 1)
        self.assertEqual(len(rig.asked("syft")), 0)

    def test_an_engine_that_does_not_answer_ends_the_jobs_that_need_it_as_did_not_run(self):
        """An engine that is installed and does not answer ends each job that needs it as did not run (127).

        Each job asks once and starts nothing else. The jobs that read the archive need no engine and still run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            self.assertIn
            image.grype
            image.sbom
        """
        rig = self.rig(world={"info_fails": True})
        for name in ("grype", "syft", "gitleaks"):
            rig.fake(name)
        said = "ci: Docker is installed and does not answer: is its engine running, and may this user use it?"
        for function in (image.build_image, image.grype, image.sbom, image.image_secrets, image.neuvector_scan, image.image_hardening, image.image_unauthorized):
            rig.lines.clear()
            self.assertEqual(function(rig.ctx), 127, function.__name__)
            self.assertIn(said, rig.lines, function.__name__)
        self.assertEqual((rig.verbs(), rig.probes()), ([], 7), "one question for each job, and no other command")
        rig.archive()
        rig.lines.clear()
        self.assertEqual((image.grype(rig.ctx), image.sbom(rig.ctx)), (0, 0), rig.lines)
        self.assertEqual(rig.probes(), 7, "an archive is read without asking the engine")

    def test_an_empty_archive_is_no_archive_and_an_image_named_by_the_environment_is_never_the_archive(self):
        """An empty archive is no archive, and an image named by the environment is never the archive.

        The second holds for one run that names another image.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.grype - Look for known vulnerabilities in the image with Grype.
            image.reference - Name the image the jobs work on.
            self.assertNotIn
            self.assertIn
        """
        rig = self.rig(world={"images": [REF]})
        rig.archive(0)
        rig.fake("grype", stdout="{}")
        self.assertEqual(image.grype(rig.ctx), 0, rig.lines)
        self.assertEqual(rig.asked("grype")[0][0], f"docker:{REF}")
        self.assertEqual(image.reference(rig.ctx), (REF, False))
        named = self.rig(world={"images": ["other:1"]}, CI_IMAGE="other:1")
        named.archive()
        named.fake("grype", stdout="{}")
        self.assertEqual(image.reference(named.ctx), ("other:1", True))
        self.assertEqual(image.grype(named.ctx), 0, named.lines)
        self.assertEqual(named.asked("grype"), [["docker:other:1", "-o", "json"]])
        named.say(images=[])
        self.assertEqual(image.grype(named.ctx), 1)
        self.assertNotIn("load", named.verbs())
        self.assertIn("ci: the engine has no image other:1: the job build-image makes it (./ci/run.sh job build-image --image)", named.lines)

    def test_grype_tells_a_missing_database_from_a_failure_and_a_missing_program_from_both(self):
        """Grype without its program or its database did not run (127); a failure is 1 and leaves no report.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.grype - Look for known vulnerabilities in the image with Grype.
            self.assertIn
            image.sbom - Write the bill of materials of the image, in the three formats Syft knows.
            self.assertFalse
        """
        rig = self.rig(docker=False)
        rig.archive()
        self.assertEqual(image.grype(rig.ctx), 127)
        self.assertIn("ci: 'grype' is not installed (./ci/run.sh tools grype installs it)", rig.lines)
        self.assertEqual(image.sbom(rig.ctx), 127)
        self.assertIn("ci: 'syft' is not installed (./ci/run.sh tools syft installs it)", rig.lines)
        rig.fake("grype", code=1, stderr="ERROR failed to load vulnerability db: database does not exist\n")
        self.assertEqual(image.grype(rig.ctx), 127)
        self.assertFalse((rig.ctx.out / "grype.json").exists())
        rig.fake("grype", code=1, stderr="something else\n")
        self.assertEqual(image.grype(rig.ctx), 1)
        self.assertFalse((rig.ctx.out / "grype.json").exists())

    def test_an_engine_that_lacks_the_image_loads_it_from_the_archive_before_the_scan(self):
        """An engine without the image loads it from the archive before NeuVector's scan.

        The scan is of that one image.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            mock.patch.object
            self.assertEqual
            image.neuvector_scan - Scan the image with NeuVector's scanner, as the jobs of the images that JDUB uses do.
        """
        rig = self.rig(world={"loads": [REF]})
        archive = rig.archive()
        with mock.patch.object(neuvector, "scan_images", return_value=0) as scan:
            self.assertEqual(image.neuvector_scan(rig.ctx), 0, rig.lines)
        scan.assert_called_once_with(rig.ctx, [REF])
        self.assertEqual(rig.verbs(), ["image", "load", "image"])
        self.assertEqual(rig.asked("docker")[1], ["load", "-i", str(archive)])

    def test_neuvector_scan_clears_the_reports_of_an_earlier_run_and_passes_the_result_of_the_scan_on(self):
        """The scan's result is the job's; an image that is not there fails it; without Docker it did not run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            neuvector.safe - Make a file name from an image's name.
            mock.patch.object
            self.assertEqual
            image.neuvector_scan - Scan the image with NeuVector's scanner, as the jobs of the images that JDUB uses do.
            self.assertFalse
            self.assertIn
        """
        rig = self.rig(world={"images": [REF]})
        (rig.ctx.out / "neuvector").mkdir()
        old = [rig.ctx.out / "neuvector.json", rig.ctx.out / "neuvector" / (neuvector.safe(REF) + ".json")]
        for path in old:
            path.write_text("{}", encoding="utf-8")
        for code in (0, 1, 127):
            with mock.patch.object(neuvector, "scan_images", return_value=code) as scan:
                self.assertEqual(image.neuvector_scan(rig.ctx), code)
            scan.assert_called_once_with(rig.ctx, [REF])
        self.assertFalse(any(path.exists() for path in old))
        rig.say(images=[])
        with mock.patch.object(neuvector, "scan_images", return_value=0) as scan:
            self.assertEqual(image.neuvector_scan(rig.ctx), 1)
        scan.assert_not_called()
        self.assertIn(f"ci: the engine has no image {REF} and ci-out/image.tar does not hold it: the job build-image makes it (./ci/run.sh job build-image --image)", rig.lines)
        bare = self.rig(docker=False)
        self.assertEqual(image.neuvector_scan(bare.ctx), 127)

    def test_secrets_are_searched_with_the_program_of_jdub_inside_a_container_of_the_image(self):
        """Gitleaks is shown to the container read-only, and the container has no network.

        The folders that are not read are the ones of the settings and the engine's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.image_secrets - Look for keys and tokens in the files of the image with Gitleaks, run in a container of the image.
            self.assertIn
            os.getuid
            os.getgid
            self.assertTrue
            Path - builds a filesystem path
        """
        rig = self.rig(world={"images": [REF], "secrets_report": "[]"}, IMAGE_SECRETS_SKIP="/usr/share/doc /opt/old/")
        rig.fake("gitleaks")
        self.assertEqual(image.image_secrets(rig.ctx), 0, rig.lines)
        call = next(one for one in rig.asked("docker") if one[0] == "run")
        pairs = [(call[i], call[i + 1]) for i in range(len(call) - 1)]
        self.assertEqual(call[:2], ["run", "--rm"])
        self.assertIn(("--network", "none"), pairs)
        self.assertIn(("--user", f"{os.getuid()}:{os.getgid()}"), pairs)
        self.assertIn(("-e", "HOME=/tmp"), pairs)
        self.assertIn(("--entrypoint", "/cfg/gitleaks"), pairs)
        mounts = [second for first, second in pairs if first == "-v"]
        self.assertEqual(len(mounts), 3)
        self.assertTrue(any(mount.endswith(":/cfg/gitleaks.toml:ro") for mount in mounts), mounts)
        self.assertIn(f"{(rig.bin / 'gitleaks').resolve()}:/cfg/gitleaks:ro", mounts)
        self.assertTrue(any(mount.endswith("/out:/out") for mount in mounts), mounts)
        self.assertEqual(call[call.index(REF):], [REF, "dir", "--config", "/cfg/gitleaks.toml", "--redact", "--no-banner", "--max-target-megabytes", "10", "--exit-code", "2",
                                                  "--report-format", "json", "--report-path", "/out/image-secrets.json", "/"])
        config = rig.seen.read_text(encoding="utf-8")
        self.assertIn("[extend]\nuseDefault = true\n", config)
        for folder in ("proc", "sys", "dev", "cfg", "out", "usr/share/doc", "opt/old"):
            self.assertIn(f"'''^/{folder}(/|$)'''", config, folder)
        self.assertEqual((rig.ctx.out / "image-secrets.json").read_text(encoding="utf-8"), "[]")
        self.assertEqual(list(Path(rig.ctx.env["CI_HOME"]).glob("image-secrets-*")), [])

    def test_a_secret_found_fails_the_job_and_keeps_the_report_and_a_search_that_did_not_finish_keeps_none(self):
        """A secret found fails the job and keeps the report; a search that did not finish keeps none.

        Exit code 2 of Gitleaks is a finding; any other code, or no report, is a search that did not finish.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.image_secrets - Look for keys and tokens in the files of the image with Gitleaks, run in a container of the image.
            json.loads - parses JSON text
            self.assertFalse
            self.assertIn
            Path - builds a filesystem path
        """
        rig = self.rig(world={"images": [REF], "secrets_code": 2, "secrets_report": '[{"RuleID": "aws-access-token", "File": "/etc/x"}]'})
        rig.fake("gitleaks")
        self.assertEqual(image.image_secrets(rig.ctx), 1)
        self.assertEqual(json.loads((rig.ctx.out / "image-secrets.json").read_text(encoding="utf-8"))[0]["RuleID"], "aws-access-token")
        for code, report in ((1, None), (0, None), (137, "[]")):
            rig.say(secrets_code=code, secrets_report=report)
            self.assertEqual(image.image_secrets(rig.ctx), 1, code)
            self.assertFalse((rig.ctx.out / "image-secrets.json").exists(), code)
        self.assertIn("ci: gitleaks did not finish (status 137); no report was kept", rig.lines)
        self.assertEqual(list(Path(rig.ctx.env["CI_HOME"]).glob("image-secrets-*")), [])

    def test_the_search_for_secrets_needs_gitleaks_docker_and_an_image_and_says_which_is_missing(self):
        """No Gitleaks and no Docker are jobs that did not run (127); no image is a job that failed (1).

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.rig - Make a rig that is removed when the test ends.
            self.assertEqual
            image.image_secrets - Look for keys and tokens in the files of the image with Gitleaks, run in a container of the image.
            self.assertIn
        """
        rig = self.rig(world={"images": [REF]})
        self.assertEqual(image.image_secrets(rig.ctx), 127)
        self.assertIn("ci: 'gitleaks' is not installed (./ci/run.sh tools gitleaks installs it)", rig.lines)
        rig.fake("gitleaks")
        rig.say(images=[])
        self.assertEqual(image.image_secrets(rig.ctx), 1)
        self.assertEqual(rig.verbs(), ["image"])
        bare = self.rig(docker=False)
        bare.fake("gitleaks")
        self.assertEqual(image.image_secrets(bare.ctx), 127)

    def test_the_settings_of_gitleaks_leave_out_the_folders_given_and_nothing_else(self):
        """The settings of Gitleaks hold the default rules and one pattern for each folder that is left out.

        The slashes are taken off the names and empty names are dropped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            image.secrets_config - Write the settings of Gitleaks for a search through the files of an image.
        """
        triple = "'''"
        paths = f"{triple}^/proc(/|$){triple}, {triple}^/usr/x(/|$){triple}"
        self.assertEqual(image.secrets_config(["/proc", "usr/x/", "", "/"]),
                         f'[extend]\nuseDefault = true\n\n[allowlist]\ndescription = "folders of the image that are not read"\npaths = [{paths}]\n')


class DefinitionTests(unittest.TestCase):
    """The jobs in the pipeline: SAM's own names, run when a run asks for images, with a function for each."""

    def setUp(self):
        """Read the settings of the repository and the pipeline that its definition makes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        """
        self.cfg = support.repo_settings()
        self.pipe = table.load(self.cfg)

    def test_the_jobs_of_the_image_are_the_ones_of_sams_pipeline_and_run_when_images_are_asked_for(self):
        """The seven jobs are SAM's, in its stages, and run only when a run asks for images.

        A run without images leaves them out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            self.assertEqual
            self.assertIsNotNone
            run.function_of
            self.assertNotIn
        """
        shared = {job.name: job for job in table.parse((self.cfg.root / "pipelines" / "shared" / "pipeline.env").read_text(encoding="utf-8"))[1]}
        asked = {job.name: job for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": "true"})}
        for name in JOBS:
            self.assertEqual((asked[name].stage, asked[name].when), (shared[name].stage, "image"), name)
            self.assertEqual(asked[name].needs, shared[name].needs, name)
            self.assertIsNotNone(run.function_of(asked[name]), name)
        quiet = [job.name for job in table.chosen(self.pipe, {})]
        for name in JOBS:
            self.assertNotIn(name, quiet)

    def test_the_modes_start_as_reports_for_the_jobs_that_have_never_run_on_a_runner(self):
        """The five jobs that gate in the shared file only report here, until a first real run.

        build-image, grype, sbom, image-hardening and image-unauthorized report where the shared file gates.

        The image has to have been built and scanned once on a real runner before they gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
            self.assertEqual
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        shared = {job.name: job.mode for job in table.parse((self.cfg.root / "pipelines" / "shared" / "pipeline.env").read_text(encoding="utf-8"))[1]}
        self.assertEqual({name: shared[name] for name in ("build-image", "grype", "sbom", "image-hardening", "image-unauthorized")}, {name: "gate" for name in ("build-image", "grype", "sbom", "image-hardening", "image-unauthorized")})
        got = {job.name: job.mode for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": "true"}) if job.name in JOBS}
        self.assertEqual(got, {name: "report" for name in JOBS})
        gated = {job.name: job.mode for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": "true", "PIPELINE_MODE_GRYPE": "gate", "PIPELINE_MODE_BUILD_IMAGE": "gate"}) if job.name in JOBS}
        self.assertEqual((gated["grype"], gated["build-image"], gated["sbom"]), ("gate", "gate", "report"))

    def test_every_job_has_code_and_none_is_named_as_another_job_of_the_runner(self):
        """The runner has a function for each job of the image, and no name is one of another module's jobs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            image.JOBS.items
            self.assertIs
            self.assertFalse
        """
        self.assertEqual(set(image.JOBS), set(JOBS))
        for name, function in image.JOBS.items():
            self.assertIs(run.FUNCTIONS[name], function, name)
        self.assertFalse(set(image.JOBS) & set(jobs.JOBS))
        self.assertFalse(set(image.JOBS) & set(neuvector.JOBS))
        self.assertEqual((image.BUILDER, image.READERS), ("build-image", ("grype", "sbom", "image-secrets", "neuvector-scan", "image-hardening", "image-unauthorized")))

    def test_the_jobs_that_stay_off_say_what_they_wait_for(self):
        """The two jobs for an image that JDUB does not run have a reason that names what is missing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.load_file - Read a YAML file.
            self.assertIs
            self.assertIn
        """
        listed = yamlish.load_file(str(self.cfg.root / "pipelines" / "definition.yaml"))["jobs"]
        for name, words in (("oscap", ("ssg-rhel9", "not written")), ("clamav-scan", ("ClamAV", "signatures"))):
            self.assertIs(listed[name]["use"], False, name)
            for word in words:
                self.assertIn(word, listed[name]["reason"], (name, word))


class RecipeTests(unittest.TestCase):
    """The recipe of the image and the script that puts the programs of the computer in it."""

    def setUp(self):
        """Read the recipe, its ignore file and the settings.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            jobs.load_conf - Read the settings of the pipeline from vars/ci.env.
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
        """
        self.root = support.REPO
        self.recipe = (self.root / "image" / "Containerfile").read_text(encoding="utf-8")
        self.conf = jobs.load_conf(support.repo_settings(), {})

    def test_the_recipe_has_the_bases_the_settings_name_and_runs_as_a_user_with_no_rights(self):
        """The recipe has the bases of the settings, the program as entry point and no root at the end.

        The last user is 10001.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.assertIn
            self.recipe.splitlines
            self.assertLess
            self.recipe.index
        """
        self.assertEqual((self.conf["CI_IMAGE"], self.conf["CI_IMAGE_FILE"]), (image.DEFAULT, "image/Containerfile"))
        self.assertIn(f"ARG BASE={self.conf['CI_IMAGE_BASE']}\n", self.recipe)
        self.assertIn(f"ARG DOCKER_CLI={self.conf['CI_IMAGE_DOCKER_CLI']}\n", self.recipe)
        self.assertIn("FROM ${DOCKER_CLI} AS docker-cli\n", self.recipe)
        self.assertIn("\nFROM ${BASE}\n", self.recipe)
        self.assertEqual([line for line in self.recipe.splitlines() if line.startswith("USER ")][-1], "USER 10001")
        self.assertIn('ENTRYPOINT ["/opt/jdub/jdub"]\n', self.recipe)
        self.assertIn("ENV HOME=/home/jdub JDUB_STATE_DIR=/home/jdub/.jdub CI_HOME=/opt/jdub-tools PATH=/opt/jdub-tools/venv/bin:/opt/jdub-tools/bin:", self.recipe)
        self.assertIn("\nRUN /opt/jdub/jdub tools install\n", self.recipe)
        self.assertLess(self.recipe.index("USER 10001"), self.recipe.index("RUN /opt/jdub/jdub tools install"))

    def test_the_recipe_takes_the_list_of_programs_and_the_script_that_installs_it_and_the_ignore_file_leaves_out_what_a_run_writes(self):
        """The recipe copies in the list and the script and runs them; the ignore file keeps a run's files out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
        """
        self.assertIn("COPY vars/host-programs.env /tmp/host-programs.env\n", self.recipe)
        self.assertIn("COPY image/install-programs.sh /tmp/install-programs.sh\n", self.recipe)
        self.assertIn("bash /tmp/install-programs.sh /tmp/host-programs.env", self.recipe)
        self.assertIn('SKIP="docker podman gh"', self.recipe)
        self.assertIn("COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker\n", self.recipe)
        ignored = (self.root / "image" / "Containerfile.dockerignore").read_text(encoding="utf-8").split()
        for folder in (".git", "ci-out", "seed-out"):
            self.assertIn(folder, ignored)


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the image builds on Linux")
class InstallScriptTests(unittest.TestCase):
    """The script image/install-programs.sh, run with package managers that only write down what they were asked."""

    MANAGER = '''#!@PYTHON@
import json, os, sys
argv = sys.argv[1:]
open("@CALLS@", "a").write(json.dumps([os.path.basename(sys.argv[0])] + argv) + chr(10))
if argv and argv[0] in ("install", "add"):
    for word in argv[1:]:
        if not word.startswith("-") and word not in "@LEAVE@".split():
            open(os.path.join("@BIN@", word), "w").write("#!/bin/sh" + chr(10))
            os.chmod(os.path.join("@BIN@", word), 0o755)
'''

    def make(self, manager: str, leave: str = "") -> Path:
        """Make a folder of programs that holds one package manager, and a rm that deletes nothing.

        The folder of tools has the two programs the script uses (ln and mkdir).

        Inputs:
            manager: the name of the package manager (apt-get, microdnf, dnf, apk).
            leave: packages that the manager does not make a program of.
        Returns:
            The folder, which is the whole path of the script.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            self.addCleanup
            Path - builds a filesystem path
            self.MANAGER.replace
            shutil.which - finds a program on PATH
        """
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        bin_dir, tools, calls = self.work / "bin", self.work / "tools", self.work / "calls"
        for folder in (bin_dir, tools, calls):
            folder.mkdir()
        self.bin, self.calls = bin_dir, calls
        for name in (manager, "rm"):
            script = self.MANAGER.replace("@PYTHON@", sys.executable).replace("@CALLS@", str(calls / name)).replace("@LEAVE@", leave).replace("@BIN@", str(bin_dir))
            (bin_dir / name).write_text(script, encoding="utf-8")
            (bin_dir / name).chmod(0o755)
        for name in ("ln", "mkdir"):
            (tools / name).symlink_to(shutil.which(name) or name)
        return bin_dir

    def run_script(self, listing: Path, **env: str) -> "subprocess.CompletedProcess[str]":
        """Run the script on a list with the folder of programs as its only path.

        Inputs:
            listing: the list of programs.
            env: the settings of the script.
        Returns:
            What the script did: its status and its two outputs.
        Calls:
            subprocess.run - runs an outside command and waits
            shutil.which - finds a program on PATH
        """
        script = support.REPO / "image" / "install-programs.sh"
        return subprocess.run([shutil.which("bash") or "bash", str(script), str(listing)], capture_output=True, text=True,
                              env={"PATH": f"{self.bin}{os.pathsep}{self.work / 'tools'}", "LINK_DIR": str(self.bin), **env}, timeout=60)

    def packages(self, name: str) -> List[List[str]]:
        """Read what a program was asked, one list of words for each start.

        Inputs:
            name: the program.
        Returns:
            The words of each start, with the program's own name first.
        Calls:
            json.loads - parses JSON text
        """
        path = self.calls / name
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []

    def test_each_family_installs_the_packages_the_list_names_for_it_and_checks_every_program(self):
        """Each family gets the packages of its own column, and every program of the list is checked.

        apt, dnf (microdnf here) and apk; dnf gets the Python of the settings, and every family the extra packages.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a folder of programs that holds one package manager, and a rm that deletes nothing.
            self.run_script - Run the script on a list with the folder of programs as its only path.
            self.assertEqual
            self.packages - Read what a program was asked, one list of words for each start.
            self.assertTrue
            self.assertIn
            os.readlink
        """
        listing = support.REPO / "vars" / "host-programs.env"
        settings = {"SKIP": "docker podman gh", "EXTRA": "ca-certificates"}
        self.make("apt-get")
        done = self.run_script(listing, **settings)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.packages("apt-get"), [["apt-get", "update"], ["apt-get", "install", "-y", "--no-install-recommends", "zstd", "git", "bash", "openssl", "python3", "python3-venv", "ca-certificates"]])
        (removed,) = self.packages("rm")
        self.assertEqual(removed[:2], ["rm", "-rf"])
        self.assertTrue(all(word.startswith("/var/lib/apt/lists/") for word in removed[2:]), removed)
        self.assertIn("install-programs: every program of the list is on the path: zstd git bash openssl python3\n", done.stdout)
        self.make("microdnf")
        done = self.run_script(listing, PYTHON_DNF="python3.12 python3.12-pip", **settings)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.packages("microdnf"), [["microdnf", "install", "-y", "--setopt=install_weak_deps=0", "--nodocs", "zstd", "git", "bash", "openssl", "python3.12", "python3.12-pip",
                                                       "ca-certificates"], ["microdnf", "clean", "all"]])
        self.assertTrue((self.bin / "python3").is_symlink())
        self.assertEqual(os.readlink(self.bin / "python3"), str(self.bin / "python3.12"))
        self.make("apk")
        done = self.run_script(listing, **settings)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.packages("apk"), [["apk", "add", "--no-cache", "zstd", "git", "bash", "openssl", "python3", "ca-certificates"]])

    def test_a_program_that_is_skipped_is_neither_installed_nor_checked_and_the_others_are(self):
        """SKIP leaves a program out of the packages and out of the check.

        Without it every package of the list goes in and each program is checked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a folder of programs that holds one package manager, and a rm that deletes nothing.
            self.run_script - Run the script on a list with the folder of programs as its only path.
            self.assertEqual
            self.packages - Read what a program was asked, one list of words for each start.
            self.assertIn
        """
        listing = support.REPO / "vars" / "host-programs.env"
        self.make("apk")
        done = self.run_script(listing, SKIP="docker podman gh zstd git bash openssl")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.packages("apk"), [["apk", "add", "--no-cache", "python3"]])
        self.make("apk")
        done = self.run_script(listing)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.packages("apk")[0][3:], ["zstd", "docker-cli", "podman", "git", "bash", "openssl", "github-cli", "python3"])
        self.assertIn("install-programs: docker is not on the path after the install", done.stderr)

    def test_a_program_that_is_not_on_the_path_after_the_install_fails_the_build(self):
        """The check with command -v is what fails the build when a package did not bring its program.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a folder of programs that holds one package manager, and a rm that deletes nothing.
            self.run_script - Run the script on a list with the folder of programs as its only path.
            self.assertEqual
            self.assertIn
        """
        self.make("apk", leave="openssl")
        done = self.run_script(support.REPO / "vars" / "host-programs.env", SKIP="docker podman gh")
        self.assertEqual(done.returncode, 1)
        self.assertIn("install-programs: openssl is not on the path after the install", done.stderr)

    def test_a_list_with_no_package_for_the_family_or_a_system_with_no_package_manager_stops_with_the_reason(self):
        """A program with no package for the family, or a system with no manager, stops the script.

        Each says why in one line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make a folder of programs that holds one package manager, and a rm that deletes nothing.
            self.run_script - Run the script on a list with the folder of programs as its only path.
            self.assertEqual
            self.assertIn
        """
        self.make("apk")
        listing = self.work / "list.env"
        listing.write_text("# a list\n\nzstd=where|what|apt zstd, dnf zstd\n", encoding="utf-8")
        done = self.run_script(listing)
        self.assertEqual(done.returncode, 1)
        self.assertIn("install-programs: the list has no apk package for zstd", done.stderr)
        (self.bin / "apk").unlink()
        done = self.run_script(listing)
        self.assertEqual(done.returncode, 1)
        self.assertIn("install-programs: this system has no package manager that the list names (apt-get, microdnf, dnf or apk)", done.stderr)

    def test_every_program_of_the_list_has_a_package_for_each_of_the_three_families(self):
        """The list gives apt, dnf and apk packages for every program.

        So the base of the image can be swapped for another family.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
        """
        for line in (support.REPO / "vars" / "host-programs.env").read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            families = sorted(entry.strip().split(" ")[0] for entry in line.rpartition("|")[2].split(","))
            self.assertEqual(families, ["apk", "apt", "dnf"], line.split("=")[0])


if __name__ == "__main__":
    unittest.main()
