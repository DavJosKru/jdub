"""The table of the pipeline: the shared file is read, JDUB's definition picks its jobs, and the environment may change how one job runs for one run."""
import unittest

from tests import support
from jdub import JdubError
from jdub.ci import table

USED = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", "tests", "shell-syntax", "shellcheck", "ruff", "gitleaks", "opengrep",
        "grype-source", "nuclei", "gate"]


class TableTests(unittest.TestCase):
    """What the pipeline file and JDUB's definition make."""

    def setUp(self):
        """Read the settings of the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            table.load
        """
        self.cfg = support.repo_settings()
        self.pipe = table.load(self.cfg)

    def test_the_shared_file_is_read_whole(self):
        """The shared file gives its stages and its forty-one jobs, each with a mode that exists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
            self.assertEqual
            self.assertIn
        """
        settings, jobs = table.parse((self.cfg.root / "pipelines" / "shared" / "pipeline.env").read_text(encoding="utf-8"))
        self.assertEqual(len(jobs), 41)
        self.assertEqual(settings["PIPELINE_STAGES"].split()[:3], [".pre", "compliance-check", "build"])
        for job in jobs:
            self.assertIn(job.mode, table.MODES, job.name)
            self.assertIn(job.stage, settings["PIPELINE_STAGES"].split(), job.name)

    def test_the_jobs_that_run_are_the_ones_of_the_definition_in_stage_order(self):
        """The jobs that run are the fourteen of the definition, by stage and then by the order of the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        self.assertEqual([job.name for job in table.chosen(self.pipe, {})], USED)
        self.assertEqual(self.pipe.gate_stage, "gate")
        self.assertEqual(self.pipe.always, ("gate", "fix", "evidence"))

    def test_the_environment_changes_the_mode_of_one_job_for_one_run(self):
        """PIPELINE_MODE_NAME or SCANNER_NAME turns a job to gate, report or off for one run.

        The dashes of the job's name become underscores in the variable.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            self.assertEqual
            self.assertNotIn
        """
        got = {job.name: job.mode for job in table.chosen(self.pipe, {"PIPELINE_MODE_RUFF": "report", "SCANNER_SHELL_SYNTAX": "off", "SCANNER_GITLEAKS": "REPORT"})}
        self.assertEqual(got["ruff"], "report")
        self.assertEqual(got["gitleaks"], "report")
        self.assertNotIn("shell-syntax", got)
        self.assertEqual(got["tests"], "gate")

    def test_a_mode_that_is_not_one_is_refused_with_the_name_of_the_variable(self):
        """A variable that holds anything but gate, report or off stops the run and names itself.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        with self.assertRaisesRegex(JdubError, "PIPELINE_MODE_TESTS is 'loud'"):
            table.chosen(self.pipe, {"PIPELINE_MODE_TESTS": "loud"})

    def test_a_job_line_with_an_unknown_mode_is_refused_with_its_line_number(self):
        """The pipeline file is read strictly: a mode that is not gate, report or off is an error at that line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
        """
        with self.assertRaisesRegex(JdubError, "line 2: the job one has the mode 'maybe'"):
            table.parse("PIPELINE_STAGES=a b\none=a|cmd|maybe|||\n")

    def test_an_own_job_is_made_from_the_definition_and_refused_when_it_cannot_run(self):
        """An own job is made from the definition, and refused when it cannot run.

        A job under own gets the command of the runner, its files and when it runs; a mode or a when that does not exist names the job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.own - Make the jobs that only JDUB runs, the ones under own in the definition.
            self.assertEqual
            self.assertRaisesRegex
        """
        job = table.own({"scan": {"stage": "sca", "mode": "report", "when": "image", "artifacts": "ci-out/a.json ci-out/b/"}})[0]
        self.assertEqual((job.name, job.stage, job.mode, job.when, job.command), ("scan", "sca", "report", "image", "bash ci/run.sh job scan"))
        self.assertEqual(job.artifacts, ("ci-out/a.json", "ci-out/b/"))
        self.assertEqual(table.own({"scan": {"stage": "sca", "mode": "gate"}})[0].when, "")
        with self.assertRaisesRegex(JdubError, "the own job scan has the mode 'loud'"):
            table.own({"scan": {"stage": "sca", "mode": "loud"}})
        with self.assertRaisesRegex(JdubError, "runs when 'always'"):
            table.own({"scan": {"stage": "sca", "mode": "gate", "when": "always"}})

    def test_the_job_that_scans_images_waits_for_a_run_that_asks_for_them(self):
        """The job that scans images waits for a run that asks for them.

        Without PIPELINE_IMAGES the table leaves it out; with a word that means yes it stands in the stage of the scans.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            self.assertTrue
            table.images_asked - Say whether a run asks for the jobs that scan the images of a release.
            self.assertFalse
        """
        self.assertEqual([job.name for job in table.chosen(self.pipe, {})], USED)
        for word in ("1", "true", "TRUE", " yes "):
            self.assertTrue(table.images_asked({"PIPELINE_IMAGES": word}), word)
            self.assertEqual([job.name for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": word})], USED[:12] + ["neuvector"] + USED[12:])
        for word in ("", "0", "false", "no", "on"):
            self.assertFalse(table.images_asked({"PIPELINE_IMAGES": word}), word)
            self.assertEqual([job.name for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": word})], USED)
        self.assertFalse(table.images_asked({}))

    def test_a_job_waits_for_every_job_of_the_stages_before_its_own(self):
        """A job waits for the jobs of the earlier stages, and a job of the first stage waits for none.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
            self.assertEqual
            table.before - Name the jobs a job waits for: every job of the stages before its own.
        """
        jobs = table.chosen(self.pipe, {})
        by_name = {job.name: job for job in jobs}
        self.assertEqual(table.before(self.pipe, jobs, by_name["definition"]), [])
        self.assertEqual(table.before(self.pipe, jobs, by_name["code-rules"]), ["definition"])
        self.assertEqual(table.before(self.pipe, jobs, by_name["tests"]), ["definition", "code-rules", "yamllint", "checkov", "sbom-source"])
        self.assertEqual(table.before(self.pipe, jobs, by_name["gate"]), USED[:-1])

    def test_a_definition_that_cannot_be_read_says_which_files_were_meant(self):
        """A repository with no definition file gives one line that names both files.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.assertRaisesRegex
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        """
        lab = support.Lab(parts=("vars",))
        self.addCleanup(lab.close)
        with self.assertRaisesRegex(JdubError, "pipelines/shared/pipeline.env and pipelines/definition.yaml"):
            table.load(lab.cfg)


if __name__ == "__main__":
    unittest.main()
