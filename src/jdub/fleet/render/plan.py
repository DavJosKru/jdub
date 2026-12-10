"""The whole render: every part adds its files to one plan, which is the same for the same two files."""
from __future__ import annotations

from typing import Any

from jdub import JdubError
from jdub.fleet.data import Rules
from jdub.fleet.render import cluster, doors, names, programs, tunnels, walls
from jdub.fleet.render.model import Plan, context


def build(rules: Rules, fleet: Any, seg: Any) -> Plan:
    """Work out every file that `jdub fleet render` writes, from two files that passed the check.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read and checked.
        seg: segments.yaml, as read and checked.
    Returns:
        The Plan: the files by path, and the warnings. A network of IPv6 addresses is an error, because the rules are written for IPv4.
    Calls:
        context - Work out what the renderer needs from two files that passed the check.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Plan - The files a render writes, by path, and the warnings it has for the person who reads them.
    """
    ctx = context(rules, fleet, seg)
    if ctx.rng.version != 4:
        raise JdubError(f"segments.yaml: network.range {ctx.rng} is an IPv6 range, and the renderer writes rules for IPv4 only: use an IPv4 range")
    plan = Plan()
    for part in (cluster, walls, tunnels, names, doors, programs):
        part.add(ctx, plan)
    plan.warnings += [f"overlay {item['name']} is not applied: overlays are not built yet (it patches {item['target']}: {item['reason']})" for item in fleet.get("overlays") or []]
    return plan
