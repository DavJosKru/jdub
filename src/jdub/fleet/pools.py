"""The node groups: what a pool may be, whether it may scale, and whether the network has room for the machines at their largest."""
from __future__ import annotations

from typing import Any, Dict

from jdub.fleet.facts import Facts

FIXED = ("control-plane", "storage")      # pools that never scale: etcd needs a majority, and storage keeps its data on its disks
CONTROL_PLANE_SIZES = (1, 3, 5)


def pool_errors(facts: Facts, cname: str, pname: str, pool: Dict[str, Any]) -> None:
    """Check one pool: its limits, whether it may scale, and what scaling or a gpu needs.

    A fixed pool does not scale, a control plane has 1, 3 or 5 members, and a pool that scales needs the autoscaler and a node scaler.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
        cname: the cluster.
        pname: the pool.
        pool: what fleet.yaml says of it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    errors, where = facts.out.errors, f"fleet.yaml: pools.{cname}.{pname}"
    low, high, size = pool.get("min", pool["size"]), pool.get("max", pool["size"]), pool["size"]
    if not low <= size <= high:
        errors.append(f"{where}: size {size} is outside min {low} and max {high}")
    if pool["kind"] in FIXED and (pool.get("autoscale") or low != high):
        errors.append(f"{where}: a {pool['kind']} pool is fixed: it cannot autoscale or have a min and max apart")
    if pool["kind"] == "control-plane" and size not in CONTROL_PLANE_SIZES:
        errors.append(f"{where}: a control plane has 1, 3 or 5 members, not {size} (etcd needs a majority)")
    if pool.get("autoscale"):
        if facts.eff[cname]["cluster-autoscaler"][0] != "enabled":
            errors.append(f"{where}: autoscale is true, but cluster-autoscaler is not enabled in {cname}")
        if not facts.providers(cname, "node-scaler"):
            errors.append(f"{where}: autoscale is true, but nothing in {cname} provides node-scaler (node-group-provider on the ops host)")
        if low == high:
            facts.out.notes.append(f"{where}: autoscale is true but min equals max, so it cannot scale")
    if pool["kind"] == "gpu" and not facts.providers(cname, "gpu"):
        errors.append(f"{where}: a gpu pool needs the gpu module enabled in {cname}")


def pools_errors(facts: Facts) -> None:
    """Check every pool of every cluster, and that the network has room for the machines.

    Each cluster needs a control-plane pool, and the pools at their largest sizes, with one ops host for each cluster, must fit in the range.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        pool_errors - Check one pool: its limits, whether it may scale, and what scaling or a gpu needs.
    """
    clusters, pools = facts.fleet["clusters"], facts.fleet.get("pools") or {}
    for cname, group in pools.items():
        if cname not in clusters:
            facts.out.errors.append(f"fleet.yaml: pools.{cname}: cluster is not defined")
            continue
        if "control-plane" not in [pool["kind"] for pool in group.values()]:
            facts.out.errors.append(f"fleet.yaml: pools.{cname}: a cluster needs a control-plane pool")
        for pname, pool in group.items():
            pool_errors(facts, cname, pname, pool)
    facts.out.notes += [f"{cname}: no pools are listed, so its nodes are not managed by these files" for cname in clusters if cname not in pools]
    need = sum(pool.get("max", pool["size"]) for group in pools.values() for pool in group.values()) + len(clusters)
    room = facts.rng.num_addresses - 2
    if need > room:
        facts.out.errors.append(f"segments.yaml: network.range {facts.rng} holds {room} machines, and the pools at their largest sizes need {need} (with one ops host for each cluster)")
