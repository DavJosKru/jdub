"""The command jdub ci, run the way the command line runs it: what it lists, what it refuses and says, and what it leaves in the repository."""
import json
import sys
import unittest
from typing import List
from unittest import mock

from tests import support
from jdub.ci import cli as ci

USED = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", "tests", "shell-syntax", "shellcheck", "ruff", "gitleaks", "opengrep",
        "grype-source", "nuclei", "gate"]
LEGS = ["neuvector-k3s", "neuvector-registry", "neuvector-garage", "neuvector-coredns", "neuvector-system"]
BUILD = ["build-image"]     # the job that makes JDUB's own image, which a run that asks for images adds
SCANS = ["image-secrets", "grype", "sbom", "image-unauthorized", "image-hardening", "neuvector-scan"]     # the jobs that scan that image
ASKED = USED[:5] + BUILD + USED[5:12] + SCANS + LEGS + USED[12:]     # the jobs of a run that asks for images


def table_rows(out: str) -> List[List[str]]:
    """Split the table that jdub ci list prints into rows of words.

    Inputs:
        out: what the command printed.
    Returns:
        The rows up to the first empty line, which ends the table; the notes under it are not rows.
    Calls:
        None.
    """
    rows: List[List[str]] = []
    for line in out.splitlines():
        if not line.strip():
            break
        rows.append(line.split())
    return rows


