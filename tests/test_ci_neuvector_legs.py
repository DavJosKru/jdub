"""The job of one image: neuvector-k3s, neuvector-registry, neuvector-garage, neuvector-coredns and neuvector-system, each scanned alone, with a fake Docker."""
import hashlib
import json
import os
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

from tests.test_ci_neuvector import AIRGAP, AIRGAP_REFS, CLEAN, DOCKER, FOUND, ZSTD, FakeEngine
from jdub import JdubError
from jdub.ci import jobs, neuvector, run, table

SCANNER = "docker.io/neuvector/scanner:latest"
DIGEST = "sha256:" + "11" * 32


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class LegTests(FakeEngine, unittest.TestCase):
    """What the job of one image does: it scans that image alone, in its own registry, and writes its own summary."""

    def go_leg(self, key: str, ctx: Optional[jobs.Ctx] = None, **more: Any) -> int:
        """Run the job of one image against a world that has the lock's images pullable.

        Inputs:
            key: the image: a key of the lock, or system.
            ctx: the context (default: a new one).
            more: changes to the world (images, reports, pull_fails ...).
        Returns:
            What the job returned.
        Calls:
            self.world - Write the world of the fake Docker: its images, its reports and what fails.
            self.program - Put a fake program on the path.
            mock.patch
            neuvector.leg - Scan one image of a release with NeuVector's scanner: the job of that image in a pipeline.
            self.ctx - Make the context of the job, with the fake programs first on the path.
        """
        self.world(**more)
        self.program("docker", DOCKER)
        with mock.patch("jdub.ci.neuvector.time.sleep", side_effect=self.nap):
            return neuvector.leg(ctx or self.ctx(), key)

    def summary(self, ctx: jobs.Ctx, key: str) -> Dict[str, Any]:
        """Read ci-out/neuvector-KEY.json, the summary of the job of one image.

        Inputs:
            ctx: the context.
            key: the image.
        Returns:
            What it holds.
        Calls:
            json.loads - parses JSON text
        """
        return json.loads((ctx.out / f"neuvector-{key}.json").read_text(encoding="utf-8"))

    def system(self) -> None:
        """Make the system images of k3s available to the fake Docker.

        The lock is pinned to the file, zstd is on the path, and the file holds two images.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            self.program - Put a fake program on the path.
            self.reports.update
        """
        self.pin(hash_of=AIRGAP)
        self.program("zstd", ZSTD)
        self.reports.update({"rancher/mirrored-pause": CLEAN, "rancher/local-path-provisioner": CLEAN})

    def test_a_job_for_one_image_scans_only_that_image_through_a_registry_named_after_it(self):
        """The job of k3s pulls and pushes the k3s image alone, and what it starts is named after it.

        The registry image is pulled by its digest as it is for the scan of all images, the scanner reads the one image from the registry of this job, and nothing is left behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.pin - Pin the lock of the copy: a digest for each image, and the hash of the k3s file for amd64.
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.assertFalse
        """
        self.pin()
        ctx = self.ctx()
        self.assertEqual(self.go_leg("k3s", ctx), 0, "\n".join(self.lines))
        asked = self.asked()
        self.assertEqual([words[1] for words in asked if words[0] == "pull"], [SCANNER, "docker.io/rancher/k3s@" + DIGEST, "docker.io/library/registry@" + DIGEST])
        registry = [words for words in asked if words[:2] == ["run", "-d"]]
        self.assertEqual(registry, [["run", "-d", "--name", "neuvector-scan-k3s", "--network", "neuvector-scan-k3s", "-p", "127.0.0.1::5000", self.refs["registry"]]])
        self.assertEqual([words[1] for words in asked if words[0] == "push"], ["127.0.0.1:49153/rancher/k3s:v1.37.2-k3s1"])
        scans = [words for words in asked if words[:3] == ["run", "--rm", "--name"]]
        self.assertEqual(len(scans), 1)
        self.assertEqual(scans[0][3], "neuvector.scanner-k3s")
        self.assertEqual(scans[0][scans[0].index("--network") + 1], "neuvector-scan-k3s")
        for wanted in ("SCANNER_REGISTRY=http://neuvector-scan-k3s:5000", "SCANNER_REPOSITORY=rancher/k3s", "SCANNER_TAG=v1.37.2-k3s1"):
            self.assertIn(wanted, scans[0])
        for gone in (["rm", "-f", "-v", "neuvector-scan-k3s"], ["rm", "-f", "-v", "neuvector.scanner-k3s"], ["network", "rm", "neuvector-scan-k3s"],
                     ["rmi", "127.0.0.1:49153/rancher/k3s:v1.37.2-k3s1"]):
            self.assertIn(gone, asked)
        self.assertFalse(any(word in ("neuvector-scan", "neuvector.scanner") for words in asked for word in words), "the names of the scan of all images are not used")

    def test_the_summary_of_a_job_for_one_image_is_its_own_and_the_reports_of_the_others_stay(self):
        """Each job writes its own summary and report and leaves the files of the others as they are.

        The summary is ci-out/neuvector-KEY.json.

        A job that runs again removes the old report of its own image before it scans, so a scan that wrote nothing never leaves one that looks new.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
            self.summary - Read ci-out/neuvector-KEY.json, the summary of the job of one image.
            self.assertFalse
            self.reports.pop
            self.assertTrue
        """
        ctx = self.ctx()
        self.assertEqual(self.go_leg("k3s", ctx), 0, "\n".join(self.lines))
        self.assertEqual(self.go_leg("garage", ctx), 0, "\n".join(self.lines))
        k3s, garage = self.summary(ctx, "k3s"), self.summary(ctx, "garage")
        self.assertEqual((k3s["job"], k3s["leg"], k3s["complete"]), ("neuvector", "k3s", True))
        self.assertEqual([image["image"] for image in k3s["images"]], [self.refs["k3s"]])
        self.assertEqual(k3s["totals"], {"critical": 1, "high": 1, "medium": 1, "low": 0, "unknown": 1})
        self.assertEqual((garage["leg"], [image["image"] for image in garage["images"]]), ("garage", [self.refs["garage"]]))
        self.assertEqual(garage["totals"], {"critical": 0, "high": 0, "medium": 0, "low": 0, "unknown": 0})
        self.assertEqual(sorted(path.name for path in (ctx.out / "neuvector").iterdir()), ["docker.io_dxflrs_garage_v2.5.0.json", "docker.io_rancher_k3s_v1.37.2-k3s1.json"])
        self.assertFalse((ctx.out / "neuvector.json").exists(), "the summary of all images is the job of all images")
        self.reports.pop("rancher/k3s")
        self.assertEqual(self.go_leg("k3s", ctx), 1)
        self.assertFalse(self.summary(ctx, "k3s")["complete"])
        self.assertFalse((ctx.out / "neuvector" / "docker.io_rancher_k3s_v1.37.2-k3s1.json").exists(), "the old report of the image is gone")
        self.assertTrue((ctx.out / "neuvector" / "docker.io_dxflrs_garage_v2.5.0.json").is_file())
        self.assertTrue(self.summary(ctx, "garage")["complete"])

    def test_the_job_for_the_system_images_scans_those_and_pulls_no_image_of_the_lock_but_the_registry(self):
        """The job of system fetches, unpacks and loads the k3s file, and scans the images in it alone.

        The file is downloaded and checked against its pinned hash first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.system - Make the system images of k3s available to the fake Docker.
            hashlib.sha256 - hashes bytes with SHA-256
            self.ctx - Make the context of the job, with the fake programs first on the path.
            mock.patch
            self.assertEqual
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
            self.asked - List what the fake Docker was asked, in order.
            self.assertIn
            self.summary - Read ci-out/neuvector-KEY.json, the summary of the job of one image.
        """
        self.system()

        def download(url: str, dest: Path, emit: Any) -> str:
            """Stand in for the download: write the file the lock is pinned to.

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
            dest.write_bytes(AIRGAP)
            return hashlib.sha256(AIRGAP).hexdigest()

        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="true")
        with mock.patch("jdub.ci.neuvector.seed.download", side_effect=download):
            self.assertEqual(self.go_leg("system", ctx), 0, "\n".join(self.lines))
        asked = self.asked()
        self.assertEqual([words[1] for words in asked if words[0] == "pull"], [SCANNER, "docker.io/library/registry@" + DIGEST])
        self.assertEqual([words[1] for words in asked if words[0] == "push"], ["127.0.0.1:49153/rancher/mirrored-pause:3.6", "127.0.0.1:49153/rancher/local-path-provisioner:v0.0.31"])
        self.assertIn(["network", "create", "neuvector-scan-system"], asked)
        record = self.summary(ctx, "system")
        self.assertEqual((record["leg"], record["complete"], record["source"]), ("system", True, "the k3s file that bundles/lock.json names"))
        self.assertEqual([image["image"] for image in record["images"]], AIRGAP_REFS)
        self.assertEqual(sorted(path.name for path in (ctx.out / "neuvector").iterdir()),
                         ["docker.io_rancher_local-path-provisioner_v0.0.31.json", "docker.io_rancher_mirrored-pause_3.6.json"])

    def test_the_job_for_the_system_images_is_left_out_when_the_settings_say_so_and_needs_no_docker(self):
        """With NEUVECTOR_SYSTEM_IMAGES false the job of system passes at once and says why.

        It leaves a summary that is not complete.

        The job of the other images does not look at the setting.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            neuvector.leg - Scan one image of a release with NeuVector's scanner: the job of that image in a pipeline.
            self.summary - Read ci-out/neuvector-KEY.json, the summary of the job of one image.
            self.assertIn
            self.assertFalse
            self.calls.exists
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
        """
        ctx = self.ctx(NEUVECTOR_SYSTEM_IMAGES="false")
        self.assertEqual(neuvector.leg(ctx, "system"), 0, "\n".join(self.lines))
        record = self.summary(ctx, "system")
        self.assertEqual((record["leg"], record["complete"], record["images"]), ("system", False, []))
        self.assertIn("NEUVECTOR_SYSTEM_IMAGES is false", record["note"])
        self.assertIn("the system images of k3s are not scanned", "\n".join(self.lines))
        self.assertFalse(self.calls.exists(), "no Docker was asked")
        self.assertEqual(list((self.lab.path / "ci-home").glob("neuvector-*")), [], "the folder the job worked in is removed")
        self.assertEqual(self.go_leg("k3s", self.ctx(NEUVECTOR_SYSTEM_IMAGES="false")), 0)

    def test_an_image_the_lock_does_not_pin_is_refused_with_the_images_it_does(self):
        """An image that bundles/lock.json does not pin is refused, with the images it does pin.

        Docker is not asked.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertRaises
            neuvector.leg - Scan one image of a release with NeuVector's scanner: the job of that image in a pipeline.
            self.assertIn
            self.assertFalse
            self.calls.exists
        """
        ctx = self.ctx()
        with self.assertRaises(JdubError) as said:
            neuvector.leg(ctx, "nginx")
        self.assertIn("pins no image nginx; its images are k3s, registry, garage, coredns, and system stands for the system images of k3s", str(said.exception))
        self.assertFalse((ctx.out / "neuvector-nginx.json").exists())
        self.assertFalse(self.calls.exists())

    def test_without_docker_or_a_scanner_the_job_of_an_image_did_not_run(self):
        """No Docker, a Docker that does not answer and no scanner are 127, and no summary says otherwise.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            neuvector.leg - Scan one image of a release with NeuVector's scanner: the job of that image in a pipeline.
            self.assertIn
            self.lines.clear
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
            self.assertFalse
        """
        ctx = self.ctx()
        self.assertEqual(neuvector.leg(ctx, "k3s"), 127)
        self.assertIn("there is no docker on this computer", "\n".join(self.lines))
        self.lines.clear()
        self.assertEqual(self.go_leg("k3s", ctx, info=1), 127)
        self.assertIn("does not answer", "\n".join(self.lines))
        self.lines.clear()
        self.assertEqual(self.go_leg("k3s", ctx, images=[], pull_fails=["*"]), 127)
        self.assertIn("could not be pulled and the engine has no copy", "\n".join(self.lines))
        self.assertFalse((ctx.out / "neuvector-k3s.json").exists())

    def test_a_registry_image_that_cannot_be_had_fails_the_job_of_another_image_and_a_copy_saves_it(self):
        """Without the registry image of the lock the image is not scanned, and the summary says why.

        A copy that the engine has is used.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.assertEqual
            self.go_leg - Run the job of one image against a world that has the lock's images pullable.
            self.summary - Read ci-out/neuvector-KEY.json, the summary of the job of one image.
            self.assertFalse
            self.assertIn
            self.asked - List what the fake Docker was asked, in order.
            self.calls.unlink
            self.assertTrue
        """
        ctx = self.ctx()
        self.assertEqual(self.go_leg("k3s", ctx, pull_fails=[self.refs["registry"]]), 1)
        record = self.summary(ctx, "k3s")
        self.assertFalse(record["complete"])
        self.assertIn("registry image of the scan is not in the engine", record["images"][0]["error"])
        self.assertFalse([words for words in self.asked() if words[0] == "push" or words[:2] == ["run", "-d"]], "no registry is started")
        self.calls.unlink()
        self.assertEqual(self.go_leg("k3s", ctx, pull_fails=[self.refs["registry"]], images=[SCANNER, self.refs["registry"]]), 0, "\n".join(self.lines))
        self.assertTrue(self.summary(ctx, "k3s")["complete"])

    def test_the_runner_runs_the_job_of_one_image_and_keeps_its_result_and_its_log_under_its_name(self):
        """The runner finds the code of neuvector-garage, and a report job that finds nothing passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
            self.world - Write the world of the fake Docker: its images, its reports and what fails.
            self.program - Put a fake program on the path.
            self.ctx - Make the context of the job, with the fake programs first on the path.
            mock.patch
            self.assertEqual
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            json.loads - parses JSON text
            self.assertTrue
            self.assertIn
        """
        job = next(one for one in table.load(self.lab.cfg).jobs if one.name == "neuvector-garage")
        self.world()
        self.program("docker", DOCKER)
        ctx = self.ctx()
        with mock.patch("jdub.ci.neuvector.time.sleep", side_effect=self.nap):
            self.assertEqual(run.run_job(ctx, job), 0, "\n".join(self.lines))
        result = json.loads((ctx.out / "pipeline" / "neuvector-garage.json").read_text(encoding="utf-8"))
        self.assertEqual((result["job"], result["stage"], result["mode"], result["status"], result["exit"]), ("neuvector-garage", "scan-image", "report", "passed", 0))
        self.assertTrue((ctx.out / "neuvector-garage.json").is_file())
        self.assertIn("== neuvector-garage (scan-image, report)", "\n".join(self.lines))
        self.assertTrue((ctx.out / "logs" / "neuvector-garage.log").is_file())

    def test_a_job_of_one_image_that_does_not_finish_is_a_warning_in_a_report_and_a_failure_in_a_gate(self):
        """A scan that did not finish exits 2 as a report and 1 as a gate.

        A gate is what a release needs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.program - Put a fake program on the path.
            self.reports.pop
            self.world - Write the world of the fake Docker: its images, its reports and what fails.
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
            mock.patch
            self.assertEqual
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            self.ctx - Make the context of the job, with the fake programs first on the path.
        """
        self.program("docker", DOCKER)
        self.reports.pop("dxflrs/garage")
        for env, code in (({"PIPELINE_IMAGES": "true"}, 2), ({"PIPELINE_IMAGES": "true", "PIPELINE_MODE_NEUVECTOR": "gate"}, 1),
                          ({"PIPELINE_IMAGES": "true", "PIPELINE_MODE_NEUVECTOR": "gate", "PIPELINE_MODE_NEUVECTOR_GARAGE": "report"}, 2)):
            self.world()
            job = next(one for one in table.chosen(table.load(self.lab.cfg), env) if one.name == "neuvector-garage")
            with mock.patch("jdub.ci.neuvector.time.sleep", side_effect=self.nap):
                self.assertEqual(run.run_job(self.ctx(), job), code, str(env))

    def test_the_job_of_all_images_is_still_one_run_with_one_summary(self):
        """The job neuvector, asked for by name, scans every image in one run with one summary.

        The summary is ci-out/neuvector.json.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
            table.whole - Find the job that runs every job of a group at once, when the run asks for it.
            self.assertEqual
            self.ctx - Make the context of the job, with the fake programs first on the path.
            self.go - Run the job against a world that has the lock's images pullable.
            self.assertTrue
            self.assertFalse
        """
        pipe = table.load(self.lab.cfg)
        whole = table.whole(pipe, "neuvector", {"PIPELINE_IMAGES": "true"})
        self.assertEqual((whole.name, whole.mode, whole.command, whole.artifacts), ("neuvector", "report", "bash ci/run.sh job neuvector", ("ci-out/neuvector.json", "ci-out/neuvector/")))
        ctx = self.ctx()
        self.assertEqual(self.go(ctx), 0, "\n".join(self.lines))
        self.assertTrue((ctx.out / "neuvector.json").is_file())
        self.assertFalse(list(ctx.out.glob("neuvector-*.json")), "no summary of one image")
