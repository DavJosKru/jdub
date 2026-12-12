"""The pin check: the pipeline JDUB shares with SAM is the pinned one, and every job of it is accounted for in JDUB's definition."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List, Mapping

from jdub import yamlish
from jdub.settings import Settings

NAME = "pin"
JOB = re.compile(r"^([a-z][a-z0-9_-]*)=([^|]*)\|")
HEADER = ("# The pipeline JDUB shares with SAM, pinned: the SHA-256 of each file of this folder. `python3 scripts/pin_pipeline.py` rewrites this file when\n"
          "# a newer pipeline is taken over from SAM on purpose, and `jdub lint pin` fails when a file differs from it.\n")


def shared(cfg: Settings) -> Path:
    """Name the folder that holds the shared pipeline.

    Inputs:
        cfg: the settings.
    Returns:
        The folder.
    Calls:
        None.
    """
    return cfg.root / "pipelines" / "shared"


def digests(cfg: Settings) -> Dict[str, str]:
    """Hash every file of the shared pipeline except the pin file.

    Inputs:
        cfg: the settings.
    Returns:
        File name to SHA-256, sorted by name.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
        shared - Name the folder that holds the shared pipeline.
    """
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(shared(cfg).iterdir()) if p.is_file() and p.name != "PINNED"}


def jobs(cfg: Settings) -> Dict[str, str]:
    """List the jobs of the shared pipeline.

    Inputs:
        cfg: the settings.
    Returns:
        Job name to its stage.
    Calls:
        shared - Name the folder that holds the shared pipeline.
        JOB.match
    """
    found = {}
    for line in (shared(cfg) / "pipeline.env").read_text(encoding="utf-8").splitlines():
        match = JOB.match(line)
        if match:
            found[match.group(1)] = match.group(2)
    return found


def write(cfg: Settings) -> Path:
    """Write the pin file from the files as they are now.

    Inputs:
        cfg: the settings.
    Returns:
        The path of the pin file.
    Calls:
        shared - Name the folder that holds the shared pipeline.
        digests - Hash every file of the shared pipeline except the pin file.
    """
    path = shared(cfg) / "PINNED"
    path.write_text(HEADER + "".join(f"{value}  {name}\n" for name, value in digests(cfg).items()), encoding="utf-8", newline="\n")
    return path


def own(entries: Mapping[str, Mapping[str, object]], mine: Mapping[str, str]) -> List[str]:
    """Check the jobs that only JDUB runs, which pipelines/definition.yaml lists under own.

    Inputs:
        entries: the own section: for each job its stage, its mode, when it runs, the files it leaves and why it is JDUB's.
        mine: the jobs of the shared pipeline, with their stages.
    Returns:
        The problems: a name the shared pipeline has too (its job is the shared one); a stage the shared pipeline does not have; a mode that is not off, report or gate;
        a when that is not image; no artifacts; no reason.
    Calls:
        None.
    """
    problems = []
    for name, entry in entries.items():
        entry = entry or {}
        if name in mine:
            problems.append(f"pipelines/definition.yaml: the own job {name} is also a job of the shared pipeline: list it under jobs, not under own")
        if entry.get("stage") not in set(mine.values()):
            problems.append(f"pipelines/definition.yaml: the own job {name} is in stage {entry.get('stage')}, and the shared pipeline has no such stage")
        if entry.get("mode") not in ("off", "report", "gate") or entry.get("when", "") not in ("", "image"):
            problems.append(f"pipelines/definition.yaml: the own job {name} has the mode {entry.get('mode')} and runs when {entry.get('when', '')!r}: a mode is off, report or gate, and when is image or nothing")
        problems += [f"pipelines/definition.yaml: the own job {name} gives no {key}" for key in ("artifacts", "reason") if not entry.get(key)]
    return problems


def check(cfg: Settings) -> List[str]:
    """Compare the shared files with the pin file, and the shared jobs with JDUB's definition.

    Inputs:
        cfg: the settings.
    Returns:
        The problems: a file that changed, was added or is gone since the pin; a job the definition does not list or lists without a reason when it is off;
        a job the shared pipeline does not have; a job whose stage differs; a job with a mode that is not report or gate, or a when that is not image.
        When the shared file of the jobs cannot be read the jobs are not compared, and that is a problem.
    Calls:
        shared - Name the folder that holds the shared pipeline.
        digests - Hash every file of the shared pipeline except the pin file.
        yamlish.load_file - Read a YAML file.
        jobs - List the jobs of the shared pipeline.
        own - Check the jobs that only JDUB runs, which pipelines/definition.yaml lists under own.
    """
    problems = []
    try:
        lines = [l.split() for l in (shared(cfg) / "PINNED").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    except OSError:
        return ["pipelines/shared/PINNED is missing: run python3 scripts/pin_pipeline.py"]
    pinned, now = {name: value for value, name in lines}, digests(cfg)
    problems += [f"pipelines/shared/{name} changed since it was pinned: if the new pipeline is taken over on purpose, run python3 scripts/pin_pipeline.py"
                 for name in now if name in pinned and now[name] != pinned[name]]
    problems += [f"pipelines/shared/{name} is not pinned" for name in now if name not in pinned]
    problems += [f"pipelines/shared/{name} is pinned and gone" for name in pinned if name not in now]
    try:
        written = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))
        listed = written["jobs"]
    except (OSError, KeyError, yamlish.YamlError) as bad:
        return problems + [f"pipelines/definition.yaml cannot be read: {bad}"]
    try:
        mine = jobs(cfg)
    except OSError as bad:
        return problems + [f"pipelines/shared/pipeline.env cannot be read, so its jobs cannot be compared with pipelines/definition.yaml: {bad}"]
    problems += [f"pipelines/definition.yaml does not list the shared job {name}: take it, or say why not" for name in mine if name not in listed]
    problems += [f"pipelines/definition.yaml lists the job {name}, which the shared pipeline does not have" for name in listed if name not in mine]
    for name, entry in listed.items():
        if name in mine and entry.get("stage") != mine[name]:
            problems.append(f"pipelines/definition.yaml: the job {name} is in stage {entry.get('stage')}, and the shared pipeline has it in {mine[name]}")
        if entry.get("use") is False and not entry.get("reason"):
            problems.append(f"pipelines/definition.yaml: the job {name} is off and gives no reason")
        mode, when = entry.get("mode", "report"), entry.get("when", "")
        if mode not in ("report", "gate") or when not in ("", "image"):
            problems.append(f"pipelines/definition.yaml: the job {name} has the mode {mode!r} and runs when {when!r}: a mode is report or gate, and when is image or nothing")
    return problems + own(written.get("own") or {}, mine)
