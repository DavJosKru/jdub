"""The jobs of the e2e stage: tools that are pointed at a JDUB cluster that is already running, which is how a person meets JDUB.

Nothing here makes a cluster: `jdub up` does. A job that finds nothing answering says so and did not run, which a report job may do. The addresses that are
scanned are the ones a cluster publishes on this computer (the API of each node and the image registry) and the ones you add in vars/ci.env.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

from jdub.ci import tools
from jdub.ci.jobs import Ctx

TEMPLATES = "nuclei-templates"      # the tool of the lock file that holds the templates of Nuclei: a folder of data, pinned like a program
NODES = 3                           # the nodes whose API is looked for: the first one, and the two that a cluster of three adds
SEVERITY = "low,medium,high,critical"


def endpoints(ctx: Ctx) -> List[Tuple[str, str]]:
    """List the addresses that a JDUB cluster publishes on this computer, and the ones the person added.

    Inputs:
        ctx: the context (JDUB_API_PORT and JDUB_REGISTRY_PORT of vars/jdub.env; NUCLEI_TARGETS of vars/ci.env).
    Returns:
        (what it is, its address) for each one, whether or not anything answers there.
    Calls:
        None.
    """
    api = ctx.cfg.as_int("JDUB_API_PORT", 1, 65535 - NODES)
    registry = ctx.cfg.as_int("JDUB_REGISTRY_PORT", 1, 65535)
    found = [(f"the API of node {number + 1}", f"https://127.0.0.1:{api + number}") for number in range(NODES)]
    found.append(("the image registry", f"http://127.0.0.1:{registry}"))
    return found + [(url, url) for url in ctx.words("NUCLEI_TARGETS")]


def answers(url: str, seconds: float) -> bool:
    """Say whether something listens at the host and port of an address.

    Inputs:
        url: an address such as https://127.0.0.1:6443.
        seconds: how long a connection may take.
    Returns:
        True when a connection could be made, False when it could not or the address has no host or a bad port.
    Calls:
        urlsplit - Split an address into its parts.
        tools.listens - Say whether something accepts a connection at a host and a port.
    """
    try:
        parts = urlsplit(url)
        return bool(parts.hostname) and tools.listens(parts.hostname or "", parts.port or (443 if parts.scheme == "https" else 80), seconds)
    except ValueError:
        return False


def has_templates(folder: Path) -> bool:
    """Say whether a folder holds Nuclei templates.

    Inputs:
        folder: the folder.
    Returns:
        True when it is a folder with at least one YAML file in it.
    Calls:
        None.
    """
    return folder.is_dir() and next(folder.rglob("*.yaml"), None) is not None


def templates(ctx: Ctx) -> Optional[Path]:
    """Find the templates of Nuclei: the folder of your own, or the ones of the lock file.

    They are put in place from the lock file when they are not there yet.

    Inputs:
        ctx: the context (NUCLEI_TEMPLATES_DIR names a folder of your own; CI_AUTO_TOOLS=false forbids putting anything in place).
    Returns:
        The folder, or None after saying why there is none.
    Calls:
        Path - builds a filesystem path
        has_templates - Say whether a folder holds Nuclei templates.
    """
    given = ctx.conf.get("NUCLEI_TEMPLATES_DIR", "")
    folder = Path(given) if given else Path(ctx.env["CI_HOME"]) / "data" / TEMPLATES
    if has_templates(folder):
        return folder
    if given:
        ctx.emit(f"ci: NUCLEI_TEMPLATES_DIR ({given}) holds no templates, so Nuclei did not run")
        return None
    if ctx.conf.get("CI_AUTO_TOOLS", "true").lower() != "false":
        ctx.emit(f"ci: the templates of Nuclei are not there; putting them there from the lock file ({TEMPLATES})")
        ctx.install(ctx.cfg, [TEMPLATES], ctx.env, ctx.emit)
        if has_templates(folder):
            return folder
    ctx.emit(f"ci: Nuclei has no templates, so it did not run (./ci/run.sh tools {TEMPLATES} puts them there; NUCLEI_TEMPLATES_DIR names a folder of your own)")
    return None


def nuclei(ctx: Ctx) -> int:
    """Scan what a running JDUB cluster publishes with the templates of Nuclei.

    It looks at the API of each node and at the image registry.

    Only the addresses that answer are scanned, and the templates that attack or flood a server are left out (NUCLEI_ARGS). The report is
    ci-out/nuclei.jsonl, one JSON line for each finding and an empty file when there are none.

    Inputs:
        ctx: the context (NUCLEI_SEVERITY, NUCLEI_ARGS, NUCLEI_TARGETS, NUCLEI_TEMPLATES_DIR, NUCLEI_CONNECT_SECONDS).
    Returns:
        0 when Nuclei ran, whatever it found (the gate judges how a job ended, not what it found: milestone M8); 1 when Nuclei failed;
        127 when it did not run: nothing answers, it is not installed, or it has no templates and cannot fetch them.
    Calls:
        endpoints - List the addresses that a JDUB cluster publishes on this computer, and the ones the person added.
        answers - Say whether something listens at the host and port of an address.
        templates - Find the templates of Nuclei: the folder of your own, or the ones of the lock file.
    """
    try:
        seconds = float(ctx.conf.get("NUCLEI_CONNECT_SECONDS") or 3)
    except ValueError:
        seconds = 3.0
    live: List[str] = []
    for name, url in endpoints(ctx):
        if answers(url, seconds):
            live.append(url)
            ctx.emit(f"ci: {name} answers at {url}")
    if not live:
        ctx.emit("ci: no JDUB cluster answers on this computer (the API ports start at JDUB_API_PORT, the registry is JDUB_REGISTRY_PORT), so Nuclei did not run; "
                 "./jdub up makes a cluster to scan")
        return 127
    if not ctx.need("nuclei"):
        return 127
    folder = templates(ctx)
    if folder is None:
        return 127
    report, listing = ctx.out / "nuclei.jsonl", ctx.out / "nuclei-targets.txt"
    report.unlink(missing_ok=True)
    listing.write_text("".join(url + "\n" for url in live), encoding="utf-8")
    argv = ["nuclei", "-l", str(listing), "-t", str(folder), "-s", ctx.conf.get("NUCLEI_SEVERITY") or SEVERITY, "-jsonl", "-o", str(report),
            "-silent", "-nc", "-duc", "-ni", *ctx.words("NUCLEI_ARGS")]
    if ctx.call(argv):
        report.unlink(missing_ok=True)
        return 1
    report.touch()      # Nuclei writes the file only when it found something; a clean run is an empty one, which the gate reads as "nothing found"
    return 0


JOBS: Dict[str, Callable[[Ctx], int]] = {"nuclei": nuclei}
