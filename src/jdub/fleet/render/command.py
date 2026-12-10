"""`jdub fleet render`: check the two files, and when they pass, write what each cluster and each machine is given into a folder."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, List

from jdub.fleet import data
from jdub.fleet.check import check
from jdub.fleet.command import FILES, read_file
from jdub.fleet.render import files
from jdub.fleet.render.plan import build
from jdub.settings import Settings

SHOWN = 12


def listing(diff: files.Diff) -> List[str]:
    """Say which files differ, a few of each kind.

    Inputs:
        diff: what a write changed or would change.
    Returns:
        The lines: a plus for a file that is new, a tilde for one that differs and a minus for one that goes.
    Calls:
        None.
    """
    out = []
    for mark, paths in (("+", diff.added), ("~", diff.changed), ("-", diff.removed)):
        out += [f"  {mark} {path}" for path in paths[:SHOWN]]
        out += [f"  {mark} and {len(paths) - SHOWN} more" for _ in paths[SHOWN:SHOWN + 1]]
    return out


def run(cfg: Settings, folder: str, out: str, check_only: bool, say: Callable[[str], None]) -> int:
    """Render the two files of a folder into another folder, or say whether that folder is up to date.

    Nothing is written when the files do not pass the check, and with check_only nothing is written at all.

    Inputs:
        cfg: the settings.
        folder: the folder that holds fleet.yaml and segments.yaml (empty: the one JDUB_FLEET_DIR names, from the JDUB folder).
        out: the folder to write (empty: the one JDUB_FLEET_OUT names, from the JDUB folder).
        check_only: True to compare and write nothing.
        say: shows a line.
    Returns:
        0 when the files passed and were written, or the folder is up to date; 1 when the files did not pass, or the folder is not up to date.
    Calls:
        Path - builds a filesystem path
        read_file - Read one of the two files and count its lines.
        data.load - Read the rules, the catalogue and the two schemas, check them against themselves and bring them together.
        check - Check fleet.yaml and segments.yaml, each alone and then against each other.
        build - Work out every file that `jdub fleet render` writes, from two files that passed the check.
        files.compare - Say what writing a plan into a folder would change.
        files.write - Write a plan into a folder: what is new or different, then the manifest, and then take away what an earlier render wrote and this one does not.
        listing - Say which files differ, a few of each kind.
    """
    where = Path(folder).expanduser() if folder else cfg.root / cfg.get("JDUB_FLEET_DIR")
    docs, lines = {}, {}
    for name in FILES:
        docs[name], lines[name] = read_file(where / name)
    rules = data.load(cfg)
    result = check(rules, docs["fleet.yaml"], docs["segments.yaml"], lines)
    if result.errors:
        say(f"== {len(result.errors)} error(s): nothing was written; `jdub fleet check` says the same with more")
        for text in result.errors:
            say(f"  ERROR {text}")
        return 1
    plan = build(rules, docs["fleet.yaml"], docs["segments.yaml"])
    target = Path(out).expanduser() if out else cfg.root / cfg.get("JDUB_FLEET_OUT")
    diff = files.compare(plan, target) if check_only else files.write(plan, target)
    total, clusters = len(plan.files) + 1, len(docs["fleet.yaml"]["clusters"])
    if check_only:
        say(f"{total} files for {clusters} clusters would go into {target}: {len(diff.added)} new, {len(diff.changed)} different, {len(diff.removed)} to remove, {diff.same} the same")
    else:
        say(f"wrote {total} files for {clusters} clusters into {target}: {len(diff.added)} new, {len(diff.changed)} changed, {len(diff.removed)} removed, {diff.same} as they were")
    for line in listing(diff) if check_only or not diff.clean and len(diff.added) + len(diff.changed) + len(diff.removed) <= SHOWN else []:
        say(line)
    for text in plan.warnings + result.notes:
        say(f"  note  {text}")
    if check_only:
        say("  the folder is up to date" if diff.clean else "  the folder is not up to date: run `jdub fleet render` to bring it up to date")
    return 1 if check_only and not diff.clean else 0
