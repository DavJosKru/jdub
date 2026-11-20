"""jdub lint: checks on JDUB's own files. Each check is a module with a NAME and a check(cfg) that lists the problems it found."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, Dict, List, Sequence

from jdub import JdubError
from jdub.settings import Settings, read_env

PLAIN_NAMES = ("jdub", "PINNED", ".gitignore", ".gitattributes")


def config(cfg: Settings) -> Dict[str, str]:
    """Read the settings of the checks.

    Inputs:
        cfg: the settings (the repository folder).
    Returns:
        The lines of vars/lint.env.
    Calls:
        read_env - Read KEY=VALUE lines, ignoring comments (a # and what follows it) and blank lines.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    found = read_env(cfg.root / "vars" / "lint.env")
    if not found:
        raise JdubError("vars/lint.env was not found or is empty")
    return found


def matches(rel: str, pattern: str) -> bool:
    """Say whether a path fits a shell pattern in which * stays inside one folder and ** crosses folders.

    Inputs:
        rel: the path from the repository folder, with / between folders.
        pattern: the pattern.
    Returns:
        True when it fits.
    Calls:
        re.escape
        re.fullmatch - matches a pattern against the whole text
    """
    regex = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    return re.fullmatch(regex, rel) is not None


def files(cfg: Settings, patterns: Sequence[str] = ("**",), suffixes: bool = True) -> List[Path]:
    """List the text files of the repository that match patterns, skipping the folders no check enters.

    Inputs:
        cfg: the settings.
        patterns: shell patterns for the path from the repository folder, with / between folders (see matches); the default takes every file.
        suffixes: True keeps only the kinds of file LINT_TEXT_SUFFIXES names (and a few plain names).
    Returns:
        The paths, sorted.
    Calls:
        config - Read the settings of the checks.
        os.walk - walks a folder tree
        Path - builds a filesystem path
        matches - Say whether a path fits a shell pattern in which * stays inside one folder and ** crosses folders.
    """
    conf = config(cfg)
    skip, kinds = set(conf["LINT_SKIP_DIRS"].split()), tuple(conf["LINT_TEXT_SUFFIXES"].split())
    found = []
    for folder, names, leaves in os.walk(cfg.root):
        names[:] = [n for n in names if n not in skip]
        for leaf in leaves:
            path = Path(folder) / leaf
            rel = path.relative_to(cfg.root).as_posix()
            if suffixes and not (leaf.endswith(kinds) or leaf in PLAIN_NAMES):
                continue
            if any(matches(rel, pattern) for pattern in patterns):
                found.append(path)
    return sorted(found)


def relative(cfg: Settings, path: Path) -> str:
    """Write a path as the check messages show it.

    Inputs:
        cfg: the settings.
        path: a file under the repository folder.
    Returns:
        The path from the repository folder, with / between folders.
    Calls:
        None.
    """
    return path.relative_to(cfg.root).as_posix()


def checks() -> Dict[str, Callable[[Settings], List[str]]]:
    """Gather the checks.

    Inputs:
        None.
    Returns:
        Name to check function, in the order they run.
    Calls:
        None.
    """
    from jdub.lint import airgap, docs, names, neutral, pin, schemas, standards
    return {m.NAME: m.check for m in (neutral, airgap, names, docs, schemas, pin, standards)}


def run(cfg: Settings, wanted: Sequence[str], emit: Callable[[str], None]) -> int:
    """Run some checks, or all of them, and show what each found.

    Inputs:
        cfg: the settings.
        wanted: the names of the checks (empty: all).
        emit: shows a line.
    Returns:
        0 when no check found a problem, else 1.
    Calls:
        checks - Gather the checks.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    every = checks()
    unknown = [name for name in wanted if name not in every]
    if unknown:
        raise JdubError(f"there is no check called {', '.join(unknown)}; the checks are {', '.join(every)}")
    bad = 0
    for name, check in every.items():
        if wanted and name not in wanted:
            continue
        problems = check(cfg)
        emit(f"{'FAIL' if problems else 'ok  '} {name}")
        for line in problems:
            emit(f"     {line}")
        bad += len(problems)
    emit("lint: OK" if not bad else f"lint: {bad} problem(s)")
    return 0 if not bad else 1
