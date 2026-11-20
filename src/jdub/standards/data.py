"""Load the data files of docs/data and answer the small questions every other module asks of them."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

from jdub import JdubError

FILES = {"apps": "apps.json", "fedramp": "fedramp.json", "links": "links.json", "nist": "nist-800-53r5.json", "dod": "dod-devsecops.json", "iso": "iso27002-2022.json"}
SCHEMAS = {"apps": "jdub-apps/1", "fedramp": "jdub-fedramp/1", "links": "jdub-links/1", "nist": "jdub-nist/1", "dod": "jdub-dod/1", "iso": "jdub-iso/1"}
PIPELINE_FILE = ("pipelines", "shared", "pipeline.env")
JOB_LINE = re.compile(r"^([a-z][a-z0-9_-]*)=([^|]*)\|([^|]*)\|([^|]*)\|")
LINK_KEYS = ("link", "nist_link")                   # keys that hold one link id
LINK_LISTS = ("links", "also")                      # keys that hold a list of link ids
Data = Dict[str, Any]


def folder(root: Path) -> Path:
    """Name the folder of the data files.

    Inputs:
        root: the repository folder.
    Returns:
        docs/data under it.
    Calls:
        None.
    """
    return root / "docs" / "data"


def present(root: Path) -> bool:
    """Say whether the repository has the data of the standards pages at all.

    Inputs:
        root: the repository folder.
    Returns:
        True when the apps file is there.
    Calls:
        folder - Name the folder of the data files.
    """
    return (folder(root) / FILES["apps"]).is_file()


def load(root: Path) -> Data:
    """Read the six data files.

    Inputs:
        root: the repository folder.
    Returns:
        The short name of each file (apps, fedramp, links, nist, dod, iso) to what it holds.
    Calls:
        FILES.items
        folder - Name the folder of the data files.
        json.loads - parses JSON text
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    found: Data = {}
    for name, leaf in FILES.items():
        path = folder(root) / leaf
        try:
            found[name] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as bad:
            raise JdubError(f"docs/data/{leaf} cannot be read: {bad}") from bad
    return found


def by_id(rows: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Index rows by their id.

    Inputs:
        rows: dictionaries that each have an id.
    Returns:
        Id to row; a repeated id keeps the first row.
    Calls:
        None.
    """
    found: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        found.setdefault(row["id"], row)
    return found


def jobs(root: Path) -> Dict[str, Tuple[str, str]]:
    """Read the jobs of the pinned shared pipeline.

    Inputs:
        root: the repository folder.
    Returns:
        Job name to (stage, mode), where the mode is gate, report or off. A missing file gives nothing.
    Calls:
        JOB_LINE.match
    """
    path = root.joinpath(*PIPELINE_FILE)
    found: Dict[str, Tuple[str, str]] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            match = JOB_LINE.match(line)
            if match:
                found[match.group(1)] = (match.group(2), match.group(4))
    return found


def walk_links(data: Data, names: Tuple[str, ...] = ("apps", "fedramp", "dod", "iso", "nist")) -> Set[str]:
    """Collect the link ids that data files name.

    Inputs:
        data: what load gave.
        names: which files to look in (the apps, FedRAMP, DoD, ISO and NIST files unless told otherwise).
    Returns:
        The ids found under the keys that hold link ids, at any depth.
    Calls:
        None.
    """
    used: Set[str] = set()

    def visit(node: Any) -> None:
        """Look through one piece of the data for link ids.

        Inputs:
            node: a dictionary, a list or a plain value.
        Returns:
            Nothing.
        Calls:
            None.
        """
        if isinstance(node, dict):
            for key, value in node.items():
                if key in LINK_KEYS and isinstance(value, str):
                    used.add(value)
                elif key in LINK_LISTS and isinstance(value, list):
                    used.update(v for v in value if isinstance(v, str))
                else:
                    visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    for name in names:
        visit(data[name])
    return used


def ids(rows: Iterable[Dict[str, Any]]) -> List[str]:
    """List the ids of rows in order.

    Inputs:
        rows: dictionaries that each have an id.
    Returns:
        The ids.
    Calls:
        None.
    """
    return [row["id"] for row in rows]
