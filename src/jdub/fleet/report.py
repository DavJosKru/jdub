"""What `jdub fleet check` tells a person: what it found, then each cluster as the files define it, what is exposed, and who may talk to whom."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub.fleet.data import Rules
from jdub.fleet.effective import Row, effective
from jdub.fleet.facts import Result
from jdub.fleet.network import environment_segments, expand, network
from jdub.fleet.servers import name_servers

QUANTUM_SAYS = {"hybrid": "a post-quantum key exchange beside the classical one wherever a tool has it; certificates and signatures stay classical",
                "classical": "the classical key exchange alone, so nothing is set against a future quantum computer"}


def clusters_lines(rules: Rules, fleet: Dict[str, Any], eff: Dict[str, Row]) -> List[str]:
    """Say for each cluster what it is and how many programs are enabled, paused and disabled in it.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml.
        eff: what each cluster runs.
    Returns:
        One line for each cluster.
    Calls:
        None.
    """
    out = []
    for cname, cluster in fleet["clusters"].items():
        states = [state for state, _ in eff[cname].values()]
        off = [name for name, (state, _) in eff[cname].items() if state == "disabled" and cluster["profile"] in rules.modules[name].scope]
        out.append(f"  {cname:<8} {cluster['profile']:<10} {cluster['substrate']:<9} enabled {states.count('enabled'):>2}, paused {states.count('paused')}, "
                   f"disabled {states.count('disabled'):>2}   disabled here: {', '.join(off) or 'none'}")
    return out


def exposure_lines(fleet: Dict[str, Any]) -> List[str]:
    """Say what the fleet exposes: each name, where it leads and who may reach it.

    Inputs:
        fleet: fleet.yaml.
    Returns:
        One line for each line of expose.
    Calls:
        None.
    """
    return [f"  {x['cluster']:<9} {x['name']:<9} {x['host']}.{x['cluster']}.{fleet['fleet']['domain']}  ->  {x['to']} via {x['via']}, for {x['who']}" for x in fleet.get("expose") or []]


def wall_lines(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> List[str]:
    """Say who may talk to whom: each opening, the flows, the tunnels and the pairs that stay apart.

    The word environments in an opening is shown as the clusters it stands for.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml.
        seg: segments.yaml.
    Returns:
        The lines.
    Calls:
        environment_segments - List the segments whose cluster is an environment (dev, staging or prod).
        expand - Say which segments the `from` or `to` of an opening stands for; the word environments stands for every environment.
        network - Work out what the renderer would write from segments.yaml.
    """
    segs = list(seg["segments"])
    envs = environment_segments(rules, fleet, segs)
    out = []
    for opening in seg["openings"]:
        sources, targets = expand(opening["from"], segs, envs)[0], expand(opening["to"], segs, envs)[0]
        mode = f"  ({opening['mode']})" if opening.get("mode") else ""
        out.append(f"  {opening['id']:<8} {', '.join(sources):<26} -> {', '.join(targets):<22} to {opening.get('to-host', 'any host'):<13} "
                   f"ports {', '.join(map(str, opening['ports']))}{mode}")
    flows, tunnels, apart = network(rules, fleet, seg)
    name = lambda pair: "-".join(sorted(pair, key=segs.index))
    out.append(f"  that is {len(flows)} allowed flows (opening, from, to, host, port); every other flow between segments is refused")
    out.append(f"  {len(tunnels)} tunnels between ops hosts, made with {rules.encryption[seg['encryption']]}: {', '.join(name(t) for t in tunnels) or 'none'}")
    out.append(f"  {len(apart)} pairs with no tunnel and no flow: {', '.join(name(t) for t in apart) or 'none'}")
    return out


def overview_lines(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> List[str]:
    """Say what the two files make of the fleet: network, level, rotation, clusters, names and walls.

    It assumes the files have passed every check.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, which has passed every check.
        seg: segments.yaml, which has passed every check.
    Returns:
        The lines.
    Calls:
        ipaddress.ip_network
        name_servers - List the machines that answer for the zone of a cluster, each as its kind of machine.
        QUANTUM_SAYS.get
        clusters_lines - Say for each cluster what it is and how many programs are enabled, paused and disabled in it.
        effective - Work out, for each cluster, the state and settings of every program in the catalogue.
        exposure_lines - Say what the fleet exposes: each name, where it leads and who may reach it.
        wall_lines - Say who may talk to whom: each opening, the flows, the tunnels and the pairs that stay apart.
    """
    import ipaddress
    rng, rot, nodes = ipaddress.ip_network(seg["network"]["range"]), fleet["rotation"], fleet["nodes"]
    need = sum(p.get("max", p["size"]) for group in (fleet.get("pools") or {}).values() for p in group.values()) + len(fleet["clusters"])
    doors = ", ".join(f"{c} {e.get('reach', 'private')}" for c, e in (fleet.get("edge") or {}).items())
    return [
        "",
        f"The network: one range, {rng}, which holds {rng.num_addresses - 2} machines; the pools at their largest sizes need {need}, with one ops host for each cluster.",
        "A machine belongs to a segment by its cluster, never by its address, subnet or route.",
        f"The fleet: level {fleet['fleet']['level']}, air-gapped {'yes' if fleet['fleet']['airgap'] else 'no'}; front doors: {doors}.",
        f"Rotation: nodes every {rot['nodes-days']} days at most, mesh certificates {rot['pod-certs-hours']} hours, service certificates {rot['service-certs-days']} days, "
        f"secrets {rot['secrets-days']} days, keys {rot['keys-days']} days; nodes are made from one {nodes['image']} image, FIPS {'on' if nodes['fips'] else 'off'}, SELinux {nodes['selinux']}.",
        f"Names: the zone of each cluster is answered by its name servers ({', '.join(f'{cname} {len(name_servers(fleet, cname))}' for cname in fleet['clusters'])}), and its names go only when all of them do.",
        f"Post-quantum: {fleet['crypto']['quantum']}, which is {QUANTUM_SAYS.get(fleet['crypto']['quantum'], 'not described here')} (decision 30).",
        "", "Each cluster, as the files define it:", *clusters_lines(rules, fleet, effective(rules, fleet)),
        "", f"What the fleet exposes (each name is <host>.<cluster>.{fleet['fleet']['domain']}, answered by the cluster's own DNS, as a name for its Ready workers):",
        *exposure_lines(fleet),
        "", "Who may talk to whom (segments.yaml; anything not listed is refused on every machine):", *wall_lines(rules, fleet, seg)]


def render(rules: Rules, fleet: Any, seg: Any, result: Result, lines: Dict[str, int]) -> List[str]:
    """Write the whole answer of `jdub fleet check`.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
        result: what the check found.
        lines: the number of lines of each file.
    Returns:
        The lines; what the files make of the fleet follows only when no error was found, because it assumes the files are whole.
    Calls:
        overview_lines - Say what the two files make of the fleet: network, level, rotation, clusters, names and walls.
    """
    out = [f"fleet.yaml {lines['fleet.yaml']} lines, segments.yaml {lines['segments.yaml']} lines (a file may have {rules.limits['file-lines']})",
           f"== {len(result.errors)} error(s), {len(result.notes)} note(s)"]
    out += [f"  ERROR {text}" for text in result.errors] + [f"  note  {text}" for text in result.notes]
    return out if result.errors else out + overview_lines(rules, fleet, seg)
