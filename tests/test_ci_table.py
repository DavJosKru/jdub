"""The table of the pipeline: the shared file is read, JDUB's definition picks its jobs, and the environment may change how one job runs for one run."""
import json
import unittest

from tests import support
from jdub import JdubError
from jdub.ci import table

USED = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", "tests", "shell-syntax", "shellcheck", "ruff", "gitleaks", "opengrep",
        "grype-source", "nuclei", "gate"]
LEGS = ["neuvector-k3s", "neuvector-registry", "neuvector-garage", "neuvector-coredns", "neuvector-system"]     # the job for each image, which a run that asks for images adds
BUILD = ["build-image"]     # the job that makes JDUB's own image, which such a run adds after the checks of the files
SCANS = ["image-secrets", "grype", "sbom", "image-unauthorized", "image-hardening", "neuvector-scan"]     # the jobs that scan that image, which such a run adds with the job for each image
ASKED = USED[:5] + BUILD + USED[5:12] + SCANS + LEGS + USED[12:]     # the jobs of a run that asks for images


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

    def test_a_job_of_the_shared_file_may_take_a_mode_and_a_when_from_the_definition(self):
        """A job that is on takes the mode and the when of its entry, and a bad one is refused.

        An entry with no mode keeps the mode of the shared file, and one with no when runs always.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
            table.used_of - Take the jobs of the shared file that the definition uses, with its changes to them.
            self.assertEqual
            self.assertRaisesRegex
        """
        jobs = table.parse("PIPELINE_STAGES=a b\none=a|cmd|gate|||\ntwo=b|cmd|report|||\nthree=b|cmd|gate|||\nfour=b|cmd|gate|||\n")[1]
        listed = {"one": {"use": True, "mode": "report", "when": "image"}, "two": {"use": True}, "three": {"use": False, "reason": "not yet"}, "four": {"use": True, "mode": "gate"}}
        got = table.used_of(jobs, listed)
        self.assertEqual([(job.name, job.mode, job.when) for job in got], [("one", "report", "image"), ("two", "report", ""), ("four", "gate", "")])
        self.assertEqual([(job.stage, job.command) for job in got], [("a", "cmd"), ("b", "cmd"), ("b", "cmd")], "the rest of the line is the one of the shared file")
        with self.assertRaisesRegex(JdubError, "the job one has the mode 'loud' and runs when ''"):
            table.used_of(jobs, {"one": {"use": True, "mode": "loud"}})
        with self.assertRaisesRegex(JdubError, "the job one has the mode 'gate' and runs when 'sometimes'"):
            table.used_of(jobs, {"one": {"use": True, "when": "sometimes"}})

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
            self.assertEqual([job.name for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": word})], ASKED)
        for word in ("", "0", "false", "no", "on"):
            self.assertFalse(table.images_asked({"PIPELINE_IMAGES": word}), word)
            self.assertEqual([job.name for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": word})], USED)
        self.assertFalse(table.images_asked({}))

    def test_a_job_for_each_image_is_made_from_the_own_section_and_a_group_job_stands_for_all_of_them(self):
        """A job with each: images is made for every image, and a group job stands for all of them.

        Each is named after the job and the image, with the image in its files.

        The group job is not one of them: it has the files of the entry without the image, and the name of the job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.own - Make the jobs that only JDUB runs, the ones under own in the definition.
            self.assertEqual
            table.groups - Make the jobs that run a whole group at once: the ones under own that have a job for each image.
        """
        entries = {"scan": {"stage": "sca", "mode": "report", "when": "image", "each": "images", "artifacts": "ci-out/scan-{leg}.json ci-out/scan/"},
                   "other": {"stage": "sca", "mode": "gate", "artifacts": "ci-out/other.json"}}
        made = table.own(entries, ["k3s", "garage", "system"])
        self.assertEqual([job.name for job in made], ["scan-k3s", "scan-garage", "scan-system", "other"])
        self.assertEqual([(job.group, job.leg) for job in made], [("scan", "k3s"), ("scan", "garage"), ("scan", "system"), ("", "")])
        self.assertEqual([job.command for job in made], ["bash ci/run.sh job scan-k3s", "bash ci/run.sh job scan-garage", "bash ci/run.sh job scan-system", "bash ci/run.sh job other"])
        self.assertEqual(made[1].artifacts, ("ci-out/scan-garage.json", "ci-out/scan/"))
        self.assertEqual({(job.stage, job.mode, job.when) for job in made[:3]}, {("sca", "report", "image")})
        whole = table.groups(entries)
        self.assertEqual([(job.name, job.group, job.leg, job.command, job.mode, job.when) for job in whole], [("scan", "", "", "bash ci/run.sh job scan", "report", "image")])
        self.assertEqual(whole[0].artifacts, ("ci-out/scan.json", "ci-out/scan/"))
        self.assertEqual([job.name for job in table.own({"other": entries["other"]}, ["k3s", "garage"])], ["other"], "a job without each is made once, whatever the images")

    def test_a_job_for_each_image_is_refused_with_no_image_a_name_that_cannot_be_one_or_a_wrong_each(self):
        """The own section says what is wrong: no image, a bad image name, or a word that is not images.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            table.own - Make the jobs that only JDUB runs, the ones under own in the definition.
        """
        entry = {"scan": {"stage": "sca", "mode": "report", "each": "images"}}
        with self.assertRaisesRegex(JdubError, "the own job scan has a job for each image, and there is no image"):
            table.own(entry, [])
        with self.assertRaisesRegex(JdubError, "the image K3S cannot be part of the name of a job"):
            table.own(entry, ["K3S"])
        with self.assertRaisesRegex(JdubError, "has a job for each 'nodes'"):
            table.own({"scan": {"stage": "sca", "mode": "report", "each": "nodes"}}, ["k3s"])

    def test_the_images_are_the_keys_of_the_lock_and_system_and_no_key_may_be_called_system(self):
        """The images are the keys of the lock in file order, then system; a key called system is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            table.images - Name the images JDUB uses: the ones bundles/lock.json pins, and the system images of k3s.
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertRaisesRegex
        """
        self.assertEqual(table.images(self.cfg), ["k3s", "registry", "garage", "coredns", "system"])
        lab = support.Lab(parts=("vars", "bundles"))
        self.addCleanup(lab.close)
        path = lab.root / "bundles" / "lock.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["images"]["system"] = data["images"]["registry"]
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(JdubError, "has an image called system"):
            table.images(lab.cfg)

    def test_the_mode_of_the_job_of_one_image_comes_from_its_own_variable_and_then_from_the_one_of_all(self):
        """The variable of an image decides for it, and the variable of the group for the others.

        PIPELINE_MODE_NEUVECTOR_K3S decides for k3s; PIPELINE_MODE_NEUVECTOR decides for every image that has no variable of its own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            table.override - Find the mode that the environment gives a job for one run.
            self.assertRaisesRegex
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        both = {"PIPELINE_MODE_NEUVECTOR": "gate", "PIPELINE_MODE_NEUVECTOR_K3S": "off"}
        self.assertEqual(table.override("neuvector-k3s", both, "neuvector"), "off")
        self.assertEqual(table.override("neuvector-garage", both, "neuvector"), "gate")
        self.assertEqual(table.override("neuvector-garage", {"SCANNER_NEUVECTOR": "report"}, "neuvector"), "report")
        self.assertEqual(table.override("neuvector-garage", both), "", "a job that is not one of a group does not hear the variable of the group")
        self.assertEqual(table.override("neuvector-garage", {}, "neuvector"), "")
        with self.assertRaisesRegex(JdubError, "PIPELINE_MODE_NEUVECTOR is 'loud'"):
            table.override("neuvector-garage", {"PIPELINE_MODE_NEUVECTOR": "loud"}, "neuvector")
        modes = {job.name: job.mode for job in table.chosen(self.pipe, {"PIPELINE_IMAGES": "true", **both})}
        self.assertEqual({name: modes.get(name) for name in LEGS}, {**{name: "gate" for name in LEGS}, "neuvector-k3s": None})

    def test_the_job_of_all_images_is_asked_for_by_name_and_only_by_a_run_that_asks_for_images(self):
        """table.whole gives the job of the group with the mode of the run, or nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            table.whole - Find the job that runs every job of a group at once, when the run asks for it.
            self.assertEqual
            self.assertIsNone
        """
        asked = {"PIPELINE_IMAGES": "true"}
        job = table.whole(self.pipe, "neuvector", asked)
        self.assertEqual((job.name, job.mode, job.group, job.artifacts), ("neuvector", "report", "", ("ci-out/neuvector.json", "ci-out/neuvector/")))
        self.assertEqual(table.whole(self.pipe, "neuvector", {**asked, "PIPELINE_MODE_NEUVECTOR": "gate"}).mode, "gate")
        self.assertIsNone(table.whole(self.pipe, "neuvector", {}), "images are not asked for")
        self.assertIsNone(table.whole(self.pipe, "neuvector", {**asked, "PIPELINE_MODE_NEUVECTOR": "off"}))
        self.assertIsNone(table.whole(self.pipe, "neuvector-k3s", asked), "a job of one image is not a group")
        self.assertIsNone(table.whole(self.pipe, "grype-source", asked))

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
