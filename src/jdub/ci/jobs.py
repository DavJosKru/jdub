"""The jobs of the pipeline that JDUB runs: each one starts a tool, or a check of JDUB's own, and says with its exit code how it went."""
from __future__ import annotations

import os
import shutil
import subprocess  # noqa: S404  (the jobs start the pipeline's tools with a list of arguments, never through a shell)
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional

from jdub import toolbox
from jdub.ci import OUT, tools
from jdub.settings import Settings

SKIP = {".git", "ci-out", "__pycache__", "node_modules", ".venv", "seed-out", ".ruff_cache", ".jdub"}
YAMLLINT = "{extends: relaxed, rules: {line-length: disable, colons: {max-spaces-after: -1}, commas: {max-spaces-after: -1}}}"
EMPTY_SARIF = '{"version":"2.1.0","runs":[{"tool":{"driver":{"name":"%s"}},"results":[]}]}\n'
TOOLS = {"shellcheck": ["shellcheck"], "ruff": ["python"], "yamllint": ["python"], "checkov": ["checkov"], "gitleaks": ["gitleaks"],
         "opengrep": ["opengrep"], "sbom-source": ["syft"], "grype-source": ["grype"], "nuclei": ["nuclei", "nuclei-templates"],
         "grype": ["grype"], "sbom": ["syft"], "image-secrets": ["gitleaks"]}       # job -> the tools of the lock files it needs
TOOLS_OF = {"ruff": "python", "yamllint": "python"}      # a program that is installed under another name than its own


