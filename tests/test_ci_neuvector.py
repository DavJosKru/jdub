"""The job neuvector: the images that bundles/lock.json pins and the system images of k3s, scanned through a registry of the scan, with a fake Docker."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

from tests import support
from jdub import JdubError, yamlish
from jdub.ci import jobs, neuvector, run, table

DOCKER = '''#!@PYTHON@
import json, sys
path = "@WORLD@"
world = json.load(open(path))
argv = sys.argv[1:]
open("@CALLS@", "a").write(json.dumps(argv) + chr(10))
images = set(world["images"])
cmd = argv[0]


def save():
    world["images"] = sorted(images)
    json.dump(world, open(path, "w"))


def env(name):
    return [argv[i + 1].split("=", 1)[1] for i in range(len(argv) - 1) if argv[i] == "-e" and argv[i + 1].startswith(name + "=")]


if cmd == "info":
    sys.exit(world.get("info", 0))
if cmd == "image":
    if argv[-1] not in images:
        sys.stderr.write("Error: No such image: " + argv[-1] + chr(10))
        sys.exit(1)
    print("sha256:" + "ab" * 32 + " 2026-12-09T03:00:00Z" if "{{.Created}}" in " ".join(argv) else "sha256:" + "cd" * 32)
elif cmd == "pull":
    if argv[1] in world.get("pull_fails", []) or "*" in world.get("pull_fails", []):
        sys.stderr.write("Error response from daemon: pull access denied" + chr(10))
        sys.exit(1)
    images.add(argv[1])
    print("Status: Downloaded newer image for " + argv[1])
elif cmd == "load":
    wanted = world["airgap_loads"] if "airgap" in argv[2] else ["docker.io/neuvector/scanner:latest"]
    for ref in wanted:
        images.add(ref)
        print("Loaded image: " + ref)
elif cmd == "tag":
    if argv[1] not in images:
        sys.stderr.write("Error: No such image: " + argv[1] + chr(10))
        sys.exit(1)
    images.add(argv[2])
elif cmd == "push":
    if world.get("push_fails", 0) > 0:
        world["push_fails"] -= 1
        save()
        sys.exit(1)
    print("The push refers to repository [" + argv[1] + "]")
elif cmd == "rmi":
    images.discard(argv[1])
elif cmd == "port":
    print(world.get("port", "127.0.0.1:49153"))
elif cmd == "run" and "-d" in argv:
    if world.get("registry", 0):
        sys.stderr.write("docker: Error response from daemon: cannot start" + chr(10))
        sys.exit(world["registry"])
    print("c0ffee")
elif cmd == "run":
    repo = env("SCANNER_REPOSITORY")[0]
    mount = argv[argv.index("-v") + 1].split(":/var/neuvector")[0]
    print("scanner: scanning " + repo)
    report = world["reports"].get(repo)
    if report is not None:
        open(mount + "/scan_result.json", "w").write(report if isinstance(report, str) else json.dumps(report))
save()
'''
ZSTD = '''#!@PYTHON@
import sys
argv = sys.argv[1:]
open("@CALLS@", "a").write(" ".join(argv) + chr(10))
open(argv[argv.index("-o") + 1], "wb").write(b"a tar of images")
'''
LEGS = ["neuvector-k3s", "neuvector-registry", "neuvector-garage", "neuvector-coredns", "neuvector-system"]
CLEAN = {"report": {"vulnerabilities": []}}
FOUND = {"report": {"cvedb_version": "3.945", "cvedb_create_time": "2026-12-09T02:00:00Z", "vulnerabilities": [
    {"name": "CVE-2026-0001", "severity": "Critical", "package_name": "openssl", "package_version": "3.0.1", "fixed_version": "3.0.2", "link": "https://example.test/1"},
    {"name": "CVE-2026-0002", "severity": "High", "package_name": "curl", "package_version": "8.0", "fixed_version": ""},
    {"name": "CVE-2026-0003", "severity": "Medium", "package_name": "zlib", "package_version": "1.2", "fixed_version": "1.3"},
    {"name": "CVE-2026-0004", "severity": "Negligible", "package_name": "tar", "package_version": "1", "fixed_version": ""}]}}
AIRGAP = b"the k3s system images"
AIRGAP_REFS = ["docker.io/rancher/mirrored-pause:3.6", "docker.io/rancher/local-path-provisioner:v0.0.31"]


class FakeEngine:
    """A copy of the files the job reads, with a Docker that is a script and a world kept in a file: what the tests of the job and of its jobs for each image stand on."""

    def setUp(self):
        """Make the repository copy, the folder of fake programs and the world of the fake Docker.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.bin.mkdir
        """
        self.lab = support.Lab(parts=("vars", "pipelines", "bundles"))
        self.addCleanup(self.lab.close)
        self.bin = self.lab.path / "bin"
        self.bin.mkdir()
        self.calls, self.zstd_calls = self.lab.path / "calls", self.lab.path / "zstd-calls"
        self.lines: List[str] = []
        self.keys = ["k3s", "registry", "garage", "coredns"]
        self.refs = {"k3s": "docker.io/rancher/k3s:v1.37.2-k3s1", "registry": "docker.io/library/registry:3.1.2", "garage": "docker.io/dxflrs/garage:v2.5.0",
                     "coredns": "docker.io/coredns/coredns:1.15.0"}
        self.reports = {"rancher/k3s": FOUND, "library/registry": CLEAN, "dxflrs/garage": CLEAN, "coredns/coredns": CLEAN}
        self.world_path = self.lab.path / "world.json"
        self.have = ["docker.io/neuvector/scanner:latest"]
        self.sleeps: List[float] = []

    def nap(self, seconds: float) -> None:
        """Stand in for time.sleep: keep the waits of the job and let the waits of subprocess go by.

        The patch holds for the whole process, and subprocess itself sleeps a few milliseconds while it waits for a program, more often when the computer is busy.

        Inputs:
            seconds: how long the caller wanted to wait.
        Returns:
            Nothing. A wait of a second or more is kept in self.sleeps and nobody waits.
        Calls:
            self.sleeps.append
        """
        if seconds >= 1:
            self.sleeps.append(seconds)

    def world(self, **more: Any) -> None:
        """Write the world of the fake Docker: its images, its reports and what fails.

        Inputs:
            more: what to set: images, reports, pull_fails, push_fails, registry, info, port, airgap_loads.
        Returns:
            Nothing.
        Calls:
            self.world_path.write_text
            json.dumps - writes JSON text
        """
        world = {"images": list(self.have), "reports": self.reports, "airgap_loads": AIRGAP_REFS}
        world.update(more)
        self.world_path.write_text(json.dumps(world), encoding="utf-8")

    def program(self, name: str, template: str) -> None:
        """Put a fake program on the path.

        Inputs:
            name: the program.
            template: its script, with @PYTHON@, @WORLD@ and @CALLS@ where the test's own values go.
        Returns:
            Nothing.
        Calls:
            None.
        """
        text = template.replace("@PYTHON@", sys.executable).replace("@WORLD@", str(self.world_path)).replace("@CALLS@", str(self.zstd_calls if name == "zstd" else self.calls))
        (self.bin / name).write_text(text, encoding="utf-8")
        (self.bin / name).chmod(0o755)

    def ctx(self, **env: str) -> jobs.Ctx:
        """Make the context of the job, with the fake programs first on the path.

        Inputs:
            env: the environment of the job (a setting of vars/ci.env by its name replaces the line).
        Returns:
            The context, with the folder of the reports made.
        Calls:
            jobs.make - Make the context of a run.
        """
        values = {"PATH": str(self.bin), "CI_HOME": str(self.lab.path / "ci-home"), "CI_AUTO_TOOLS": "false", "NEUVECTOR_SYSTEM_IMAGES": "false", **env}
        made = jobs.make(self.lab.cfg, values, self.lines.append)
        made.out.mkdir(parents=True, exist_ok=True)
        return made

    def go(self, ctx: Optional[jobs.Ctx] = None, **more: Any) -> int:
        """Run the job against a world that has the lock's images pullable.

        Inputs:
            ctx: the context (default: a new one).
            more: changes to the world.
        Returns:
            What the job returned.
        Calls:
            self.world - Write the world of the fake Docker: its images, its reports and what fails.
            self.program - Put a fake program on the path.
            mock.patch
            neuvector.neuvector - Scan the images of a release with NeuVector's scanner.
            self.ctx - Make the context of the job, with the fake programs first on the path.
        """
        self.world(**more)
        self.program("docker", DOCKER)
        with mock.patch("jdub.ci.neuvector.time.sleep", side_effect=self.nap):
            return neuvector.neuvector(ctx or self.ctx())

    def go_named(self, names: List[str], ctx: Optional[jobs.Ctx] = None, **more: Any) -> int:
        """Scan images of the engine that are named, against a world that has them.

        Inputs:
            names: the images.
            ctx: the context (default: a new one).
            more: changes to the world (images, reports ...).
        Returns:
            What the scan returned.
        Calls:
            self.world - Write the world of the fake Docker: its images, its reports and what fails.
            self.program - Put a fake program on the path.
            mock.patch
            neuvector.scan_images - Scan images that the engine has already, for example the one a pipeline has just built.
            self.ctx - Make the context of the job, with the fake programs first on the path.
        """
        self.world(**more)
        self.program("docker", DOCKER)
        with mock.patch("jdub.ci.neuvector.time.sleep", side_effect=self.nap):
            return neuvector.scan_images(ctx or self.ctx(), names)

    def asked(self) -> List[List[str]]:
        """List what the fake Docker was asked, in order.

        Inputs:
            None.
        Returns:
            One list of words for each start.
        Calls:
            json.loads - parses JSON text
            self.calls.read_text
            self.calls.is_file
        """
        return [json.loads(line) for line in self.calls.read_text(encoding="utf-8").splitlines()] if self.calls.is_file() else []

    def record(self, ctx: jobs.Ctx) -> Dict[str, Any]:
        """Read ci-out/neuvector.json.

        Inputs:
            ctx: the context.
        Returns:
            What it holds.
        Calls:
            json.loads - parses JSON text
        """
        return json.loads((ctx.out / "neuvector.json").read_text(encoding="utf-8"))

    def pin(self, digest: str = "sha256:" + "11" * 32, hash_of: Optional[bytes] = None) -> None:
        """Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.

        Inputs:
            digest: the digest every image gets.
            hash_of: the bytes whose SHA-256 the k3s file is pinned to (none: the hash stays empty).
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            hashlib.sha256 - hashes bytes with SHA-256
            json.dumps - writes JSON text
        """
        path = self.lab.root / "bundles" / "lock.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for entry in data["images"].values():
            entry["digest"] = digest
        data["files"]["k3s-airgap"]["sha256"]["amd64"] = hashlib.sha256(hash_of).hexdigest() if hash_of else ""
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class NeuvectorTests(FakeEngine, unittest.TestCase):
    """The job that scans every image of a release in one run, in a copy of the files it reads."""

    def test_every_image_of_the_lock_is_scanned_through_a_registry_that_lives_for_the_scan(self):
        """The images of the lock are scanned through a registry that lives for the scan.

        The registry of the seed runs on a network of its own, each image is pushed there, the scanner reads it there, and everything is removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.assertFalse
        """
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 0, "\n".join(self.lines))
        asked = self.asked()
        registry = [words for words in asked if words[:2] == ["run", "-d"]]
        self.assertEqual(registry, [["run", "-d", "--name", "neuvector-scan", "--network", "neuvector-scan", "-p", "127.0.0.1::5000", self.refs["registry"]]])
        pushed = [words[1] for words in asked if words[0] == "push"]
        self.assertEqual(pushed, ["127.0.0.1:49153/rancher/k3s:v1.37.2-k3s1", "127.0.0.1:49153/library/registry:3.1.2", "127.0.0.1:49153/dxflrs/garage:v2.5.0",
                                  "127.0.0.1:49153/coredns/coredns:1.15.0"])
        scans = [words for words in asked if words[:3] == ["run", "--rm", "--name"]]
        self.assertEqual(len(scans), 4)
        first = scans[0]
        for wanted in ("SCANNER_ON_DEMAND=true", "SCANNER_REGISTRY=http://neuvector-scan:5000", "SCANNER_REPOSITORY=rancher/k3s", "SCANNER_TAG=v1.37.2-k3s1"):
            self.assertIn(wanted, first)
        self.assertEqual(first[first.index("--network") + 1], "neuvector-scan")
        self.assertEqual(first[-1], "docker.io/neuvector/scanner:latest")
        self.assertFalse(any("docker.sock" in word for words in asked for word in words), "the scanner never gets the Docker socket")
        tail = asked[-7:]
        self.assertIn(["rm", "-f", "-v", "neuvector-scan"], tail)
        self.assertIn(["network", "rm", "neuvector-scan"], tail)
        self.assertIn(["rmi", "127.0.0.1:49153/rancher/k3s:v1.37.2-k3s1"], asked)

    def test_the_findings_are_listed_and_kept_but_not_judged(self):
        """The findings are listed and kept, and not judged.

        A critical vulnerability does not fail the job: the file says what was found, the reports are kept, and the log says that the policy is milestone M8.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertTrue
            self.assertIn
        """
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 0)
        record = self.record(ctx)
        self.assertTrue(record["complete"])
        self.assertEqual(record["totals"], {"critical": 1, "high": 1, "medium": 1, "low": 0, "unknown": 1})
        k3s = record["images"][0]
        self.assertEqual((k3s["image"], k3s["scanned"], k3s["fixable"], k3s["report"]), (self.refs["k3s"], True, 2, "neuvector/docker.io_rancher_k3s_v1.37.2-k3s1.json"))
        self.assertEqual(k3s["vulnerabilities"], {"critical": 1, "high": 1, "medium": 1, "low": 0, "unknown": 1})
        self.assertEqual(k3s["database"], {"cvedb_version": "3.945", "cvedb_create_time": "2026-12-09T02:00:00Z"})
        self.assertEqual(record["scanner"], {"image": "docker.io/neuvector/scanner:latest", "id": "sha256:" + "ab" * 32, "created": "2026-12-09T03:00:00Z"})
        self.assertTrue((ctx.out / "neuvector" / "docker.io_rancher_k3s_v1.37.2-k3s1.json").is_file())
        self.assertIn("not judged", "\n".join(self.lines))
        self.assertIn("4 of 4 images scanned: 1 critical, 1 high, 1 medium, 0 low, 1 of unknown severity", "\n".join(self.lines))

    def test_an_image_is_pulled_by_its_digest_and_given_the_name_the_seed_uses(self):
        """An image is pulled by its digest and given the name the seed uses.

        With a digest in the lock the pull names the digest, the engine is told the tag too, and the report says how the image came.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.record - Read ci-out/neuvector.json.
        """
        self.pin()
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 0)
        asked = self.asked()
        self.assertIn(["pull", "docker.io/rancher/k3s@sha256:" + "11" * 32], asked)
        self.assertIn(["tag", "docker.io/rancher/k3s@sha256:" + "11" * 32, self.refs["k3s"]], asked)
        image = self.record(ctx)["images"][0]
        self.assertEqual((image["pinned"], image["source"]), ("sha256:" + "11" * 32, "pulled by its digest"))

    def test_a_pull_that_fails_falls_back_to_the_copy_the_engine_has_and_says_so(self):
        """The image the engine has is scanned, and the report says its digest was not checked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertIn
        """
        ctx = self.ctx()
        self.assertEqual(self.go(ctx, pull_fails=[self.refs["k3s"]], images=["docker.io/neuvector/scanner:latest", self.refs["k3s"]]), 0)
        image = self.record(ctx)["images"][0]
        self.assertIn("the pull failed, so its digest was not checked", image["source"])

    def test_an_image_that_cannot_be_had_is_not_scanned_and_the_job_fails_after_the_rest(self):
        """An image that cannot be had fails the job after the others were scanned.

        The other images are still scanned and kept; the file says which one is missing and the job returns 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertFalse
            self.assertIn
        """
        ctx = self.ctx()
        self.assertEqual(self.go(ctx, pull_fails=[self.refs["garage"]]), 1)
        record = self.record(ctx)
        self.assertFalse(record["complete"])
        self.assertEqual([image["scanned"] for image in record["images"]], [True, True, False, True])
        self.assertIn("could not be pulled", record["images"][2]["error"])

    def test_a_push_is_tried_again_while_the_registry_starts(self):
        """Two refused pushes and a third that works: the job waits between them and passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
        """
        self.assertEqual(self.go(push_fails=2), 0)
        self.assertEqual(self.sleeps, [2, 2])

    def test_a_scan_that_failed_is_a_failure_and_the_twenty_minutes_are_named(self):
        """A scan that failed is a failure, and the twenty minutes are named.

        The scanner exits 0 and writes an error_message; the job fails, so a scan that did not finish never passes for a clean one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertFalse
            self.assertIn
        """
        self.reports["library/registry"] = {"error_message": "context deadline exceeded"}
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 1)
        image = self.record(ctx)["images"][1]
        self.assertFalse(image["scanned"])
        self.assertIn("the scan failed: context deadline exceeded", image["error"])
        self.assertIn("stops after 20 minutes", image["error"])

    def test_a_scan_that_wrote_nothing_or_something_else_is_a_failure(self):
        """A scan that wrote nothing, or something that is no report, is a failure.

        No scan_result.json, a file that is not JSON and a JSON file that is not a report each fail their image.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertIn
        """
        del self.reports["rancher/k3s"]
        self.reports["library/registry"] = "this is not JSON"
        self.reports["dxflrs/garage"] = {"hello": 1}
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 1)
        errors = [image.get("error", "") for image in self.record(ctx)["images"]]
        self.assertIn("wrote no scan_result.json", errors[0])
        self.assertIn("is not JSON", errors[1])
        self.assertIn("neither a report nor a list of vulnerabilities", errors[2])
        self.assertEqual(errors[3], "")

    def test_a_registry_that_does_not_start_fails_every_image_and_still_cleans_up(self):
        """A registry that does not start fails every image, and everything is still removed.

        Nothing is scanned, each image says why, the job returns 1, and the network and the names are removed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertIn
            self.asked - List what the fake Docker was asked, in order.
        """
        ctx = self.ctx()
        self.assertEqual(self.go(ctx, registry=125), 1)
        self.assertEqual({image["error"] for image in self.record(ctx)["images"]}, {"was not scanned: the registry of the scan did not start"})
        self.assertIn(["network", "rm", "neuvector-scan"], self.asked())

    def test_without_docker_or_with_a_docker_that_does_not_answer_the_job_did_not_run(self):
        """The code 127 is what the pipeline calls did not run, and the line says what is missing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            neuvector.neuvector - Scan the images of a release with NeuVector's scanner.
            self.assertIn
            self.assertFalse
            self.lines.clear
            self.go - Run the job against a world that has the lock's images pullable.
        """
        ctx = self.ctx()
        self.assertEqual(neuvector.neuvector(ctx), 127)
        self.assertIn("there is no docker on this computer", "\n".join(self.lines))
        self.assertFalse((ctx.out / "neuvector.json").exists())
        self.lines.clear()
        self.assertEqual(self.go(info=1), 127)
        self.assertIn("does not answer", "\n".join(self.lines))

    def test_a_scanner_that_cannot_be_had_is_a_job_that_did_not_run(self):
        """A scanner that cannot be had is a job that did not run.

        No copy in the engine and no pull: 127, and the line names the archive setting for a computer with no network.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.assertIn
        """
        self.assertEqual(self.go(images=[], pull_fails=["docker.io/neuvector/scanner:latest"]), 127)
        self.assertIn("NEUVECTOR_SCANNER_ARCHIVE", "\n".join(self.lines))

    def test_a_scanner_pull_that_fails_uses_the_copy_the_engine_has_and_says_its_database_is_old(self):
        """The job goes on with the copy, and the line says the database is as old as that image.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.assertIn
        """
        self.assertEqual(self.go(pull_fails=["docker.io/neuvector/scanner:latest"]), 0)
        self.assertIn("its database is as old as that image", "\n".join(self.lines))

    def test_the_scanner_is_loaded_from_an_archive_when_one_is_named_and_not_pulled(self):
        """With NEUVECTOR_SCANNER_ARCHIVE the engine loads the file, and no pull of the scanner happens.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.assertNotIn
        """
        archive = self.lab.path / "scanner.tar"
        archive.write_bytes(b"a saved scanner")
        ctx = self.ctx(NEUVECTOR_SCANNER_ARCHIVE=str(archive))
        self.assertEqual(self.go(ctx, images=[]), 0, "\n".join(self.lines))
        asked = self.asked()
        self.assertIn(["load", "-i", str(archive)], asked)
        self.assertNotIn(["pull", "docker.io/neuvector/scanner:latest"], asked)

    def test_the_system_images_of_k3s_are_downloaded_checked_unpacked_loaded_and_scanned(self):
        """The system images of k3s are fetched, checked, unpacked, loaded and scanned.

        The file is fetched once, its hash is checked, zstd unpacks it, the engine loads it and each image it names is scanned.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            self.program - Put a fake program on the path.
            hashlib.sha256 - hashes bytes with SHA-256
            self.reports.update
            self.ctx - Make the context of the job, with the fake programs first on the path.
            mock.patch
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.record - Read ci-out/neuvector.json.
            self.assertTrue
            self.assertIn
            self.zstd_calls.read_text
            self.asked - List what the fake Docker was asked, in order.
        """
        self.pin(hash_of=AIRGAP)
        self.program("zstd", ZSTD)
        fetched: List[str] = []

        def download(url: str, dest: Path, emit: Any) -> str:
            """Stand in for the download: write the file the lock is pinned to.

            Inputs:
                url: the address.
                dest: where the file goes.
                emit: shows a line.
            Returns:
                The SHA-256 of what was written.
            Calls:
                fetched.append
                dest.write_bytes
                hashlib.sha256 - hashes bytes with SHA-256
            """
            fetched.append(url)
            dest.write_bytes(AIRGAP)
            return hashlib.sha256(AIRGAP).hexdigest()

        self.reports.update({"rancher/mirrored-pause": CLEAN, "rancher/local-path-provisioner": CLEAN})
        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")
        with mock.patch("jdub.ci.neuvector.seed.download", side_effect=download):
            self.assertEqual(self.go(ctx), 0, "\n".join(self.lines))
            self.assertEqual(self.go(self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")), 0)
        self.assertEqual(fetched, ["https://github.com/k3s-io/k3s/releases/download/v1.37.2%2Bk3s1/k3s-airgap-images-amd64.tar.zst"], "the second run keeps the file")
        record = self.record(ctx)
        self.assertEqual([image["image"] for image in record["images"]][4:], AIRGAP_REFS)
        self.assertTrue(record["complete"])
        self.assertIn("-d -q -f -o", self.zstd_calls.read_text(encoding="utf-8"))
        loads = [words for words in self.asked() if words[0] == "load"]
        self.assertTrue(loads[0][2].endswith("k3s-airgap.tar"))

    def test_system_images_that_cannot_be_checked_or_unpacked_fail_the_job_with_the_reason(self):
        """System images that cannot be checked or unpacked fail the job with the reason.

        No pinned hash, a download with another hash and no zstd each leave one failed entry; the images of the lock are still scanned.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go - Run the job against a world that has the lock's images pullable.
            self.assertIn
            self.record - Read ci-out/neuvector.json.
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            hashlib.sha256 - hashes bytes with SHA-256
            mock.patch
            self.assertFalse
        """
        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")
        self.assertEqual(self.go(ctx), 1)
        self.assertIn("pins no hash for k3s-airgap-images-amd64.tar.zst", self.record(ctx)["images"][4]["error"])
        self.pin(hash_of=AIRGAP)

        def wrong(url: str, dest: Path, emit: Any) -> str:
            """Stand in for a download that gives another file.

            Inputs:
                url: the address.
                dest: where the file goes.
                emit: shows a line.
            Returns:
                The SHA-256 of what was written.
            Calls:
                dest.write_bytes
                hashlib.sha256 - hashes bytes with SHA-256
            """
            dest.write_bytes(b"another file")
            return hashlib.sha256(b"another file").hexdigest()

        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")
        with mock.patch("jdub.ci.neuvector.seed.download", side_effect=wrong):
            self.assertEqual(self.go(ctx), 1)
        self.assertIn("it was removed", self.record(ctx)["images"][4]["error"])
        kept = self.lab.path / "ci-home" / "neuvector-airgap" / "k3s-airgap-images-amd64.tar.zst"
        self.assertFalse(kept.exists())
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(AIRGAP)
        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")
        self.assertEqual(self.go(ctx), 1)
        self.assertIn("zstd is not installed", self.record(ctx)["images"][4]["error"])

    def test_an_image_of_the_engine_is_scanned_through_the_registry_of_the_scan_and_nothing_else_is(self):
        """A named image of the engine is scanned through the registry of the scan; the lock's are left alone.

        The registry image of the lock is pulled by its digest, the image is pushed under its own name, the scanner reads it there, and the report says where the images came
        from and that the findings are not judged.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.go_named - Scan images of the engine that are named, against a world that has them.
            self.assertEqual
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.assertFalse
            self.record - Read ci-out/neuvector.json.
            self.assertTrue
        """
        self.pin()
        ctx = self.ctx()
        code = self.go_named(["sam"], ctx, images=[*self.have, "sam"], reports={"sam": FOUND})
        self.assertEqual(code, 0, "\n".join(self.lines))
        asked = self.asked()
        self.assertIn(["pull", "docker.io/library/registry@sha256:" + "11" * 32], asked)
        self.assertEqual([words[1] for words in asked if words[0] == "push"], ["127.0.0.1:49153/sam:latest"])
        scans = [words for words in asked if words[:3] == ["run", "--rm", "--name"]]
        self.assertEqual(len(scans), 1)
        for wanted in ("SCANNER_ON_DEMAND=true", "SCANNER_REGISTRY=http://neuvector-scan:5000", "SCANNER_REPOSITORY=sam", "SCANNER_TAG=latest"):
            self.assertIn(wanted, scans[0])
        self.assertFalse(any("docker.sock" in word for words in asked for word in words), "the scanner never gets the Docker socket")
        self.assertFalse(any("k3s" in word for words in asked for word in words if words[0] != "info"), "the images of the lock are not scanned")
        self.assertIn(["network", "rm", "neuvector-scan"], asked)
        self.assertIn(["rmi", "127.0.0.1:49153/sam:latest"], asked)
        record = self.record(ctx)
        self.assertEqual(record["source"], "images of the engine, named on the command line")
        self.assertIn("gate of the pipeline that built the image", record["note"])
        self.assertTrue(record["complete"])
        self.assertEqual(record["totals"], {"critical": 1, "high": 1, "medium": 1, "low": 0, "unknown": 1})
        one = record["images"][0]
        self.assertEqual((one["image"], one["from"], one["scanned"], one["report"]), ("sam", "named", True, "neuvector/sam.json"))
        self.assertTrue((ctx.out / "neuvector" / "sam.json").is_file())
        self.assertIn("1 of 1 images scanned", "\n".join(self.lines))

    def test_a_named_image_that_the_engine_does_not_have_is_not_scanned_and_the_scan_fails(self):
        """An image that is not in the engine fails the scan with the reason; nothing is pushed or started.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_named - Scan images of the engine that are named, against a world that has them.
            self.record - Read ci-out/neuvector.json.
            self.assertFalse
            self.assertIn
            self.asked - List what the fake Docker was asked, in order.
        """
        ctx = self.ctx()
        self.assertEqual(self.go_named(["sam"], ctx), 1)
        record = self.record(ctx)
        self.assertFalse(record["complete"])
        self.assertIn("is not in the engine", record["images"][0]["error"])
        asked = self.asked()
        self.assertFalse([words for words in asked if words[0] == "push" or words[:2] == ["run", "-d"]], "no registry is started for an image that is not there")
        self.assertIn("ci: sam: is not in the engine", "\n".join(self.lines))

    def test_a_registry_image_that_cannot_be_had_fails_the_named_images_with_the_reason(self):
        """Without the lock's registry image, by copy or by pull, no image is scanned and the line says why.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_named - Scan images of the engine that are named, against a world that has them.
            self.assertIn
            self.record - Read ci-out/neuvector.json.
            self.assertFalse
            self.asked - List what the fake Docker was asked, in order.
        """
        ctx = self.ctx()
        self.assertEqual(self.go_named(["sam"], ctx, images=[*self.have, "sam"], pull_fails=["*"]), 1)
        self.assertIn("registry image of the scan is not in the engine", self.record(ctx)["images"][0]["error"])
        self.assertIn("could not be pulled, and the engine has no copy", "\n".join(self.lines))
        self.assertFalse([words for words in self.asked() if words[0] == "push"])

    def test_the_scan_of_named_images_needs_a_name_and_a_docker_that_answers(self):
        """With no image the command says how to ask; with no working Docker the scan did not run (127).

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertRaises
            neuvector.scan_images - Scan images that the engine has already, for example the one a pipeline has just built.
            self.assertIn
            self.assertEqual
            self.assertFalse
            self.lines.clear
            self.go_named - Scan images of the engine that are named, against a world that has them.
        """
        ctx = self.ctx()
        with self.assertRaises(JdubError) as said:
            neuvector.scan_images(ctx, [])
        self.assertIn("name the images to scan: jdub ci scan IMAGE...", str(said.exception))
        self.assertEqual(neuvector.scan_images(ctx, ["sam"]), 127)
        self.assertIn("there is no docker on this computer", "\n".join(self.lines))
        self.assertFalse((ctx.out / "neuvector.json").exists())
        self.lines.clear()
        self.assertEqual(self.go_named(["sam"], info=1), 127)
        self.assertIn("does not answer", "\n".join(self.lines))

    def test_an_image_named_twice_is_scanned_once_and_a_scanner_that_cannot_be_had_is_a_scan_that_did_not_run(self):
        """A repeated name is one scan, and with no scanner in the engine and no pull the scan did not run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_named - Scan images of the engine that are named, against a world that has them.
            self.asked - List what the fake Docker was asked, in order.
            self.calls.unlink
            self.lines.clear
            self.assertIn
        """
        ctx = self.ctx()
        self.assertEqual(self.go_named(["sam", "sam"], ctx, images=[*self.have, "sam"], reports={"sam": CLEAN}), 0)
        self.assertEqual([words[1] for words in self.asked() if words[0] == "push"], ["127.0.0.1:49153/sam:latest"])
        self.calls.unlink()
        self.lines.clear()
        self.assertEqual(self.go_named(["sam"], ctx, images=["sam"], pull_fails=["*"]), 127)
        self.assertIn("could not be pulled and the engine has no copy", "\n".join(self.lines))


class ReportTests(unittest.TestCase):
    """What the job reads from the scanner's file, and how names are made."""

    def read(self, data: Any) -> Any:
        """Write a report to a temporary file and read it.

        Inputs:
            data: the report, as text or as something JSON can hold.
        Returns:
            What read_report gives.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            json.dumps - writes JSON text
            neuvector.read_report - Read what the scanner wrote for one image.
        """
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scan_result.json"
            path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
            return neuvector.read_report(path)

    def test_the_report_gives_counts_by_severity_the_fixable_ones_and_the_database(self):
        """The report gives counts by severity, the fixable ones and the database.

        The shape that SAM's earlier job read on its runner, with the severities in capitals and one that is not a severity.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.read - Write a report to a temporary file and read it.
            self.assertEqual
        """
        error, counts, fixable, database = self.read(FOUND)
        self.assertEqual((error, fixable), ("", 2))
        self.assertEqual(counts, {"critical": 1, "high": 1, "medium": 1, "low": 0, "unknown": 1})
        self.assertEqual(database, {"cvedb_version": "3.945", "cvedb_create_time": "2026-12-09T02:00:00Z"})
        self.assertEqual(self.read({"vulnerabilities": [{"severity": "low"}]})[1], {"critical": 0, "high": 0, "medium": 0, "low": 1})

    def test_an_image_without_vulnerabilities_is_a_clean_report_only_when_the_file_is_a_report(self):
        """An empty list or a report with no list counts as none; a file that holds no report does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.read - Write a report to a temporary file and read it.
            self.assertIn
        """
        self.assertEqual(self.read(CLEAN)[:2], ("", {"critical": 0, "high": 0, "medium": 0, "low": 0}))
        self.assertEqual(self.read({"report": {"image_id": "x"}})[0], "")
        self.assertIn("neither a report", self.read({"image": "x"})[0])
        self.assertIn("not a JSON object", self.read([1, 2])[0])
        self.assertIn("is not JSON", self.read("{")[0])

    def test_an_error_message_anywhere_in_the_file_fails_the_scan(self):
        """The scanner writes error_message when a scan failed, at the top or inside the report.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.read - Write a report to a temporary file and read it.
        """
        self.assertEqual(self.read({"error_message": "no such image"})[0], "the scan failed: no such image")
        self.assertEqual(self.read({"report": {"error_message": "no such image", "vulnerabilities": []}})[0], "the scan failed: no such image")
        self.assertEqual(self.read({"error_message": "", "report": {}})[0], "")

    def test_the_repository_and_the_tag_are_what_the_registry_of_the_scan_holds(self):
        """The host is dropped, a missing tag is latest, and a file name keeps only safe characters.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            neuvector.split - Split an image's name into the repository and the tag that the scanner asks for.
            neuvector.safe - Make a file name from an image's name.
        """
        self.assertEqual(neuvector.split("docker.io/rancher/k3s:v1.37.2-k3s1"), ("rancher/k3s", "v1.37.2-k3s1"))
        self.assertEqual(neuvector.split("registry.k8s.io/pause:3.9"), ("pause", "3.9"))
        self.assertEqual(neuvector.split("localhost:5000/team/app"), ("team/app", "latest"))
        self.assertEqual(neuvector.split("rancher/mirrored-pause:3.6"), ("rancher/mirrored-pause", "3.6"))
        self.assertEqual(neuvector.safe("docker.io/rancher/k3s:v1+2"), "docker.io_rancher_k3s_v1_2")


