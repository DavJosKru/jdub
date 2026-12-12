"""The files of the forges: they are what the definition makes, every action is pinned, and each job waits for the stages before its own."""
import re
import unittest
from typing import List

from tests import support
from jdub import JdubError
from jdub.ci import export

LEGS = ["neuvector-k3s", "neuvector-registry", "neuvector-garage", "neuvector-coredns", "neuvector-system"]     # the scan of each image
BUILD = ["build-image"]     # the job that makes JDUB's own image
SCANS = ["image-secrets", "grype", "sbom", "image-unauthorized", "image-hardening", "neuvector-scan"]     # the jobs that scan that image: they take the archive of the job that made it
USED = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", *BUILD, "tests", "shell-syntax", "shellcheck", "ruff", "gitleaks", "opengrep",
        "grype-source", *SCANS, *LEGS, "nuclei", "gate"]
REPORTS = ["yamllint", "checkov", "sbom-source", *BUILD, "opengrep", "grype-source", *SCANS, *LEGS, "nuclei"]
IMAGES = BUILD + SCANS + LEGS     # the jobs that run only when a run asks for images
UNIT = ["definition", "code-rules", "yamllint", "checkov", "sbom-source", "tests", "shell-syntax", "shellcheck", "ruff"]


def committed(forge: str) -> str:
    """Read the file of a forge as it is in the repository.

    Inputs:
        forge: github, gitea or gitlab.
    Returns:
        Its text.
    Calls:
        None.
    """
    return (support.REPO / export.FILES[forge]).read_text(encoding="utf-8")


def block(text: str, name: str, indent: int = 2) -> List[str]:
    """Take the lines of one job out of a file.

    Inputs:
        text: the file.
        name: the job.
        indent: how far the names of the jobs are indented: 2 in a GitHub or Gitea workflow, 0 in the GitLab file.
    Returns:
        The lines from the name of the job to the line before the next job.
    Calls:
        re.match - matches a pattern at the start of text
    """
    lines = text.splitlines()
    pad = " " * indent
    start = lines.index(f"{pad}{name}:")
    stop = next((i for i in range(start + 1, len(lines)) if re.match(rf"^{pad}[A-Za-z][\w.-]*:$", lines[i])), len(lines))
    return lines[start:stop]


def names(text: str, indent: int = 2) -> List[str]:
    """List the jobs of a file, in the order they are written.

    Inputs:
        text: the file.
        indent: how far the names of the jobs are indented.
    Returns:
        The names that follow the line jobs: (GitHub, Gitea) or the ones that have a stage (GitLab).
    Calls:
        re.match - matches a pattern at the start of text
    """
    lines = text.splitlines()
    if indent:
        return [m[1] for m in (re.match(r"^  ([a-z][\w-]*):$", line) for line in lines[lines.index("jobs:"):]) if m]
    return [lines[i][:-1] for i in range(len(lines) - 1) if re.match(r"^[a-z][\w-]*:$", lines[i]) and lines[i + 1].startswith("  stage: ")]


def needs(lines: List[str]) -> List[str]:
    """Read the jobs a GitHub or Gitea job waits for.

    Inputs:
        lines: the lines of the job.
    Returns:
        The names in its needs line; none when it has none.
    Calls:
        re.match - matches a pattern at the start of text
    """
    found = [re.match(r"^    needs: \[(.*)\]$", line) for line in lines]
    return next((m[1].split(", ") for m in found if m), [])


