"""Docstring tools for SAM's Python code: read what each function calls, check the docstring standard, rewrite Calls sections.

The standard (docs/dev/DEVELOPING.md): every module, class, function and method has a docstring. A function docstring is a
one-sentence summary followed by Inputs, Returns and Calls sections. Calls is generated from the code, so
``codecheck.py --write`` keeps it in step and ``codecheck.py`` fails when it has gone stale.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SECTION = re.compile(r"^(Inputs|Returns|Calls|Raises|Yields|Notes|Example|Examples):\s*$")
ENTRY = re.compile(r"^(\*{0,2}\w+)\s*(?:\([^)]*\))?\s*:\s*(.*)$")
SUMMARY_MAX = 100
NONE_WORDS = ("none", "nothing")

# Calls nobody needs described: Python built-ins.
SKIP_CALLS = frozenset(
    "len str int float bool list dict set tuple frozenset range enumerate zip map filter sorted reversed min max sum any all "
    "isinstance issubclass getattr setattr hasattr delattr repr print iter next type super abs round format bytes bytearray "
    "id hash callable vars chr ord divmod pow slice object".split())

# One-line notes for common outside calls, keyed by full dotted name; used when a call is not project code.
EXTERNAL_NOTES = {
    "os.getenv": "reads an environment variable", "os.environ.get": "reads an environment variable",
    "os.path.join": "joins path parts", "os.path.exists": "checks that a path exists",
    "os.path.isfile": "checks for a regular file", "os.path.isdir": "checks for a folder",
    "os.makedirs": "creates a folder and its parents", "os.remove": "deletes a file",
    "os.replace": "moves a file over another, atomically", "os.chmod": "changes file permissions",
    "os.kill": "sends a signal to a process", "os.getpid": "returns this process id",
    "os.execvp": "replaces this process with another program", "pathlib.Path": "builds a filesystem path",
    "json.loads": "parses JSON text", "json.dumps": "writes JSON text", "json.load": "parses JSON from a file",
    "json.dump": "writes JSON to a file", "re.compile": "compiles a regular expression",
    "re.match": "matches a pattern at the start of text", "re.search": "finds a pattern in text",
    "re.sub": "replaces pattern matches", "re.findall": "lists every pattern match",
    "re.fullmatch": "matches a pattern against the whole text", "re.split": "splits text on a pattern",
    "subprocess.run": "runs an outside command and waits", "subprocess.Popen": "starts an outside command",
    "subprocess.check_output": "runs an outside command and returns its output",
    "shutil.which": "finds a program on PATH", "shutil.copy": "copies a file",
    "shutil.copy2": "copies a file with its timestamps", "shutil.copytree": "copies a folder tree",
    "shutil.rmtree": "deletes a folder tree", "shutil.move": "moves a file or folder",
    "time.sleep": "waits", "time.time": "reads the clock", "time.monotonic": "reads a steady clock for timing",
    "asyncio.sleep": "waits without blocking", "asyncio.run": "runs a coroutine to completion",
    "asyncio.create_task": "starts a coroutine in the background", "asyncio.gather": "runs coroutines together",
    "httpx.AsyncClient": "opens an async HTTP client", "httpx.Client": "opens an HTTP client",
    "shlex.split": "splits a command line the way a shell does", "shlex.quote": "quotes text for a shell",
    "tempfile.mkdtemp": "makes a temporary folder", "tempfile.TemporaryDirectory": "makes a self-cleaning temporary folder",
    "hashlib.sha256": "hashes bytes with SHA-256", "textwrap.dedent": "removes common indentation",
    "random.choice": "picks a random item", "sys.exit": "ends the program", "tarfile.open": "opens a tar archive",
    "zipfile.ZipFile": "opens a zip archive", "ast.parse": "parses Python source into a tree",
    "ast.walk": "visits every node of a tree", "ast.get_docstring": "reads a docstring",
    "tokenize.generate_tokens": "splits Python source into tokens", "fnmatch.fnmatch": "matches a name against a wildcard",
    "argparse.ArgumentParser": "builds a command-line parser",
}


@dataclass
class Fn:
    """A function or method found in the project, with the one-line summary its callers quote."""

    module: str
    qual: str
    node: ast.AST
    cls: Optional[str]
    summary: str
    nested: bool = False


@dataclass
class Mod:
    """One parsed Python file: its functions, classes and import aliases."""

    name: str
    rel: str
    path: Path
    text: str
    crlf: bool
    tree: ast.Module
    imports: Dict[str, str] = field(default_factory=dict)
    funcs: Dict[str, Fn] = field(default_factory=dict)
    classes: Dict[str, ast.ClassDef] = field(default_factory=dict)


@dataclass
class Index:
    """Every parsed module plus the tables that turn a call into project code."""

    mods: Dict[str, Mod] = field(default_factory=dict)
    dotted: Dict[str, str] = field(default_factory=dict)
    methods: Dict[str, List[str]] = field(default_factory=dict)


def summary_of(node: ast.AST) -> str:
    """Return the first line of a node's docstring, or "" when it has none.

    Inputs:
        node: a module, class or function node.
    Returns:
        The stripped first docstring line.
    Calls:
        ast.get_docstring - reads a docstring
    """
    doc = ast.get_docstring(node)
    return doc.strip().splitlines()[0].strip() if doc and doc.strip() else ""


def params_of(node: ast.AST) -> List[str]:
    """List a function's parameter names, leaving out self and cls.

    Inputs:
        node: a function node.
    Returns:
        Parameter names in declaration order, with *args and **kwargs listed by bare name.
    Calls:
        None.
    """
    a = node.args
    names = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs]
    names += [x.arg for x in (a.vararg, a.kwarg) if x]
    return [n for n in names if n not in ("self", "cls")]


def _absolute(module: Optional[str], level: int, package: str) -> str:
    """Turn a relative import into a dotted module name.

    Inputs:
        module: the module part after the dots, if any.
        level: how many leading dots the import had.
        package: the dotted package the importing file lives in.
    Returns:
        The absolute dotted name ("" when it cannot be worked out).
    Calls:
        None.
    """
    if not level:
        return module or ""
    parts = package.split(".") if package else []
    parts = parts[: max(0, len(parts) - (level - 1))]
    return ".".join(parts + ([module] if module else []))


def imports_of(tree: ast.AST, package: str) -> Dict[str, str]:
    """Map every name an import statement creates to the dotted thing it refers to.

    Inputs:
        tree: a module or function node to scan.
        package: the dotted package of the file, for relative imports.
    Returns:
        A dict of local alias -> dotted target.
    Calls:
        ast.walk - visits every node of a tree
        _absolute - Turn a relative import into a dotted module name.
    """
    table: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                table[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module, node.level, package)
            for a in node.names:
                table[a.asname or a.name] = f"{base}.{a.name}" if base else a.name
    return table


def _collect(tree: ast.AST, mod: Mod) -> None:
    """Fill a module's function and class tables, including methods and nested functions.

    Inputs:
        tree: the parsed module.
        mod: the Mod to fill in.
    Returns:
        Nothing.
    Calls:
        ast.iter_child_nodes
        Fn - A function or method found in the project, with the one-line summary its callers quote.
        summary_of - Return the first line of a node's docstring, or "" when it has none.
    """
    def visit(node: ast.AST, prefix: str, cls: Optional[str], inner: bool) -> None:
        """Walk the statements under a node, recording definitions under their qualified names."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = prefix + child.name
                mod.funcs[qual] = Fn(mod.name, qual, child, cls, summary_of(child), inner)
                visit(child, qual + ".", cls, True)
            elif isinstance(child, ast.ClassDef):
                mod.classes[prefix + child.name] = child
                visit(child, prefix + child.name + ".", child.name, inner)
            else:
                visit(child, prefix, cls, inner)
    visit(tree, "", None, False)


