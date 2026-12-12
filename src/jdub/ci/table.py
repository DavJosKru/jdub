"""The table of the pipeline: the jobs of the shared file, which of them JDUB uses, and how each one runs."""
from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from jdub import JdubError, yamlish
from jdub.lock import Lock
from jdub.settings import Settings

MODES = ("off", "report", "gate")
SETTING = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
JOB = re.compile(r"^([a-z][a-z0-9_-]*)=(.*)$")
LEG = re.compile(r"^[a-z][a-z0-9_-]*$")
SYSTEM = "system"          # the image that is not one: the leg for the system images of k3s, which the k3s file of the lock names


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
    group: str = ""            # the job that has one of these for each image (each: images in the definition), when this is one of them
    leg: str = ""              # the image of this one: the key of the lock, or system


@dataclass(frozen=True)
class Table:
    """The pipeline as JDUB runs it: the stages in order, and the jobs JDUB uses."""

    stages: Tuple[str, ...]
    always: Tuple[str, ...]
    gate_stage: str
    jobs: Tuple[Job, ...]
    settings: Dict[str, str]
    groups: Tuple[Job, ...] = ()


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


def override(name: str, env: Mapping[str, str], group: str = "") -> str:
    """Find the mode that the environment gives a job for one run.

    Inputs:
        name: the job.
        env: the environment.
        group: the job that has one of these for each image, when this is one of them: its variable counts for all of its jobs, and the variable of one of them comes first.
    Returns:
        The mode from PIPELINE_MODE_NAME or SCANNER_NAME (dashes become underscores), or "" when neither is set.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    for word in (name, group):
        slug = word.upper().replace("-", "_")
        for variable in (f"PIPELINE_MODE_{slug}", f"SCANNER_{slug}") if word else ():
            value = env.get(variable, "").strip().lower()
            if value in MODES:
                return value
            if value:
                raise JdubError(f"{variable} is '{value}', and a mode is off, report or gate")
    return ""


def used_of(jobs: Sequence[Job], listed: Mapping[str, Mapping[str, object]]) -> Tuple[Job, ...]:
    """Take the jobs of the shared file that the definition uses, with its changes to them.

    A job that is on (use: true) may say more: when: image makes it a job that runs only when a run asks for images (as the shared file's stages build and scan-image do for SAM),
    and mode: report or gate sets how it runs here, so that a job that has never run for real can report before it gates.

    Inputs:
        jobs: the jobs of the shared file.
        listed: the jobs section of pipelines/definition.yaml, by job name.
    Returns:
        The jobs that are on, in the order of the shared file.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        dataclasses.replace - copies a dataclass with changes
    """
    used = []
    for job in jobs:
        entry = listed.get(job.name) or {}
        if entry.get("use") is not True:
            continue
        mode, when = str(entry.get("mode", job.mode)), str(entry.get("when", ""))
        if mode not in MODES or when not in ("", "image"):
            raise JdubError(f"pipelines/definition.yaml: the job {job.name} has the mode '{mode}' and runs when '{when}'; a mode is off, report or gate, and a job runs always or when images are asked for (image)")
        used.append(dataclasses.replace(job, mode=mode, when=when))
    return tuple(used)


def own(entries: Mapping[str, Mapping[str, object]], images: Sequence[str] = ()) -> Tuple[Job, ...]:
    """Make the jobs that only JDUB runs, the ones under own in the definition.

    The shared pipeline does not have them. A job with each: images is made once for each of the images, and is named after the job and the image (neuvector-k3s).
    {leg} in its artifacts is the image.

    Inputs:
        entries: the own section of pipelines/definition.yaml, by job name: stage, mode, artifacts (words), when (image or nothing), each (images or nothing) and the reason.
        images: the images, for the jobs that have a job for each: the keys of the lock and system.
    Returns:
        The jobs, in the order of the section.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        LEG.match
        Job - One line of the pipeline file: a job, its stage and how it runs (gate, report or off).
    """
    made = []
    for name, entry in entries.items():
        mode, when, each = str((entry or {}).get("mode", "")), str((entry or {}).get("when", "")), str((entry or {}).get("each", ""))
        if mode not in MODES or when not in ("", "image") or each not in ("", "images"):
            raise JdubError(f"pipelines/definition.yaml: the own job {name} has the mode '{mode}', runs when '{when}' and has a job for each '{each}'; a mode is off, report or gate, "
                            "a job runs always or when images are asked for (image), and it has a job for each image (images) or none")
        if each and not images:
            raise JdubError(f"pipelines/definition.yaml: the own job {name} has a job for each image, and there is no image")
        for leg in images if each else [""]:
            if leg and not LEG.match(leg):
                raise JdubError(f"the image {leg} cannot be part of the name of a job: bundles/lock.json names its images with lowercase letters, digits, dashes and underscores")
            job = f"{name}-{leg}" if leg else name
            files = str(entry.get("artifacts", "")).replace("{leg}", leg)
            made.append(Job(job, str(entry.get("stage", "")), f"bash ci/run.sh job {job}", mode, (), tuple(files.split()), when, name if leg else "", leg))
    return tuple(made)


def groups(entries: Mapping[str, Mapping[str, object]]) -> Tuple[Job, ...]:
    """Make the jobs that run a whole group at once: the ones under own that have a job for each image.

    They are not in the pipeline, whose jobs are the ones of each image; they are asked for by name (jdub ci job neuvector --image) and scan every image in one run.

    Inputs:
        entries: the own section of pipelines/definition.yaml.
    Returns:
        One job for each entry with each: images, with the files of the entry without -{leg}.
    Calls:
        Job - One line of the pipeline file: a job, its stage and how it runs (gate, report or off).
    """
    return tuple(Job(name, str(entry.get("stage", "")), f"bash ci/run.sh job {name}", str(entry.get("mode", "")), (), tuple(str(entry.get("artifacts", "")).replace("-{leg}", "").split()),
                     str(entry.get("when", ""))) for name, entry in entries.items() if (entry or {}).get("each"))


def images(cfg: Settings) -> List[str]:
    """Name the images JDUB uses: the ones bundles/lock.json pins, and the system images of k3s.

    Inputs:
        cfg: the settings.
    Returns:
        The keys of the lock, in file order, and system.
    Calls:
        Lock.read
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    keys = Lock.read(cfg).keys()
    if SYSTEM in keys:
        raise JdubError(f"bundles/lock.json has an image called {SYSTEM}, and that is the name of the system images of k3s in the pipeline: give the image another key")
    return [*keys, SYSTEM]


def load(cfg: Settings) -> Table:
    """Read the shared pipeline file and JDUB's definition of which jobs it uses.

    Inputs:
        cfg: the settings.
    Returns:
        The table, with the jobs that the definition marks use: true, then the jobs that only JDUB runs (own), a job for each image where the definition says so.
    Calls:
        parse - Read the pipeline file: its settings and its jobs, in the order of the file.
        yamlish.load_file - Read a YAML file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        used_of - Take the jobs of the shared file that the definition uses, with its changes to them.
        own - Make the jobs that only JDUB runs, the ones under own in the definition.
        images - Name the images JDUB uses: the ones bundles/lock.json pins, and the system images of k3s.
        Table - The pipeline as JDUB runs it: the stages in order, and the jobs JDUB uses.
        groups - Make the jobs that run a whole group at once: the ones under own that have a job for each image.
    """
    shared = cfg.root / "pipelines" / "shared" / "pipeline.env"
    try:
        settings, jobs = parse(shared.read_text(encoding="utf-8"))
        written = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))
        listed = written["jobs"]
    except (OSError, KeyError, yamlish.YamlError) as bad:
        raise JdubError(f"the pipeline cannot be read from pipelines/shared/pipeline.env and pipelines/definition.yaml: {bad}") from None
    entries = written.get("own") or {}
    used = used_of(jobs, listed) + own(entries, images(cfg) if any((one or {}).get("each") for one in entries.values()) else ())
    return Table(tuple(settings.get("PIPELINE_STAGES", "").split()), tuple(settings.get("PIPELINE_ALWAYS", "").split()),
                 settings.get("PIPELINE_GATE_STAGE", "gate"), used, settings, groups(entries))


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
    jobs = [dataclasses.replace(job, mode=override(job.name, env, job.group) or job.mode) for job in table.jobs if job.when != "image" or images_asked(env)]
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


def whole(table: Table, name: str, env: Mapping[str, str]) -> Optional[Job]:
    """Find the job that runs every job of a group at once, when the run asks for it.

    Inputs:
        table: the pipeline.
        name: the group, for example neuvector.
        env: the environment, which asks for images and may change the mode of the job.
    Returns:
        The job with the mode of this run, or None when there is no such group, the run does not ask for images or the mode is off.
    Calls:
        override - Find the mode that the environment gives a job for one run.
        images_asked - Say whether a run asks for the jobs that scan the images of a release.
        dataclasses.replace - copies a dataclass with changes
    """
    for job in table.groups:
        mode = override(name, env) or job.mode
        if job.name == name and mode != "off" and (job.when != "image" or images_asked(env)):
            return dataclasses.replace(job, mode=mode)
    return None