class CommittedTests(unittest.TestCase):
    """The three files that are in the repository."""

    def test_the_committed_files_are_what_the_definition_makes(self):
        """None of the three is missing or different from what the definition produces.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            export.problems - Say how the files of the forges differ from what the definition makes.
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
        """
        self.assertEqual(export.problems(support.repo_settings()), [])

    def test_each_file_lists_the_jobs_once_in_stage_order(self):
        """The workflows and the GitLab file name the same jobs; GitLab has the seven stages that hold them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            names - List the jobs of a file, in the order they are written.
            committed - Read the file of a forge as it is in the repository.
            re.findall - lists every pattern match
        """
        for forge in ("github", "gitea"):
            self.assertEqual(names(committed(forge)), USED, forge)
        gitlab = committed("gitlab")
        self.assertEqual(names(gitlab, 0), USED)
        self.assertEqual(re.findall(r"^  - (.+)$", gitlab.split("stages:\n")[1].split("variables:")[0], re.M), ["compliance-check", "build", "unit-test", "sca", "scan-image", "e2e", "gate"])

    def test_every_action_a_workflow_uses_is_pinned_to_a_full_commit(self):
        """Each action is named by a full commit with its release in a comment, and no other is used.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            committed - Read the file of a forge as it is in the repository.
            self.assertEqual
            re.sub - replaces pattern matches
            self.assertRegex
        """
        for forge in ("github", "gitea"):
            used = re.findall(r"^\s+uses: (.*)$", committed(forge), re.M)
            self.assertEqual(sorted(set(re.sub(r"@.*", "", use) for use in used)), ["actions/checkout", "actions/download-artifact", "actions/upload-artifact"])
            for use in used:
                self.assertRegex(use, r"^actions/[a-z-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")

    def test_no_workflow_reads_a_secret_or_asks_for_more_than_read_access(self):
        """No file mentions secrets, and the job token of a workflow may only read the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertNotIn
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
            self.assertEqual
        """
        for forge in export.FILES:
            self.assertNotIn("secrets.", committed(forge), forge)
        for forge in ("github", "gitea"):
            self.assertIn("permissions:\n  contents: read\n", committed(forge))
            self.assertEqual(committed(forge).count("persist-credentials: false"), len(USED))

    def test_the_gitea_file_is_the_github_file_with_its_own_name_in_two_places(self):
        """Apart from the note at the top and the name of the forge in the environment the files are one text.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
            self.assertEqual
        """
        github, gitea = committed("github"), committed("gitea")
        self.assertIn("  PIPELINE_FORGE: github\n", github)
        self.assertIn("  PIPELINE_FORGE: gitea\n", gitea)
        body = lambda text, forge: text.split("name: Pipeline", 1)[1].replace(f"PIPELINE_FORGE: {forge}", "PIPELINE_FORGE: x")
        self.assertEqual(body(github, "github"), body(gitea, "gitea"))

    def test_each_job_waits_for_every_job_of_the_stages_before_its_own(self):
        """A job needs the jobs of the earlier stages: nothing for the first, every other job for the gate.

        The job that runs only when images are asked for waits like the others, but no job that always runs waits for it, because a forge skips a job whose predecessor was skipped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            needs - Read the jobs a GitHub or Gitea job waits for.
            block - Take the lines of one job out of a file.
            self.assertEqual
        """
        text = committed("github")
        got = {name: needs(block(text, name)) for name in USED}
        self.assertEqual(got["definition"], [])
        self.assertEqual(got["code-rules"], ["definition"])
        self.assertEqual(got["yamllint"], ["definition"])
        self.assertEqual(got["build-image"], UNIT[:5])
        self.assertEqual(got["tests"], UNIT[:5])
        self.assertEqual(got["opengrep"], UNIT)
        self.assertEqual(got["grype-source"], UNIT)
        for leg in SCANS + LEGS:
            self.assertEqual(got[leg], UNIT[:5] + BUILD + UNIT[5:] + ["gitleaks", "opengrep", "grype-source"], leg)
        self.assertEqual(got["nuclei"], UNIT + ["gitleaks", "opengrep", "grype-source"], "nuclei does not wait for a job that is skipped unless images are asked for")
        self.assertEqual(got["gate"], USED[:-1])

    def test_the_gate_runs_after_a_failure_and_reads_the_reports_that_the_others_do_not(self):
        """Only the gate runs when a job before it failed, and only the gate downloads what the jobs kept.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            block - Take the lines of one job out of a file.
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        text = committed("github")
        gate = "\n".join(block(text, "gate"))
        self.assertIn("    if: ${{ !cancelled() }}", gate)
        self.assertIn("          pattern: job-*\n          path: ci-out\n          merge-multiple: true", gate)
        for name in USED[:-1]:
            other = "\n".join(block(text, name))
            self.assertNotIn("!cancelled()", other, name)
            self.assertNotIn("pattern: job-*", other, name)
            self.assertEqual("download-artifact" in other, name in SCANS, name)
        gitlab = committed("gitlab")
        self.assertEqual([name for name in USED if "  when: always" in block(gitlab, name, 0)], ["gate"])

    def test_a_report_job_may_end_with_two_and_a_gate_job_may_not(self):
        """In every file a job that reports lets exit code 2 pass, and a job that gates does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            block - Take the lines of one job out of a file.
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        for forge in ("github", "gitea"):
            for name in USED:
                job = "\n".join(block(committed(forge), name))
                words = f"bash ci/run.sh job {name}" + (" --image" if name in IMAGES else "")
                if name in REPORTS:
                    self.assertIn(f'        run: {words} || test "$?" = 2\n', job + "\n", (forge, name))
                else:
                    self.assertIn(f"        run: {words}\n", job + "\n", (forge, name))
                    self.assertNotIn("test \"$?\"", job, (forge, name))
        for name in USED:
            job = "\n".join(block(committed("gitlab"), name, 0))
            self.assertEqual("  allow_failure:\n    exit_codes: 2" in job, name in REPORTS, name)

    def test_the_scan_of_the_images_is_in_every_run_and_runs_on_a_push_or_when_asked_by_hand(self):
        """The scan of the images is in every run and runs on a push to main or when a run by hand asks.

        The job is listed with a condition, more time and the flag, the box is ticked from the start, and no other job reads the box.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
            block - Take the lines of one job out of a file.
            self.assertNotIn
            needs - Read the jobs a GitHub or Gitea job waits for.
            self.assertLess
            self.assertEqual
        """
        for forge in ("github", "gitea"):
            text = committed(forge)
            head = text.split("jobs:")[0]
            self.assertIn("  workflow_dispatch:\n    inputs:\n      image:\n        description: ", head, forge)
            self.assertIn("        type: boolean\n        default: true\n", head, forge)
            self.assertIn("  PIPELINE_IMAGES: ${{ (github.event_name == 'workflow_dispatch' && inputs.image) || (github.event_name == 'push' && vars.CI_SCAN_IMAGES != 'false') }}\n", head, forge)
            for leg in IMAGES:
                job = "\n".join(block(text, leg)) + "\n"
                self.assertIn("    if: ${{ (github.event_name == 'workflow_dispatch' && inputs.image) || (github.event_name == 'push' && vars.CI_SCAN_IMAGES != 'false') }}\n", job, (forge, leg))
                self.assertIn("    timeout-minutes: 120\n", job, (forge, leg))
                self.assertIn(f"        run: bash ci/run.sh job {leg} --image || test \"$?\" = 2\n", job, (forge, leg))
                self.assertIn(f"          name: job-{leg}\n", job, (forge, leg))
                self.assertNotIn(leg, needs(block(text, "nuclei")), (forge, leg))
                self.assertIn(leg, needs(block(text, "gate")), (forge, leg))
            for name in USED:
                if name not in IMAGES:
                    self.assertNotIn("inputs.image", "\n".join(block(text, name)), name)
                    self.assertIn("    timeout-minutes: 45\n", "\n".join(block(text, name)) + "\n", name)
        gitlab = committed("gitlab")
        for leg in IMAGES:
            job = "\n".join(block(gitlab, leg, 0)) + "\n"
            self.assertIn('  rules:\n    - if: $PIPELINE_IMAGES == "true"\n', job, leg)
            self.assertIn(f"    - bash ci/run.sh job {leg} --image\n", job, leg)
            self.assertIn("  timeout: 120 minutes\n", job, leg)
        self.assertIn('variables:\n  PIPELINE_FORGE: gitlab\n  GIT_DEPTH: "0"\n  PIPELINE_IMAGES: "false"\n', gitlab)
        self.assertIn('    - if: $CI_COMMIT_BRANCH == "main" && $CI_PIPELINE_SOURCE == "push" && $CI_SCAN_IMAGES != "false"\n'
                      '      variables:\n        PIPELINE_IMAGES: "true"\n', gitlab)
        self.assertLess(gitlab.index('$CI_PIPELINE_SOURCE == "push" && $CI_SCAN_IMAGES'), gitlab.index('    - if: $CI_COMMIT_BRANCH == "main"\n'))
        self.assertEqual([name for name in USED if "  rules:" in block(gitlab, name, 0)], IMAGES)

    def test_the_image_travels_from_the_job_that_builds_it_to_the_jobs_that_scan_it(self):
        """build-image keeps the image as an artifact, and the jobs that scan it take it before they start.

        On GitHub and Gitea each job starts on a machine of its own, so the archive is an artifact of one day that the repository variable CI_IMAGE_ARCHIVE can leave out, and the
        reports of build-image do not carry it. On GitLab the image stays in the engine of the runner: the variable is false until the project sets it, and the jobs that scan the
        image take the artifacts of build-image, which hold the archive when it is on. The job for each image of the seed has no use for it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
            block - Take the lines of one job out of a file.
            self.assertNotIn
            self.assertLess
            USED.index
            self.assertEqual
        """
        for forge in ("github", "gitea"):
            text = committed(forge)
            self.assertIn("\n  CI_IMAGE_ARCHIVE: ${{ vars.CI_IMAGE_ARCHIVE || 'true' }}\njobs:\n", text, forge)
            build = "\n".join(block(text, "build-image")) + "\n"
            self.assertIn("          name: job-build-image\n          path: |\n            ci-out\n            !ci-out/image.tar\n", build, forge)
            self.assertIn("      - name: Keep bulk-build-image\n        if: always() && env.CI_IMAGE_ARCHIVE != 'false'\n", build, forge)
            self.assertIn("          name: bulk-build-image\n          path: ci-out/image.tar\n          compression-level: 0\n          retention-days: 1\n", build, forge)
            self.assertNotIn("download-artifact", build, forge)
            for name in USED:
                job = "\n".join(block(text, name)) + "\n"
                if name in SCANS:
                    self.assertIn("      - name: Get the image of build-image\n        if: needs.build-image.result != 'skipped' && env.CI_IMAGE_ARCHIVE != 'false'\n"
                                  "        continue-on-error: true\n", job, (forge, name))
                    self.assertIn("        with:\n          name: bulk-build-image\n          path: ci-out\n", job, (forge, name))
                    self.assertLess(job.index("Get the image of build-image"), job.index(f"Run {name}"), (forge, name))
                if name not in SCANS + BUILD:
                    self.assertNotIn("bulk-build-image", job, (forge, name))
        gitlab = committed("gitlab")
        self.assertIn('  PIPELINE_IMAGES: "false"\n  CI_IMAGE_ARCHIVE: "false"\n', gitlab)
        for name in USED:
            job = "\n".join(block(gitlab, name, 0)) + "\n"
            taken = "    - {job: build-image, optional: true}\n" in job
            held = "    - {job: build-image, artifacts: false, optional: true}\n" in job
            if USED.index(name) <= USED.index("build-image"):
                self.assertEqual((taken, held), (False, False), name)
            else:
                self.assertEqual((taken, held), (True, False) if name in SCANS + ["gate"] else (False, True), name)

    def test_only_the_job_that_reads_the_whole_history_gets_all_of_it(self):
        """Only gitleaks, which reads every commit, gets the full history in a workflow.

        GitLab clones in full.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertEqual
            block - Take the lines of one job out of a file.
            self.assertIn
        """
        text = committed("github")
        self.assertEqual([name for name in USED if "fetch-depth: 0" in "\n".join(block(text, name))], ["gitleaks"])
        self.assertIn('  GIT_DEPTH: "0"\n', committed("gitlab"))

    def test_every_job_keeps_the_folder_of_its_reports_even_when_it_fails(self):
        """Each job uploads ci-out as job-NAME whatever happened, and GitLab keeps it when the job fails.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            block - Take the lines of one job out of a file.
            committed - Read the file of a forge as it is in the repository.
            self.assertIn
        """
        for name in USED:
            job = "\n".join(block(committed("github"), name))
            self.assertIn(f"      - name: Keep job-{name}\n        if: always()\n", job + "\n", name)
            self.assertIn(f"          name: job-{name}\n          path: " + ("|\n            ci-out\n            !ci-out/image.tar\n" if name in BUILD else "ci-out\n"), job + "\n", name)
            self.assertIn("  artifacts:\n    when: always\n    paths:\n      - ci-out/\n", "\n".join(block(committed("gitlab"), name, 0)) + "\n", name)

    def test_the_jobs_run_where_the_variable_says_or_on_the_machines_of_the_forge(self):
        """Every job takes its runner from the variable CI_RUNNER, and falls back to ubuntu-latest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertEqual
            self.assertIn
        """
        for forge in ("github", "gitea"):
            text = committed(forge)
            self.assertEqual(text.count(f"    runs-on: {export.RUNNER}\n"), len(USED))
        self.assertIn("vars.CI_RUNNER", export.RUNNER)
        self.assertIn("ubuntu-latest", export.RUNNER)

    def test_the_gitlab_file_says_which_runners_take_the_jobs(self):
        """Each job carries the tag jdub, and the file says what a runner with that tag needs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            committed - Read the file of a forge as it is in the repository.
            self.assertEqual
            self.assertIn
        """
        text = committed("gitlab")
        self.assertEqual(text.count("  tags: [jdub]\n"), len(USED))
        self.assertIn("a runner that carries the tag jdub, with bash, git and Python 3 (with venv)", text)