class DefinitionTests(unittest.TestCase):
    """The job in the pipeline: JDUB's own, in the scan-image stage, and only when a run asks for images."""

    def setUp(self):
        """Read the settings of the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
        """
        self.cfg = support.repo_settings()

    def test_the_job_is_one_of_jdubs_own_and_runs_when_images_are_asked_for(self):
        """The job is JDUB's own and runs when a run asks for images.

        It is not in the shared file, a run without --image leaves it out, and a run with it puts it in its stage before the gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
            self.assertFalse
            table.load
            self.assertEqual
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        shared = table.parse((self.cfg.root / "pipelines" / "shared" / "pipeline.env").read_text(encoding="utf-8"))[1]
        self.assertFalse([job.name for job in shared if job.name.startswith("neuvector") and job.name != "neuvector-scan"])
        pipe = table.load(self.cfg)
        self.assertEqual([job.name for job in table.chosen(pipe, {}) if job.name.startswith("neuvector")], [])
        names = [job.name for job in table.chosen(pipe, {"PIPELINE_IMAGES": "true"})]
        self.assertEqual(names[names.index(LEGS[0]) - 1], "neuvector-scan")
        self.assertEqual(names[names.index(LEGS[0]):], LEGS + ["nuclei", "gate"])
        job = next(one for one in table.chosen(pipe, {"PIPELINE_IMAGES": "1"}) if one.name == "neuvector-k3s")
        self.assertEqual((job.stage, job.mode, job.when, job.group, job.leg), ("scan-image", "report", "image", "neuvector", "k3s"))
        self.assertEqual(job.artifacts, ("ci-out/neuvector-k3s.json", "ci-out/neuvector/"))

    def test_a_release_can_make_the_scan_a_gate_and_the_runner_knows_the_jobs(self):
        """A release makes the scans a gate with one variable, and the runner has code for each job.

        PIPELINE_MODE_NEUVECTOR=gate changes the mode of the jobs of every image for one run, and run.py has code for them.

        The variable of one image comes before the one of the group.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.load
            self.assertEqual
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            self.assertIsNotNone
            run.function_of
            self.assertIn
            table.whole
        """
        pipe = table.load(self.cfg)
        asked = {"PIPELINE_IMAGES": "true", "PIPELINE_MODE_NEUVECTOR": "gate"}
        self.assertEqual({job.name: job.mode for job in table.chosen(pipe, asked) if job.group}, {name: "gate" for name in LEGS})
        one = {job.name: job.mode for job in table.chosen(pipe, {**asked, "PIPELINE_MODE_NEUVECTOR_REGISTRY": "report", "SCANNER_NEUVECTOR_GARAGE": "off"}) if job.group}
        self.assertEqual(one, {"neuvector-k3s": "gate", "neuvector-registry": "report", "neuvector-coredns": "gate", "neuvector-system": "gate"})
        for job in table.chosen(pipe, asked):
            self.assertIsNotNone(run.function_of(job), job.name)
        self.assertIn("neuvector", run.FUNCTIONS)
        self.assertEqual(table.whole(pipe, "neuvector", asked).mode, "gate")

    def test_the_own_section_says_why_the_job_is_jdubs_and_what_it_leaves(self):
        """Each own job gives its stage, mode, artifacts and reason, in the words the lint check reads.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.load_file - Read a YAML file.
            self.assertEqual
            self.assertIn
        """
        own = yamlish.load_file(str(self.cfg.root / "pipelines" / "definition.yaml"))["own"]
        self.assertEqual(list(own), ["neuvector"])
        self.assertIn("Grype", own["neuvector"]["reason"])
        self.assertEqual(own["neuvector"]["each"], "images")
        self.assertEqual(own["neuvector"]["artifacts"].split(), ["ci-out/neuvector-{leg}.json", "ci-out/neuvector/"])


if __name__ == "__main__":
    unittest.main()
