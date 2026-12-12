"""Running the pipeline: one job with its log and result, a whole run in stage order, and the gate that judges the results."""
from __future__ import annotations

import dataclasses
import json
import shutil
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from jdub import JdubError
from jdub.ci import LOGS, OUT, RESULTS, e2e, image, neuvector, table
from jdub.ci import jobs as checks
from jdub.ci.jobs import Ctx
from jdub.ci.table import Job

PASSED, FAILED, WARNING, DID_NOT_RUN, NO_RESULT = "passed", "failed", "warning", "did not run", "no result"
NOTE = "This gate judges how each job ended. It does not yet judge what the scanners found: a policy for findings arrives with milestone M8."


def stamp() -> str:
    """Tell the time in UTC, as the result files write it.

    Inputs:
        None.
    Returns:
        For example 2026-12-04T10:15:00Z.
    Calls:
        datetime.now - reads the clock
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def shown(ctx: Ctx, path: Path) -> str:
    """Write a path the way the reports do: from the repository folder, with / between folders.

    Inputs:
        ctx: the context.
        path: the path.
    Returns:
        The path from the repository folder, or the whole path when it is outside it.
    Calls:
        None.
    """
    try:
        return path.relative_to(ctx.root).as_posix()
    except ValueError:
        return str(path)


def where(ctx: Ctx, artifact: str) -> Path:
    """Find the file that a job's artifact names inside the folder of the reports.

    Inputs:
        ctx: the context.
        artifact: a name from the pipeline file: ci-out/FILE, with a ? when the file may be missing and a / when it is a folder.
    Returns:
        The path in the folder of the reports (CI_OUT may put that folder elsewhere than ci-out).
    Calls:
        None.
    """
    name = artifact.rstrip("?").rstrip("/")
    return ctx.out / (name[len(OUT) + 1:] if name.startswith(OUT + "/") else name)


def outcome(mode: str, raw: int) -> Tuple[str, int]:
    """Turn what a job returned into the word for its result and its exit code.

    Inputs:
        mode: gate or report.
        raw: what the job returned: 0 it passed, 127 a program it needs is missing, anything else it found problems.
    Returns:
        (the word, the exit code). A gate job that does not pass exits 1. A report job that found problems exits 2, which is a warning
        and the pipeline goes on, and one that could not run exits 0.
    Calls:
        None.
    """
    if raw == 0:
        return PASSED, 0
    if raw == 127:
        return DID_NOT_RUN, 1 if mode == "gate" else 0
    return (FAILED, 1) if mode == "gate" else (WARNING, 2)


def read_result(ctx: Ctx, name: str) -> Dict[str, Any]:
    """Read the result file a job left.

    Inputs:
        ctx: the context.
        name: the job.
    Returns:
        The result, or an empty one when the job left none or the file cannot be read.
    Calls:
        json.loads - parses JSON text
    """
    try:
        found = json.loads((ctx.out / RESULTS / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def function_of(job: Job) -> Optional[Callable[[Ctx], int]]:
    """Find the code of a job.

    Inputs:
        job: the job.
    Returns:
        Its own code, or for the job of one image of a group (neuvector-k3s) the code of the group run for that image; None when there is none.
    Calls:
        FUNCTIONS.get
        neuvector.GROUPS.get
    """
    own = FUNCTIONS.get(job.name)
    code = neuvector.GROUPS.get(job.group)
    return own or (None if code is None else lambda ctx: code(ctx, job.leg))


def run_job(ctx: Ctx, job: Job) -> int:
    """Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.

    Inputs:
        ctx: the context.
        job: the job, with the mode of this run.
    Returns:
        The exit code of the job: 0 it passed (or a report job could not run), 1 a gate job did not pass, 2 a report job found problems.
    Calls:
        function_of - Find the code of a job.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        folder - Make sure a folder of the run's output is there.
        time.monotonic - reads a steady clock for timing
        stamp - Tell the time in UTC, as the result files write it.
        open
        dataclasses.replace - copies a dataclass with changes
        traceback.format_exc - writes the trace of an error
        outcome - Turn what a job returned into the word for its result and its exit code.
        shown - Write a path the way the reports do: from the repository folder, with / between folders.
        json.dumps - writes JSON text
    """
    function = function_of(job)
    if function is None:
        raise JdubError(f"the job {job.name} has no code in JDUB; the jobs that have are {', '.join(sorted(FUNCTIONS))}")
    log = folder(ctx, LOGS) / f"{job.name}.log"
    began, started = time.monotonic(), stamp()
    with open(log, "w", encoding="utf-8") as sink:
        def emit(line: str) -> None:
            """Show a line and keep it in the log of the job.

            Inputs:
                line: the text.
            Returns:
                Nothing.
            Calls:
                ctx.emit - shows a line
                sink.write - writes to the log
            """
            ctx.emit(line)
            sink.write(line + "\n")
            sink.flush()

        emit(f"== {job.name} ({job.stage}, {job.mode})")
        try:
            raw = function(dataclasses.replace(ctx, emit=emit))
        except JdubError as bad:
            emit(f"jdub: {job.name} failed: {bad}")
            raw = 1
        except Exception:       # a job that breaks is a failed job with a result, never a run that stops without one
            emit("jdub: the job stopped on a mistake in JDUB itself:")
            for line in traceback.format_exc().splitlines()[-12:]:
                emit("  " + line)
            raw = 1
        word, code = outcome(job.mode, raw)
        emit(f"== {job.name}: {word}")
    record = {"job": job.name, "stage": job.stage, "mode": job.mode, "status": word, "exit": code, "raw": raw,
              "seconds": round(time.monotonic() - began, 1), "started": started, "log": shown(ctx, log)}
    (folder(ctx, RESULTS) / f"{job.name}.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return code


def folder(ctx: Ctx, name: str) -> Path:
    """Make sure a folder of the run's output is there.

    Inputs:
        ctx: the context.
        name: its name inside the folder of the reports.
    Returns:
        The folder.
    Calls:
        None.
    """
    path = ctx.out / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def judged(ctx: Ctx) -> List[Job]:
    """List the jobs that the gate judges: the ones that run, in the stages before the gate.

    Inputs:
        ctx: the context.
    Returns:
        The jobs, in order.
    Calls:
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
    """
    pipe = table.load(ctx.cfg)
    rank = pipe.stages.index(pipe.gate_stage) if pipe.gate_stage in pipe.stages else len(pipe.stages)
    return [job for job in table.chosen(pipe, ctx.env) if job.stage in pipe.stages and pipe.stages.index(job.stage) < rank]


def sheet(verdict: Dict[str, Any]) -> str:
    """Write the verdict of the gate as a page of Markdown.

    Inputs:
        verdict: what gate.json holds.
    Returns:
        The text of gate.md.
    Calls:
        None.
    """
    lines = [f"# Gate: {'passed' if verdict['passed'] else 'FAILED'}", "", "| Job | Stage | Mode | Result | Seconds |", "|---|---|---|---|---|"]
    lines += [f"| {r['job']} | {r['stage']} | {r['mode']} | {r['status']} | {r['seconds']} |" for r in verdict["jobs"]]
    for title, key in (("A gate job did not pass:", "failed"), ("Warnings (a report job found problems, or could not run):", "warnings")):
        if verdict[key]:
            lines += ["", title] + [f"- {line}" for line in verdict[key]]
    return "\n".join(lines + ["", verdict["note"], ""])


def gate_job(ctx: Ctx) -> int:
    """Judge the run: it passes when every gate job passed, and the report jobs that did not are listed.

    Inputs:
        ctx: the context.
    Returns:
        0 when the run passed, 1 when a gate job failed, could not run or left no result. ci-out/gate.json and gate.md say why.
    Calls:
        judged - List the jobs that the gate judges: the ones that run, in the stages before the gate.
        read_result - Read the result file a job left.
        where - Find the file that a job's artifact names inside the folder of the reports.
        stamp - Tell the time in UTC, as the result files write it.
        json.dumps - writes JSON text
        sheet - Write the verdict of the gate as a page of Markdown.
    """
    rows: List[Dict[str, Any]] = []
    failed: List[str] = []
    warnings: List[str] = []
    for job in judged(ctx):
        found = read_result(ctx, job.name)
        word = str(found.get("status", NO_RESULT))
        rows.append({"job": job.name, "stage": job.stage, "mode": job.mode, "status": word, "seconds": found.get("seconds", 0)})
        if word != PASSED:
            (failed if job.mode == "gate" else warnings).append(f"{job.name}: {word}" + (f" (see {found['log']})" if found.get("log") else ""))
        if word in (PASSED, WARNING):
            warnings += [f"{job.name}: it left no {a}" for a in job.artifacts if not a.endswith("?") and not where(ctx, a).exists()]
    verdict = {"passed": not failed, "generated": stamp(), "jobs": rows, "failed": failed, "warnings": warnings, "note": NOTE}
    ctx.out.mkdir(parents=True, exist_ok=True)
    (ctx.out / "gate.json").write_text(json.dumps(verdict, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ctx.out / "gate.md").write_text(sheet(verdict), encoding="utf-8")
    for line in failed:
        ctx.emit(f"FAILED  {line}")
    for line in warnings:
        ctx.emit(f"warning {line}")
    ctx.emit(f"gate: {'passed' if not failed else 'FAILED'} ({len(rows)} jobs, {len(failed)} failed, {len(warnings)} warning(s)); {NOTE}")
    return 1 if failed else 0


def reset(ctx: Ctx, jobs: List[Job]) -> None:
    """Take away what an earlier run left, so that the gate never judges old results.

    Inputs:
        ctx: the context.
        jobs: the jobs about to run.
    Returns:
        Nothing. Something that cannot be removed stops the run with a message, because the gate would judge it.
    Calls:
        where - Find the file that a job's artifact names inside the folder of the reports.
        shutil.rmtree - deletes a folder tree
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        shown - Write a path the way the reports do: from the repository folder, with / between folders.
    """
    old = [ctx.out / name for name in (RESULTS, LOGS, "gate.json", "gate.md")] + [where(ctx, artifact) for job in jobs for artifact in job.artifacts]
    for path in old:
        try:
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
        except OSError as bad:
            raise JdubError(f"{shown(ctx, path)} is left from an earlier run and cannot be removed ({bad.strerror or bad}): "
                            "remove it, or set CI_OUT to a folder you can change") from None


def pipeline(ctx: Ctx, only: List[str]) -> int:
    """Run the jobs one after the other in the order of the stages, then judge them.

    A stage that is not one of the always-stages does not start when a gate job of an earlier stage failed. The gate runs in every case.

    Inputs:
        ctx: the context.
        only: run just these jobs, without the gate (empty: all of them).
    Returns:
        1 when a gate job failed, else 0; the exit code of the gate when it ran.
    Calls:
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        reset - Take away what an earlier run left, so that the gate never judges old results.
        run_job - Run one job: show what it says, keep it in ci-out/logs, and write its result to ci-out/pipeline.
    """
    pipe = table.load(ctx.cfg)
    every = table.chosen(pipe, ctx.env)
    unknown = [name for name in only if name not in {job.name for job in every}]
    if unknown:
        raise JdubError(f"{', '.join(unknown)} is not a job that runs; the jobs are {', '.join(job.name for job in every)} (jdub ci list)")
    jobs = [job for job in every if not only or job.name in only]
    reset(ctx, jobs)
    order = {stage: number for number, stage in enumerate(pipe.stages)}
    broken = -1
    code = 0
    for job in jobs:
        if job.stage not in pipe.always and broken >= 0 and order.get(job.stage, 0) > broken:
            ctx.emit(f"-- {job.name} did not start: a gate job of an earlier stage failed")
            continue
        result = run_job(ctx, job)
        if job.stage in pipe.always:
            code = result
        elif result == 1:
            code = 1
            broken = order.get(job.stage, 0) if broken < 0 else min(broken, order.get(job.stage, 0))
    return code


def status(ctx: Ctx) -> int:
    """Show how the last run went: each job, how it ended, how long it took, and the verdict of the gate.

    Inputs:
        ctx: the context.
    Returns:
        0.
    Calls:
        table.chosen - List the jobs that run: the ones JDUB uses, with the mode of this run, minus the ones that are off.
        table.load - Read the shared pipeline file and JDUB's definition of which jobs it uses.
        read_result - Read the result file a job left.
        json.loads - parses JSON text
    """
    jobs = table.chosen(table.load(ctx.cfg), ctx.env)
    found = {job.name: read_result(ctx, job.name) for job in jobs}
    if not any(found.values()):
        ctx.emit("no run is recorded in this folder yet: ./ci/run.sh pipeline starts one")
        return 0
    width = max(len(job.name) for job in jobs)
    ctx.emit(f"{'job'.ljust(width)}  {'stage'.ljust(16)}  mode    result       seconds")
    for job in jobs:
        one = found[job.name]
        ctx.emit(f"{job.name.ljust(width)}  {job.stage.ljust(16)}  {job.mode.ljust(6)}  {str(one.get('status', NO_RESULT)).ljust(11)}  {one.get('seconds', '')}")
    try:
        verdict = json.loads((ctx.out / "gate.json").read_text(encoding="utf-8"))
        ctx.emit(f"gate: {'passed' if verdict.get('passed') else 'FAILED'} at {verdict.get('generated', '?')}")
    except (OSError, ValueError):
        ctx.emit("gate: it has not run")
    return 0


FUNCTIONS = {**checks.JOBS, **e2e.JOBS, **image.JOBS, **neuvector.JOBS, "gate": gate_job}