class LabTests(unittest.TestCase):
    """Writing and checking the files in a copy of the repository."""

    def setUp(self):
        """Copy the files the definition needs.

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
        self.lines: List[str] = []

    def test_write_makes_the_files_that_are_named_and_says_where(self):
        """One name writes one file, with the folders it needs, and shows its path.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            export.write - Write the files of the forges that are named.
            self.assertEqual
            self.assertTrue
            self.assertFalse
        """
        done = export.write(self.lab.cfg, ["gitea"], self.lines.append)
        self.assertEqual(self.lines, ["wrote .gitea/workflows/pipeline.yaml"])
        self.assertEqual(list(done), ["gitea"])
        self.assertTrue((self.lab.root / ".gitea" / "workflows" / "pipeline.yaml").is_file())
        self.assertFalse((self.lab.root / ".github").exists())

    def test_write_with_all_or_with_no_name_writes_every_file(self):
        """Both ways write the three files, and the files are what problems says they should be.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            export.write - Write the files of the forges that are named.
            export.problems - Say how the files of the forges differ from what the definition makes.
        """
        self.assertEqual(sorted(export.write(self.lab.cfg, ["all"], self.lines.append)), ["gitea", "github", "gitlab"])
        self.assertEqual(export.problems(self.lab.cfg), [])
        (self.lab.root / ".gitlab-ci.yml").unlink()
        self.assertEqual(sorted(export.write(self.lab.cfg, [], self.lines.append)), ["gitea", "github", "gitlab"])
        self.assertEqual(export.problems(self.lab.cfg), [])

    def test_an_unknown_forge_is_refused_before_anything_is_written(self):
        """The message names the forges there are, and the forge that was named first is not written either.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaisesRegex
            export.write - Write the files of the forges that are named.
            self.assertFalse
            export.render - Make the text of one forge's file from the definition.
        """
        with self.assertRaisesRegex(JdubError, "bitbucket: the forges are github, gitea, gitlab, or all"):
            export.write(self.lab.cfg, ["github", "bitbucket"], self.lines.append)
        self.assertFalse((self.lab.root / ".github").exists())
        with self.assertRaisesRegex(JdubError, "'bitbucket' is not a forge JDUB writes files for; they are github, gitea, gitlab"):
            export.render(self.lab.cfg, "bitbucket")

    def test_problems_names_the_files_that_are_missing_and_the_ones_that_differ(self):
        """A missing file and a changed file each get a line that says which command writes it again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            export.problems - Say how the files of the forges differ from what the definition makes.
            export.FILES.items
            export.write - Write the files of the forges that are named.
        """
        self.assertEqual(export.problems(self.lab.cfg), [f"{name} is missing: ./ci/run.sh export {forge} writes it" for forge, name in export.FILES.items()])
        export.write(self.lab.cfg, ["all"], self.lines.append)
        path = self.lab.root / ".github" / "workflows" / "pipeline.yml"
        path.write_text(path.read_text(encoding="utf-8") + "# by hand\n", encoding="utf-8")
        self.assertEqual(export.problems(self.lab.cfg), [".github/workflows/pipeline.yml is not what the definition makes: ./ci/run.sh export github writes it again"])

    def test_the_tag_of_the_gitlab_runners_is_the_one_in_the_settings(self):
        """With another CI_GITLAB_TAGS in vars/ci.env the file says another tag in the note and on every job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            export.render - Make the text of one forge's file from the definition.
            self.assertEqual
            self.assertNotIn
        """
        path = self.lab.root / "vars" / "ci.env"
        path.write_text(path.read_text(encoding="utf-8").replace("CI_GITLAB_TAGS=jdub", "CI_GITLAB_TAGS=bench"), encoding="utf-8")
        text = export.render(self.lab.cfg, "gitlab")
        self.assertEqual(text.count("  tags: [bench]\n"), len(USED))
        self.assertNotIn("[jdub]", text)

    def test_with_the_scan_of_the_images_off_no_file_has_the_box_the_variable_or_the_job(self):
        """With the scan of the images off, the files carry nothing of it.

        With neuvector off in the definition, they have no input, no variable, no note and no job for images.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            re.subn
            self.assertEqual
            export.render - Make the text of one forge's file from the definition.
            names - List the jobs of a file, in the order they are written.
            self.assertNotIn
        """
        path = self.lab.root / "pipelines" / "definition.yaml"
        old = "mode: report, when: image"
        self.assertIn(old, path.read_text(encoding="utf-8"))
        text = path.read_text(encoding="utf-8").replace(old, "mode: off, when: image")
        for name, stage in [(name, "build" if name in BUILD else "scan-image") for name in BUILD + SCANS]:
            text, found = re.subn(rf"^  {name}: \{{use: true, .*\}}$", f'  {name}: {{use: false, stage: {stage}, reason: "off for this test"}}', text, flags=re.M)
            self.assertEqual(found, 1, name)
        path.write_text(text, encoding="utf-8")
        without = [name for name in USED if name not in IMAGES]
        for forge in ("github", "gitea"):
            text = export.render(self.lab.cfg, forge)
            self.assertEqual(names(text), without, forge)
            for word in ("inputs", "PIPELINE_IMAGES", "neuvector", "timeout-minutes: 120", "CI_IMAGE_ARCHIVE", "bulk-build-image", "image.tar"):
                self.assertNotIn(word, text, (forge, word))
            self.assertIn("  workflow_dispatch:\npermissions:", text)
        gitlab = export.render(self.lab.cfg, "gitlab")
        self.assertEqual(names(gitlab, 0), without)
        for word in ("PIPELINE_IMAGES", "neuvector", "scan-image", "timeout: 120 minutes", "CI_IMAGE_ARCHIVE", "image.tar"):
            self.assertNotIn(word, gitlab, word)

    def test_a_job_the_definition_turns_off_is_left_out_of_every_file(self):
        """With use: false and a reason on ruff, no file has that job and the gate does not wait for it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            export.render - Make the text of one forge's file from the definition.
            self.assertEqual
            names - List the jobs of a file, in the order they are written.
            self.assertNotIn
            needs - Read the jobs a GitHub or Gitea job waits for.
            block - Take the lines of one job out of a file.
        """
        path = self.lab.root / "pipelines" / "definition.yaml"
        old = "  ruff: {use: true, stage: unit-test}"
        self.assertIn(old, path.read_text(encoding="utf-8"))
        path.write_text(path.read_text(encoding="utf-8").replace(old, '  ruff: {use: false, stage: unit-test, reason: "left out by a test"}'), encoding="utf-8")
        github = export.render(self.lab.cfg, "github")
        self.assertEqual(names(github), [name for name in USED if name != "ruff"])
        self.assertNotIn("ruff", needs(block(github, "gate")))
        self.assertEqual(names(export.render(self.lab.cfg, "gitlab"), 0), [name for name in USED if name != "ruff"])


if __name__ == "__main__":
    unittest.main()
