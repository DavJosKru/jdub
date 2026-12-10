"""The schemas check: every schema is valid JSON, and every configuration and example file passes the schema its kind names."""
from __future__ import annotations

import json
from typing import List

from jdub import JdubError, config, kinds, lint, schema
from jdub.settings import Settings

NAME = "schemas"
KINDS = kinds.KINDS
FILES = ["examples/*.yaml"]     # files of any kind: each says which in its own `kind` line
CONFIGS = ["iac/shipped/defaults/*.yaml", "iac/shipped/defaults/profiles/*.yaml", "iac/config/*.yaml", "iac/config/profiles/*.yaml", "iac/config/clusters/*/cluster.yaml"]
APPS = "iac/config/clusters/*/apps/*.yaml"     # a file with no kind: it holds one program's entry, and its name says which program


def check(cfg: Settings) -> List[str]:
    """Read the schemas and validate the files that follow them.

    Inputs:
        cfg: the settings.
    Returns:
        The problems: an unreadable schema, a file that breaks its schema, a kind with no schema or no example.
    Calls:
        json.loads - parses JSON text
        schema.unsupported - List the keywords of a schema that this checker does not understand, which it would quietly ignore.
        lint.files - List the text files of the repository that match patterns, skipping the folders no check enters.
        kinds.check_file - Check a YAML file against the schema its `kind` names.
        lint.relative - Write a path as the check messages show it.
        config.read - Read one file of the stack and check it against the schema.
    """
    problems, seen = [], set()
    for kind in KINDS:
        path = cfg.root / "schemas" / f"{kind}.schema.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as bad:
            problems.append(f"schemas/{kind}.schema.json cannot be read: {bad}")
            continue
        if data.get("type") != "object" or not data.get("title"):
            problems.append(f"schemas/{kind}.schema.json needs a title and type object")
        problems += [f"schemas/{kind}.schema.json {line}" for line in schema.unsupported(data)]
    for path in lint.files(cfg, FILES, suffixes=False):
        kind, bad = kinds.check_file(cfg, path)
        seen.add(kind)
        problems += [f"{lint.relative(cfg, path)}: {line}" for line in bad]
    for patterns, program in ((CONFIGS, False), ([APPS], True)):
        for path in lint.files(cfg, patterns, suffixes=False):
            try:
                config.read(cfg, path.name, path, path.stem if program else "")      # a block with nothing under it, or a file of comments, is valid here too
                seen.add("config")
            except JdubError as bad:
                problems.append(str(bad))
    problems += [f"there is no example or profile of kind {kind}" for kind in KINDS if kind not in seen]
    return problems
