"""What every part of the renderer reads: the two files, what each cluster runs, the walls, and the plan that the parts add their files to."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from typing import Any, Dict, List, NamedTuple, Tuple

from jdub.fleet.data import Rules
from jdub.fleet.effective import Row, effective
from jdub.fleet.network import network


class Flow(NamedTuple):
    """What one opening lets through from one segment to another: the machines that answer and the ports."""

    opening: str
    src: str
    dst: str
    host: str
    ports: Tuple[int, ...]


@dataclass
class Plan:
    """The files a render writes, by path, and the warnings it has for the person who reads them."""

    files: Dict[str, str] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)

    def add(self, path: str, text: str) -> None:
        """Add a file to the plan.

        Inputs:
            path: where it goes, below the folder that is written, with slashes.
            text: what it holds.
        Returns:
            Nothing. A path used twice, or one that leaves the folder, is a mistake of JDUB and stops the run.
        Calls:
            ValueError
        """
        if path in self.files or path.startswith("/") or ".." in path.split("/") or "\\" in path:
            raise ValueError(f"the renderer adds the path {path!r} twice or outside its folder")
        self.files[path] = text


@dataclass(frozen=True)
class Context:
    """The two files as the check passed them, and what follows from them: what each cluster runs, the flows, the tunnels and the network."""

    rules: Rules
    fleet: Dict[str, Any]
    seg: Dict[str, Any]
    eff: Dict[str, Row]
    segs: Tuple[str, ...]
    flows: Tuple[Flow, ...]
    tunnels: Tuple[Tuple[str, str], ...]
    rng: Any


def context(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> Context:
    """Work out what the renderer needs from two files that passed the check.

    The flows are grouped by opening, the two ends and the machines that answer, and come in the order of the openings of segments.yaml.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
    Returns:
        The Context.
    Calls:
        network
        Flow - What one opening lets through from one segment to another: the machines that answer and the ports.
        Context - The two files as the check passed them, and what follows from them: what each cluster runs, the flows, the tunnels and the network.
        effective
        ipaddress.ip_network
    """
    raw, pairs, _ = network(rules, fleet, seg)
    segs = tuple(seg["segments"])
    order = {opening["id"]: index for index, opening in enumerate(seg["openings"])}
    grouped: Dict[Tuple[str, str, str, str], List[int]] = {}
    for opening, a, b, host, port in raw:
        grouped.setdefault((opening, a, b, host), []).append(port)
    keys = sorted(grouped, key=lambda key: (order[key[0]], segs.index(key[1]), segs.index(key[2])))
    flows = tuple(Flow(*key, tuple(sorted(grouped[key]))) for key in keys)
    tunnels = tuple(tuple(sorted(pair, key=segs.index)) for pair in pairs)
    return Context(rules=rules, fleet=fleet, seg=seg, eff=effective(rules, fleet), segs=segs, flows=flows, tunnels=tunnels,  # type: ignore[arg-type]
                   rng=ipaddress.ip_network(seg["network"]["range"]))
