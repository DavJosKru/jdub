"""jdub status: how the cluster is right now, as a few lines for a person or as JSON for a program."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from jdub import MILESTONE, VERSION, JdubError, cluster, seed
from jdub.lifecycle import Context

SERVICE_ROLES = ("registry", "object-store", "dns")


def collect(ctx: Context) -> Dict[str, Any]:
    """Ask the runtime and the cluster how things are, and put the answers in one dict.

    Inputs:
        ctx: the context.
    Returns:
        cluster, profile, shape, logical, substrate, runtime, state (absent, stopped, running, degraded or unknown), ready, serving,
        nodes, services, kubeconfig, seed, version, milestone and others (the other clusters on this computer, listed when this one is absent).
        It never raises: a runtime that does not answer is reported as state unknown.
    Calls:
        seed.status
        cluster.view
        cluster.node_names
        _wanted - List the ops services the profile asks for, by role.
    """
    p = ctx.profile
    data: Dict[str, Any] = {
        "cluster": p.name, "profile": p.variant, "shape": p.label, "logical": p.substrate == "container", "substrate": p.substrate,
        "runtime": None, "state": "unknown", "ready": 0, "serving": False, "nodes": {}, "services": {}, "kubeconfig": "",
        "seed": {}, "version": VERSION, "milestone": MILESTONE, "problem": "", "others": []}
    try:
        info = ctx.rt.info()
    except JdubError as bad:
        data["problem"] = str(bad)
        return data
    data["runtime"] = f"{info['engine']} {info['version']}"
    have = seed.status(ctx.cfg, ctx.rt, ctx.lock)
    data["seed"] = {"ready": have["ready"], "missing": [key for key, there in have["images"].items() if not there] + ([] if have["airgap"] else ["k3s-airgap"])}
    path = ctx.kubeconfig_path()
    data["kubeconfig"] = str(path) if path.is_file() else ""
    found = ctx.nodes.machines(p.name)
    servers = [m for m in found if m.role == "server"]
    running = [m for m in found if m.state == "running"]
    view = cluster.view(ctx.nodes, p.name) if running else {"serving": False, "nodes": {}, "ready": 0}
    states = {m.name: ("stopped" if m.state != "running" else view["nodes"].get(m.name, "NotReady")) for m in servers}
    data["nodes"] = {name: states.get(name, "missing") for name in cluster.node_names(p.name, p.nodes)}
    kept = {m.role: m.state for m in found if m.role in SERVICE_ROLES}
    data["services"] = {role: kept[role] for role in SERVICE_ROLES if role in kept}
    data["ready"], data["serving"] = view["ready"], view["serving"]
    missing = [role for role in ("registry", "object-store", "dns") if role in _wanted(ctx) and data["services"].get(role) != "running"]
    if not found:
        data["state"] = "absent"
        data["others"] = [name for name in ctx.nodes.clusters() if name != p.name]
    elif not running:
        data["state"] = "stopped"
    elif data["serving"] and data["ready"] == p.nodes and len(servers) == p.nodes and not missing:
        data["state"] = "running"
    else:
        data["state"] = "degraded"
    return data


def _wanted(ctx: Context) -> List[str]:
    """List the ops services the profile asks for, by role.

    Inputs:
        ctx: the context.
    Returns:
        registry, object-store and dns, as far as the profile names them.
    Calls:
        None.
    """
    return [{"registry": "registry", "garage": "object-store", "dns": "dns"}[s] for s in ctx.profile.services]


def render(data: Dict[str, Any]) -> str:
    """Write the dict collect made as lines for a person.

    Inputs:
        data: what collect gave.
    Returns:
        The text, without a final newline.
    Calls:
        None.
    """
    lines = [f"cluster {data['cluster']}: {data['profile']}, {data['shape']}"]
    if data["problem"]:
        return "\n".join(lines + [f"state: unknown. {data['problem']}"])
    ready = f"{data['ready']} node(s) ready, API {'answering' if data['serving'] else 'not answering'}" if data["state"] in ("running", "degraded") else ""
    lines.append(f"state: {data['state']}" + (f" ({ready})" if ready else ""))
    lines.append(f"runtime: {data['runtime']}")
    if data["nodes"]:
        lines.append("nodes: " + ", ".join(f"{name} {state}" for name, state in data["nodes"].items()))
    if data["services"]:
        lines.append("ops host: " + ", ".join(f"{role} {state}" for role, state in data["services"].items()))
    if data["others"]:
        lines.append("clusters here: " + ", ".join(data["others"]) + " (add --name NAME to pick one)")
    lines.append(f"kubeconfig: {data['kubeconfig'] or 'none (jdub kubectl works without it)'}")
    lines.append("seed: complete" if data["seed"]["ready"] else
                 "seed: missing " + ", ".join(data["seed"]["missing"]) + " ('jdub seed build' with internet, or 'jdub seed load FOLDER' without)")
    lines.append(f"jdub {data['version']} (milestone {data['milestone']})")
    return "\n".join(lines)


def to_json(data: Dict[str, Any]) -> str:
    """Write the dict collect made as JSON.

    Inputs:
        data: what collect gave.
    Returns:
        The text, indented, without a final newline.
    Calls:
        json.dumps - writes JSON text
    """
    return json.dumps(data, indent=2)
