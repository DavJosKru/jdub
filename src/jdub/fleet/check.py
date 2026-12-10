"""The whole check: the stages run in order, and a stage that finds the files broken stops the ones after it, which assume they are whole."""
from __future__ import annotations

from typing import Any, Dict, Optional

from jdub.fleet import door, lints, pairs, pools, posture, programs, quantum, servers, shape
from jdub.fleet.data import Rules
from jdub.fleet.effective import effective
from jdub.fleet.facts import Facts, Result


def check(rules: Rules, fleet: Any, seg: Any, lines: Optional[Dict[str, int]] = None) -> Result:
    """Check fleet.yaml and segments.yaml, each alone and then against each other.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
        lines: the number of lines of each file, by name (omitted: the size is not checked).
    Returns:
        The errors, which stop a render, and the notes, which are shown beside them.
    Calls:
        Result - What a check found: errors stop a render, and notes are shown beside them for the person who reviews the change.
        lints.size - Find the files that have outgrown the limit.
        lints.sections - Find the sections that are in the wrong file or that no file has.
        shape.shape_errors - Run the first stage on both files: the old-YAML words, the cloud services, the schemas, then the catalogue and the names.
        pairs.pair_errors - Check that each cluster is a segment of the same name, that its profile is a kind there is, and that the network is a private range.
        pairs.opening_errors - Check each opening: its id is its own, its ends are segments, and it does not join two environments.
        Facts - The two files, what each cluster runs, the flows the openings allow, and where the findings go.
        effective - Work out, for each cluster, the state and settings of every program in the catalogue.
    """
    out = Result(errors=lints.size(lines or {}, rules))
    schema_keys = {name: list(rules.schemas[name]["properties"]) for name in ("fleet", "segments")}
    out.errors += lints.sections("fleet.yaml", fleet, schema_keys["fleet"], "segments.yaml", schema_keys["segments"])
    out.errors += lints.sections("segments.yaml", seg, schema_keys["segments"], "fleet.yaml", schema_keys["fleet"])
    if out.errors:
        return out
    out.errors += shape.shape_errors(rules, fleet, seg)
    if out.errors:
        return out
    found, rng = pairs.pair_errors(rules, fleet, seg)
    out.errors += found
    if out.errors:
        return out
    found, flows = pairs.opening_errors(rules, fleet, seg)
    out.errors += found
    if out.errors:
        return out
    facts = Facts(rules=rules, fleet=fleet, seg=seg, eff=effective(rules, fleet), flows=flows, rng=rng, out=out)
    for rule in (programs.scope_errors, programs.typed_errors, programs.overlay_errors, programs.need_errors, door.gateway_errors, door.expose_errors, door.port_errors, door.level_errors, door.edge_errors,
                 pools.pools_errors, servers.dns_errors, posture.posture_errors, posture.offline_notes, quantum.quantum_notes):
        rule(facts)
    return out
