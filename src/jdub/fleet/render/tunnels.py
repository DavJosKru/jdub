"""The tunnels: for each pair of segments with a flow between them, what crosses it and with what tool, as a file the ops hosts will read."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub.fleet.render import emit
from jdub.fleet.render.model import Context, Plan


def carried(ctx: Context, a: str, b: str) -> List[Dict[str, Any]]:
    """List what a tunnel carries: the flows of the openings between its two segments, in either direction.

    Inputs:
        ctx: the files and what follows from them.
        a: one segment.
        b: the other.
    Returns:
        One row for each flow: the opening, the two ends, the machines that answer when it names them, the ports, the mode when it has one, and the reason.
    Calls:
        None.
    """
    openings = {opening["id"]: opening for opening in ctx.seg["openings"]}
    rows = []
    for flow in ctx.flows:
        if {flow.src, flow.dst} != {a, b}:
            continue
        row: Dict[str, Any] = {"opening": flow.opening, "from": flow.src, "to": flow.dst}
        if flow.host != "-":
            row["to-host"] = flow.host
        row["ports"] = list(flow.ports)
        if "mode" in openings[flow.opening]:
            row["mode"] = openings[flow.opening]["mode"]
        row["why"] = openings[flow.opening]["why"]
        rows.append(row)
    return rows


def add(ctx: Context, plan: Plan) -> None:
    """Add a file for each tunnel to the plan.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing.
    Calls:
        carried - List what a tunnel carries: the flows of the openings between its two segments, in either direction.
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    for a, b in ctx.tunnels:
        head = (f"Tunnel between {a} and {b}. Written by `jdub fleet render`: change segments.yaml and render again, never this file.\n"
                "It joins the ops hosts of the two segments. Only what is listed under carries may cross it, and the host firewalls refuse the rest.\n"
                "The ops hosts do not read this file yet: setting the tunnel up is not built.\n"
                "additional-key-exchange is the second key exchange that crypto.quantum asks for beside the classical one (RFC 9370), or none.")
        doc = {"pair": [a, b], "tool": ctx.rules.encryption[ctx.seg["encryption"]], "between": "the ops host of each segment",
               "additional-key-exchange": ctx.rules.quantum[ctx.fleet["crypto"]["quantum"]]["ike-additional-key-exchange"], "carries": carried(ctx, a, b)}
        plan.add(f"tunnels/{a}-{b}.yaml", emit.dump(doc, head))
