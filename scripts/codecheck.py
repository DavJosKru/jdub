#!/usr/bin/env python3
"""Check SAM's code against its size and comment rules (Python 3.9+, standard library only).

    python3 scripts/codecheck.py            check everything; exit 1 when a rule is broken
    python3 scripts/codecheck.py --size     only the size rule
    python3 scripts/codecheck.py --docs     only the docstring rules
    python3 scripts/codecheck.py --write    regenerate the Calls sections of every required file, then check
    python3 scripts/codecheck.py --report   print counts instead of checking

A code file may hold at most MAX_CODE_LINES lines of code. Comments, docstrings and blank lines never count.
Which files must follow the docstring standard is set by DOCS_REQUIRED / DOCS_EXEMPT in vars/codestyle.env. Python files
follow it as docstrings; shell and JavaScript files follow it as the comment block above each function (scripts/commentscan.py).
"""
from __future__ import annotations

import fnmatch
import io
import subprocess
import sys
import tokenize
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commentscan  # noqa: E402  (sits beside this file)
import docscan  # noqa: E402  (sits beside this file)

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"vendor", "patches", "third_party", "__pycache__", ".git", "node_modules", "build", "dist"}
KINDS = {".py": "py", ".sh": "hash", ".js": "c", ".c": "c"}
DEFAULTS = {"MAX_CODE_LINES": "500", "DOCS_REQUIRED": "", "DOCS_EXEMPT": ""}


def read_env(path: Path) -> Dict[str, str]:
    """Read KEY=VALUE lines from a vars file, ignoring comments.

    Inputs:
        path: the env file; a missing file gives an empty result.
    Returns:
        A dict of the settings found.
    Calls:
        None.
    """
    out: Dict[str, str] = {}
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = raw.split("#", 1)[0].partition("=")
            if sep and key.strip():
                out[key.strip()] = value.strip().strip('"')
    return out


def config(root: Path) -> Dict[str, str]:
    """Load the style settings, falling back to the defaults.

    Inputs:
        root: the repository folder.
    Returns:
        A dict with MAX_CODE_LINES, DOCS_REQUIRED and DOCS_EXEMPT.
    Calls:
        read_env - Read KEY=VALUE lines from a vars file, ignoring comments.
    """
    return {**DEFAULTS, **read_env(root / "vars" / "codestyle.env")}


def kind_of(path: Path) -> Optional[str]:
    """Say how a file's comments are written: "py", "hash" (# comments) or "c" (// and /* */).

    Inputs:
        path: any file path.
    Returns:
        The kind, or None for files that are not code.
    Calls:
        KINDS.get
    """
    return "hash" if path.name.startswith("Dockerfile") else KINDS.get(path.suffix)


def repo_files(root: Path) -> List[Path]:
    """List the code files in the repository: tracked or not yet ignored, minus vendor and build folders.

    Inputs:
        root: the repository folder.
    Returns:
        Sorted paths of code files.
    Calls:
        subprocess.run - runs an outside command and waits
        kind_of - Say how a file's comments are written: "py", "hash" (# comments) or "c" (// and /* */).
    """
    names: List[str] = []
    try:
        run = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard"],
                             capture_output=True, text=True, timeout=30)
        if run.returncode == 0:
            names = run.stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        pass
    if not names:
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    paths = [root / n for n in sorted(set(names))]
    return [p for p in paths if p.is_file() and kind_of(p) and not set(p.relative_to(root).parts) & SKIP_DIRS]


def _docstring_lines(tree: object) -> set:
    """Collect the line numbers a Python file spends on docstrings.

    Inputs:
        tree: the parsed module.
    Returns:
        A set of 1-based line numbers.
    Calls:
        ast.walk - visits every node of a tree
    """
    import ast
    lines: set = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                lines.update(range(body[0].lineno, body[0].end_lineno + 1))
    return lines


