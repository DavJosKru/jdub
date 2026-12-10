"""The kinds of YAML file that name themselves with a line `kind:`, and the schema of each one."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

from jdub import JdubError, schema, yamlish
from jdub.settings import Settings

KINDS = ("config", "app", "workspace", "fleet", "segments")   # each has a schema in schemas/ and at least one example or default that follows it


def read_schema(cfg: Settings, kind: str) -> Dict[str, Any]:
    """Read one of the schemas in schemas/.

    Inputs:
        cfg: the settings.
        kind: one of KINDS.
    Returns:
        The schema. A schema that is missing or is not JSON is an error that names it.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        open
        json.load - parses JSON from a file
    """
    path = cfg.root / "schemas" / f"{kind}.schema.json"
    if not path.is_file():
        raise JdubError(f"the schema {path.name} is missing from the schemas folder")
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as bad:
        raise JdubError(f"the schema {path.name} cannot be read: {bad}") from None


def check_file(cfg: Settings, path: Path) -> Tuple[str, list]:
    """Check a YAML file against the schema its `kind` names.

    Inputs:
        cfg: the settings.
        path: the file.
    Returns:
        (the kind, the problems); the kind is "" when the file does not name one.
    Calls:
        yamlish.load_file - Read a YAML file.
        schema.validate - Check a value read from a file against a whole schema.
        read_schema - Read one of the schemas in schemas/.
    """
    try:
        data = yamlish.load_file(str(path))
    except (yamlish.YamlError, OSError) as bad:
        return "", [str(bad)]
    kind = data.get("kind", "") if isinstance(data, dict) else ""
    if kind not in KINDS:
        return "", [f"{path.name}: needs a line 'kind:' with one of {', '.join(KINDS[:-1])} or {KINDS[-1]}"]
    try:
        return kind, schema.validate(data, read_schema(cfg, kind))
    except JdubError as bad:
        return kind, [str(bad)]
