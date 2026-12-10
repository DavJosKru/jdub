"""The table of the pipeline: the jobs of the shared file, which of them JDUB uses, and how each one runs."""
from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass
from typing import Dict, List, Mapping, Tuple

from jdub import JdubError, yamlish
from jdub.settings import Settings

MODES = ("off", "report", "gate")
SETTING = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
JOB = re.compile(r"^([a-z][a-z0-9_-]*)=(.*)$")


@dataclass(frozen=True)
class Job:
    """One line of the pipeline file: a job, its stage and how it runs (gate, report or off)."""

    name: str
    stage: str
    command: str
    mode: str
    needs: Tuple[str, ...]
    artifacts: Tuple[str, ...]
    when: str = ""


@dataclass(frozen=True)
class Table:
    """The pipeline as JDUB runs it: the stages in order, and the jobs JDUB uses."""

    stages: Tuple[str, ...]
    always: Tuple[str, ...]
    gate_stage: str
    jobs: Tuple[Job, ...]
    settings: Dict[str, str]


def parse(text: str) -> Tuple[Dict[str, str], List[Job]]:
    """Read the pipeline file: its settings and its jobs, in the order of the file.

    Inputs:
        text: the file.
    Returns:
        The settings (NAME to value) and the jobs. A job line is name=stage|command|mode|needs|artifacts|image.
    Calls:
        JOB.match
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Job - One line of the pipeline file: a job, its stage and how it runs (gate, report or off).
        SETTING.match
    """
    settings: Dict[str, str] = {}
    jobs: List[Job] = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        job = JOB.match(line)
        if job:
            fields = [part.strip() for part in job.group(2).split("|")] + [""] * 6
            if fields[2] not in MODES:
                raise JdubError(f"pipeline.env line {number}: the job {job.group(1)} has the mode '{fields[2]}', and a mode is off, report or gate")
            jobs.append(Job(job.group(1), fields[0], fields[1], fields[2], tuple(w for w in fields[3].split(",") if w), tuple(fields[4].split())))
            continue
        setting = SETTING.match(line)
        if setting:
            settings[setting.group(1)] = setting.group(2).strip()
    return settings, jobs


def override(name: str, env: Mapping[str, str]) -> str:
    """Find the mode that the environment gives a job for one run.

    Inputs:
        name: the job.
        env: the environment.
    Returns:
        The mode from PIPELINE_MODE_NAME or SCANNER_NAME (dashes become underscores), or "" when neither is set.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    slug = name.upper().replace("-", "_")
    for variable in (f"PIPELINE_MODE_{slug}", f"SCANNER_{slug}"):
        value = env.get(variable, "").strip().lower()
        if value in MODES:
            return value
        if value:
            raise JdubError(f"{variable} is '{value}', and a mode is off, report or gate")
    return ""


def own(entries: Mapping[str, Mapping[str, object]]) -> Tuple[Job, ...]:
    """Make the jobs that only JDUB runs, the ones under own in the definition.

    The shared pipeline does not have them.

    Inputs:
        entries: the own section of pipelines/definition.yaml, by job name: stage, mode, artifacts (words), when (image or nothing) and the reason.
    Returns:
        The jobs, in the order of the section.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Job - One line of the pipeline file: a job, its stage and how it runs (gate, report or off).
    """
    made = []
    for name, entry in entries.items():
        mode, when = str((entry or {}).get("mode", "")), str((entry or {}).get("when", ""))
        if mode not in MODES or when not in ("", "image"):
            raise JdubError(f"pipelines/definition.yaml: the own job {name} has the mode '{mode}' and runs when '{when}'; a mode is off, report or gate, and a job runs always or when images are asked for (image)")
        made.append(Job(name, str(entry.get("stage", "")), f"bash ci/run.sh job {name}", mode, (), tuple(str(entry.get("artifacts", "")).split()), when))
    return tuple(made)


def load(cfg: Settings) -> Table:
    """Read the shared pipeline file and JDUB's definition of which jobs it uses.

    Inputs:
        cfg: the settings.
    Returns:
        The table, with the jobs that the definition marks use: true, then the jobs that only JDUB runs (own).
    Calls:
        parse - Read the pipeline file: its settings and its jobs, in the order of the file.
        yamlish.load_file - Read a YAML file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        own - Make the jobs that only JDUB runs, the ones under own in the definition.
        Table - The pipeline as JDUB runs it: the stages in order, and the jobs JDUB uses.
    """
    shared = cfg.root / "pipelines" / "shared" / "pipeline.env"
    try:
        settings, jobs = parse(shared.read_text(encoding="utf-8"))
        written = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))
        listed = written["jobs"]
    except (OSError, KeyError, yamlish.YamlError) as bad:
        raise JdubError(f"the pipeline cannot be read from pipelines/shared/pipeline.env and pipelines/definition.yaml: {bad}") from None
    used = tuple(job for job in jobs if (listed.get(job.name) or {}).get("use") is True) + own(written.get("own") or {})
    return Table(tuple(settings.get("PIPELINE_STAGES", "").split()), tuple(settings.get("PIPELINE_ALWAYS", "").split()),
                 settings.get("PIPELINE_GATE_STAGE", "gate"), used, settings)


def images_asked(env: Mapping[str, str]) -> bool:
    """Say whether a run asks for the jobs that scan the images of a release.

    Inputs:
        env: the environment of the run (jdub ci ... --image sets PIPELINE_IMAGES).
    Returns:
        True when PIPELINE_IMAGES is 1, true or yes.
    Calls:
        None.
    """
    return env.get("PIPELINE_IMAGES", "").strip().lower() in ("1", "true", "yes")


def chosen(table: Table, env: Mapping[str, str]) -> List[Job]:
    """List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.

    Inputs:
        table: the pipeline.
        env: the environment, which may change a job's mode for one run, and which asks for the jobs that scan images (PIPELINE_IMAGES).
    Returns:
        The jobs in stage order and, inside a stage, in the order of the file. A job that runs only when images are asked for is left out of a run that does not ask.
    Calls:
        dataclasses.replace - copies a dataclass with changes
        override - Find the mode that the environment gives a job for one run.
        images_asked - Say whether a run asks for the jobs that scan the images of a release.
    """
    jobs = [dataclasses.replace(job, mode=override(job.name, env) or job.mode) for job in table.jobs if job.when != "image" or images_asked(env)]
    order = {stage: number for number, stage in enumerate(table.stages)}
    return sorted((job for job in jobs if job.mode != "off"), key=lambda job: order.get(job.stage, len(order)))


def before(table: Table, jobs: List[Job], job: Job) -> List[str]:
    """Name the jobs a job waits for: every job of the stages before its own.

    Inputs:
        table: the pipeline.
        jobs: the jobs that run.
        job: the one in question.
    Returns:
        Their names, in order.
    Calls:
        None.
    """
    if job.stage not in table.stages:
        return []
    rank = table.stages.index(job.stage)
    return [other.name for other in jobs if other.stage in table.stages and table.stages.index(other.stage) < rank]
