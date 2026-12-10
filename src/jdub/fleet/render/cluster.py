"""The cluster itself: what it is, and the variables for the node groups that make its machines."""
from __future__ import annotations

from typing import Any, Dict

from jdub.fleet.render import emit
from jdub.fleet.render.model import Context, Plan
from jdub.fleet.render.names import edge_address, zone_name
from jdub.fleet.servers import name_servers


def identity(ctx: Context, cname: str) -> Dict[str, Any]:
    """Collect what the files that install the programs need to know about a cluster that no program owns.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The facts: the fleet, the cluster and its kind, where it runs, its zone and the machines that answer for it, its front door, how long things live,
        what it brings itself, and the words that crypto.quantum gives to each tool.
    Calls:
        edge_address - Give the address of a cluster's front door when the files fix it.
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
        name_servers - List the machines that answer for the zone of a cluster, each as its kind of machine.
    """
    cluster, whole = ctx.fleet["clusters"][cname], ctx.fleet["fleet"]
    edge = dict((ctx.fleet.get("edge") or {}).get(cname) or {})
    door = {"source": edge.get("source", "none"), "reach": edge.get("reach", "private")}
    if edge_address(edge):
        door["address"] = edge_address(edge)
    quantum = ctx.fleet["crypto"]["quantum"]
    return {"fleet": whole["name"], "cluster": cname, "segment": cname, "profile": cluster["profile"],
            "distribution": ctx.fleet["profiles"][cluster["profile"]]["distribution"], "substrate": cluster["substrate"], "zone": zone_name(ctx, cname),
            "name-servers": {f"ns{number}": kind for number, kind in enumerate(name_servers(ctx.fleet, cname), 1)},
            "level": whole["level"], "airgap": whole["airgap"], "secrets": whole["secrets"], "front-door": door, "rotation": dict(ctx.fleet["rotation"]),
            "crypto": {"quantum": quantum, **ctx.rules.quantum[quantum]}, "byo": dict(cluster.get("byo") or {})}


def variables(ctx: Context, cname: str) -> Dict[str, Any]:
    """Collect the variables of the node groups of a cluster, for the module that makes the machines.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The variables, with underscores in their names: the image and its settings, how long a node lives, and each pool with its sizes.
    Calls:
        None.
    """
    nodes, cluster = ctx.fleet["nodes"], ctx.fleet["clusters"][cname]
    pools = {}
    for name, pool in ((ctx.fleet.get("pools") or {}).get(cname) or {}).items():
        item = {"kind": pool["kind"], "size": pool["size"], "min": pool.get("min", pool["size"]), "max": pool.get("max", pool["size"]),
                "autoscale": bool(pool.get("autoscale", False))}
        if "machine" in pool:
            item["machine"] = pool["machine"]
        pools[name] = item
    return {"cluster": cname, "profile": cluster["profile"], "distribution": ctx.fleet["profiles"][cluster["profile"]]["distribution"],
            "substrate": cluster["substrate"], "network_range": str(ctx.rng), "image": nodes["image"], "fips": nodes["fips"], "selinux": nodes["selinux"],
            "replace_after_days": ctx.fleet["rotation"]["nodes-days"], "ops_hosts": 1, "pools": pools}


def add(ctx: Context, plan: Plan) -> None:
    """Add the facts and the node-group variables of every cluster to the plan.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing.
    Calls:
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
        identity - Collect what the files that install the programs need to know about a cluster that no program owns.
        emit.dump_json - Write a value as JSON, indented two spaces, in the order it was built.
        variables - Collect the variables of the node groups of a cluster, for the module that makes the machines.
    """
    for cname in ctx.fleet["clusters"]:
        plan.add(f"clusters/{cname}/cluster.yaml", emit.dump(identity(ctx, cname), f"What {cname} is. Written by `jdub fleet render`: change fleet.yaml and render again, never this file."))
        plan.add(f"clusters/{cname}/nodes.tfvars.json", emit.dump_json(variables(ctx, cname)))
