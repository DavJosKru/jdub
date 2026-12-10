"""The host firewall: the nftables rules of each kind of machine in each cluster, made from the openings of segments.yaml and from nothing else."""
from __future__ import annotations

import re
from typing import Dict, List

from jdub.fleet.render.model import Context, Plan

IKE_PORTS = "{ 500, 4500 }"
KEPT_ICMP = "destination-unreachable, time-exceeded, parameter-problem"
ROLE_WORDS = {"ops": "the ops host", "control-plane": "the control-plane nodes", "worker": "the worker nodes", "storage": "the storage nodes", "gpu": "the gpu nodes"}


def target_set(host: str, seg: str) -> str:
    """Name the set of machines in a segment that an opening's to-host means.

    Inputs:
        host: the to-host of the opening: a dash for every machine, ops for the ops host, or the name of a service, which the workers of the front door answer.
        seg: the segment.
    Returns:
        The name of the set.
    Calls:
        None.
    """
    return {"-": "members_", "ops": "ops_"}.get(host, "edge_") + seg


def reaches(host: str, role: str) -> bool:
    """Say whether a machine of a role is one of the machines that an opening's to-host means.

    Inputs:
        host: the to-host of the opening.
        role: the role of the machine: ops, control-plane, worker, storage or gpu.
    Returns:
        True when the machine answers on the ports of the opening.
    Calls:
        None.
    """
    if host == "-":
        return True
    return role == "ops" if host == "ops" else role == "worker"


def listed(ports: tuple) -> str:
    """Write one port, or several in braces.

    Inputs:
        ports: the port numbers, in order.
    Returns:
        The text that follows dport.
    Calls:
        None.
    """
    return str(ports[0]) if len(ports) == 1 else "{ " + ", ".join(str(port) for port in ports) + " }"


def partners(ctx: Context, seg: str) -> List[str]:
    """List the segments that a segment has a tunnel with, in the order of the tunnels.

    Inputs:
        ctx: the files and what follows from them.
        seg: the segment.
    Returns:
        The names.
    Calls:
        None.
    """
    return [b if a == seg else a for a, b in ctx.tunnels if seg in (a, b)]


def tunnel_name(ctx: Context, seg: str, other: str) -> str:
    """Name the tunnel between two segments the way its file is named.

    It is the two names in the order of segments.yaml.

    Inputs:
        ctx: the files and what follows from them.
        seg: one segment.
        other: the other.
    Returns:
        The name.
    Calls:
        None.
    """
    return "-".join(sorted((seg, other), key=ctx.segs.index))


def door_ports(ctx: Context, seg: str) -> tuple:
    """List the ports the front door of a cluster listens on.

    They are the listeners of the gateways it exposes something through.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster.
    Returns:
        The port numbers, ascending.
    Calls:
        None.
    """
    gateways = ctx.fleet.get("gateways") or {}
    names = {line["via"] for line in ctx.fleet.get("expose") or [] if line["cluster"] == seg}
    return tuple(sorted({listener["port"] for name in names for listener in gateways[name]["listeners"]}))


def input_rules(ctx: Context, seg: str, role: str) -> List[str]:
    """Write the rules for what arrives at a machine.

    The order is the meaning: what the machine started, then its own segment and its pods, then what an opening or a tunnel allows, then a refusal of every other
    segment, and only then the doors that anyone may use (the names on each name server, the front door on the workers), so that no door is open to another segment.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster the machine belongs to.
        role: ops, control-plane, worker, storage or gpu.
    Returns:
        The rules, in order.
    Calls:
        partners - List the segments that a segment has a tunnel with, in the order of the tunnels.
        tunnel_name - Name the tunnel between two segments the way its file is named.
        reaches - Say whether a machine of a role is one of the machines that an opening's to-host means.
        listed - Write one port, or several in braces.
        door_ports - List the ports the front door of a cluster listens on.
    """
    rules = ["ct state established,related accept", 'iifname "lo" accept', "udp sport 67 udp dport 68 accept"]
    if role != "ops":
        pods = ctx.rules.distributions[ctx.fleet["profiles"][ctx.fleet["clusters"][seg]["profile"]]["distribution"]]
        rules.append(f'ip saddr {{ {pods["pods"]}, {pods["services"]} }} accept comment "pods and services"')
    rules.append(f"ip saddr @members_{seg} accept")
    for other in partners(ctx, seg) if role == "ops" else []:
        for match in (f"udp dport {IKE_PORTS}", "meta l4proto esp"):
            rules.append(f'ip saddr @ops_{other} {match} accept comment "tunnel {tunnel_name(ctx, seg, other)}"')
    for flow in ctx.flows:
        if flow.dst == seg and reaches(flow.host, role):
            rules.append(f'ip saddr @members_{flow.src} tcp dport {listed(flow.ports)} accept comment "opening {flow.opening}"')
    rules += [f"ip saddr @members_{other} drop" for other in ctx.segs if other != seg]
    rules.append(f"icmp type {{ {KEPT_ICMP} }} accept")
    if role in ctx.fleet["dns"]["answer-on"]:
        rules += [f'{proto} dport 53 accept comment "names"' for proto in ("udp", "tcp")]
    if role == "worker" and door_ports(ctx, seg):
        rules.append(f'tcp dport {listed(door_ports(ctx, seg))} accept comment "front door"')
    return rules


