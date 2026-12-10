"""What each cluster really runs: the state and the settings of every program, from the defaults, the kinds of cluster and the overrides of a fleet."""
from __future__ import annotations

from typing import Any, Dict, Tuple

from jdub.fleet.data import Rules

Row = Dict[str, Tuple[str, Dict[str, Any]]]


def effective(rules: Rules, fleet: Dict[str, Any]) -> Dict[str, Row]:
    """Work out, for each cluster, the state and settings of every program in the catalogue.

    A program takes its default in every cluster of a kind it is made for, and is disabled in the others; a cluster can override either. A program that
    fleet.yaml does not name takes the catalogue's default. A derived program is enabled by the edge of a cluster and by nothing else.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, read and shaped.
    Returns:
        Cluster to program to (state, settings); a disabled program has no settings.
    Calls:
        None.
    """
    out: Dict[str, Row] = {}
    edge, named = fleet.get("edge") or {}, fleet["modules"] or {}
    for cname, cluster in fleet["clusters"].items():
        row: Row = {}
        for name, module in rules.modules.items():
            if module.derived:
                row[name] = ("enabled" if (edge.get(cname) or {}).get("source") == name else "disabled", {})
                continue
            entry = named.get(name)
            settings = {} if entry is None else dict(entry.get("settings") or {})
            state = (module.default if entry is None else entry["default"]) if cluster["profile"] in module.scope else "disabled"
            override = ((entry or {}).get("clusters") or {}).get(cname)
            if isinstance(override, str):
                state = override
            elif isinstance(override, dict):
                state = override.get("state", state)
                settings.update(override.get("settings") or {})
            row[name] = (state, settings if state != "disabled" else {})
        out[cname] = row
    return out
