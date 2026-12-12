"""The jobs of the pipeline: each one starts its tool with the arguments of the settings, keeps the report, and answers with the code that says how it went."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

from tests import support
from jdub.ci import jobs

SCRIPT = '''#!{python}
import json, os, sys
argv = sys.argv[1:]
open({calls!r}, "a", encoding="utf-8").write(json.dumps(argv) + "\\n")
plan = {plan!r}
for option, text in plan.get("after", []):
    if option in argv:
        open(argv[argv.index(option) + 1], "w", encoding="utf-8").write(text)
for prefix, text in plan.get("equals", []):
    for word in argv:
        if word.startswith(prefix + "="):
            open(word.split("=", 1)[1], "w", encoding="utf-8").write(text)
for option, name, text in plan.get("inside", []):
    if option in argv:
        open(os.path.join(argv[argv.index(option) + 1], name), "w", encoding="utf-8").write(text)
sys.stdout.write(plan.get("stdout", ""))
sys.stderr.write(plan.get("stderr", ""))
sys.exit(plan.get("code", 0))
'''


class Bench:
    """A repository in a temporary folder, a folder of programs that only write down how they were started, and a context to run the jobs in."""

    def __init__(self, files: Optional[Dict[str, str]] = None, **env: str) -> None:
        """Make the repository with the real settings files, the folder of fake programs and the files given.

        Inputs:
            files: the files to write, by path from the repository folder.
            env: the environment of the jobs, on top of a path that holds the fake programs only and CI_AUTO_TOOLS=false.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.bin.mkdir
            self.add - Write a file in the repository.
            jobs.make - Make the context of a run.
            self.ctx.out.mkdir
        """
        self.lab = support.Lab(parts=("vars", "pipelines", "bundles"))
        self.bin = self.lab.path / "bin"
        self.bin.mkdir()
        self.calls = self.lab.path / "calls"
        self.lines: List[str] = []
        for name, text in (files or {}).items():
            self.add(name, text)
        values = {"PATH": str(self.bin), "CI_HOME": str(self.lab.path / "ci-home"), "CI_AUTO_TOOLS": "false", **env}
        self.ctx = jobs.make(self.lab.cfg, values, self.lines.append)
        self.ctx.out.mkdir(parents=True, exist_ok=True)

    def add(self, name: str, text: str) -> None:
        """Write a file in the repository.

        Inputs:
            name: its path from the repository folder.
            text: what it holds.
        Returns:
            Nothing.
        Calls:
            None.
        """
        path = self.lab.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def fake(self, name: str, **plan: Any) -> None:
        """Put a program on the path that writes down its arguments and does what the plan says.

        Inputs:
            name: the program.
            plan: code, stdout, stderr; after (option and text: the file named after the option gets the text); equals (prefix and text: the file in prefix=FILE);
                inside (option, file name and text: a file in the folder named after the option).
        Returns:
            Nothing.
        Calls:
            SCRIPT.format
            self.calls.mkdir
        """
        path = self.bin / name
        path.write_text(SCRIPT.format(python=sys.executable, calls=str(self.calls / name), plan=plan), encoding="utf-8")
        path.chmod(0o755)
        self.calls.mkdir(exist_ok=True)

    def asked(self, name: str) -> List[List[str]]:
        """List the times a fake program was started, with its arguments.

        Inputs:
            name: the program.
        Returns:
            One list of arguments for each start.
        Calls:
            json.loads - parses JSON text
        """
        path = self.calls / name
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []

    def close(self) -> None:
        """Remove the temporary folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.close - Remove the temporary folder.
        """
        self.lab.close()


@unittest.skipIf(os.name == "nt", "the fake programs are scripts; the pipeline runs on Linux")
class JobTests(unittest.TestCase):
    """Each job, with fake programs in place of the real ones."""

    def bench(self, files: Optional[Dict[str, str]] = None, **env: str) -> Bench:
        """Make a bench that is removed when the test ends.

        Inputs:
            files: the files to write.
            env: the environment of the jobs.
        Returns:
            The bench.
        Calls:
            Bench - A repository in a temporary folder, a folder of programs that only write down how they were started, and a context to run the jobs in.
            self.addCleanup
        """
        made = Bench(files, **env)
        self.addCleanup(made.close)
        return made

    def test_a_program_that_is_not_installed_ends_the_job_with_127_and_the_line_says_how_to_get_it(self):
        """Without the program the job did not run: the code is 127.

        The line names the command that installs the program.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.shellcheck - Find mistakes in the shell scripts with ShellCheck.
            self.assertIn
            jobs.ruff
        """
        bench = self.bench({"a.sh": "echo hi\n"})
        self.assertEqual(jobs.shellcheck(bench.ctx), 127)
        self.assertIn("ci: 'shellcheck' is not installed (./ci/run.sh tools shellcheck installs it)", bench.lines)
        self.assertEqual(jobs.ruff(bench.ctx), 127)
        self.assertIn("ci: 'ruff' is not installed (./ci/run.sh tools python installs it)", bench.lines)

    def test_a_missing_program_is_put_there_from_the_lock_files_unless_the_setting_says_not(self):
        """With CI_AUTO_TOOLS on, the job asks the installer for the tool and then runs the program.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.shellcheck
        """
        bench = self.bench({"a.sh": "echo hi\n"}, CI_AUTO_TOOLS="true")
        asked: List[List[str]] = []

        def install(cfg: Any, names: List[str], env: Any, emit: Any) -> int:
            """Stand in for the installer: write down what was asked and make the program.

            Inputs:
                cfg: the settings.
                names: the tools.
                env: the environment.
                emit: shows a line.
            Returns:
                0.
            Calls:
                bench.fake - Put a program on the path that writes down its arguments and does what the plan says.
            """
            asked.append(names)
            bench.fake("shellcheck")
            return 0

        bench.ctx.install = install
        self.assertEqual(jobs.shellcheck(bench.ctx), 0)
        self.assertEqual(asked, [["shellcheck"]])
        self.assertEqual(bench.asked("shellcheck"), [["--severity=error", "--format=gcc", "a.sh"]])
        quiet = self.bench({"a.sh": "echo hi\n"}, CI_AUTO_TOOLS="false")
        quiet.ctx.install = install
        self.assertEqual(jobs.shellcheck(quiet.ctx), 127)
        self.assertEqual(len(asked), 1)

    def test_the_job_files_are_the_ones_git_knows_or_would_take_and_never_the_reports(self):
        """A file git would ignore is left out, and so is everything in a folder of reports or caches.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            shutil.which - finds a program on PATH
            self.skipTest
            self.bench - Make a bench that is removed when the test ends.
            subprocess.run - runs an outside command and waits
            self.assertEqual
        """
        if not shutil.which("git"):
            self.skipTest("git is not installed")
        bench = self.bench({"a.sh": "", "sub/b.sh": "", "skipped.sh": "", ".gitignore": "skipped.sh\n", "ci-out/c.sh": "", "x.txt": ""})
        subprocess.run(["git", "init", "-q", str(bench.lab.root)], check=True)
        self.assertEqual(bench.ctx.files(".sh"), ["a.sh", "sub/b.sh"])

    def test_shell_scripts_that_do_not_parse_fail_the_job_and_are_named(self):
        """bash -n reads each script: one with a syntax error fails the job and its name is said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.shell_syntax - Make sure every shell script parses.
            self.assertIn
            self.assertNotIn
        """
        bench = self.bench({"good.sh": "echo hi\n", "bad.sh": "if then\n"}, PATH="/usr/bin:/bin")
        self.assertEqual(jobs.shell_syntax(bench.ctx), 1)
        self.assertIn("syntax error in bad.sh", bench.lines)
        self.assertNotIn("syntax error in good.sh", bench.lines)
        fine = self.bench({"good.sh": "echo hi\n"}, PATH="/usr/bin:/bin")
        self.assertEqual(jobs.shell_syntax(fine.ctx), 0)

    def test_shellcheck_is_given_the_level_of_the_settings_and_every_script(self):
        """ShellCheck gets the level of the settings and the sorted .sh files, and its code is the job's.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.shellcheck - Find mistakes in the shell scripts with ShellCheck.
        """
        bench = self.bench({"b.sh": "", "a.sh": "", "docs/x.md": ""}, SHELLCHECK_SEVERITY="warning")
        bench.fake("shellcheck", code=1)
        self.assertEqual(jobs.shellcheck(bench.ctx), 1)
        self.assertEqual(bench.asked("shellcheck"), [["--severity=warning", "--format=gcc", "a.sh", "b.sh"]])

    def test_ruff_gets_the_rules_of_the_settings_and_keeps_its_report_only_when_it_finished(self):
        """The settings become options, and a code above 1 (Ruff itself failed) takes the report away.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.ruff - Find wrong or unsafe code in the Python files with Ruff.
            self.assertIn
            json.loads - parses JSON text
            self.assertFalse
        """
        bench = self.bench()
        bench.fake("ruff", code=1, stdout='[{"code": "S101"}]')
        self.assertEqual(jobs.ruff(bench.ctx), 1)
        argv = bench.asked("ruff")[0]
        self.assertEqual(argv[:5], ["check", "--no-cache", "--output-format", "json", "--select"])
        self.assertIn("E9,F63,F7,F82,S", argv)
        self.assertIn("S603", argv)
        self.assertEqual(argv[argv.index("--per-file-ignores") + 1], "tests/**:S")
        self.assertEqual(argv[-1], ".")
        self.assertEqual(json.loads((bench.ctx.out / "ruff.json").read_text(encoding="utf-8")), [{"code": "S101"}])
        bench.fake("ruff", code=2, stdout="not a report")
        self.assertEqual(jobs.ruff(bench.ctx), 2)
        self.assertFalse((bench.ctx.out / "ruff.json").exists())

    def test_yamllint_reads_the_yaml_files_and_only_them(self):
        """Every .yml and .yaml file is given to yamllint with the relaxed rules.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.yamllint - Check the YAML files with yamllint.
            self.assertIn
            self.assertNotIn
        """
        bench = self.bench({"a.yaml": "a: 1\n", "d/b.yml": "b: 2\n", "c.txt": "", "ci-out/skip.yaml": ""})
        bench.fake("yamllint")
        self.assertEqual(jobs.yamllint(bench.ctx), 0)
        argv = bench.asked("yamllint")[0]
        self.assertEqual(argv[0], "-d")
        self.assertIn("extends: relaxed", argv[1])
        self.assertIn("colons: {max-spaces-after: -1}", argv[1])
        self.assertIn("a.yaml", argv)
        self.assertIn("d/b.yml", argv)
        self.assertNotIn("ci-out/skip.yaml", argv)

    def test_gitleaks_reads_the_history_when_there_is_one_and_the_files_when_there_is_not(self):
        """The mode is git in a repository and dir outside one, and the report is redacted.

        A failure of Gitleaks itself takes the report away.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.gitleaks - Look for secrets in the history of the repository (or in its files, when it has none) with Gitleaks.
            self.assertIn
            self.assertTrue
            self.assertFalse
        """
        bench = self.bench()
        bench.fake("gitleaks", after=[["--report-path", "[]"]])
        self.assertEqual(jobs.gitleaks(bench.ctx), 0)
        self.assertEqual(bench.asked("gitleaks")[0][0], "dir")
        self.assertIn("--redact", bench.asked("gitleaks")[0])
        self.assertTrue((bench.ctx.out / "gitleaks.json").is_file())
        (bench.lab.root / ".git").mkdir()
        self.assertEqual(jobs.gitleaks(bench.ctx), 0)
        self.assertEqual(bench.asked("gitleaks")[1][0], "git")
        bench.fake("gitleaks", code=1, after=[["--report-path", '[{"RuleID": "x"}]']])
        self.assertEqual(jobs.gitleaks(bench.ctx), 1)
        self.assertTrue((bench.ctx.out / "gitleaks.json").is_file())
        bench.fake("gitleaks", code=126, after=[["--report-path", "half"]])
        self.assertEqual(jobs.gitleaks(bench.ctx), 126)
        self.assertFalse((bench.ctx.out / "gitleaks.json").exists())

    def test_opengrep_reads_the_rules_of_the_settings_and_refuses_to_run_with_none(self):
        """Each folder of rules becomes --config and each path left out --exclude; no rules is a failure.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.opengrep - Look for dangerous code patterns with Opengrep, using rules kept in this repository.
            self.assertTrue
            self.assertIn
        """
        bench = self.bench()
        bench.fake("opengrep", after=[["--json-output", "{}"]])
        self.assertEqual(jobs.opengrep(bench.ctx), 0)
        argv = bench.asked("opengrep")[0]
        self.assertEqual(argv[:3], ["scan", "--quiet", "--error"])
        self.assertEqual(argv[argv.index("--config") + 1], "ci/rules")
        self.assertEqual([argv[i + 1] for i, word in enumerate(argv) if word == "--exclude"], ["ci-out", "seed-out"])
        self.assertTrue((bench.ctx.out / "opengrep.json").is_file())
        bare = self.bench(OPENGREP_OWN_RULES="", OPENGREP_RULES="")
        bare.fake("opengrep")
        self.assertEqual(jobs.opengrep(bare.ctx), 1)
        self.assertIn("ci: opengrep has no rules: set OPENGREP_OWN_RULES in vars/ci.env", bare.lines)

    def test_the_bill_of_materials_is_written_in_both_formats(self):
        """Syft reads the repository folder, leaves out the settings' paths and writes CycloneDX and SPDX.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.sbom_source - Write the bill of materials of the source: the packages it declares, in the two common formats.
            self.assertIn
            self.assertTrue
        """
        bench = self.bench()
        bench.fake("syft", equals=[["cyclonedx-json", "{}"], ["spdx-json", "{}"]])
        self.assertEqual(jobs.sbom_source(bench.ctx), 0)
        argv = bench.asked("syft")[0]
        self.assertEqual(argv[0], f"dir:{bench.lab.root}")
        self.assertIn("./ci-out/**", argv)
        self.assertTrue((bench.ctx.out / "sbom-source.cdx.json").is_file() and (bench.ctx.out / "sbom-source.spdx.json").is_file())

    def test_grype_reads_the_bill_of_materials_and_tells_a_missing_database_from_a_finding(self):
        """No bill of materials fails the job, and no database is 127 (it did not run).

        Any other failure of Grype is a failure.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.grype_source - Look for known vulnerabilities in the declared packages with Grype.
            self.assertTrue
            self.assertFalse
        """
        bench = self.bench()
        bench.fake("grype", stdout='{"matches": []}')
        self.assertEqual(jobs.grype_source(bench.ctx), 1)
        self.assertTrue(any("sbom-source" in line for line in bench.lines))
        (bench.ctx.out / "sbom-source.cdx.json").write_text("{}", encoding="utf-8")
        self.assertEqual(jobs.grype_source(bench.ctx), 0)
        self.assertEqual(bench.asked("grype")[0][0], f"sbom:{bench.ctx.out / 'sbom-source.cdx.json'}")
        self.assertTrue((bench.ctx.out / "grype-source.json").is_file())
        bench.fake("grype", code=1, stderr="ERROR failed to load vulnerability db: database does not exist\n")
        self.assertEqual(jobs.grype_source(bench.ctx), 127)
        self.assertFalse((bench.ctx.out / "grype-source.json").exists())
        bench.fake("grype", code=1, stderr="something else\n")
        self.assertEqual(jobs.grype_source(bench.ctx), 1)

    def test_checkov_keeps_its_report_when_it_finished_and_says_so_when_it_did_not(self):
        """A report is kept for code 0 or 1, and an empty one is written when Checkov leaves none.

        Any other code is 2.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.checkov - Check the infrastructure files for insecure settings with Checkov.
            json.loads - parses JSON text
            self.assertIn
            self.assertFalse
        """
        bench = self.bench()
        bench.fake("checkov", code=1, inside=[["--output-file-path", "results_sarif.sarif", '{"runs": [1]}']])
        self.assertEqual(jobs.checkov(bench.ctx), 1)
        self.assertEqual(json.loads((bench.ctx.out / "checkov.sarif").read_text(encoding="utf-8")), {"runs": [1]})
        argv = bench.asked("checkov")[0]
        self.assertEqual(argv[argv.index("--framework") + 1:argv.index("--framework") + 4], ["terraform", "github_actions", "gitlab_ci"])
        self.assertIn("--skip-download", argv)
        bench.fake("checkov", code=0)
        self.assertEqual(jobs.checkov(bench.ctx), 0)
        self.assertEqual(json.loads((bench.ctx.out / "checkov.sarif").read_text(encoding="utf-8"))["version"], "2.1.0")
        bench.fake("checkov", code=3)
        self.assertEqual(jobs.checkov(bench.ctx), 2)
        self.assertFalse((bench.ctx.out / "checkov.sarif").exists())

    def test_the_tests_job_hands_the_settings_to_the_test_runner(self):
        """The runner gets -j and the filter of the settings, and the source folder on the path of Python.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            self.assertEqual
            jobs.tests - Run every test file of JDUB, a few at a time.
            json.loads - parses JSON text
        """
        bench = self.bench(CI_TEST_JOBS="3", CI_TEST_FILTER="cli lint")
        bench.add("tests/run_all.py", "import json, os, sys\nopen(os.environ['OUT'], 'w').write(json.dumps([sys.argv[1:], os.environ['PYTHONPATH']]))\n")
        out = bench.lab.path / "run.json"
        bench.ctx.env["OUT"] = str(out)
        self.assertEqual(jobs.tests(bench.ctx), 0)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), [["-j", "3", "cli", "lint"], str(bench.lab.root / "src")])

    def test_the_definition_job_finds_a_forge_file_that_is_not_what_the_definition_makes(self):
        """The job passes when the forge files are as exported, and fails after a change by hand.

        It names the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.bench - Make a bench that is removed when the test ends.
            shutil.copy - copies a file
            self.assertEqual
            jobs.definition - Check that the definition of the pipeline is sound and the files of the forges are up to date.
            self.assertTrue
        """
        bench = self.bench()
        for name in (".github/workflows/pipeline.yml", ".gitea/workflows/pipeline.yaml", ".gitlab-ci.yml"):
            (bench.lab.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(support.REPO / name, bench.lab.root / name)
        self.assertEqual(jobs.definition(bench.ctx), 0, bench.lines)
        bench.add(".gitlab-ci.yml", "stages: []\n")
        self.assertEqual(jobs.definition(bench.ctx), 1)
        self.assertTrue(any(".gitlab-ci.yml is not what the definition makes" in line for line in bench.lines), bench.lines)

    def test_a_setting_of_the_file_is_replaced_by_the_environment(self):
        """A line of vars/ci.env gives the value, and a variable of the same name replaces it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.repo_settings - Read the settings of the repository itself, with no environment variable and no home folder.
            self.assertEqual
            jobs.load_conf - Read the settings of the pipeline from vars/ci.env.
            self.assertNotIn
        """
        cfg = support.repo_settings()
        self.assertEqual(jobs.load_conf(cfg, {})["CI_TEST_JOBS"], "2")
        self.assertEqual(jobs.load_conf(cfg, {"CI_TEST_JOBS": "5"})["CI_TEST_JOBS"], "5")
        self.assertNotIn("#", "".join(jobs.load_conf(cfg, {})))


if __name__ == "__main__":
    unittest.main()
