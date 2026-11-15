"""The names check: words that must not appear anywhere in JDUB's files."""
from __future__ import annotations

import re
from typing import List

from jdub import lint
from jdub.settings import Settings

NAME = "names"


def banned() -> "re.Pattern[str]":
    """Build the pattern of the banned names, from pieces so that this file does not hold them.

    Inputs:
        None.
    Returns:
        A case-insensitive pattern.
    Calls:
        re.compile - compiles a regular expression
    """
    pieces = [r"big\s*" + "bang", "twist" + "cli", "twist" + "lock", "prisma" + r"\s*cloud"]
    return re.compile("|".join(pieces), re.IGNORECASE)


def check(cfg: Settings) -> List[str]:
    """Look for the banned names in every text file.

    Inputs:
        cfg: the settings.
    Returns:
        One problem for each line that has one. The platform is written BB core, and scanners are named only when they are free software.
    Calls:
        banned - Build the pattern of the banned names, from pieces so that this file does not hold them.
        lint.files - List the text files of the repository that match patterns, skipping the folders no check enters.
        lint.relative - Write a path as the check messages show it.
    """
    pattern, problems = banned(), []
    for path in lint.files(cfg):
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if pattern.search(line):
                problems.append(f"{lint.relative(cfg, path)}:{number}: uses a name JDUB does not use (write 'BB core' for the platform it follows)")
    return problems
