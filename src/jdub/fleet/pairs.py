"""The second stage: the two files describe the same clusters, the network is one private range, and every opening joins segments that exist and may be joined."""
from __future__ import annotations

import ipaddress
from typing import Any, Dict, List, Optional, Set, Tuple

from jdub.fleet.data import Rules
from jdub.fleet.network import environment_segments, expand


def pair_errors(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> Tuple[List[str], Optional[Any]]:
    """Check that clusters and segments match, profiles are kinds, and the network is a private range.

    Each cluster is its own segment, with the same name in both files, and exactly one cluster is of the manager kind.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, whose shape the schema has passed.
        seg: segments.yaml, whose shape the schema has passed.
    Returns:
        (the messages, the network's range, or None when it is not one).
    Calls:
        ipaddress.ip_network
    """
    found: List[str] = []
    clusters, segs = fleet["clusters"], seg["segments"]
    managers = [name for name, c in clusters.items() if c["profile"] == rules.manager]
    if len(managers) != 1:
        found.append(f"fleet.yaml: clusters: exactly one cluster must have the {rules.manager} profile, found {len(managers)}")
    for name, cluster in clusters.items():
        if cluster["profile"] not in fleet["profiles"]:
            found.append(f"fleet.yaml: cluster {name}: profile {cluster['profile']!r} is not defined under profiles")
        if cluster["profile"] not in rules.kinds:
            found.append(f"fleet.yaml: cluster {name}: profile {cluster['profile']!r} is not one of the five kinds ({', '.join(sorted(rules.kinds))})")
        if name not in segs:
            found.append(f"cluster {name} has no segment of the same name in segments.yaml: each cluster is its own network segment (decision 2)")
    found += [f"segment {name} has no cluster of the same name in fleet.yaml" for name in segs if name not in clusters]
    text = seg["network"]["range"]
    try:
        rng = ipaddress.ip_network(text)
    except ValueError as bad:
        return found + [f"segments.yaml: network.range {text!r} is not an address range ({bad})"], None
    if not rng.is_private:
        found.append(f"segments.yaml: network.range {rng} is not a private range: the fleet's own network uses addresses that the internet does not route")
    used = {fleet["profiles"][c["profile"]]["distribution"] for c in clusters.values() if c["profile"] in fleet["profiles"]}
    for name in sorted(used):
        for what, text in sorted(rules.distributions[name].items()):
            if rng.version == ipaddress.ip_network(text).version and rng.overlaps(ipaddress.ip_network(text)):
                found.append(f"segments.yaml: network.range {rng} overlaps the {what} range of {name} ({text}): the machines and the pods of a cluster cannot share addresses, "
                             "so use another private range")
    return found, rng


def opening_errors(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> Tuple[List[str], Set[tuple]]:
    """Check each opening: its id is its own, its ends are segments, and it does not join two environments.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, whose shape the schema has passed.
        seg: segments.yaml, whose shape the schema has passed.
    Returns:
        (the messages, the flows the openings allow as (opening, from, to)).
    Calls:
        environment_segments - List the segments whose cluster is an environment (dev, staging or prod).
        expand - Say which segments the `from` or `to` of an opening stands for; the word environments stands for every environment.
    """
    found: List[str] = []
    flows: Set[tuple] = set()
    segs, seen = seg["segments"], set()
    envs = environment_segments(rules, fleet, segs)
    for index, opening in enumerate(seg["openings"]):
        where = f"openings[{index}] ({opening['id']})"
        if opening["id"] in seen:
            found.append(f"segments.yaml: {where}: the id {opening['id']!r} is used twice")
        seen.add(opening["id"])
        if opening.get("to-host") in rules.reserved - {"ops"}:
            found.append(f"segments.yaml: {where}: to-host {opening['to-host']!r} is a name that every cluster's DNS keeps for itself: name the host the opening reaches, or ops for the ops host")
        sources, bad_from = expand(opening["from"], segs, envs)
        targets, bad_to = expand(opening["to"], segs, envs)
        found += [f"segments.yaml: {where}: {name!r} is not a segment (the segments are {', '.join(segs)}, or the word environments)" for name in bad_from + bad_to]
        if isinstance(opening["from"], str) and opening["from"] == opening["to"]:
            found.append(f"segments.yaml: {where}: an opening must join two different segments, and this one joins {opening['from']} to itself")
        for a in sources:
            for b in targets:
                if a != b and a in envs and b in envs:
                    found.append(f"segments.yaml: {where}: joins {a} and {b}, which are both environments: environments cannot reach each other (decision 2)")
                if a != b:
                    flows.add((opening["id"], a, b))
    return found, flows