@dataclass
class Ctx:
    """What a job needs: the repository, the folder of its reports, the settings of the pipeline and a way to say things and to start programs."""

    cfg: Settings
    out: Path
    conf: Dict[str, str]
    env: Dict[str, str]
    emit: Callable[[str], None]
    install: Callable[..., int] = field(default=tools.install)

    @property
    def root(self) -> Path:
        """Name the folder of the repository.

        Inputs:
            None.
        Returns:
            The folder.
        Calls:
            None.
        """
        return self.cfg.root

    def words(self, name: str) -> List[str]:
        """Split a setting of vars/ci.env into its words.

        Inputs:
            name: the setting.
        Returns:
            The words, or none when the setting is empty or missing.
        Calls:
            self.conf.get - Give one setting as text.
        """
        return self.conf.get(name, "").split()

    def files(self, *suffixes: str) -> List[str]:
        """List our own files that end in one of the suffixes.

        The files are the ones Git knows or would take, apart from folders that hold reports and caches.

        Inputs:
            suffixes: for example ".sh".
        Returns:
            Paths from the repository folder, sorted.
        Calls:
            subprocess.run - runs an outside command and waits
            self.root.rglob
        """
        names: List[str] = []
        try:
            listed = subprocess.run(["git", "-C", str(self.root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, timeout=60)
            if listed.returncode == 0:
                names = [n for n in listed.stdout.decode("utf-8", "replace").split("\0") if n]
        except (OSError, subprocess.SubprocessError):
            names = []
        if not names:
            names = [p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()]
        return sorted(n for n in names if n.endswith(suffixes) and not set(n.split("/")) & SKIP and (self.root / n).is_file())

    def need(self, program: str) -> bool:
        """Say whether a program can be started, and put it there from the lock files when it may be.

        Inputs:
            program: its name.
        Returns:
            True when it is on the path of the tools. When it is not, the line shown says how to get it.
        Calls:
            shutil.which - finds a program on PATH
            self.env.get - Give one setting as text.
            TOOLS_OF.get
            self.conf.get - Give one setting as text.
            self.emit
            self.install - Install tools with the fake outside world.
        """
        if shutil.which(program, path=self.env.get("PATH")):
            return True
        name = TOOLS_OF.get(program, program)
        if self.conf.get("CI_AUTO_TOOLS", "true").lower() != "false":
            self.emit(f"ci: '{program}' is not installed; putting it there from the lock files")
            self.install(self.cfg, [name], self.env, self.emit)
            if shutil.which(program, path=self.env.get("PATH")):
                return True
        self.emit(f"ci: '{program}' is not installed (./ci/run.sh tools {name} installs it)")
        return False

    def call(self, argv: List[str], to: Optional[Path] = None, extra: Optional[Mapping[str, str]] = None, keep: Optional[List[str]] = None, quiet: bool = False) -> int:
        """Start a program in the repository and show what it says.

        Inputs:
            argv: the program and its arguments.
            to: a file that gets the program's output instead of the screen (its errors are still shown).
            extra: more environment for this program.
            keep: a list that gets every line the program said, for a job that has to read them.
            quiet: show nothing of what it said (a program that cannot be started is still shown); a question to the engine, or a clean-up that may find nothing to do.
        Returns:
            Its exit code, or 127 when it cannot be started.
        Calls:
            open
            subprocess.run - runs an outside command and waits
            subprocess.Popen - starts an outside command
            self.emit
        """
        env = {**self.env, **(extra or {})}
        lines: List[str] = []
        try:
            if to is not None:
                with open(to, "wb") as sink:
                    done = subprocess.run(argv, cwd=self.root, env=env, stdout=sink, stderr=subprocess.PIPE, timeout=3600)
                lines = done.stderr.decode("utf-8", "replace").splitlines()
                code = done.returncode
            else:
                with subprocess.Popen(argv, cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as proc:
                    lines = [line.rstrip("\n") for line in proc.stdout or []]
                code = proc.returncode
        except OSError as bad:
            self.emit(f"ci: {argv[0]} could not be started: {bad}")
            return 127
        for line in [] if quiet else lines:
            self.emit(line)
        if keep is not None:
            keep += lines
        return code


def load_conf(cfg: Settings, env: Mapping[str, str]) -> Dict[str, str]:
    """Read the settings of the pipeline from vars/ci.env.

    Each line is replaced by an environment variable of the same name when there is one.

    Inputs:
        cfg: the settings.
        env: the environment.
    Returns:
        The settings by name.
    Calls:
        None.
    """
    found: Dict[str, str] = {}
    path = cfg.root / "vars" / "ci.env"
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        name, sep, value = line.partition("=")
        if sep and name.strip() and not name.lstrip().startswith("#"):
            found[name.strip()] = env.get(name.strip(), value.strip())
    return found


def make(cfg: Settings, env: Mapping[str, str], emit: Callable[[str], None]) -> Ctx:
    """Make the context of a run.

    Inputs:
        cfg: the settings.
        env: the environment.
        emit: shows a line.
    Returns:
        The context: the reports go to CI_OUT (ci-out), and the tools of the pipeline come first on the path.
    Calls:
        load_conf - Read the settings of the pipeline from vars/ci.env.
        Path - builds a filesystem path
        toolbox.home - Name the folder where the tools are kept between runs.
        os.pathsep.join
        Ctx - What a job needs: the repository, the folder of its reports, the settings of the pipeline and a way to say things and to start programs.
    """
    conf = load_conf(cfg, env)
    out = Path(env.get("CI_OUT") or conf.get("CI_OUT") or OUT)
    out = out if out.is_absolute() else cfg.root / out
    where = toolbox.home(cfg, env)
    path = os.pathsep.join([str(where / "venv" / "bin"), str(where / "bin"), env.get("PATH", os.defpath)])
    return Ctx(cfg, out, conf, {**env, "PATH": path, "CI_HOME": str(where), "CI_ROOT": str(cfg.root), "CI_OUT": str(out)}, emit)


def definition(ctx: Ctx) -> int:
    """Check that the definition of the pipeline is sound and the files of the forges are up to date.

    Inputs:
        ctx: the context.
    Returns:
        0, or 1 after naming every problem.
    Calls:
        pin.check - Compare the shared files with the pin file, and the shared jobs with JDUB's definition.
        export.problems - Say how the files of the forges differ from what the definition makes.
    """
    from jdub.ci import export
    from jdub.lint import pin
    problems = pin.check(ctx.cfg) + export.problems(ctx.cfg)
    for problem in problems:
        ctx.emit(problem)
    ctx.emit("the definition is sound and the files of the forges are up to date" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


def code_rules(ctx: Ctx) -> int:
    """Run JDUB's own rules: the size and comment rules of the code, then the checks of jdub lint.

    Inputs:
        ctx: the context.
    Returns:
        0 when both pass, otherwise 1.
    Calls:
        lint.run - Run the checks that are named, or all of them, and say what each found.
    """
    from jdub import lint
    first = ctx.call([sys.executable, "scripts/codecheck.py"])
    return 1 if first or lint.run(ctx.cfg, [], ctx.emit) else 0


def tests(ctx: Ctx) -> int:
    """Run every test file of JDUB, a few at a time.

    Inputs:
        ctx: the context (CI_TEST_JOBS: how many files at once; CI_TEST_FILTER: only the files whose name holds one of these words).
    Returns:
        0 when every file passed, otherwise 1.
    Calls:
        None.
    """
    argv = [sys.executable, "tests/run_all.py", "-j", ctx.conf.get("CI_TEST_JOBS") or "2", *ctx.words("CI_TEST_FILTER")]
    return ctx.call(argv, extra={"PYTHONPATH": str(ctx.root / "src")})


def shell_syntax(ctx: Ctx) -> int:
    """Make sure every shell script parses.

    Inputs:
        ctx: the context.
    Returns:
        0 when all do, otherwise 1 after naming the ones that do not.
    Calls:
        None.
    """
    bad = [name for name in ctx.files(".sh") if ctx.call(["bash", "-n", name])]
    for name in bad:
        ctx.emit(f"syntax error in {name}")
    return 1 if bad else 0


def shellcheck(ctx: Ctx) -> int:
    """Find mistakes in the shell scripts with ShellCheck.

    Inputs:
        ctx: the context (SHELLCHECK_SEVERITY: error, warning, info or style).
    Returns:
        ShellCheck's status; 127 when it is not installed.
    Calls:
        None.
    """
    files = ctx.files(".sh")
    if not ctx.need("shellcheck"):
        return 127
    return ctx.call(["shellcheck", f"--severity={ctx.conf.get('SHELLCHECK_SEVERITY') or 'error'}", "--format=gcc", *files]) if files else 0


def ruff(ctx: Ctx) -> int:
    """Find wrong or unsafe code in the Python files with Ruff.

    Its security rules (S) stand where Bandit stood.

    Inputs:
        ctx: the context (RUFF_SELECT, RUFF_IGNORE, RUFF_PER_FILE_IGNORES and RUFF_EXCLUDE).
    Returns:
        Ruff's status (1: findings; anything higher: Ruff itself failed, and its report is removed); 127 when it is not installed.
    Calls:
        None.
    """
    if not ctx.need("ruff"):
        return 127
    argv = ["ruff", "check", "--no-cache", "--output-format", "json"]
    argv += ["--select", ctx.conf["RUFF_SELECT"]] if ctx.conf.get("RUFF_SELECT") else []
    for flag, name in (("--ignore", "RUFF_IGNORE"), ("--per-file-ignores", "RUFF_PER_FILE_IGNORES"), ("--extend-exclude", "RUFF_EXCLUDE")):
        for word in ctx.words(name):
            argv += [flag, word]
    code = ctx.call([*argv, "."], to=ctx.out / "ruff.json")
    if code > 1:
        (ctx.out / "ruff.json").unlink(missing_ok=True)
    return code


def yamllint(ctx: Ctx) -> int:
    """Check the YAML files with yamllint.

    Long lines and values lined up in columns are allowed: the data files carry their reasons on the line, and line up what is alike.

    Inputs:
        ctx: the context.
    Returns:
        yamllint's status; 127 when it is not installed.
    Calls:
        None.
    """
    if not ctx.need("yamllint"):
        return 127
    files = ctx.files(".yml", ".yaml")
    return ctx.call(["yamllint", "-d", YAMLLINT, *files]) if files else 0


def gitleaks(ctx: Ctx) -> int:
    """Look for secrets in the history of the repository (or in its files, when it has none) with Gitleaks.

    Inputs:
        ctx: the context. A .gitleaks.toml in the repository lists what is allowed, each with its reason.
    Returns:
        Gitleaks' status (1: leaks found; higher: Gitleaks itself failed, and its report is removed); 127 when it is not installed.
    Calls:
        None.
    """
    if not ctx.need("gitleaks"):
        return 127
    kind = "git" if (ctx.root / ".git").exists() else "dir"
    report = ctx.out / "gitleaks.json"
    code = ctx.call(["gitleaks", kind, "--redact", "--no-banner", "--report-format", "json", "--report-path", str(report), "."])
    if code > 1:
        report.unlink(missing_ok=True)
    return code


def opengrep(ctx: Ctx) -> int:
    """Look for dangerous code patterns with Opengrep, using rules kept in this repository.

    Inputs:
        ctx: the context (OPENGREP_OWN_RULES: folders of rules of ours; OPENGREP_RULES: more; OPENGREP_EXCLUDE: paths left out).
    Returns:
        Opengrep's status (1: findings; higher: it failed, and its report is removed); 127 when it is not installed.
    Calls:
        None.
    """
    if not ctx.need("opengrep"):
        return 127
    rules = ctx.words("OPENGREP_OWN_RULES") + ctx.words("OPENGREP_RULES")
    if not rules:
        ctx.emit("ci: opengrep has no rules: set OPENGREP_OWN_RULES in vars/ci.env")
        return 1
    argv = ["opengrep", "scan", "--quiet", "--error"]
    for rule in rules:
        argv += ["--config", rule]
    for path in ctx.words("OPENGREP_EXCLUDE"):
        argv += ["--exclude", path]
    code = ctx.call([*argv, "--json-output", str(ctx.out / "opengrep.json"), "."])
    if code > 1:
        (ctx.out / "opengrep.json").unlink(missing_ok=True)
    return code


def sbom_source(ctx: Ctx) -> int:
    """Write the bill of materials of the source: the packages it declares, in the two common formats.

    Inputs:
        ctx: the context (SBOM_SOURCE_EXCLUDE: paths Syft leaves out).
    Returns:
        Syft's status; 127 when it is not installed.
    Calls:
        None.
    """
    if not ctx.need("syft"):
        return 127
    argv = ["syft", f"dir:{ctx.root}", "-q"]
    for path in ctx.words("SBOM_SOURCE_EXCLUDE"):
        argv += ["--exclude", path]
    argv += ["-o", f"cyclonedx-json={ctx.out / 'sbom-source.cdx.json'}", "-o", f"spdx-json={ctx.out / 'sbom-source.spdx.json'}"]
    return ctx.call(argv, extra={"SYFT_CHECK_FOR_APP_UPDATE": "false"})


def run_grype(ctx: Ctx, source: str, report: Path) -> int:
    """Run Grype on a source and keep its JSON report, telling a missing database from a failure.

    Grype reads the database of vulnerabilities that it keeps in CI_HOME.

    Inputs:
        ctx: the context.
        source: what Grype reads: sbom:FILE, docker-archive:FILE or docker:IMAGE.
        report: the file that gets the report. It is removed when Grype fails.
    Returns:
        0 when Grype ran, whatever it found (the gate judges how a job ended, not what it found: milestone M8), otherwise 1; 127 when it is not installed or has no database
        of vulnerabilities and cannot fetch one.
    Calls:
        Path - builds a filesystem path
    """
    if not ctx.need("grype"):
        return 127
    extra = {"GRYPE_CHECK_FOR_APP_UPDATE": "false", "GRYPE_DB_CACHE_DIR": str(Path(ctx.env["CI_HOME"]) / "grype-db")}
    said: List[str] = []
    code = ctx.call(["grype", source, "-o", "json"], to=report, extra=extra, keep=said)
    if code:
        report.unlink(missing_ok=True)
    if code and any("vulnerability db" in line for line in said):
        ctx.emit("ci: Grype has no database of vulnerabilities and could not fetch one, so it did not run; a computer with a network fetches it (GRYPE_DB_CACHE_DIR)")
        return 127
    return 1 if code else 0


def grype_source(ctx: Ctx) -> int:
    """Look for known vulnerabilities in the declared packages with Grype.

    Grype reads the bill of materials that the job sbom-source wrote, and the database of vulnerabilities it keeps in CI_HOME.

    Inputs:
        ctx: the context.
    Returns:
        0 when Grype ran, whatever it found (the gate judges how a job ended, not what it found: milestone M8), otherwise 1; 127 when it is not installed or has no database and cannot fetch one.
    Calls:
        run_grype - Run Grype on a source and keep its JSON report, telling a missing database from a failure.
    """
    if not ctx.need("grype"):
        return 127
    source = ctx.out / "sbom-source.cdx.json"
    if not source.is_file() or source.stat().st_size == 0:
        ctx.emit("ci: ci-out/sbom-source.cdx.json is missing; the job sbom-source makes it (./ci/run.sh job sbom-source)")
        return 1
    return run_grype(ctx, f"sbom:{source}", ctx.out / "grype-source.json")


def checkov(ctx: Ctx) -> int:
    """Check the infrastructure files for insecure settings with Checkov.

    These are the OpenTofu modules and the workflow files.

    Inputs:
        ctx: the context (CHECKOV_FRAMEWORKS: the kinds of files; CHECKOV_SKIP: paths left out).
    Returns:
        Checkov's status (1: failed checks); 2 when it did not finish; 127 when it is not installed. The report is ci-out/checkov.sarif.
    Calls:
        Path - builds a filesystem path
        tempfile.mkdtemp - makes a temporary folder
        shutil.move - moves a file or folder
        shutil.rmtree - deletes a folder tree
    """
    if not ctx.need("checkov"):
        return 127
    sarif = ctx.out / "checkov.sarif"
    sarif.unlink(missing_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="checkov-"))
    argv = ["checkov", "--directory", ".", "--output", "cli", "--output", "sarif", "--output-file-path", str(folder), "--skip-download", "--quiet", "--compact"]
    frameworks = ctx.words("CHECKOV_FRAMEWORKS")
    argv += ["--framework", *frameworks] if frameworks else []
    for path in ctx.words("CHECKOV_SKIP"):
        argv += ["--skip-path", path]
    code = ctx.call(argv)
    found = sorted(folder.glob("*.sarif"))
    if code <= 1 and found:
        shutil.move(str(found[0]), str(sarif))
    elif code == 0:
        sarif.write_text(EMPTY_SARIF % "checkov", encoding="utf-8")
    else:
        ctx.emit(f"ci: checkov did not finish (status {code}); no report was kept")
        code = 2
    shutil.rmtree(folder, ignore_errors=True)
    return code


JOBS: Dict[str, Callable[[Ctx], int]] = {
    "definition": definition, "code-rules": code_rules, "tests": tests, "shell-syntax": shell_syntax, "shellcheck": shellcheck, "ruff": ruff,
    "yamllint": yamllint, "gitleaks": gitleaks, "opengrep": opengrep, "sbom-source": sbom_source, "grype-source": grype_source, "checkov": checkov,
}
