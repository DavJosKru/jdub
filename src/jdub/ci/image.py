"""JDUB's own image: the job that builds it and the jobs that scan it, as SAM's pipeline does for SAM's."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Callable, Dict, List, Optional, Tuple

from jdub import VERSION
from jdub.ci import OUT, hardening, layers, neuvector, report, unauthorized
from jdub.ci import jobs as checks
from jdub.ci.jobs import Ctx

ARCHIVE = "image.tar"           # the image saved as a file: what the build job leaves for the jobs that start on other machines
RECORD = "image.json"           # what the build job made: the name, the identity and the revision of the image
DEFAULT = "jdub-toolbox:ci"     # the name of the image when CI_IMAGE says none
ALWAYS_SKIPPED = ("/proc", "/sys", "/dev", "/cfg", "/out")      # folders of the image that the search for secrets never reads
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def docker_of(ctx: Ctx) -> Optional[str]:
    """Find the container engine program and check that the engine answers, and say so when it does not.

    Inputs:
        ctx: the context.
    Returns:
        The path of docker, or None after saying that the job did not run (no docker here, or an engine that does not answer; Podman is not tried).
    Calls:
        shutil.which - finds a program on PATH
    """
    found = shutil.which("docker", path=ctx.env.get("PATH"))
    if found is None:
        ctx.emit("ci: the jobs of the image need Docker, and there is no docker on this computer (Podman is not tried)")
        return None
    if ctx.call([found, "info", "--format", "{{.ServerVersion}}"], quiet=True):
        ctx.emit("ci: Docker is installed and does not answer: is its engine running, and may this user use it?")
        return None
    return found


def reference(ctx: Ctx) -> Tuple[str, bool]:
    """Name the image the jobs work on.

    Inputs:
        ctx: the context (CI_IMAGE of vars/ci.env; a variable of that name in the environment names another image of the engine for one run).
    Returns:
        The name, and whether the environment named it: then the archive of the build job is not the image, and the engine is asked for it.
    Calls:
        None.
    """
    return ctx.conf.get("CI_IMAGE") or DEFAULT, bool(ctx.env.get("CI_IMAGE"))


def present(ctx: Ctx, docker: str, ref: str) -> bool:
    """Ask the engine whether it has an image.

    Inputs:
        ctx: the context.
        docker: the engine's program.
        ref: the image's name.
    Returns:
        True when it has.
    Calls:
        None.
    """
    return ctx.call([docker, "image", "inspect", "--format", "{{.Id}}", ref], quiet=True) == 0


def ready(ctx: Ctx, docker: str, ref: str, named: bool) -> bool:
    """Make sure the engine has the image, loading it from the build job's archive if need be.

    The archive of the build job is loaded when this computer's engine has not got the image, as on a machine that did not build it.

    Inputs:
        ctx: the context.
        docker: the engine's program.
        ref: the image's name.
        named: the environment named this image, so the archive is not it.
    Returns:
        True when the engine has the image. False after saying what to do: the job build-image makes it.
    Calls:
        present - Ask the engine whether it has an image.
    """
    if present(ctx, docker, ref):
        return True
    archive = ctx.out / ARCHIVE
    if not named and archive.is_file() and archive.stat().st_size and ctx.call([docker, "load", "-i", str(archive)]) == 0 and present(ctx, docker, ref):
        return True
    ctx.emit(f"ci: the engine has no image {ref}" + ("" if named else f" and {OUT}/{ARCHIVE} does not hold it") + ": the job build-image makes it (./ci/run.sh job build-image --image)")
    return False


def source_of(ctx: Ctx, ref: str, named: bool) -> str:
    """Say where Grype and Syft read the image from.

    Inputs:
        ctx: the context.
        ref: the image's name.
        named: the environment named this image.
    Returns:
        docker-archive:FILE when the build job left its archive and no other image was named (no engine is needed then), otherwise docker:IMAGE.
    Calls:
        None.
    """
    archive = ctx.out / ARCHIVE
    return f"docker-archive:{archive}" if not named and archive.is_file() and archive.stat().st_size else f"docker:{ref}"


def commit(ctx: Ctx) -> str:
    """Name the commit that the image is made from.

    Inputs:
        ctx: the context.
    Returns:
        The commit's hash, or unknown when the folder is not a repository.
    Calls:
        None.
    """
    lines: List[str] = []
    code = ctx.call(["git", "-C", str(ctx.root), "rev-parse", "HEAD"], keep=lines, quiet=True)
    return lines[-1].strip() if code == 0 and lines else "unknown"


def smoke(ctx: Ctx, docker: str, ref: str) -> bool:
    """Start the image once, the way a person does, and check that the program in it answers.

    Inputs:
        ctx: the context.
        docker: the engine's program.
        ref: the image's name.
    Returns:
        True when jdub --version in the image ends with 0 and says its name.
    Calls:
        None.
    """
    said: List[str] = []
    code = ctx.call([docker, "run", "--rm", ref, "--version"], keep=said)
    if code or not any(line.startswith("jdub ") for line in said):
        ctx.emit(f"ci: the image {ref} was built, and jdub --version in it did not answer (status {code}): its first run is above")
        return False
    return True


def base_labels(ctx: Ctx, docker: str) -> List[str]:
    """Name the base of the recipe and the digest the engine holds for it, as labels of the new image.

    Inputs:
        ctx: the context (CI_IMAGE_BASE).
        docker: the engine's program.
    Returns:
        The options --label org.opencontainers.image.base.name and, when the digest is known, ...base.digest. The digest is the one in the name when the name pins
        it (name@sha256:...); otherwise the engine pulls the base and says which digest it holds. No options when CI_IMAGE_BASE is empty.
    Calls:
        DIGEST.search
    """
    base = ctx.conf.get("CI_IMAGE_BASE", "")
    if not base:
        return []
    labels = ["--label", f"{hardening.BASE_NAME}={base}"]
    said: List[str] = []
    found = DIGEST.search(base.partition("@")[2])
    if not found and ctx.call([docker, "pull", "--quiet", base], quiet=True) == 0 and ctx.call([docker, "image", "inspect", "--format", "{{index .RepoDigests 0}}", base], keep=said, quiet=True) == 0:
        found = DIGEST.search(said[-1].partition("@")[2]) if said else None
    return labels + (["--label", f"{hardening.BASE_DIGEST}={found.group(0)}"] if found else [])


def build_image(ctx: Ctx) -> int:
    """Build JDUB's image from the repository, start it once, and save it for the jobs that scan it.

    The image carries the labels version, revision and created of the Open Container Initiative (the recipe sets the title), and the name and digest of its base: image-hardening reads them.

    Inputs:
        ctx: the context (CI_IMAGE, CI_IMAGE_FILE, CI_IMAGE_BASE, CI_IMAGE_DOCKER_CLI and CI_IMAGE_ARCHIVE of vars/ci.env).
    Returns:
        0 when the image was built and answered; 1 when it was not, or the archive could not be written; 127 when there is no Docker. The files are ci-out/image.json (what
        the image is) and, unless CI_IMAGE_ARCHIVE is false, ci-out/image.tar (the image as a file, for a job that starts on another machine).
    Calls:
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        reference - Name the image the jobs work on.
        commit - Name the commit that the image is made from.
        datetime.now
        base_labels - Name the base of the recipe and the digest the engine holds for it, as labels of the new image.
        json.dumps - writes JSON text
        smoke - Start the image once, the way a person does, and check that the program in it answers.
    """
    docker = docker_of(ctx)
    if docker is None:
        return 127
    ref, _ = reference(ctx)
    recipe = ctx.conf.get("CI_IMAGE_FILE", "image/Containerfile")
    for name in (RECORD, ARCHIVE):
        (ctx.out / name).unlink(missing_ok=True)
    if not (ctx.root / recipe).is_file():
        ctx.emit(f"ci: {recipe} is missing: it is the recipe of the image (CI_IMAGE_FILE in vars/ci.env)")
        return 1
    revision = commit(ctx)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    argv = [docker, "build", "--pull", "--progress=plain", "-f", recipe, "-t", ref]
    for option, setting in (("BASE", "CI_IMAGE_BASE"), ("DOCKER_CLI", "CI_IMAGE_DOCKER_CLI")):
        argv += ["--build-arg", f"{option}={ctx.conf[setting]}"] if ctx.conf.get(setting) else []
    for label, value in (("version", VERSION), ("revision", revision), ("created", created)):
        argv += ["--label", f"org.opencontainers.image.{label}={value}"]
    if ctx.call(argv + base_labels(ctx, docker) + ["."]):
        ctx.emit(f"ci: the image {ref} was not built (the recipe is {recipe}; the log of the build is above)")
        return 1
    lines: List[str] = []
    if ctx.call([docker, "image", "inspect", "--format", "{{.Id}}", ref], keep=lines, quiet=True) or not lines:
        ctx.emit(f"ci: the engine has no image {ref} after the build")
        return 1
    saved = ""
    if ctx.conf.get("CI_IMAGE_ARCHIVE", "true").lower() != "false":
        ctx.out.mkdir(parents=True, exist_ok=True)
        if ctx.call([docker, "save", "-o", str(ctx.out / ARCHIVE), ref]):
            ctx.emit(f"ci: the image {ref} could not be saved as {OUT}/{ARCHIVE}")
            return 1
        saved = ARCHIVE
    record = {"image": ref, "id": lines[-1].strip(), "revision": revision, "version": VERSION, "archive": saved, "base": ctx.conf.get("CI_IMAGE_BASE", ""), "created": created}
    (ctx.out / RECORD).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    ctx.emit(f"image: {ref} is {record['id']}, made from commit {revision}" + (f"; saved as {OUT}/{ARCHIVE}" if saved else ""))
    return 0 if smoke(ctx, docker, ref) else 1


def grype(ctx: Ctx) -> int:
    """Look for known vulnerabilities in the image with Grype.

    Inputs:
        ctx: the context.
    Returns:
        0 when Grype ran, whatever it found (the gate judges how a job ended, not what it found: milestone M8), 1 when it failed or there is no image, and 127 when it
        is not installed or has no database and cannot fetch one. The report is ci-out/grype.json.
    Calls:
        reference - Name the image the jobs work on.
        source_of - Say where Grype and Syft read the image from.
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        ready - Make sure the engine has the image, loading it from the build job's archive if need be.
        checks.run_grype - Run Grype on a source and keep its JSON report, telling a missing database from a failure.
    """
    (ctx.out / "grype.json").unlink(missing_ok=True)
    ref, named = reference(ctx)
    source = source_of(ctx, ref, named)
    if source.startswith("docker:"):
        docker = docker_of(ctx)
        if docker is None:
            return 127
        if not ready(ctx, docker, ref, named):
            return 1
    return checks.run_grype(ctx, source, ctx.out / "grype.json")


def sbom(ctx: Ctx) -> int:
    """Write the bill of materials of the image, in the three formats Syft knows.

    Inputs:
        ctx: the context.
    Returns:
        Syft's status, or 1 when there is no image, or 127 when Syft is not installed. The files are ci-out/sbom.cdx.json (CycloneDX), ci-out/sbom.spdx.json (SPDX) and
        ci-out/sbom.syft.json (Syft's own, which keeps the most detail).
    Calls:
        reference - Name the image the jobs work on.
        source_of - Say where Grype and Syft read the image from.
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        ready - Make sure the engine has the image, loading it from the build job's archive if need be.
    """
    names = ("sbom.cdx.json", "sbom.spdx.json", "sbom.syft.json")
    for name in names:
        (ctx.out / name).unlink(missing_ok=True)
    if not ctx.need("syft"):
        return 127
    ref, named = reference(ctx)
    source = source_of(ctx, ref, named)
    if source.startswith("docker:"):
        docker = docker_of(ctx)
        if docker is None:
            return 127
        if not ready(ctx, docker, ref, named):
            return 1
    argv = ["syft", source, "-q"]
    for kind, name in zip(("cyclonedx-json", "spdx-json", "syft-json"), names):
        argv += ["-o", f"{kind}={ctx.out / name}"]
    return ctx.call(argv, extra={"SYFT_CHECK_FOR_APP_UPDATE": "false"})


def secrets_config(skipped: List[str]) -> str:
    """Write the settings of Gitleaks for a search through the files of an image.

    Inputs:
        skipped: the folders of the image that are not read.
    Returns:
        The text of the file: the default rules, and the folders left out.
    Calls:
        None.
    """
    paths = ", ".join("'''^/%s(/|$)'''" % one.strip("/") for one in skipped if one.strip("/"))
    return f'[extend]\nuseDefault = true\n\n[allowlist]\ndescription = "folders of the image that are not read"\npaths = [{paths}]\n'


def image_secrets(ctx: Ctx) -> int:
    """Look for keys and tokens in the files of the image with Gitleaks, run in a container of the image.

    The program is JDUB's and the image does not carry it, so it is shown to the container read-only in /cfg, a folder that is not read. The container has no
    network and runs as the user of this computer.

    Inputs:
        ctx: the context (IMAGE_SECRETS_SKIP of vars/ci.env: the folders that are not read; a file larger than 10 MB is not read either).
    Returns:
        0 when no secret was found; 1 when one was, or the search did not finish, or there is no image; 127 when Gitleaks is not installed or there is no Docker. The report is
        ci-out/image-secrets.json: where each secret is and which rule found it, never its value. A search that did not finish leaves no report.
    Calls:
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        reference - Name the image the jobs work on.
        ready - Make sure the engine has the image, loading it from the build job's archive if need be.
        Path - builds a filesystem path
        shutil.which - finds a program on PATH
        tempfile.mkdtemp - makes a temporary folder
        secrets_config - Write the settings of Gitleaks for a search through the files of an image.
        os.getuid
        os.getgid
        shutil.copyfile - copies a file
        shutil.rmtree - deletes a folder tree
    """
    target = ctx.out / "image-secrets.json"
    target.unlink(missing_ok=True)
    if not ctx.need("gitleaks"):
        return 127
    docker = docker_of(ctx)
    if docker is None:
        return 127
    ref, named = reference(ctx)
    if not ready(ctx, docker, ref, named):
        return 1
    tool = Path(shutil.which("gitleaks", path=ctx.env.get("PATH")) or "gitleaks").resolve()
    home = Path(ctx.env["CI_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="image-secrets-", dir=home))
    try:
        (work / "out").mkdir()
        (work / "gitleaks.toml").write_text(secrets_config([*ctx.words("IMAGE_SECRETS_SKIP"), *ALWAYS_SKIPPED]), encoding="utf-8")
        code = ctx.call([docker, "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp", "-v", f"{work / 'gitleaks.toml'}:/cfg/gitleaks.toml:ro",
                         "-v", f"{tool}:/cfg/gitleaks:ro", "-v", f"{work / 'out'}:/out", "--entrypoint", "/cfg/gitleaks", ref, "dir", "--config", "/cfg/gitleaks.toml",
                         "--redact", "--no-banner", "--max-target-megabytes", "10", "--exit-code", "2", "--report-format", "json", "--report-path", "/out/image-secrets.json", "/"])
        if code in (0, 2) and (work / "out" / "image-secrets.json").is_file():
            shutil.copyfile(work / "out" / "image-secrets.json", target)
            return 0 if code == 0 else 1
        ctx.emit(f"ci: gitleaks did not finish (status {code}); no report was kept")
        return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


def neuvector_scan(ctx: Ctx) -> int:
    """Scan the image with NeuVector's scanner, as the jobs of the images that JDUB uses do.

    The image goes to a registry that lives for the scan only (the scanner is JDUB's own, the same one that ./jdub ci scan starts).

    Inputs:
        ctx: the context (the settings NEUVECTOR_* of vars/ci.env).
    Returns:
        What neuvector.scan_images returns, or 1 when there is no image, or 127 when there is no Docker. The findings are listed in ci-out/neuvector.json and
        ci-out/neuvector/, not judged.
    Calls:
        reference - Name the image the jobs work on.
        neuvector.safe - Make a file name from an image's name.
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        ready - Make sure the engine has the image, loading it from the build job's archive if need be.
        neuvector.scan_images - Scan images that the engine has already, for example the one a pipeline has just built.
    """
    ref, named = reference(ctx)
    (ctx.out / "neuvector.json").unlink(missing_ok=True)
    (ctx.out / "neuvector" / (neuvector.safe(ref) + ".json")).unlink(missing_ok=True)
    docker = docker_of(ctx)
    if docker is None:
        return 127
    if not ready(ctx, docker, ref, named):
        return 1
    return neuvector.scan_images(ctx, [ref])


def load_image(ctx: Ctx) -> Tuple[Optional[layers.Image], int]:
    """Read the image from the archive of the build job, or from one that the engine saves for the job.

    Inputs:
        ctx: the context.
    Returns:
        The image and 0; or None and the job's status: 127 when there is no archive and no Docker, 1 when the image is not there, cannot be saved or cannot be read.
    Calls:
        reference - Name the image the jobs work on.
        docker_of - Find the container engine program and check that the engine answers, and say so when it does not.
        ready - Make sure the engine has the image, loading it from the build job's archive if need be.
        Path - builds a filesystem path
        tempfile.mkdtemp - makes a temporary folder
        layers.read - Read an image saved with docker save (or podman save, or an OCI layout) from its file.
        shutil.rmtree - deletes a folder tree
    """
    ref, named = reference(ctx)
    archive, work = ctx.out / ARCHIVE, None
    try:
        if named or not (archive.is_file() and archive.stat().st_size):
            docker = docker_of(ctx)
            if docker is None:
                if not named:
                    ctx.emit(f"ci: there is no {OUT}/{ARCHIVE} to read either (the job build-image leaves it): run that job first, or run this one where Docker has the image")
                return None, 127
            if not ready(ctx, docker, ref, named):
                return None, 1
            home = Path(ctx.env["CI_HOME"])
            home.mkdir(parents=True, exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix="image-", dir=home))
            archive = work / ARCHIVE
            if ctx.call([docker, "save", "-o", str(archive), ref]):
                ctx.emit(f"ci: the image {ref} could not be saved to be read")
                return None, 1
        try:
            return layers.read(archive), 0
        except layers.ImageError as exc:
            ctx.emit(f"ci: {exc}")
            return None, 1
    finally:
        if work is not None:
            shutil.rmtree(work, ignore_errors=True)


def judged(ctx: Ctx, tool: str, found: List[report.Finding], path: Path) -> int:
    """Write the report of a check of the image and say what it found.

    Inputs:
        ctx: the context (IMAGE_RULES_FAIL: the mildest severity that fails the job, high when it says none).
        tool: the job's name.
        found: the findings.
        path: the SARIF file to write.
    Returns:
        0 when no finding fails the job, 1 when one does.
    Calls:
        report.failing - Pick the findings that fail a job.
        report.sarif - Write the findings as a SARIF file.
        report.lines - Write what a check found, for the log.
    """
    failed = report.failing(found, ctx.conf)
    ctx.out.mkdir(parents=True, exist_ok=True)
    path.write_text(report.sarif(tool, found), encoding="utf-8")
    for line in report.lines(tool, found, len(failed)):
        ctx.emit(line)
    return 1 if failed else 0


def examine(ctx: Ctx, kind: ModuleType) -> int:
    """Run a check that reads the layers and the configuration of the image, and judge what it finds.

    Inputs:
        ctx: the context (IMAGE_RULES_FAIL, and the settings the check reads).
        kind: the module of the check, hardening or unauthorized: its from_settings makes the rules, the rules say whether any is on, and its check finds what breaks them.
    Returns:
        0 when no finding is at or above IMAGE_RULES_FAIL; 1 when one is, or a setting is wrong, or no rule is on, or the image is not there or cannot be read; 127 when there is no
        archive and no Docker. The report is ci-out/<job>.sarif: the rule and the place of each finding, never a value of the image.
    Calls:
        report.severity_of - Read how severe a rule is.
        load_image - Read the image from the archive of the build job, or from one that the engine saves for the job.
        judged - Write the report of a check of the image and say what it found.
    """
    path = ctx.out / f"{kind.TOOL}.sarif"
    path.unlink(missing_ok=True)
    try:
        report.severity_of(ctx.conf, "IMAGE_RULES_FAIL")
        rules = kind.from_settings(ctx.conf)
    except ValueError as exc:
        ctx.emit(f"ci: {exc}")
        return 1
    if not rules.on:
        ctx.emit(f"ci: {kind.NOTHING}: nothing is checked")
        return 1
    image, code = load_image(ctx)
    return code if image is None else judged(ctx, kind.TOOL, kind.check(image, rules), path)


def image_hardening(ctx: Ctx) -> int:
    """Check the image against the hardening rules (not root, no setuid file, no secret, labels).

    The layers and the configuration of the image are read from its archive; no container is started, and no value of a variable goes into a report.

    Inputs:
        ctx: the context (the IMAGE_HARDENING_ settings of vars/ci.env).
    Returns:
        What examine returns. The report is ci-out/image-hardening.sarif.
    Calls:
        examine - Run a check that reads the layers and the configuration of the image, and judge what it finds.
    """
    return examine(ctx, hardening)


def image_unauthorized(ctx: Ctx) -> int:
    """Find the files that must not be in the image, by reading its layers.

    Inputs:
        ctx: the context (the IMAGE_UNAUTHORIZED_ settings of vars/ci.env).
    Returns:
        What examine returns. The report is ci-out/image-unauthorized.sarif: where each file is and which pattern it matched, never what is in it.
    Calls:
        examine - Run a check that reads the layers and the configuration of the image, and judge what it finds.
    """
    return examine(ctx, unauthorized)


JOBS: Dict[str, Callable[[Ctx], int]] = {"build-image": build_image, "grype": grype, "sbom": sbom, "image-secrets": image_secrets, "neuvector-scan": neuvector_scan,
                                          "image-hardening": image_hardening, "image-unauthorized": image_unauthorized}
BUILDER = "build-image"                                         # the job that makes the image
READERS = tuple(name for name in JOBS if name != BUILDER)       # the jobs that scan it: where each job starts on a machine of its own, they take the archive of the builder