class CiCommandTests(unittest.TestCase):
    """jdub ci in a copy of the files it reads."""

    def setUp(self):
        """Copy the files the pipeline reads.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(parts=("vars", "pipelines", "bundles"))
        self.addCleanup(self.lab.close)

    def test_list_shows_the_jobs_that_run_with_their_stage_mode_and_tools(self):
        """One row for each of the fourteen jobs in stage order, with a dash where no program is needed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            table_rows - Split the table that jdub ci list prints into rows of words.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.lab.cli("ci", "list")
        rows = table_rows(out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(rows[0], ["job", "stage", "mode", "tools"])
        self.assertEqual([row[0] for row in rows[1:]], USED)
        self.assertIn(["gitleaks", "sca", "gate", "gitleaks"], rows)
        self.assertIn(["opengrep", "sca", "report", "opengrep"], rows)
        self.assertIn(["definition", ".pre", "gate", "-"], rows)
        self.assertIn(["nuclei", "e2e", "report", "nuclei", "nuclei-templates"], rows)

    def test_the_environment_changes_the_mode_of_one_job_for_one_run(self):
        """PIPELINE_MODE_RUFF=report makes ruff a report job, and SCANNER_GITLEAKS=off drops gitleaks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            table_rows - Split the table that jdub ci list prints into rows of words.
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        code, out, err = self.lab.cli("ci", "list", PIPELINE_MODE_RUFF="report", SCANNER_GITLEAKS="off")
        rows = table_rows(out)
        self.assertEqual(code, 0, err)
        self.assertIn(["ruff", "unit-test", "report", "python"], rows)
        self.assertNotIn("gitleaks", [row[0] for row in rows])

    def test_list_names_the_jobs_that_wait_for_images_and_image_puts_them_in_the_table(self):
        """A note under the table names the jobs of the images, and --image adds them to the table.

        Under the table one line names them and another says that neuvector runs all of them; with --image each is a row in the stage of the scans, and the environment can make
        them gate jobs, all at once by the name of the group or one by one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
            table_rows - Split the table that jdub ci list prints into rows of words.
            self.assertNotIn
        """
        code, out, err = self.lab.cli("ci", "list")
        self.assertEqual((code, err), (0, ""))
        self.assertIn(f"jobs that run only when a run asks for images (--image; Docker and a network are needed): {', '.join(BUILD + SCANS + LEGS)}", out.splitlines())
        self.assertIn(f"neuvector: one job for each image ({', '.join(LEGS)}); jdub ci job neuvector --image runs all of them in one go", out.splitlines())
        code, out, err = self.lab.cli("ci", "list", "--image")
        rows = table_rows(out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([row[0] for row in rows[1:]], ASKED)
        for leg in LEGS + ["neuvector-scan"]:
            self.assertIn([leg, "scan-image", "report", "-"], rows)
        self.assertIn(["build-image", "build", "report", "-"], rows)
        self.assertIn(["grype", "scan-image", "report", "grype"], rows)
        self.assertIn(["sbom", "scan-image", "report", "syft"], rows)
        self.assertIn(["image-secrets", "scan-image", "report", "gitleaks"], rows)
        self.assertNotIn("only when a run asks for images", out)
        code, out, err = self.lab.cli("ci", "list", "--image", PIPELINE_MODE_NEUVECTOR="gate", PIPELINE_MODE_NEUVECTOR_GARAGE="report")
        self.assertEqual(code, 0, err)
        modes = {row[0]: row[2] for row in table_rows(out)}
        self.assertEqual({leg: modes[leg] for leg in LEGS}, {**{leg: "gate" for leg in LEGS}, "neuvector-garage": "report"})

    def test_a_job_that_waits_for_images_is_refused_without_the_flag_and_the_message_says_how_to_ask(self):
        """jdub ci job neuvector, and the job of one image, explain what to add, and start nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        for name in ("neuvector", "neuvector-k3s"):
            code, out, err = self.lab.cli("ci", "job", name)
            self.assertEqual((code, out), (1, ""))
            self.assertIn(f"the job {name} runs only when a run asks for images: jdub ci job {name} --image", err)
            self.assertFalse((self.lab.root / "ci-out").exists())

    def test_a_job_of_one_image_and_the_job_of_all_are_found_by_name_and_a_job_that_is_off_says_so(self):
        """With --image the job of one image and the job of all of them are found by name.

        Turned off, each says that it is off, and not that images must be asked for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ci.find - Find a job that runs, or say why it does not.
            self.assertEqual
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertIn
            self.assertNotIn
            self.assertFalse
        """
        asked = {"PIPELINE_IMAGES": "true"}
        one = ci.find(self.lab.cfg, {**asked, "PIPELINE_MODE_NEUVECTOR": "gate"}, "neuvector-garage")
        self.assertEqual((one.name, one.leg, one.mode), ("neuvector-garage", "garage", "gate"))
        every = ci.find(self.lab.cfg, asked, "neuvector")
        self.assertEqual((every.name, every.mode, every.command), ("neuvector", "report", "bash ci/run.sh job neuvector"))
        for name, off in (("neuvector-garage", "PIPELINE_MODE_NEUVECTOR_GARAGE"), ("neuvector", "PIPELINE_MODE_NEUVECTOR")):
            code, out, err = self.lab.cli("ci", "job", name, "--image", **{off: "off"})
            self.assertEqual((code, out), (1, ""))
            self.assertIn(f"the job {name} is off for this run: pipelines/definition.yaml or ", err)
            self.assertIn(off, err)
            self.assertNotIn("runs only when a run asks for images", err)
        self.assertFalse((self.lab.root / "ci-out").exists())

    def test_list_all_adds_the_jobs_jdub_does_not_run_and_the_reason_for_each(self):
        """The twenty-two other jobs of the shared file follow, each with the reason the definition gives.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        code, out, err = self.lab.cli("ci", "list", "--all")
        lines = out.splitlines()
        self.assertEqual((code, err), (0, ""))
        later = lines[lines.index("jobs of the shared pipeline that JDUB does not run, and why:") + 1:]
        self.assertEqual(len(later), 20)
        self.assertTrue(all(line.startswith("  ") and ": " in line for line in later))
        self.assertIn("  hadolint: it lints Dockerfiles", "\n".join(later))

    def test_a_job_that_is_off_is_refused_with_its_reason_and_an_unknown_one_with_the_list(self):
        """The first message carries the reason from the definition and the second lists the jobs that run.

        Neither starts anything.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        code, out, err = self.lab.cli("ci", "job", "hadolint")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("the job hadolint does not run here: it lints Dockerfiles", err)
        code, out, err = self.lab.cli("ci", "job", "nothing")
        self.assertEqual(code, 1)
        self.assertIn("there is no job called nothing; the jobs that run are definition, code-rules,", err)
        self.assertFalse((self.lab.root / "ci-out").exists())

    def test_job_wants_exactly_one_name(self):
        """With no name, or two, the command says how to ask.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        for words in (("ci", "job"), ("ci", "job", "ruff", "tests")):
            code, out, err = self.lab.cli(*words)
            self.assertEqual(code, 1, words)
            self.assertIn("name one job: jdub ci job NAME", err)

    def test_scan_wants_images_and_is_one_of_the_actions_of_the_parser(self):
        """With no image, jdub ci scan says how to ask; the parser knows the action without a job or flag.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.lab.cli("ci", "scan")
        self.assertEqual(code, 1)
        self.assertIn("name the images to scan: jdub ci scan IMAGE...", err)
        code, out, err = self.lab.cli("ci", "--help")
        self.assertIn("scan IMAGE...", out)

    def test_an_action_that_does_not_exist_is_refused_by_the_parser(self):
        """The parser lists the actions there are and the command ends with exit code 2.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.lab.cli("ci", "build")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice: 'build'", err)

    def test_export_writes_the_files_and_check_says_whether_they_are_up_to_date(self):
        """Before the files exist the check lists them and exits 1; after export it exits 0.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        code, out, err = self.lab.cli("ci", "export", "--check")
        self.assertEqual(code, 1)
        self.assertIn(".github/workflows/pipeline.yml is missing: ./ci/run.sh export github writes it", out)
        self.assertEqual(self.lab.cli("ci", "export", "github")[:2], (0, "wrote .github/workflows/pipeline.yml\n"))
        self.assertEqual(self.lab.cli("ci", "export", "--check")[0], 1)
        code, out, err = self.lab.cli("ci", "export")
        self.assertEqual((code, out.splitlines()), (0, ["wrote .github/workflows/pipeline.yml", "wrote .gitea/workflows/pipeline.yaml", "wrote .gitlab-ci.yml"]))
        self.assertEqual(self.lab.cli("ci", "export", "--check")[:2], (0, "the files of the forges are up to date\n"))
        self.assertTrue((self.lab.root / ".gitlab-ci.yml").is_file())

    def test_export_of_a_forge_that_does_not_exist_names_the_ones_that_do(self):
        """The message lists the three forges, and nothing is written.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
            self.assertFalse
        """
        code, out, err = self.lab.cli("ci", "export", "bitbucket")
        self.assertEqual(code, 1)
        self.assertIn("bitbucket: the forges are github, gitea, gitlab, or all", err)
        self.assertFalse((self.lab.root / ".github").exists())

    def test_status_says_so_when_nothing_has_run_and_shows_a_job_after_it_ran(self):
        """With no results it says no run is recorded; after one job it lists every job.

        The gate is said not to have run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            json.loads - parses JSON text
            self.assertIn
        """
        self.assertEqual(self.lab.cli("ci", "status")[:2], (0, "no run is recorded in this folder yet: ./ci/run.sh pipeline starts one\n"))
        self.lab.cli("ci", "export")
        code, out, err = self.lab.cli("ci", "job", "definition")
        self.assertEqual(code, 0, out + err)
        got = json.loads((self.lab.root / "ci-out" / "pipeline" / "definition.json").read_text(encoding="utf-8"))
        self.assertEqual((got["job"], got["status"], got["exit"]), ("definition", "passed", 0))
        self.assertIn("== definition: passed", (self.lab.root / "ci-out" / "logs" / "definition.log").read_text(encoding="utf-8"))
        code, out, err = self.lab.cli("ci", "status")
        rows = [line.split() for line in out.splitlines()]
        self.assertEqual(code, 0)
        self.assertEqual([row[0] for row in rows[1:15]], USED)
        self.assertEqual(rows[1][:4], ["definition", ".pre", "gate", "passed"])
        self.assertEqual(rows[2][3:5], ["no", "result"])
        self.assertEqual(rows[-1], ["gate:", "it", "has", "not", "run"])

    def test_check_judges_the_definition_and_the_forge_files_without_starting_a_tool(self):
        """Missing forge files fail the check with exit code 1; with the files written it passes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        code, out, err = self.lab.cli("ci", "check")
        self.assertEqual(code, 1)
        self.assertIn(".gitlab-ci.yml is missing: ./ci/run.sh export gitlab writes it", out)
        self.assertIn("3 problem(s)", out)
        self.lab.cli("ci", "export")
        code, out, err = self.lab.cli("ci", "check")
        self.assertEqual(code, 0, out + err)

    def test_an_image_added_to_the_lock_gets_its_job_when_the_files_are_written_again(self):
        """The check fails when the lock has an image that the forge files have no job for.

        It passes once the files are written again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            json.loads - parses JSON text
            json.dumps - writes JSON text
            self.assertIn
            self.assertNotIn
        """
        self.lab.cli("ci", "export")
        self.assertEqual(self.lab.cli("ci", "check")[0], 0)
        path = self.lab.root / "bundles" / "lock.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["images"]["nginx"] = data["images"]["coredns"]
        path.write_text(json.dumps(data), encoding="utf-8")
        code, out, err = self.lab.cli("ci", "check")
        self.assertEqual(code, 1, out + err)
        self.assertIn(".github/workflows/pipeline.yml is not what the definition makes: ./ci/run.sh export github writes it again", out)
        pipeline = self.lab.root / ".github" / "workflows" / "pipeline.yml"
        self.assertNotIn("neuvector-nginx", pipeline.read_text(encoding="utf-8"))
        self.assertEqual(self.lab.cli("ci", "export")[0], 0)
        self.assertEqual(self.lab.cli("ci", "check")[0], 0)
        self.assertIn("  neuvector-nginx:\n", pipeline.read_text(encoding="utf-8"))

    def test_the_programs_of_the_lock_files_are_not_fetched_on_a_computer_they_are_not_built_for(self):
        """On another kind of computer the tools action stops with exit code 127 and says what to do instead.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        with mock.patch("jdub.toolbox.platform.system", return_value="Darwin"), mock.patch("jdub.toolbox.platform.machine", return_value="arm64"):
            code, out, err = self.lab.cli("ci", "tools", "gitleaks")
        self.assertEqual(code, 127)
        self.assertIn("built for Linux on x86-64, and this computer is Darwin arm64: run these jobs on a forge, or in WSL 2", out)

    def test_a_copy_of_jdub_without_the_pipeline_says_so_instead_of_failing_to_import(self):
        """The program of a release leaves the pipeline out; the command then says who it is for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            mock.patch.dict
            self.lab.cli - Run one jdub command in this process, as the command line would, and give what came of it.
            self.assertEqual
            self.assertIn
        """
        with mock.patch.dict(sys.modules, {"jdub.ci": None}):
            code, out, err = self.lab.cli("ci", "list")
        self.assertEqual(code, 1)
        self.assertIn("this copy of JDUB does not carry the pipeline", err)


if __name__ == "__main__":
    unittest.main()
