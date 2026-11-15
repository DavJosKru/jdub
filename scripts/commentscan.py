#!/usr/bin/env python3
"""Check the comment block above every top-level shell and JavaScript function (Python 3.9+, standard library only).

A shell function carries a block of # lines directly above it:

    # name - summary.
    #   Inputs:  what it takes.
    #   Returns: what it gives back.
    #   Calls:   what it runs.
    name() {

A JavaScript function carries the same four facts in a /** ... */ block directly above it:

    /**
     * name - summary.
     *   Inputs:  what it takes.
     *   Returns: what it gives back.
     *   Calls:   what it runs.
     */
    function name(a) {

A "# ----" divider above a shell block is allowed, and so are "# shellcheck" and "# retry-ok:" lines between the block and
its function. Only functions that start in the first column count: indent a function inside a here-document to keep it out.
The blocks are written by hand (unlike the Calls of Python docstrings, which scripts/codecheck.py --write generates).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

KINDS = {".sh": "shell", ".js": "js"}
KEYS = ("Inputs:", "Returns:", "Calls:")
DIVIDER = re.compile(r"#\s*-{3,}")
SHELL_FN = re.compile(r"^(?:function\s+)?([A-Za-z_][\w:.-]*)\s*\(\)|^function\s+([A-Za-z_][\w:.-]*)")
JS_FN = re.compile(
    r"^(?:export\s+)?(?:async\s+)?function\b\s*\*?\s*([A-Za-z_$][\w$]*)"
    r"|^(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?"
    r"(?:function\b|\([^)]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)")


def find_functions(lines: List[str], kind: str) -> List[Tuple[int, str]]:
    """List the top-level functions of a file: where each starts and what it is called.

    Inputs:
        lines: the file's lines.
        kind: "shell" or "js".
    Returns:
        (index of the line, function name) pairs; indented definitions are not top-level and are left out.
    Calls:
        None.
    """
    pattern = SHELL_FN if kind == "shell" else JS_FN
    found = []
    for at, line in enumerate(lines):
        match = pattern.match(line)
        if match:
            found.append((at, next(group for group in match.groups() if group)))
    return found


def strip_marks(line: str, kind: str) -> str:
    """Remove the comment marks from one line of a comment block.

    Inputs:
        line: a line from a # block or a /** ... */ block.
        kind: "shell" or "js".
    Returns:
        The line's text without its marks or outer spaces.
    Calls:
        None.
    """
    if kind == "shell":
        return line.lstrip("#").strip()
    text = line.strip()
    if text.endswith("*/"):
        text = text[:-2]
    text = text[3:] if text.startswith("/**") else text[1:] if text.startswith("*") else text
    return text.strip()


def block_above(lines: List[str], at: int, kind: str) -> List[str]:
    """Collect the comment text directly above a function, top line first.

    Inputs:
        lines: the file's lines.
        at: the index of the function's first line.
        kind: "shell" or "js".
    Returns:
        The block's lines with the comment marks removed; empty when no comment sits directly above the function.
    Calls:
        strip_marks - Remove the comment marks from one line of a comment block.
        DIVIDER.match
    """
    if kind == "shell":
        top = at
        while top > 0 and lines[top - 1].startswith("#"):
            top -= 1
        return [strip_marks(line, kind) for line in lines[top:at] if not DIVIDER.match(line)]
    if at == 0 or not lines[at - 1].rstrip().endswith("*/"):
        return []
    top = at - 1
    while top >= 0 and not lines[top].lstrip().startswith("/*"):
        if not lines[top].lstrip().startswith("*"):
            return []
        top -= 1
    if top < 0 or not lines[top].lstrip().startswith("/**"):
        return []
    return [strip_marks(line, kind) for line in lines[top:at]]


def gaps(name: str, block: List[str]) -> List[str]:
    """Name what a function's comment block lacks.

    Inputs:
        name: the function's name.
        block: the comment text above it, as block_above returns it.
    Returns:
        Short phrases, one per gap; empty when the block is complete.
    Calls:
        re.match - matches a pattern at the start of text
        re.escape
    """
    text = [line for line in block if line]
    if not text:
        return ["no comment block directly above it"]
    out = []
    head = re.match(re.escape(name) + r" - (\S.*)$", text[0])
    if not head:
        out.append(f'its first line must read "{name} - summary."')
    elif not head.group(1).endswith("."):
        out.append("the summary must end with a period")
    where = [next((i for i, line in enumerate(text) if line.startswith(key)), -1) for key in KEYS]
    absent = [key for key, i in zip(KEYS, where) if i < 0]
    if absent:
        out.append("missing " + ", ".join(absent))
    elif where != sorted(where):
        out.append("Inputs:, Returns: and Calls: must come in that order")
    return out


def check_text(rel: str, text: str, kind: str) -> Tuple[int, List[str]]:
    """Check every top-level function in one file's text.

    Inputs:
        rel: the file's path, used in the messages.
        text: the file's text (either line ending).
        kind: "shell" or "js".
    Returns:
        (number of functions found, one "path:line: name: what is missing" message per function with a gap).
    Calls:
        find_functions - List the top-level functions of a file: where each starts and what it is called.
        gaps - Name what a function's comment block lacks.
        block_above - Collect the comment text directly above a function, top line first.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    funcs = find_functions(lines, kind)
    problems = []
    for at, name in funcs:
        why = gaps(name, block_above(lines, at, kind))
        if why:
            problems.append(f"{rel}:{at + 1}: {name}: " + "; ".join(why))
    return len(funcs), problems


def scan(root: Path, paths: List[Path]) -> Tuple[int, List[str]]:
    """Check the shell and JavaScript files among the given paths.

    Inputs:
        root: the repository folder (the messages show paths relative to it).
        paths: files to check; other kinds of file are skipped.
    Returns:
        (number of functions found, the problem messages).
    Calls:
        KINDS.get
        check_text - Check every top-level function in one file's text.
    """
    total, problems = 0, []
    for path in paths:
        kind = KINDS.get(path.suffix)
        if kind:
            count, found = check_text(path.relative_to(root).as_posix(), path.read_bytes().decode("utf-8", "replace"), kind)
            total, problems = total + count, problems + found
    return total, problems
