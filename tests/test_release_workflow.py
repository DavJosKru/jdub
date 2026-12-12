"""The release workflow is written by hand, so these tests hold it to what a release must never get wrong: who may write, where the secrets go, and in what order the jobs run."""
import re
import unittest
from typing import List

from tests import support
from tests.test_ci_export import block, names, needs
from jdub import toolbox
from jdub.ci import export, table
from jdub.release import cli as release_cli, tools_part

PATH = support.REPO / ".github" / "workflows" / "release.yml"
ORDER = ["judge", "neuvector", "seed", "tools", "release", "proof", "publish"]
SETUP_PYTHON = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0"
NOT_COMMANDS = {"nuclei-templates", "ssg-rhel9", "pyyaml"}


def shell_text(lines: List[str]) -> List[str]:
    """Take the shell text out of the steps of a job.

    That is what follows `run:` on its line, or the block under `run: |`.

    Inputs:
        lines: the lines of a job.
    Returns:
        The lines of shell, stripped.
    Calls:
        re.match - matches a pattern at the start of text
    """
    found, inside, pad = [], False, 0
    for line in lines:
        start = re.match(r"^(\s*)run:\s*(.*)$", line)
        if start:
            inside, pad = start[2] in ("|", ">", "|-", ">-"), len(start[1])
            found += [] if inside else [start[2]]
        elif inside and line.strip() and len(line) - len(line.lstrip()) <= pad:
            inside = False
        elif inside:
            found.append(line.strip())
    return found


