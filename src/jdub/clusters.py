"""jdub clusters: the clusters on this computer, one line each, for a person or as JSON for a program.

It reads the container runtime and JDUB's own records and asks no cluster anything, so it is quick and works while a cluster is down.
`jdub status --name NAME` asks one cluster how it is.
"""
from __future__ import annotations

from typing import Any, Dict, List

from jdub import JdubError, lifecycle, profile as profiles
from jdub.lifecycle import Context
from jdub.settings import Settings

NODE_ROLES = ("server", "agent")        # the machines that run Kubernetes; the others are helpers (registry, object store, DNS)


def made(cfg: Settings) -> List[str]:
    """List the clusters that JDUB keeps a record of on this computer: the ones made and not purged.

    Inputs:
        cfg: the settings.
    Returns:
        Their names, sorted.
    Calls:
        None.
    """
    return sorted(path.parent.name for path in cfg.state_dir().glob("*/" + lifecycle.RECORD))


def expected(cfg: Settings, name: str, profile: str, found: int) -> int:
    """Say how many Kubernetes nodes a cluster is meant to have.

    Inputs:
        cfg: the settings.
        name: the cluster's name.
        profile: the profile it was made as (empty when nothing is recorded).
        found: how many nodes it has now.
    Returns:
        The number its profile asks for; the number it has when its profile is not known.
    Calls:
        profiles.load
    """
    if profile:
        try:
            return profiles.load(cfg, profile, name).nodes
        except JdubError:
            return found
    return found


def collect(ctx: Context) -> List[Dict[str, Any]]:
    """List the clusters on this computer with the shape and the state the container runtime shows.

    Inputs:
        ctx: a context, for the settings, the runtime and the adapter.
    Returns:
        One dict for each cluster, by name: name, profile (empty when unknown), nodes (running), expected, state (running, partly running, stopped or
        removed, data kept) and current (true for the one a command with no --name works on). A cluster with no machines and no data is left out.
    Calls:
        lifecycle.build_context
        made - List the clusters that JDUB keeps a record of on this computer: the ones made and not purged.
        lifecycle.recorded
        expected - Say how many Kubernetes nodes a cluster is meant to have.
    """
    try:
        current = lifecycle.build_context(ctx.cfg, ctx.rt, "", "", lambda _line: None, ctx.sleep, ctx.clock, True).name
    except JdubError:       # a record that names a profile this version does not have: the list is still worth showing, with no mark
        current = ""
    rows: List[Dict[str, Any]] = []
    for name in sorted(set(ctx.nodes.clusters()) | set(made(ctx.cfg))):
        found = ctx.nodes.machines(name)
        if not found and not ctx.nodes.disks(name):
            continue
        profile = lifecycle.recorded(ctx.cfg, name)
        running = sum(1 for m in found if m.role in NODE_ROLES and m.state == "running")
        meant = expected(ctx.cfg, name, profile, sum(1 for m in found if m.role in NODE_ROLES))
        if not found:
            state = "removed, data kept"
        elif not any(m.state == "running" for m in found):
            state = "stopped"
        else:
            state = "running" if running == meant and all(m.state == "running" for m in found) else "partly running"
        rows.append({"name": name, "profile": profile, "nodes": running, "expected": meant, "state": state, "current": name == current})
    return rows


def render(rows: List[Dict[str, Any]]) -> str:
    """Write the clusters as a table for a person.

    Inputs:
        rows: what collect gave.
    Returns:
        The text, without a final newline. A * marks the cluster that a command with no --name works on.
    Calls:
        None.
    """
    if not rows:
        return "no clusters on this computer: 'jdub up' makes one"
    table = [("", "NAME", "PROFILE", "NODES", "STATE")] + [
        ("*" if r["current"] else "", r["name"], r["profile"] or "?", f"{r['nodes']}/{r['expected']}" if r["state"] != "removed, data kept" else "-", r["state"])
        for r in rows]
    widths = [max(len(line[i]) for line in table) for i in range(5)]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip() for line in table]
    lines.append("* is the cluster that a command works on when it is given no --name" if any(r["current"] for r in rows)
                 else "no cluster is marked: a command needs --name NAME to pick one")
    return "\n".join(lines)
