"""The command `jdub ci`: list the jobs of the pipeline, put its tools on this computer, run a job or all of them, judge the results, write the forge files."""
from __future__ import annotations

import os
from typing import Callable, List, Mapping, Optional

from jdub import JdubError, yamlish
from jdub.ci import export, neuvector, pin, run, table, tools
from jdub.ci import jobs as checks
from jdub.ci.table import Job
from jdub.settings import Settings

ACTIONS = ("list", "tools", "pin", "job", "pipeline", "gate", "status", "export", "check", "scan")


def every_job(cfg: Settings) -> List[Job]:
    """Read every job of the shared pipeline file, the ones JDUB does not use too.

    Inputs:
        cfg: the settings.
    Returns:
        The jobs, in the order of the file.
    Calls:
        table.parse - Read the pipeline file: its settings and its jobs, in the order of the file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    try:
        return table.parse((cfg.root / "pipelines" / "shared" / "pipeline.env").read_text(encoding="utf-8"))[1]
    except OSError as bad:
        raise JdubError(f"pipelines/shared/pipeline.env cannot be read: {bad}") from None


def show_list(cfg: Settings, env: Mapping[str, str], everything: bool, emit: Callable[[str], None]) -> int:
    """Say which jobs run, in what stage and mode, with which tools; with everything, the others and why.

    Inputs:
        cfg: the settings.
        env: the environment (it may change the mode of a job).
        everything: also list the jobs of the shared file that JDUB does not use.
        emit: shows a line.
    Returns:
        0.
    Calls:
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        checks.TOOLS.get
        yamlish.load_file - Read a YAML file.
        every_job - Read every job of the shared pipeline file, the ones JDUB does not use too.
    """
    pipe = table.load(cfg)
    chosen = table.chosen(pipe, env)
    width = max(len(job.name) for job in chosen)
    emit(f"{'job'.ljust(width)}  {'stage'.ljust(16)}  {'mode'.ljust(6)}  tools")
    for job in chosen:
        emit(f"{job.name.ljust(width)}  {job.stage.ljust(16)}  {job.mode.ljust(6)}  {' '.join(checks.TOOLS.get(job.name, [])) or '-'}")
    waiting = [job.name for job in pipe.jobs if job.when == "image" and job.name not in {one.name for one in chosen}]
    notes = [f"jobs that run only when a run asks for images (--image; Docker and a network are needed): {', '.join(waiting)}"] if waiting else []
    notes += [f"{group.name}: one job for each image ({', '.join(job.name for job in pipe.jobs if job.group == group.name)}); jdub ci job {group.name} --image runs all of them in one go"
              for group in pipe.groups]
    if notes:
        emit("")
        for note in notes:
            emit(note)
    if everything:
        listed = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))["jobs"]
        emit("")
        emit("jobs of the shared pipeline that JDUB does not run, and why:")
        for job in every_job(cfg):
            one = listed.get(job.name) or {}
            if one.get("use") is not True:
                emit(f"  {job.name}: {one.get('reason', 'not listed in pipelines/definition.yaml')}")
    return 0


def find(cfg: Settings, env: Mapping[str, str], name: str) -> Job:
    """Find a job that runs, or say why it does not.

    Inputs:
        cfg: the settings.
        env: the environment.
        name: the job.
    Returns:
        The job with the mode of this run. The name of a group (neuvector) gives the job that runs all of its jobs, one for each image, in one go.
    Calls:
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        table.whole - Find the job that runs every job of a group at once, when the run asks for it.
        table.images_asked - Say whether a run asks for the jobs that scan the images of a release.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        every_job - Read every job of the shared pipeline file, the ones JDUB does not use too.
        yamlish.load_file - Read a YAML file.
    """
    pipe = table.load(cfg)
    chosen = table.chosen(pipe, env)
    for job in chosen:
        if job.name == name:
            return job
    whole = table.whole(pipe, name, env)
    if whole is not None:
        return whole
    waiting = [job for job in (*pipe.jobs, *pipe.groups) if job.name == name and job.when == "image"]
    if waiting and not table.images_asked(env):
        raise JdubError(f"the job {name} runs only when a run asks for images: jdub ci job {name} --image")
    if waiting:
        variables = " or ".join(f"PIPELINE_MODE_{word.upper().replace('-', '_')}" for word in (name, waiting[0].group) if word)
        raise JdubError(f"the job {name} is off for this run: pipelines/definition.yaml or {variables} says off")
    if any(job.name == name for job in every_job(cfg)):
        listed = yamlish.load_file(str(cfg.root / "pipelines" / "definition.yaml"))["jobs"]
        why = (listed.get(name) or {}).get("reason") or "pipelines/definition.yaml does not list it as used"
        raise JdubError(f"the job {name} does not run here: {why} (or its mode is off for this run)")
    raise JdubError(f"there is no job called {name}; the jobs that run are {', '.join(job.name for job in chosen)} (jdub ci list)")


def wanted_tools(cfg: Settings, env: Mapping[str, str]) -> List[str]:
    """Name the tools that the jobs which run need.

    Inputs:
        cfg: the settings.
        env: the environment.
    Returns:
        The tools of the lock files, in the order of the jobs, without repeats.
    Calls:
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        checks.TOOLS.get
    """
    found: List[str] = []
    for job in table.chosen(table.load(cfg), env):
        found += [name for name in checks.TOOLS.get(job.name, []) if name not in found]
    return found


def execute(cfg: Settings, action: str, names: List[str], everything: bool, check: bool, emit: Callable[[str], None], env: Optional[Mapping[str, str]] = None,
            images: bool = False) -> int:
    """Do what `jdub ci ACTION` asks.

    Inputs:
        cfg: the settings.
        action: list, tools, pin, job, pipeline, gate, status, export, check or scan.
        names: job: the one job; pipeline: only these jobs; tools and pin: only these tools; export: the forges; scan: the images of the engine to scan.
        everything: for list, also the jobs JDUB does not run.
        check: for export, write nothing and say whether the files are up to date.
        emit: shows a line.
        env: the environment (default: the one of this process).
        images: also run the jobs that scan the images of a release (they need Docker and a network): the same as PIPELINE_IMAGES=true.
    Returns:
        0 when it went well; for job and pipeline the codes of run.run_job (1 a gate failed, 2 a report found problems); for tools 127 when they could not be put here; for pin 1 when the lock files were not written.
    Calls:
        show_list - Say which jobs run, in what stage and mode, with which tools; with everything, the others and why.
        export.problems - Say how the files of the forges differ from what the definition makes.
        export.write - Write the files of the forges that are named.
        pin.pin
        checks.make - Make the context of a run.
        tools.install - Install the tools that are named.
        wanted_tools - Name the tools that the jobs which run need.
        checks.definition
        neuvector.scan_images
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        run.run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
        find - Find a job that runs, or say why it does not.
        run.pipeline - Run the jobs one after the other in the order of the stages, then judge them.
        run.status - Show how the last run went: each job, how it ended, how long it took, and the verdict of the gate.
    """
    env = dict(os.environ if env is None else env)
    env.update({"PIPELINE_IMAGES": "true"} if images else {})
    if action == "list":
        return show_list(cfg, env, everything, emit)
    if action == "export":
        if check:
            found = export.problems(cfg)
            emit("\n".join(found) if found else "the files of the forges are up to date")
            return 1 if found else 0
        export.write(cfg, names, emit)
        return 0
    if action == "pin":
        return pin.pin(cfg, names, emit)
    ctx = checks.make(cfg, env, emit)
    if action == "tools":
        return tools.install(cfg, names or wanted_tools(cfg, env), ctx.env, emit)
    if action == "check":
        return checks.definition(ctx)
    if action == "scan":
        return neuvector.scan_images(ctx, names)
    if action == "job":
        if len(names) != 1:
            raise JdubError("name one job: jdub ci job NAME (jdub ci list shows them)")
        return run.run_job(ctx, find(cfg, env, names[0]))
    if action == "gate":
        return run.run_job(ctx, find(cfg, env, "gate"))
    if action == "pipeline":
        return run.pipeline(ctx, names)
    if action == "status":
        return run.status(ctx)
    raise JdubError(f"'{action}' is not something jdub ci does; it does {', '.join(ACTIONS)}")
