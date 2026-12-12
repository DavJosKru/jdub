"""Running the pipeline: a job leaves its log and its result, a run goes by stages and stops at a failed gate job, and the gate judges what the jobs left."""
import json
import unittest
from typing import Any, Callable, Dict, List
from unittest import mock

from tests import support
from jdub import JdubError
from jdub.ci import jobs, run, table

USED = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", "tests", "shell-syntax", "shellcheck", "ruff", "gitleaks", "opengrep",
        "grype-source", "nuclei", "gate"]
LEGS = ["neuvector-k3s", "neuvector-registry", "neuvector-garage", "neuvector-coredns", "neuvector-system"]     # the scan of each image, in a run that asks for images
BUILD = ["build-image"]     # the job that makes JDUB's own image, in such a run
SCANS = ["image-secrets", "grype", "sbom", "image-unauthorized", "image-hardening", "neuvector-scan"]     # the jobs that scan that image
ASKED = USED[:5] + BUILD + USED[5:12] + SCANS + LEGS + USED[12:]     # the jobs of a run that asks for images


class RunBase(unittest.TestCase):
    """A repository with the real settings, and a context to run in."""

    def setUp(self):
        """Make the repository, the context and the list of lines it shows.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            jobs.make - Make the context of a run.
            self.ctx.out.mkdir
        """
        self.lab = support.Lab(parts=("vars", "pipelines", "bundles"))
        self.addCleanup(self.lab.close)
        self.lines: List[str] = []
        self.ctx = jobs.make(self.lab.cfg, {"PATH": "", "CI_HOME": str(self.lab.path / "home")}, self.lines.append)
        self.ctx.out.mkdir(parents=True, exist_ok=True)

    def job(self, name: str):
        """Find a job of the pipeline as it runs.

        Inputs:
            name: the job.
        Returns:
            The job.
        Calls:
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        """
        return next(job for job in table.chosen(table.load(self.lab.cfg), self.ctx.env) if job.name == name)

    def read(self, name: str) -> Dict[str, Any]:
        """Read a result file.

        Inputs:
            name: the job.
        Returns:
            What the file holds.
        Calls:
            json.loads - parses JSON text
        """
        return json.loads((self.ctx.out / "pipeline" / f"{name}.json").read_text(encoding="utf-8"))