class Shape(unittest.TestCase):
    """The file as it is in the repository."""

    def setUp(self) -> None:
        """Read the workflow.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            PATH.read_text
        """
        self.text = PATH.read_text(encoding="utf-8")

    def job(self, name: str) -> List[str]:
        """Take the lines of one job.

        Inputs:
            name: the job.
        Returns:
            Its lines.
        Calls:
            block - Take the lines of one job out of a file.
        """
        return block(self.text, name)

    def test_the_jobs_run_in_one_order_and_each_waits_for_the_one_before(self):
        """Judge and scan first, then seed and tools, then release, proof, publish.

        Nothing is built before the judge and the scan of the images are both over.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            names - List the jobs of a file, in the order they are written.
            needs - Read the jobs a GitHub or Gitea job waits for.
            self.job - Take the lines of one job.
        """
        self.assertEqual(names(self.text), ORDER)
        self.assertEqual([needs(self.job(name)) for name in ORDER], [[], [], ["judge", "neuvector"], ["judge", "neuvector"], ["seed", "tools"], ["release"], ["proof"]])

    def test_it_starts_on_a_tag_or_by_hand_and_on_nothing_a_stranger_can_cause(self):
        """No pull request, no comment, no other workflow starts it: the secrets are not for them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.text.split
            self.assertIn
            self.assertNotIn
        """
        head = self.text.split("jobs:")[0]
        self.assertIn('tags: ["v*"]', head)
        self.assertIn("workflow_dispatch:", head)
        for trigger in ("pull_request", "pull_request_target", "issue_comment", "workflow_run", "issues", "schedule"):
            self.assertNotIn(f"{trigger}:", head)

    def test_every_action_is_pinned_to_a_commit_and_is_one_the_pipeline_uses_or_the_one_that_makes_pythons(self):
        """The pipeline's commits and one more action for the Pythons; a checkout never keeps the token.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertEqual
            self.text.count
        """
        used = re.findall(r"^\s+uses: (.+)$", self.text, flags=re.M)
        self.assertEqual(len(used), 17)
        self.assertEqual(set(used), {export.CHECKOUT, export.UPLOAD, export.DOWNLOAD, SETUP_PYTHON})
        self.assertEqual(self.text.count(SETUP_PYTHON), 1)
        self.assertEqual(self.text.count("persist-credentials: false"), self.text.count(export.CHECKOUT))

    def test_only_the_publishing_job_can_write_and_the_token_is_given_to_it_alone(self):
        """Read access for the whole file, and write access in the one job that publishes.

        That job runs on a tag only, and no other power is given to the token.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.text.split
            self.assertIn
            self.assertEqual
            self.text.count
            self.job - Take the lines of one job.
            self.assertNotIn
        """
        head = self.text.split("jobs:")[0]
        self.assertIn("permissions:\n  contents: read\n", head)
        self.assertEqual(self.text.count("contents: write"), 1)
        publish = "\n".join(self.job("publish"))
        self.assertIn("contents: write", publish)
        self.assertIn("if: ${{ github.ref_type == 'tag' }}", publish)
        self.assertEqual(self.text.count("github.token"), 1)
        for power in ("write-all", "id-token", "packages:", "actions: write", "pull-requests"):
            self.assertNotIn(power, self.text)

    def test_the_two_secrets_go_to_one_step_as_variables_and_are_never_in_a_command(self):
        """Exactly two uses of secrets, both in the signing step of the release job.

        No expression is inside any shell text.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.text.splitlines
            self.assertEqual
            self.assertTrue
            self.job - Take the lines of one job.
            shell_text - Take the shell text out of the steps of a job.
            self.assertNotIn
        """
        uses = [line.strip() for line in self.text.splitlines() if "secrets." in line]
        self.assertEqual(uses, ["COSIGN_PRIVATE_KEY: ${{ secrets.COSIGN_PRIVATE_KEY }}", "COSIGN_PASSWORD: ${{ secrets.COSIGN_PASSWORD }}"])
        self.assertTrue(all(any(line.strip() == use for line in self.job("release")) for use in uses))
        for name in ORDER:
            for line in shell_text(self.job(name)):
                self.assertNotIn("${{", line, f"{name}: an expression inside a command can be made to run what its writer chose")

    def test_the_proof_has_the_release_folder_and_none_of_the_repository(self):
        """It installs with jdub-setup.sh and the fingerprint, then runs accept; it never checks the code out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.job - Take the lines of one job.
            self.assertNotIn
            self.assertIn
        """
        proof = "\n".join(self.job("proof"))
        self.assertNotIn("actions/checkout", proof)
        self.assertIn("bash release-folder/jdub-setup.sh --fingerprint", proof)
        self.assertIn("RELEASE_KEY_FINGERPRINT", proof)
        self.assertIn("jdub accept", proof)

    def test_every_command_it_runs_is_one_the_program_has(self):
        """The release actions exist, and cosign is in the lock of tools.

        The pipeline's entry is the script of the repository.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertIn
            self.assertTrue
            re.search - finds a pattern in text
        """
        for action in re.findall(r"\./jdub release (\w+)", self.text):
            self.assertIn(action, release_cli.ACTIONS)
        self.assertTrue(re.search(r"^cosign\|", (support.REPO / "vars/tools.lock").read_text(encoding="utf-8"), flags=re.M))
        self.assertIn("bash ci/run.sh pipeline", self.text)
        self.assertTrue((support.REPO / "ci" / "run.sh").is_file())

    def test_the_scan_of_the_images_is_a_job_for_each_image_and_a_tag_makes_the_scans_a_gate(self):
        """A job for each image scans it, and a tag makes the scans a gate.

        The images the release carries are scanned beside the judge, each by a job of its own, and nothing is built before the scans are over. The judge runs the pipeline as the
        forge file does, a tagged run needs every scan to finish, and what each found is kept in an artifact of its own. The list of images in the file is the one of the lock.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.job - Take the lines of one job.
            self.assertIn
            table.images - Name the images JDUB uses: the ones bundles/lock.json pins, and the system images of k3s.
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertNotIn
            self.assertEqual
            needs - Read the jobs a GitHub or Gitea job waits for.
            table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
            table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        """
        scan = "\n".join(self.job("neuvector"))
        self.assertIn('run: bash ci/run.sh job "neuvector-$IMAGE" --image || test "$?" = 2', scan)
        self.assertIn("IMAGE: ${{ matrix.image }}", scan)
        self.assertIn("PIPELINE_MODE_NEUVECTOR: ${{ github.ref_type == 'tag' && 'gate' || 'report' }}", scan)
        self.assertIn("name: neuvector-${{ matrix.image }}\n          path: ci-out", scan)
        self.assertIn("      fail-fast: false\n", scan)
        self.assertIn(f"        image: [{', '.join(table.images(support.repo_settings()))}]\n", scan)
        self.assertNotIn("--image", "\n".join(self.job("judge")))
        self.assertIn("run: bash ci/run.sh pipeline\n", "\n".join(self.job("judge")) + "\n")
        for name in ("seed", "tools"):
            self.assertEqual(needs(self.job(name)), ["judge", "neuvector"], name)
        pipe = table.load(support.repo_settings())
        legs = [one for one in pipe.jobs if one.group == "neuvector"]
        self.assertEqual([one.name for one in legs], [f"neuvector-{image}" for image in table.images(support.repo_settings())])
        self.assertEqual({(one.when, one.mode) for one in legs}, {("image", "report")})
        self.assertEqual(legs[0].artifacts, ("ci-out/neuvector-k3s.json", "ci-out/neuvector/"))
        asked = {"PIPELINE_IMAGES": "true", "PIPELINE_MODE_NEUVECTOR": "gate"}
        self.assertEqual({one.name: one.mode for one in table.chosen(pipe, asked) if one.group}, {one.name: "gate" for one in legs})

    def test_the_jobs_run_where_the_pipeline_runs(self):
        """The same choice of machine, so that one repository variable moves both.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.findall - lists every pattern match
            self.assertEqual
        """
        runs = re.findall(r"^    runs-on: (.+)$", self.text, flags=re.M)
        self.assertEqual(runs, [export.RUNNER] * len(ORDER))

    def test_the_files_pass_from_job_to_job_by_the_names_both_sides_use(self):
        """The seed goes where the seed build writes it and the release job reads it.

        The release folder goes to the proof and to the publishing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            self.job - Take the lines of one job.
        """
        self.assertIn("JDUB_SEED_DIR: ${{ github.workspace }}/seed-out", self.text)
        seed, release = "\n".join(self.job("seed")), "\n".join(self.job("release"))
        self.assertIn("name: seed-amd64\n          path: seed-out", seed)
        self.assertIn("pattern: seed-*\n          path: seeds", release)
        self.assertIn("seeds/seed-*", release)
        self.assertIn("name: tools-folder\n          path: tools-out", "\n".join(self.job("tools")))
        self.assertIn("name: tools-folder\n          path: tools-out", release)
        self.assertIn("./jdub release tools tools-out", "\n".join(self.job("tools")))
        self.assertIn("--tools tools-out --out release-out", release)
        self.assertIn("name: release-folder\n          path: release-out", release)
        self.assertIn("name: release-folder\n          path: release-folder", "\n".join(self.job("proof")))
        self.assertIn("name: release-folder\n          path: release-out", "\n".join(self.job("publish")))
        self.assertIn("./jdub release publish release-out", "\n".join(self.job("publish")))

    def test_a_tag_must_name_the_version_and_a_rehearsal_has_no_tag_to_compare(self):
        """--expect-version is given only when the run is for a tag, and a tagged run requires the signature.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.job - Take the lines of one job.
            self.assertIn
        """
        release = "\n".join(self.job("release"))
        self.assertIn('if [ "$GITHUB_REF_TYPE" = tag ]; then expect=(--expect-version "$GITHUB_REF_NAME"); fi', release)
        self.assertIn("./jdub release check release-out --require-signature", release)
        self.assertIn("environment: release", release)

    def test_the_seed_build_may_not_change_the_lock_the_tag_carries(self):
        """A seed build that had to pin something new fails the run and says what to commit.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.job - Take the lines of one job.
            self.assertIn
        """
        seed = "\n".join(self.job("seed"))
        self.assertIn("git diff --exit-code -- bundles/lock.json", seed)
        self.assertIn("commit bundles/lock.json and tag again", seed)

    def test_the_tools_are_gathered_for_the_pythons_the_settings_name_and_the_release_waits_for_them(self):
        """The Pythons of setup-python are the ones vars/release.env lists, and release needs the tools job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tools_part.versions - Read RELEASE_TOOLS_PYTHON: the Python versions that the wheels are gathered for.
            self.job - Take the lines of one job.
            re.fullmatch - matches a pattern against the whole text
            self.assertEqual
            needs - Read the jobs a GitHub or Gitea job waits for.
            self.assertIn
        """
        lines = (support.REPO / "vars" / "release.env").read_text(encoding="utf-8").splitlines()
        wanted = tools_part.versions(dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#")))
        tools = self.job("tools")
        start = next(number for number, line in enumerate(tools) if line.strip() == "python-version: |")
        listed = []
        for line in tools[start + 1:]:
            if not re.fullmatch(r"\s+\d+\.\d+", line):
                break
            listed.append(line.strip())
        self.assertEqual(listed, wanted)
        self.assertEqual(needs(tools), ["judge", "neuvector"])
        self.assertIn("needs: [seed, tools]", "\n".join(self.job("release")))

    def test_the_proof_puts_the_scanners_on_the_machine_from_the_folder_and_starts_every_one(self):
        """Every command tool of the lock files is started by name, and a tool not in place fails the job.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            toolbox.read_lock - Read the lock file of the programs.
            toolbox.read_python_lock - Read the lock file of the Python tools.
            shell_text - Take the shell text out of the steps of a job.
            self.job - Take the lines of one job.
            self.assertIn
            self.assertEqual
            self.assertTrue
            self.assertLess
        """
        programs = toolbox.read_lock(support.REPO / "vars" / "tools.lock")
        pythons = toolbox.read_python_lock(support.REPO / "vars" / "tools-python.lock")
        shell = shell_text(self.job("proof"))
        self.assertIn("~/.local/bin/jdub tools install --from release-folder", shell)
        begin = next(number for number, line in enumerate(shell) if line.startswith("export PATH=") and "tools path" in line)
        end = next(number for number, line in enumerate(shell) if line.startswith("if ~/.local/bin/jdub tools list"))
        started = {line.split()[0] for line in shell[begin + 1:end]}
        self.assertEqual(sorted((set(programs) | set(pythons)) - NOT_COMMANDS - started), [], "a tool of the lock files that the proof never starts")
        self.assertEqual(sorted(started - set(programs) - set(pythons)), [], "a command the proof starts that is no tool of the lock files")
        self.assertTrue(any("jdub tools list | grep 'not installed'" in line for line in shell))
        proof = self.job("proof")
        self.assertLess(next(n for n, line in enumerate(proof) if "tools install --from" in line), next(n for n, line in enumerate(proof) if "jdub accept" in line))


if __name__ == "__main__":
    unittest.main()
