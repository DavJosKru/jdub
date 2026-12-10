"""What the walls are: the flows that the openings of segments.yaml allow, the tunnels between ops hosts, and the pairs of segments with neither."""
from __future__ import annotations

import itertools
from typing import Any, Dict, List, Sequence, Tuple

from jdub.fleet.data import Rules


def environment_segments(rules: Rules, fleet: Dict[str, Any], segs: Sequence[str]) -> List[str]:
    """List the segments whose cluster is an environment (dev, staging or prod).

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml.
        segs: the segments.
    Returns:
        The segments, in their order.
    Calls:
        None.
    """
    return [name for name in segs if name in fleet["clusters"] and fleet["clusters"][name]["profile"] in rules.environments]


def expand(ref: Any, segs: Sequence[str], envs: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Say which segments the `from` or `to` of an opening stands for.

    The word environments stands for every environment among the segments.

    Inputs:
        ref: a name or a list of names.
        segs: the segments.
        envs: the environments among them.
    Returns:
        (the segments, the names that are none).
    Calls:
        None.
    """
    found, bad = [], []
    for name in [ref] if isinstance(ref, str) else list(ref):
        if name == "environments":
            found += [env for env in envs if env in segs]
        elif name in segs:
            found.append(name)
        else:
            bad.append(name)
    return found, bad


def network(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> Tuple[set, list, list]:
    """Work out what the renderer would write from segments.yaml.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml.
        seg: segments.yaml.
    Returns:
        (the allowed flows as (opening, from, to, host, port), the tunnels as pairs of segments, the pairs with neither a tunnel nor a flow).
    Calls:
        environment_segments - List the segments whose cluster is an environment (dev, staging or prod).
        expand - Say which segments the `from` or `to` of an opening stands for.
        itertools.combinations
    """
    segs = list(seg["segments"])
    envs = environment_segments(rules, fleet, segs)
    flows, tunnels = set(), set()
    for opening in seg["openings"]:
        sources, _ = expand(opening["from"], segs, envs)
        targets, _ = expand(opening["to"], segs, envs)
        for a in sources:
            for b in targets:
                if a != b:
                    flows.update((opening["id"], a, b, opening.get("to-host", "-"), port) for port in opening["ports"])
                    tunnels.add(frozenset((a, b)))
    order = lambda pair: sorted(segs.index(x) for x in pair)
    pairs = {frozenset(p) for p in itertools.combinations(segs, 2)}
    return flows, sorted(tunnels, key=order), sorted(pairs - tunnels, key=order)