def output_rules(ctx: Context, seg: str, role: str) -> List[str]:
    """Write the rules for what a machine sends.

    They are the openings and tunnels it may use, and a refusal of every other segment.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster the machine belongs to.
        role: ops, control-plane, worker, storage or gpu.
    Returns:
        The rules, in order.
    Calls:
        target_set - Name the set of machines in a segment that an opening's to-host means.
        listed - Write one port, or several in braces.
        partners - List the segments that a segment has a tunnel with, in the order of the tunnels.
        tunnel_name - Name the tunnel between two segments the way its file is named.
    """
    rules = ["ct state established,related accept"]
    for flow in ctx.flows:
        if flow.src == seg:
            rules.append(f'ip daddr @{target_set(flow.host, flow.dst)} tcp dport {listed(flow.ports)} accept comment "opening {flow.opening}"')
    for other in partners(ctx, seg) if role == "ops" else []:
        for match in (f"udp dport {IKE_PORTS}", "meta l4proto esp"):
            rules.append(f'ip daddr @ops_{other} {match} accept comment "tunnel {tunnel_name(ctx, seg, other)}"')
    return rules + [f"ip daddr @members_{other} drop" for other in ctx.segs if other != seg]


def forward_rules(ctx: Context, seg: str) -> List[str]:
    """Write the rules for what the ops host of a cluster passes on between its cluster and another.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster.
    Returns:
        The rules, in order.
    Calls:
        target_set - Name the set of machines in a segment that an opening's to-host means.
        listed - Write one port, or several in braces.
    """
    rules = ["ct state established,related accept"]
    for flow in ctx.flows:
        if seg in (flow.src, flow.dst):
            rules.append(f'ip saddr @members_{flow.src} ip daddr @{target_set(flow.host, flow.dst)} tcp dport {listed(flow.ports)} accept comment "opening {flow.opening}"')
    for other in ctx.segs:
        if other != seg:
            rules.append(f"ip saddr @members_{seg} ip daddr @members_{other} drop")
            rules.append(f"ip saddr @members_{other} ip daddr @members_{seg} drop")
    return rules


def firewall(ctx: Context, seg: str, role: str) -> str:
    """Write the nftables file of one kind of machine in one cluster.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster.
        role: ops, control-plane, worker, storage or gpu.
    Returns:
        The text of the file.
    Calls:
        input_rules - Write the rules for what arrives at a machine.
        output_rules - Write the rules for what a machine sends.
        forward_rules - Write the rules for what the ops host of a cluster passes on between its cluster and another.
        re.findall - lists every pattern match
    """
    chains = [("input", "drop", input_rules(ctx, seg, role)), ("output", "accept", output_rules(ctx, seg, role))]
    if role == "ops":
        chains.append(("forward", "accept", forward_rules(ctx, seg)))
    used = sorted({name for _, _, rules in chains for rule in rules for name in re.findall(r"@([a-z0-9_-]+)", rule)})
    out = [f"# Host firewall of {ROLE_WORDS[role]} of {seg}. Written by `jdub fleet render`: change segments.yaml and render again, never this file.",
           "# A machine belongs to a segment by its cluster, never by its address, so every set below starts empty and is filled from the inventory of machines,",
           "# one element for each machine, when a machine joins or leaves (the ops host does this: it is not built yet). An empty set matches nothing.",
           "#   members_<segment>  every machine of the segment, its ops host included",
           "#   ops_<segment>      the ops host of the segment",
           "#   edge_<segment>     the workers of the segment, which the front door runs on",
           "# Loading the file replaces the rules of the table jdub and keeps what its sets hold.",
           "table inet jdub", "flush table inet jdub", "table inet jdub {"]
    for name in used:
        out += [f"    set {name} {{", "        type ipv4_addr", "        flags interval", "    }"]
    for chain, policy, rules in chains:
        out += [f"    chain {chain} {{", f"        type filter hook {chain} priority filter; policy {policy};"]
        out += [f"        {rule}" for rule in rules] + ["    }"]
    return "\n".join(out + ["}"]) + "\n"


def roles(ctx: Context, seg: str) -> List[str]:
    """List the kinds of machine a cluster has: its ops host and the kinds of its pools.

    Inputs:
        ctx: the files and what follows from them.
        seg: the cluster.
    Returns:
        The roles, ops first and the rest in alphabetical order.
    Calls:
        None.
    """
    pools: Dict[str, dict] = (ctx.fleet.get("pools") or {}).get(seg) or {}
    return ["ops"] + sorted({pool["kind"] for pool in pools.values()})


def add(ctx: Context, plan: Plan) -> None:
    """Add the firewall of every kind of machine of every cluster to the plan.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing.
    Calls:
        roles - List the kinds of machine a cluster has: its ops host and the kinds of its pools.
        firewall - Write the nftables file of one kind of machine in one cluster.
    """
    for seg in ctx.fleet["clusters"]:
        for role in roles(ctx, seg):
            plan.add(f"clusters/{seg}/firewall/{role}.nft", firewall(ctx, seg, role))