def count_python(text: str) -> int:
    """Count the lines of a Python file that hold code, not comments, docstrings or blanks.

    Inputs:
        text: the file's text.
    Returns:
        The number of code lines (falls back to the plain # count when the file cannot be parsed).
    Calls:
        tokenize.generate_tokens - splits Python source into tokens
        io.StringIO
        _docstring_lines - Collect the line numbers a Python file spends on docstrings.
        ast.parse - parses Python source into a tree
        count_hash - Count the lines of a shell script or Dockerfile that hold code: not blank, not starting with #.
    """
    import ast
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        skip = _docstring_lines(ast.parse(text))
    except (tokenize.TokenError, SyntaxError):
        return count_hash(text)
    quiet = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
             tokenize.ENDMARKER, tokenize.ENCODING}
    code = {n for t in tokens if t.type not in quiet for n in range(t.start[0], t.end[0] + 1)}
    return len(code - skip)


def count_hash(text: str) -> int:
    """Count the lines of a shell script or Dockerfile that hold code: not blank, not starting with #.

    Inputs:
        text: the file's text.
    Returns:
        The number of code lines.
    Calls:
        None.
    """
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))


def count_c_like(text: str) -> int:
    """Count the lines of a JavaScript or C file that hold code, skipping comments but not strings.

    Inputs:
        text: the file's text.
    Returns:
        The number of code lines.
    Calls:
        None.
    """
    total, has_code, quote, block, i, n = 0, False, "", False, 0, len(text)
    while i < n:
        ch, nxt = text[i], text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            total, has_code, i = total + has_code, False, i + 1
        elif block:
            block, i = not (ch == "*" and nxt == "/"), i + (2 if ch == "*" and nxt == "/" else 1)
        elif quote:
            has_code = True
            if ch == "\\":
                i += 2
                continue
            quote, i = ("" if ch == quote else quote), i + 1
        elif ch == "/" and nxt == "/":
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and nxt == "*":
            block, i = True, i + 2
        else:
            if ch in "\"'`":
                quote = ch
            has_code, i = has_code or not ch.isspace(), i + 1
    return total + has_code


def code_lines(path: Path) -> int:
    """Count the code lines in a file by its kind.

    Inputs:
        path: a code file.
    Returns:
        The number of code lines.
    Calls:
        kind_of - Say how a file's comments are written: "py", "hash" (# comments) or "c" (// and /* */).
        count_python - Count the lines of a Python file that hold code, not comments, docstrings or blanks.
        count_c_like - Count the lines of a JavaScript or C file that hold code, skipping comments but not strings.
        count_hash - Count the lines of a shell script or Dockerfile that hold code: not blank, not starting with #.
    """
    text = path.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
    kind = kind_of(path)
    return count_python(text) if kind == "py" else count_c_like(text) if kind == "c" else count_hash(text)


def size_problems(root: Path, files: List[Path], limit: int) -> List[str]:
    """List the files that hold more than the allowed lines of code.

    Inputs:
        root: the repository folder.
        files: the code files to measure.
        limit: the most code lines one file may hold.
    Returns:
        One message per file over the limit.
    Calls:
        code_lines - Count the code lines in a file by its kind.
    """
    out = []
    for path in files:
        n = code_lines(path)
        if n > limit:
            out.append(f"{path.relative_to(root).as_posix()}: {n} lines of code (limit {limit}; comments and docstrings do not count)")
    return out


def docs_required(rel: str, cfg: Dict[str, str]) -> bool:
    """Say whether a file must follow the docstring standard.

    Inputs:
        rel: the file's path relative to the repository, with forward slashes.
        cfg: the style settings.
    Returns:
        True when it matches DOCS_REQUIRED and not DOCS_EXEMPT.
    Calls:
        fnmatch.fnmatch - matches a name against a wildcard
    """
    hit = lambda pats: any(fnmatch.fnmatch(rel, p) for p in pats.split())  # noqa: E731
    return hit(cfg["DOCS_REQUIRED"]) and not hit(cfg["DOCS_EXEMPT"])


