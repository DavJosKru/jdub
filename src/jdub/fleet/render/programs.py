"""The programs: one file for each program that runs in a cluster, with the settings it was given, for the files that install it to read."""
from __future__ import annotations

from jdub.fleet.render import emit
from jdub.fleet.render.model import Context, Plan


def add(ctx: Context, plan: Plan) -> None:
    """Add a file for every program that is enabled or paused in a cluster.

    A program that is disabled has no file. A secret in the settings stays the reference it is in fleet.yaml.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing.
    Calls:
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    for cname, row in ctx.eff.items():
        for name, (state, settings) in row.items():
            if state == "disabled":
                continue
            head = f"{name} in {cname}. Written by `jdub fleet render`: change fleet.yaml and render again, never this file."
            plan.add(f"clusters/{cname}/programs/{name}.yaml", emit.dump({"program": name, "cluster": cname, "state": state, "settings": settings}, head))
