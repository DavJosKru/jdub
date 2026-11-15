"""The pin check: the pipeline JDUB shares with SAM is the pinned one, and every job of it is accounted for in JDUB's definition."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List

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


def check(cfg: Settings) -> List[str]:
    """Compare the shared files with the pin file, and the shared jobs with JDUB's definition.

    Inputs:
        cfg: the settings.
    Returns:
        The problems: a file that changed, was added or is gone since the pin; a job the definition does not list or lists without a reason when it is off;
        a job the shared pipeline does not have; a job whose stage differs.
    Calls:
        shared - Name the folder that holds the shared pipeline.
        digests - Hash every file of the shared pipeline except the pin file.
        yamlish.load_file - Read a YAML file.
        jobs - List the jobs of the shared pipeline.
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
        listed = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))["jobs"]
    except (OSError, KeyError, yamlish.YamlError) as bad:
        return problems + [f"pipelines/definition.yaml cannot be read: {bad}"]
    mine = jobs(cfg)
    problems += [f"pipelines/definition.yaml does not list the shared job {name}: take it, or say why not" for name in mine if name not in listed]
    problems += [f"pipelines/definition.yaml lists the job {name}, which the shared pipeline does not have" for name in listed if name not in mine]
    for name, entry in listed.items():
        if name in mine and entry.get("stage") != mine[name]:
            problems.append(f"pipelines/definition.yaml: the job {name} is in stage {entry.get('stage')}, and the shared pipeline has it in {mine[name]}")
        if entry.get("use") is False and not entry.get("reason"):
            problems.append(f"pipelines/definition.yaml: the job {name} is off and gives no reason")
    return problems