def docs_run(root: Path, files: List[Path], cfg: Dict[str, str], write: bool) -> List[str]:
    """Check the docstrings and comment blocks of every required Python, shell and JavaScript file.

    With write=True the Calls sections of the Python files are regenerated first; shell and JavaScript blocks are hand-written.

    Inputs:
        root: the repository folder.
        files: the code files.
        cfg: the style settings.
        write: regenerate the Python Calls sections before checking.
    Returns:
        Problem messages.
    Calls:
        docscan.load - Parse Python files and build the lookup tables used to describe calls.
        docs_required - Say whether a file must follow the docstring standard.
        docscan.rewrite - Regenerate every Calls section in a file, keeping hand-written notes for outside calls.
        docscan.check_module - Check a whole file: its module docstring, every class and every function.
        commentscan.scan - Check the shell and JavaScript files among the given paths.
    """
    py = [p for p in files if p.suffix == ".py"]
    index = docscan.load(root, py)
    required = [m for m in index.mods.values() if docs_required(m.rel, cfg)]
    if write:
        for mod in required:
            new = docscan.rewrite(mod, index)
            if new is not None:
                mod.path.write_bytes((new.replace("\n", "\r\n") if mod.crlf else new).encode("utf-8"))
                print(f"refreshed Calls in {mod.rel}")
        index = docscan.load(root, py)
        required = [m for m in index.mods.values() if docs_required(m.rel, cfg)]
    problems = [problem for mod in required for problem in docscan.check_module(mod, index)]
    return problems + commentscan.scan(root, [p for p in files if docs_required(p.relative_to(root).as_posix(), cfg)])[1]


def report(root: Path, files: List[Path], cfg: Dict[str, str]) -> str:
    """Summarise code size and docstring coverage.

    Inputs:
        root: the repository folder.
        files: the code files.
        cfg: the style settings.
    Returns:
        A printable multi-line report.
    Calls:
        code_lines - Count the code lines in a file by its kind.
        commentscan.scan - Check the shell and JavaScript files among the given paths.
        docscan.load - Parse Python files and build the lookup tables used to describe calls.
        docscan.check_fn - Check one function's docstring against the standard.
    """
    sizes = sorted(((code_lines(p), p.relative_to(root).as_posix()) for p in files), reverse=True)
    seen, bad = commentscan.scan(root, files)
    index = docscan.load(root, [p for p in files if p.suffix == ".py"])
    funcs = [(m, f) for m in index.mods.values() for f in m.funcs.values()]
    done = sum(1 for m, f in funcs if not docscan.check_fn(f, m, index))
    lines = [f"{len(files)} code files, {sum(n for n, _ in sizes)} lines of code (limit {cfg['MAX_CODE_LINES']} per file)",
             "largest: " + ", ".join(f"{p} {n}" for n, p in sizes[:6]),
             f"Python functions meeting the docstring standard: {done}/{len(funcs)}",
             f"Shell and JavaScript functions with a complete comment block: {seen - len(bad)}/{seen}"]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    """Run the checks named on the command line.

    Inputs:
        argv: arguments (--size, --docs, --write, --report); None reads sys.argv.
    Returns:
        0 when every rule holds, 1 otherwise.
    Calls:
        config - Load the style settings, falling back to the defaults.
        repo_files - List the code files in the repository: tracked or not yet ignored, minus vendor and build folders.
        report - Summarise code size and docstring coverage.
        size_problems - List the files that hold more than the allowed lines of code.
        docs_run - Check the docstrings and comment blocks of every required Python, shell and JavaScript file.
    """
    args = sys.argv[1:] if argv is None else argv
    cfg, files = config(ROOT), repo_files(ROOT)
    if "--report" in args:
        print(report(ROOT, files, cfg))
        return 0
    problems: List[str] = []
    if "--docs" not in args:
        problems += size_problems(ROOT, files, int(cfg["MAX_CODE_LINES"]))
    if "--size" not in args:
        problems += docs_run(ROOT, files, cfg, "--write" in args)
    for line in problems:
        print(line)
    if problems:
        print(f"{len(problems)} problem(s). Python Calls sections are generated (python3 scripts/codecheck.py --write); "
              "shell and JavaScript comment blocks are written by hand")
        return 1
    print("codecheck: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
