"""The air-gap check: only the builders use the network (the seed, and the tools of the pipeline), and every image in the lock has a tag that does not move."""
from __future__ import annotations

import ast
import json
from typing import List

from jdub import lint
from jdub.settings import Settings

NAME = "airgap"


def imports(tree: ast.AST) -> List[str]:
    """List the modules a program imports, as dotted names.

    Inputs:
        tree: the parsed program.
    Returns:
        For example urllib.request for both 'import urllib.request' and 'from urllib import request'.
    Calls:
        ast.walk - visits every node of a tree
    """
    found: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found += [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
    return found


def check(cfg: Settings) -> List[str]:
    """Look for network modules outside the builder, and for images the lock does not pin to a tag.

    Inputs:
        cfg: the settings.
    Returns:
        One problem for each file that imports a network module and is not listed in LINT_NETWORK_ALLOWED, and for each image with no tag or the tag latest.
    Calls:
        lint.config - Read the settings of the checks.
        lint.files - List the text files of the repository that match patterns, skipping the folders no check enters.
        lint.relative - Write a path as the check messages show it.
        imports - List the modules a program imports, as dotted names.
        ast.parse - parses Python source into a tree
        json.loads - parses JSON text
    """
    conf = lint.config(cfg)
    banned, allowed = conf["LINT_NETWORK_MODULES"].split(), set(conf["LINT_NETWORK_ALLOWED"].split())
    problems = []
    for path in lint.files(cfg, ["src/**/*.py", "scripts/*.py"]):
        rel = lint.relative(cfg, path)
        found = imports(ast.parse(path.read_text(encoding="utf-8")))
        hits = sorted({b for b in banned if any(name == b or name.startswith(b + ".") for name in found)})
        if hits and rel not in allowed:
            problems.append(f"{rel}: uses the network ({', '.join(hits)}); only {', '.join(sorted(allowed))} may, because JDUB works with no internet")
    try:
        lock = json.loads((cfg.root / "bundles" / "lock.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as bad:
        return problems + [f"bundles/lock.json cannot be read: {bad}"]
    for key, entry in lock.get("images", {}).items():
        if entry.get("tag", "latest") in ("", "latest"):
            problems.append(f"bundles/lock.json: the image {key} has no fixed tag ({entry.get('tag')!r}): a tag that can move is not a pin")
    return problems
