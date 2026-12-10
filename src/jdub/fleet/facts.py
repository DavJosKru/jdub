"""What the checks pass between them: the findings, and the facts the later rules need once the two files are known to be whole."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Set

from jdub.fleet.data import Rules
from jdub.fleet.effective import Row


@dataclass
class Result:
    """What a check found: errors stop a render, and notes are shown beside them for the person who reviews the change."""

    errors: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


@dataclass
class Facts:
    """The two files, what each cluster runs, the flows the openings allow, and where the findings go."""

    rules: Rules
    fleet: Dict[str, Any]
    seg: Dict[str, Any]
    eff: Dict[str, Row]
    flows: Set[tuple]
    rng: Any
    out: Result

    def providers(self, cname: str, cap: str) -> List[str]:
        """List what gives a cluster a capability: an enabled program, a line under byo, or the edge.

        Inputs:
            cname: the cluster.
            cap: the capability.
        Returns:
            The names, a program as itself and the others as 'byo:' or 'edge:' and what they name.
        Calls:
            self.rules.modules.items - Give one setting as a list of items separated by commas, each trimmed.
            self.fleet.get - Give one setting as text.
        """
        found = []
        for name, module in self.rules.modules.items():
            state, settings = self.eff[cname][name]
            if state == "disabled" or cap not in module.provides:
                continue
            when = module.when.get(cap)
            if when and settings.get(when[0]) not in when[1]:
                continue
            found.append(name)
        byo = self.fleet["clusters"][cname].get("byo") or {}
        if cap in byo:
            found.append("byo:" + byo[cap])
        if cap == "edge-address" and cname in (self.fleet.get("edge") or {}):
            found.append("edge:" + self.fleet["edge"][cname]["source"])
        return found