def load(root: Path, paths: List[Path]) -> Index:
    """Parse Python files and build the lookup tables used to describe calls.

    Inputs:
        root: the repository folder; module names are worked out relative to it.
        paths: the .py files to read.
    Returns:
        An Index of every file that parsed (files with syntax errors are skipped).
    Calls:
        Index - Every parsed module plus the tables that turn a call into project code.
        ast.parse - parses Python source into a tree
        Mod - One parsed Python file: its functions, classes and import aliases.
        imports_of - Map every name an import statement creates to the dotted thing it refers to.
        _collect - Fill a module's function and class tables, including methods and nested functions.
        summary_of - Return the first line of a node's docstring, or "" when it has none.
    """
    index = Index()
    for path in paths:
        data = path.read_bytes()
        text = data.decode("utf-8").replace("\r\n", "\n")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        rel = path.resolve().relative_to(root.resolve())
        parts = list(rel.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        name = ".".join(parts)
        mod = Mod(name, rel.as_posix(), path, text, b"\r\n" in data, tree)
        mod.imports = imports_of(tree, name if path.name == "__init__.py" else name.rpartition(".")[0])
        _collect(tree, mod)
        index.mods[name] = mod
        names = [name] + ([name.split(".", 1)[1]] if name.startswith("scripts.") else [])
        for qual, fn in mod.funcs.items():
            for n in names:
                index.dotted[f"{n}.{qual}"] = fn.summary
            if fn.cls:
                index.methods.setdefault(qual.rpartition(".")[2], []).append(fn.summary)
        for cname, node in mod.classes.items():
            for n in names:
                index.dotted[f"{n}.{cname}"] = summary_of(node)
    return index


def _label(func: ast.AST) -> Optional[str]:
    """Spell a call target the way the code writes it, e.g. "os.path.join" or "self._off".

    Inputs:
        func: the func part of a Call node.
    Returns:
        The dotted spelling, or None when the target is not a plain name chain (such as Path(x).read_text).
    Calls:
        None.
    """
    parts: List[str] = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
        return ".".join(reversed(parts))
    return None


def _local_names(node: ast.AST) -> set:
    """Collect every name a function creates itself: parameters, assignments, loop and handler names.

    Inputs:
        node: a function node.
    Returns:
        The set of local names, which are never reported as calls into project code.
    Calls:
        ast.walk - visits every node of a tree
    """
    names = set()
    for n in ast.walk(node):
        if isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n is not node:
            names.add(n.name)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
    return names


def _describe(label: str, fn: Fn, mod: Mod, imports: Dict[str, str], index: Index) -> Tuple[str, bool]:
    """Find the description of one call: a project callee's own summary, or a note about an outside call.

    Inputs:
        label: the call as written, e.g. "pluggables.enabled".
        fn: the function that makes the call.
        mod: the module fn lives in.
        imports: import aliases visible to fn.
        index: the project tables.
    Returns:
        (description, internal) where internal is True when the call resolved to project code.
    Calls:
        EXTERNAL_NOTES.get
        summary_of - Return the first line of a node's docstring, or "" when it has none.
    """
    parts = label.split(".")
    head = parts[0]
    if head in ("self", "cls"):
        if len(parts) == 2 and fn.cls and f"{fn.cls}.{parts[1]}" in mod.funcs:
            return mod.funcs[f"{fn.cls}.{parts[1]}"].summary, True
        pool = set(index.methods.get(parts[-1], []))
        return (pool.pop(), True) if len(pool) == 1 else ("", False)
    if head in imports:
        full = ".".join([imports[head]] + parts[1:])
        if full in index.dotted:
            return index.dotted[full], True
        return EXTERNAL_NOTES.get(full, ""), False
    if label in mod.funcs:
        return mod.funcs[label].summary, True
    if label in mod.classes:
        return summary_of(mod.classes[label]), True
    return EXTERNAL_NOTES.get(label, ""), False


def expected_calls(fn: Fn, mod: Mod, index: Index) -> List[Tuple[str, str, bool]]:
    """List what a function's body calls, in order of first use, with a description of each.

    Inputs:
        fn: the function to read.
        mod: the module fn lives in.
        index: the project tables.
    Returns:
        (label, description, internal) triples; locals, built-ins and calls on local objects are left out.
    Calls:
        imports_of - Map every name an import statement creates to the dotted thing it refers to.
        _local_names - Collect every name a function creates itself: parameters, assignments, loop and handler names.
        ast.walk - visits every node of a tree
        _label - Spell a call target the way the code writes it, e.g. "os.path.join" or "self._off".
        _describe - Find the description of one call: a project callee's own summary, or a note about an outside call.
    """
    imports = dict(mod.imports)
    imports.update(imports_of(fn.node, mod.name.rpartition(".")[0]))
    local = _local_names(fn.node)
    calls = [n for stmt in fn.node.body for n in ast.walk(stmt) if isinstance(n, ast.Call)]
    found: Dict[str, Tuple[str, bool]] = {}
    for call in sorted(calls, key=lambda c: (c.lineno, c.col_offset)):
        label = _label(call.func)
        if not label:
            continue
        head = label.split(".")[0]
        if (head in local and head not in ("self", "cls")) or ("." not in label and label in SKIP_CALLS):
            continue
        if label not in found:
            found[label] = _describe(label, fn, mod, imports, index)
    return [(label, desc, internal) for label, (desc, internal) in found.items()]


def parse_doc(doc: str) -> Tuple[str, Dict[str, List[str]]]:
    """Split a cleaned docstring into its summary line and its named sections.

    Inputs:
        doc: the docstring text as ast.get_docstring returns it.
    Returns:
        (summary, sections) where sections maps a header like "Inputs" to that block's lines.
    Calls:
        SECTION.match
    """
    lines = doc.splitlines()
    sections: Dict[str, List[str]] = {}
    current = None
    for line in lines[1:]:
        m = SECTION.match(line) if line == line.lstrip() else None
        if m:
            current = m.group(1)
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return (lines[0].strip() if lines else ""), sections


def _entries(block: List[str]) -> List[str]:
    """Return the top-level lines of a section block, dropping wrapped continuation lines.

    Inputs:
        block: the raw lines under a section header.
    Returns:
        Stripped entry lines.
    Calls:
        None.
    """
    body = [line for line in block if line.strip()]
    if not body:
        return []
    base = min(len(line) - len(line.lstrip()) for line in body)
    return [line.strip() for line in body if len(line) - len(line.lstrip()) == base]


def _is_none(line: str) -> bool:
    """Say whether a section entry is the "None." / "Nothing." marker.

    Inputs:
        line: one stripped entry.
    Returns:
        True for the marker.
    Calls:
        None.
    """
    return line.rstrip(".").strip().lower() in NONE_WORDS


def documented_calls(block: List[str]) -> Dict[str, str]:
    """Read a Calls block into label -> description.

    Inputs:
        block: the raw lines under "Calls:".
    Returns:
        A dict of label -> description ("" when the entry has none).
    Calls:
        _entries - Return the top-level lines of a section block, dropping wrapped continuation lines.
        _is_none - Say whether a section entry is the "None." / "Nothing." marker.
    """
    out: Dict[str, str] = {}
    for line in _entries(block):
        if not _is_none(line):
            label, _, desc = line.partition(" - ")
            out[label.strip()] = desc.strip()
    return out


def _summary_problems(summary: str) -> List[str]:
    """Check the one-line summary.

    Inputs:
        summary: the first docstring line.
    Returns:
        Problem messages (empty when the line is fine).
    Calls:
        None.
    """
    if not summary:
        return ["no summary line"]
    out = []
    if not summary.endswith("."):
        out.append("summary line must end with a period")
    if len(summary) > SUMMARY_MAX:
        out.append(f"summary line is longer than {SUMMARY_MAX} characters")
    return out


def _inputs_problems(fn: Fn, sections: Dict[str, List[str]]) -> List[str]:
    """Check that Inputs names exactly the function's parameters.

    Inputs:
        fn: the function being checked.
        sections: its parsed docstring sections.
    Returns:
        Problem messages (empty when Inputs is right).
    Calls:
        _entries - Return the top-level lines of a section block, dropping wrapped continuation lines.
        _is_none - Say whether a section entry is the "None." / "Nothing." marker.
        ENTRY.match
        params_of - List a function's parameter names, leaving out self and cls.
    """
    if "Inputs" not in sections:
        return ["no Inputs section"]
    named, out = [], []
    for line in _entries(sections["Inputs"]):
        if _is_none(line):
            continue
        m = ENTRY.match(line)
        if m:
            named.append(m.group(1).lstrip("*"))
        else:
            out.append(f"Inputs line is not 'name: description': {line[:40]!r}")
    want = params_of(fn.node)
    out += [f"Inputs is missing '{n}'" for n in want if n not in named]
    out += [f"Inputs names '{n}' which is not a parameter" for n in named if n not in want]
    return out


def _calls_problems(fn: Fn, mod: Mod, index: Index, sections: Dict[str, List[str]]) -> List[str]:
    """Check that Calls matches what the body really calls.

    Inputs:
        fn: the function being checked.
        mod: its module.
        index: the project tables.
        sections: its parsed docstring sections.
    Returns:
        Problem messages (empty when Calls is current).
    Calls:
        documented_calls - Read a Calls block into label -> description.
        expected_calls - List what a function's body calls, in order of first use, with a description of each.
    """
    if "Calls" not in sections:
        return ["no Calls section"]
    have = documented_calls(sections["Calls"])
    want = {label: (desc, internal) for label, desc, internal in expected_calls(fn, mod, index)}
    out = [f"Calls is missing '{label}'" for label in want if label not in have]
    out += [f"Calls lists '{label}' but the body never calls it" for label in have if label not in want]
    out += [f"Calls entry '{label}' is out of date" for label, (desc, internal) in want.items()
            if internal and label in have and have[label] != desc]
    return out


def check_fn(fn: Fn, mod: Mod, index: Index) -> List[str]:
    """Check one function's docstring against the standard.

    Inputs:
        fn: the function to check.
        mod: its module.
        index: the project tables.
    Returns:
        Problem messages, each starting with file:line and the function's name.
    Calls:
        ast.get_docstring - reads a docstring
        parse_doc - Split a cleaned docstring into its summary line and its named sections.
        _summary_problems - Check the one-line summary.
        _inputs_problems - Check that Inputs names exactly the function's parameters.
        _calls_problems - Check that Calls matches what the body really calls.
    """
    where = f"{mod.rel}:{fn.node.lineno} {fn.qual}"
    doc = ast.get_docstring(fn.node)
    if not doc:
        return [f"{where}: no docstring"]
    summary, sections = parse_doc(doc)
    found = _summary_problems(summary)
    if "TODO" in doc or "FIXME" in doc:
        found.append("placeholder text left in the docstring")
    if fn.nested:                       # a helper inside another function needs only its summary
        return [f"{where}: {m}" for m in found]
    found += _inputs_problems(fn, sections)
    if not any(line.strip() for line in sections.get("Returns", [])):
        found.append("no Returns section")
    found += _calls_problems(fn, mod, index, sections)
    return [f"{where}: {m}" for m in found]


def check_module(mod: Mod, index: Index) -> List[str]:
    """Check a whole file: its module docstring, every class and every function.

    Inputs:
        mod: the parsed module.
        index: the project tables.
    Returns:
        All problem messages for the file.
    Calls:
        summary_of - Return the first line of a node's docstring, or "" when it has none.
        check_fn - Check one function's docstring against the standard.
    """
    out = [] if summary_of(mod.tree) else [f"{mod.rel}:1 module: no docstring"]
    for cname, node in mod.classes.items():
        if not summary_of(node):
            out.append(f"{mod.rel}:{node.lineno} class {cname}: no docstring")
    for fn in mod.funcs.values():
        out += check_fn(fn, mod, index)
    return out


def _doc_expr(node: ast.AST) -> Optional[ast.Expr]:
    """Find the statement that holds a node's docstring.

    Inputs:
        node: a function, class or module node.
    Returns:
        The docstring's Expr statement, or None when there is none.
    Calls:
        None.
    """
    body = getattr(node, "body", None) or []
    first = body[0] if body else None
    if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
        return first
    return None


def _plan_edit(lines: List[str], expr: ast.Expr, entries: List[str]) -> Optional[Tuple[int, int, List[str]]]:
    """Work out how to put a fresh Calls block into a docstring's lines.

    Inputs:
        lines: the file's lines.
        expr: the docstring statement.
        entries: the Calls entry lines to write (without indentation).
    Returns:
        (start, stop, replacement_lines) or None when the docstring is a one-liner or its closing quotes share a line with text.
    Calls:
        SECTION.match
    """
    start, end = expr.lineno - 1, expr.end_lineno - 1
    if end == start or lines[end].strip() not in ('"""', "'''"):
        return None
    header = next((i for i in range(start, end) if lines[i].strip() == "Calls:"), None)
    if header is None:
        indent = lines[end][: len(lines[end]) - len(lines[end].lstrip())]
        return end, end, [indent + "Calls:"] + [indent + "    " + e for e in entries]
    indent = lines[header][: len(lines[header]) - len(lines[header].lstrip())]
    stop = header + 1
    while stop < end and lines[stop].strip() and not SECTION.match(lines[stop].strip()):
        stop += 1
    return header + 1, stop, [indent + "    " + e for e in entries]


def rewrite(mod: Mod, index: Index) -> Optional[str]:
    """Regenerate every Calls section in a file, keeping hand-written notes for outside calls.

    Inputs:
        mod: the parsed module.
        index: the project tables.
    Returns:
        The new file text (with "\\n" line ends), or None when nothing changes.
    Calls:
        _doc_expr - Find the statement that holds a node's docstring.
        documented_calls - Read a Calls block into label -> description.
        parse_doc - Split a cleaned docstring into its summary line and its named sections.
        ast.get_docstring - reads a docstring
        expected_calls - List what a function's body calls, in order of first use, with a description of each.
        _plan_edit - Work out how to put a fresh Calls block into a docstring's lines.
    """
    lines = mod.text.split("\n")
    edits = []
    for fn in mod.funcs.values():
        expr = None if fn.nested else _doc_expr(fn.node)
        if expr is None:
            continue
        have = documented_calls(parse_doc(ast.get_docstring(fn.node) or "")[1].get("Calls", []))
        want = expected_calls(fn, mod, index)
        entries = ["None."] if not want else [
            (f"{label} - {text}" if text else label)
            for label, desc, internal in want
            for text in [desc if internal else (desc or have.get(label, ""))]]
        edit = _plan_edit(lines, expr, entries)
        if edit:
            edits.append(edit)
    for a, b, replacement in sorted(edits, key=lambda e: e[0], reverse=True):
        lines[a:b] = replacement
    new = "\n".join(lines)
    return None if new == mod.text else new