class JobTests(RunBase):
    """One job."""

    def test_the_word_and_the_exit_code_of_a_job_follow_its_mode(self):
        """A gate job that does not pass exits 1 and a report job that finds problems exits 2.

        A job that could not run exits 0 as a report job and 1 as a gate job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            run.outcome - Turn what a job returned into the word for its result and its exit code.
        """
        self.assertEqual([run.outcome("gate", raw) for raw in (0, 1, 127, 9)], [("passed", 0), ("failed", 1), ("did not run", 1), ("failed", 1)])
        self.assertEqual([run.outcome("report", raw) for raw in (0, 1, 127, 9)], [("passed", 0), ("warning", 2), ("did not run", 0), ("warning", 2)])

    def test_a_job_leaves_a_log_of_what_it_said_and_a_result_that_says_how_it_went(self):
        """What the job says is shown and kept in ci-out/logs, and ci-out/pipeline holds its result.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            self.assertEqual
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            self.job - Find a job of the pipeline as it runs.
            self.assertIn
            self.read
            self.assertIsInstance
            self.assertRegex
        """
        def speak(ctx: jobs.Ctx) -> int:
            """Say one line and fail.

            Inputs:
                ctx: the context.
            Returns:
                1.
            Calls:
                ctx.emit - shows a line
            """
            ctx.emit("a finding")
            return 1

        with mock.patch.dict(run.FUNCTIONS, {"ruff": speak}):
            self.assertEqual(run.run_job(self.ctx, self.job("ruff")), 1)
        log = (self.ctx.out / "logs" / "ruff.log").read_text(encoding="utf-8")
        self.assertEqual(log.splitlines(), ["== ruff (unit-test, gate)", "a finding", "== ruff: failed"])
        self.assertIn("a finding", self.lines)
        got = self.read("ruff")
        self.assertEqual({key: got[key] for key in ("job", "stage", "mode", "status", "exit", "raw", "log")},
                         {"job": "ruff", "stage": "unit-test", "mode": "gate", "status": "failed", "exit": 1, "raw": 1, "log": "ci-out/logs/ruff.log"})
        self.assertIsInstance(got["seconds"], float)
        self.assertRegex(got["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_a_job_that_breaks_is_a_failed_job_with_a_result_and_never_a_run_without_one(self):
        """A mistake in JDUB's own code is a failed job with its trace shown, and a JdubError is one line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ValueError
            JdubError
            mock.patch.dict
            self.assertEqual
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            self.job - Find a job of the pipeline as it runs.
            self.assertTrue
            self.read
            self.assertIn
        """
        def explode(ctx: jobs.Ctx) -> int:
            """Fail with a mistake.

            Inputs:
                ctx: the context.
            Returns:
                Nothing.
            Calls:
                None.
            """
            raise ValueError("a bug")

        def refuse(ctx: jobs.Ctx) -> int:
            """Fail with a refusal.

            Inputs:
                ctx: the context.
            Returns:
                Nothing.
            Calls:
                JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            """
            raise JdubError("it cannot be done")

        with mock.patch.dict(run.FUNCTIONS, {"tests": explode, "ruff": refuse}):
            self.assertEqual(run.run_job(self.ctx, self.job("tests")), 1)
            self.assertEqual(run.run_job(self.ctx, self.job("ruff")), 1)
        self.assertTrue(any("mistake in JDUB itself" in line for line in self.lines))
        self.assertTrue(any("ValueError: a bug" in line for line in self.lines))
        self.assertEqual(self.read("tests")["status"], "failed")
        self.assertIn("jdub: ruff failed: it cannot be done", self.lines)

    def test_a_report_job_that_could_not_run_is_recorded_as_such_and_does_not_fail_the_run(self):
        """Exit code 0 and the status did not run, which the gate lists as a warning.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            self.assertEqual
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            self.job - Find a job of the pipeline as it runs.
            self.read
        """
        def absent(ctx: jobs.Ctx) -> int:
            """Say that a program is missing.

            Inputs:
                ctx: the context.
            Returns:
                127.
            Calls:
                None.
            """
            return 127

        with mock.patch.dict(run.FUNCTIONS, {"opengrep": absent}):
            self.assertEqual(run.run_job(self.ctx, self.job("opengrep")), 0)
        self.assertEqual(self.read("opengrep")["status"], "did not run")

    def test_a_job_that_has_no_code_is_refused_by_name(self):
        """A job of the shared file that JDUB has no code for ends with a line that lists the jobs it has.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
            dataclasses.replace - copies a dataclass with changes
            self.job - Find a job of the pipeline as it runs.
        """
        import dataclasses
        with self.assertRaisesRegex(JdubError, "the job nothing has no code in JDUB; the jobs that have are"):
            run.run_job(self.ctx, dataclasses.replace(self.job("ruff"), name="nothing"))


class GateTests(RunBase):
    """What the gate judges."""

    def settle(self, **status: str) -> None:
        """Write the result of every judged job, passed unless said, and the reports the jobs declare.

        Inputs:
            status: job name (dashes as underscores) to the word of its result.
        Returns:
            Nothing.
        Calls:
            run.judged - List the jobs that the gate judges.
            json.dumps - writes JSON text
            run.where - Find the file that a job's artifact names inside the folder of the reports.
        """
        folder = self.ctx.out / "pipeline"
        folder.mkdir(parents=True, exist_ok=True)
        for job in run.judged(self.ctx):
            word = status.get(job.name.replace("-", "_"), "passed")
            if word != "no result":
                (folder / f"{job.name}.json").write_text(json.dumps({"job": job.name, "status": word, "seconds": 1.5, "log": f"ci-out/logs/{job.name}.log"}), encoding="utf-8")
            for artifact in job.artifacts:
                if not artifact.endswith("?"):
                    run.where(self.ctx, artifact).parent.mkdir(parents=True, exist_ok=True)
                    run.where(self.ctx, artifact).write_text("{}", encoding="utf-8")

    def verdict(self) -> Dict[str, Any]:
        """Read what the gate wrote.

        Inputs:
            None.
        Returns:
            The content of gate.json.
        Calls:
            json.loads - parses JSON text
        """
        return json.loads((self.ctx.out / "gate.json").read_text(encoding="utf-8"))

    def test_when_every_job_passed_the_gate_passes_and_writes_its_two_files(self):
        """gate.json and gate.md say passed, list the twelve jobs judged, and say what is not judged yet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            self.assertEqual
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.verdict - Read what the gate wrote.
            self.assertTrue
            self.assertIn
        """
        self.settle()
        self.assertEqual(run.gate_job(self.ctx), 0)
        got = self.verdict()
        self.assertEqual((got["passed"], got["failed"], got["warnings"]), (True, [], []))
        self.assertEqual([row["job"] for row in got["jobs"]], USED[:-1])
        sheet = (self.ctx.out / "gate.md").read_text(encoding="utf-8")
        self.assertTrue(sheet.startswith("# Gate: passed\n"))
        self.assertIn("| ruff | unit-test | gate | passed | 1.5 |", sheet)
        self.assertIn("does not yet judge what the scanners found", sheet)

    def test_a_gate_job_that_failed_did_not_run_or_left_nothing_fails_the_gate(self):
        """Each of the three is a failure, listed with the log of the job when there is one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            self.assertEqual
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.verdict - Read what the gate wrote.
            self.assertFalse
            self.assertTrue
            self.assertIn
        """
        self.settle(tests="failed", ruff="did not run", gitleaks="no result")
        self.assertEqual(run.gate_job(self.ctx), 1)
        got = self.verdict()
        self.assertFalse(got["passed"])
        self.assertEqual(got["failed"], ["tests: failed (see ci-out/logs/tests.log)", "ruff: did not run (see ci-out/logs/ruff.log)", "gitleaks: no result"])
        self.assertTrue((self.ctx.out / "gate.md").read_text(encoding="utf-8").startswith("# Gate: FAILED\n"))
        self.assertIn("FAILED  tests: failed (see ci-out/logs/tests.log)", self.lines)

    def test_a_report_job_that_found_problems_or_did_not_run_is_a_warning_and_the_gate_passes(self):
        """Warnings are listed and counted, and they do not fail the gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            self.assertEqual
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.verdict - Read what the gate wrote.
            self.assertTrue
        """
        self.settle(opengrep="warning", grype_source="did not run", checkov="no result")
        self.assertEqual(run.gate_job(self.ctx), 0)
        got = self.verdict()
        self.assertTrue(got["passed"])
        self.assertEqual(got["warnings"], ["checkov: no result", "opengrep: warning (see ci-out/logs/opengrep.log)",
                                           "grype-source: did not run (see ci-out/logs/grype-source.log)"])

    def test_a_report_a_job_declared_and_did_not_leave_is_a_warning(self):
        """A job that passed without the file the pipeline file says it leaves gets a warning.

        A file marked with a question mark may be missing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            self.assertEqual
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.verdict - Read what the gate wrote.
        """
        self.settle()
        (self.ctx.out / "ruff.json").unlink()
        self.assertEqual(run.gate_job(self.ctx), 0)
        self.assertEqual(self.verdict()["warnings"], ["ruff: it left no ci-out/ruff.json"])

    def test_a_job_that_is_off_for_this_run_is_not_judged(self):
        """With the mode of a job set to off in the environment the gate does not look for its result.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            dataclasses.replace - copies a dataclass with changes
            self.assertEqual
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.assertNotIn
            self.verdict - Read what the gate wrote.
        """
        import dataclasses
        self.settle(ruff="no result")
        off = dataclasses.replace(self.ctx, env={**self.ctx.env, "SCANNER_RUFF": "off"})
        self.assertEqual(run.gate_job(off), 0)
        self.assertNotIn("ruff", [row["job"] for row in self.verdict()["jobs"]])

    def test_the_scan_of_the_images_is_judged_only_in_a_run_that_asked_for_images(self):
        """The scan of the images is judged only in a run that asked for images.

        Without images the gate does not know the job; with them an unfinished scan is a warning, and a failure once the run makes it a gate job.

        A scan that did not run fails the gate in the same way, so that no release goes out without it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            run.judged - List the jobs that the gate judges.
            dataclasses.replace - copies a dataclass with changes
            self.settle - Write the result of every judged job, passed unless said, and the reports the jobs declare.
            run.gate_job - Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.
            self.verdict - Read what the gate wrote.
        """
        import dataclasses
        self.assertEqual([job.name for job in run.judged(self.ctx) if job.group], [])
        self.ctx = dataclasses.replace(self.ctx, env={**self.ctx.env, "PIPELINE_IMAGES": "true"})
        self.assertEqual([job.name for job in run.judged(self.ctx) if job.group], LEGS)
        self.settle(neuvector_k3s="failed")
        self.assertEqual(run.gate_job(self.ctx), 0)
        self.assertEqual([line.split(":")[0] for line in self.verdict()["warnings"]], ["neuvector-k3s"])
        self.ctx = dataclasses.replace(self.ctx, env={**self.ctx.env, "PIPELINE_MODE_NEUVECTOR": "gate"})
        self.settle(neuvector_k3s="failed", neuvector_garage="failed")
        self.assertEqual(run.gate_job(self.ctx), 1)
        self.assertEqual([line.split(":")[0] for line in self.verdict()["failed"]], ["neuvector-k3s", "neuvector-garage"])
        self.settle(neuvector_system="did not run")
        self.assertEqual(run.gate_job(self.ctx), 1)
        self.assertEqual(self.verdict()["failed"][0].split(" ")[0], "neuvector-system:")


class PipelineTests(RunBase):
    """A whole run."""

    def plan(self, **codes: int) -> List[str]:
        """Replace every job by one that writes its name down, leaves its reports and returns the code given.

        Inputs:
            codes: job name (dashes as underscores) to what it returns (default 0).
        Returns:
            The list that the names are written into, in the order the jobs start.
        Calls:
            run.where
            run.judged - List the jobs that the gate judges.
            mock.patch.dict
            self.addCleanup
        """
        order: List[str] = []

        def make(job: Any, code: int) -> Callable[[jobs.Ctx], int]:
            """Make the stand-in for one job.

            Inputs:
                job: the job.
                code: what it returns.
            Returns:
                The function.
            Calls:
                None.
            """
            def stand_in(ctx: jobs.Ctx) -> int:
                """Write the name down, leave the declared reports unless the job could not run, and return the code.

                Inputs:
                    ctx: the context.
                Returns:
                    The code.
                Calls:
                    order.append
                    run.where - Find the file that a job's artifact names inside the folder of the reports.
                    Path.write_text
                """
                order.append(job.name)
                for artifact in () if code == 127 else job.artifacts:
                    if not artifact.endswith("?"):
                        run.where(ctx, artifact).write_text("{}", encoding="utf-8")
                return code
            return stand_in

        stand_ins = {job.name: make(job, codes.get(job.name.replace("-", "_"), 0)) for job in run.judged(self.ctx)}
        patch = mock.patch.dict(run.FUNCTIONS, stand_ins)
        patch.start()
        self.addCleanup(patch.stop)
        return order

    def test_every_job_runs_in_the_order_of_the_stages_and_the_gate_judges_them(self):
        """The jobs start in stage order, each leaves a result, and the run ends with the code of the gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertTrue
            json.loads - parses JSON text
        """
        order = self.plan()
        self.assertEqual(run.pipeline(self.ctx, []), 0)
        self.assertEqual(order, USED[:-1])
        self.assertEqual(sorted(p.stem for p in (self.ctx.out / "pipeline").glob("*.json")), sorted(USED))
        self.assertTrue(json.loads((self.ctx.out / "gate.json").read_text(encoding="utf-8"))["passed"])

    def test_a_failed_gate_job_stops_the_stages_after_its_own_but_not_its_own_and_the_gate_still_runs(self):
        """The jobs of the same stage still run, the later stages do not start, and the gate fails.

        The jobs that did not start are listed as having left no result.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertIn
            json.loads - parses JSON text
            self.read
        """
        order = self.plan(code_rules=1)
        self.assertEqual(run.pipeline(self.ctx, []), 1)
        self.assertEqual(order, ["definition", "code-rules", "yamllint", "checkov", "sbom-source"])
        self.assertIn("-- tests did not start: a gate job of an earlier stage failed", self.lines)
        failed = json.loads((self.ctx.out / "gate.json").read_text(encoding="utf-8"))["failed"]
        self.assertEqual(failed[0].split(" ")[0], "code-rules:")
        self.assertIn("tests: no result", failed)
        self.assertEqual(self.read("code-rules")["status"], "failed")

    def test_a_report_job_that_found_problems_does_not_stop_the_run(self):
        """Exit code 2 of a report job is a warning: every later job runs and the gate passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            json.loads - parses JSON text
        """
        order = self.plan(yamllint=1, opengrep=1)
        self.assertEqual(run.pipeline(self.ctx, []), 0)
        self.assertEqual(order, USED[:-1])
        got = json.loads((self.ctx.out / "gate.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(w.split(":")[0] for w in got["warnings"]), ["opengrep", "yamllint"])

    def test_a_run_that_asks_for_images_scans_them_after_the_scans_of_the_files_and_before_the_end_to_end_test(self):
        """A run that asks for images scans them after the scans of the files.

        The scan of each image is one more job of the run, in its stage, and the gate judges them with the rest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            dataclasses.replace - copies a dataclass with changes
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.read
        """
        import dataclasses
        self.ctx = dataclasses.replace(self.ctx, env={**self.ctx.env, "PIPELINE_IMAGES": "true"})
        order = self.plan()
        self.assertEqual(run.pipeline(self.ctx, []), 0)
        self.assertEqual(order, ASKED[:-1])
        self.assertEqual([self.read(name)["status"] for name in BUILD + SCANS + LEGS], ["passed"] * len(BUILD + SCANS + LEGS))

    def test_a_scan_of_the_images_that_did_not_finish_is_a_warning_in_a_rehearsal_and_stops_a_release(self):
        """A scan of the images that did not finish is a warning, or stops a release.

        As a report job it lets the later jobs run and the gate pass; as a gate job (a release) it stops the stages after its own and fails the gate.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            dataclasses.replace - copies a dataclass with changes
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.read
            self.assertIn
            self.lines.clear
            json.loads - parses JSON text
        """
        import dataclasses
        self.ctx = dataclasses.replace(self.ctx, env={**self.ctx.env, "PIPELINE_IMAGES": "true"})
        order = self.plan(neuvector_garage=1)
        self.assertEqual(run.pipeline(self.ctx, []), 0)
        self.assertEqual([self.read(name)["status"] for name in LEGS], ["passed", "passed", "warning", "passed", "passed"])
        self.assertIn("nuclei", order)
        self.ctx = dataclasses.replace(self.ctx, env={**self.ctx.env, "PIPELINE_MODE_NEUVECTOR": "gate"})
        order.clear()
        self.lines.clear()
        self.assertEqual(run.pipeline(self.ctx, []), 1)
        self.assertEqual(order, ASKED[:-2])
        self.assertIn("-- nuclei did not start: a gate job of an earlier stage failed", self.lines)
        failed = json.loads((self.ctx.out / "gate.json").read_text(encoding="utf-8"))["failed"]
        self.assertEqual(failed[0].split(" ")[0], "neuvector-garage:")

    def test_named_jobs_run_alone_without_the_gate_and_an_unknown_name_is_refused(self):
        """With names only those jobs run, and a name that is not a job that runs lists the ones that are.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            self.assertEqual
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertFalse
            self.assertRaisesRegex
        """
        order = self.plan(ruff=1)
        self.assertEqual(run.pipeline(self.ctx, ["ruff", "tests"]), 1)
        self.assertEqual(order, ["tests", "ruff"])
        self.assertFalse((self.ctx.out / "gate.json").exists())
        with self.assertRaisesRegex(JdubError, "hadolint is not a job that runs; the jobs are definition, code-rules"):
            run.pipeline(self.ctx, ["hadolint"])

    def test_a_new_run_takes_away_the_results_of_the_one_before(self):
        """A result or a verdict from an earlier run is gone before the first job starts.

        So the gate never judges old results.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertFalse
        """
        self.plan()
        old = self.ctx.out / "pipeline"
        old.mkdir()
        (old / "old.json").write_text("{}", encoding="utf-8")
        (self.ctx.out / "ruff.json").write_text("[]", encoding="utf-8")
        run.pipeline(self.ctx, ["tests"])
        self.assertFalse((old / "old.json").exists())
        self.assertFalse((self.ctx.out / "gate.json").exists())

    def test_a_run_that_cannot_clear_the_old_results_stops_before_any_job_starts(self):
        """A leftover that cannot be removed ends the run with a message that names it and says what to do.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            PermissionError
            mock.patch
            self.assertRaisesRegex
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertEqual
        """
        order = self.plan()
        (self.ctx.out / "ruff.json").write_text("[]", encoding="utf-8")
        refuse = PermissionError(1, "Operation not permitted")
        with mock.patch("pathlib.Path.unlink", side_effect=refuse), self.assertRaisesRegex(JdubError, r"is left from an earlier run and cannot be removed \(Operation not permitted\): remove it, or set CI_OUT"):
            run.pipeline(self.ctx, [])
        self.assertEqual(order, [])
        (self.ctx.out / "pipeline").mkdir()
        (self.ctx.out / "pipeline" / "old.json").write_text("{}", encoding="utf-8")
        with mock.patch("shutil.rmtree", side_effect=refuse), self.assertRaisesRegex(JdubError, "ci-out/pipeline is left from an earlier run"):
            run.pipeline(self.ctx, [])
        self.assertEqual(order, [])

    def test_the_status_lists_every_job_of_the_last_run_and_the_verdict(self):
        """Before any run it says there is none; after one it has a line for each job and the verdict.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            run.status - Show how the last run went: each job, how it ended, how long it took, and the verdict of the gate.
            self.lines.clear
            self.plan - Replace every job by one that writes its name down, leaves its reports and returns the code given.
            run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
            self.assertTrue
        """
        self.assertEqual(run.status(self.ctx), 0)
        self.assertEqual(self.lines, ["no run is recorded in this folder yet: ./ci/run.sh pipeline starts one"])
        self.lines.clear()
        self.plan(yamllint=1)
        run.pipeline(self.ctx, [])
        self.lines.clear()
        run.status(self.ctx)
        self.assertEqual(len(self.lines), 1 + 14 + 1)
        self.assertTrue(any(line.startswith("yamllint") and "warning" in line for line in self.lines))
        self.assertTrue(any(line.startswith("gate") and "passed" in line for line in self.lines))
        self.assertTrue(self.lines[-1].startswith("gate: passed at "))


if __name__ == "__main__":
    unittest.main()
