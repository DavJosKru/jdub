"""The first stage of the check: the files hold only the sections they should, say nothing a schema refuses, and name only programs the catalogue knows."""
from __future__ import annotations

import difflib
import ipaddress
import re
from typing import Any, Dict, List

from jdub import schema
from jdub.fleet import lints
from jdub.fleet.data import STATES, Rules

LABEL = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
OVERRIDE = {"type": "object", "additionalProperties": False, "properties": {"state": {"enum": list(STATES)}, "settings": {"type": "object"}}}


def located(name: str, found: List[str]) -> List[str]:
    """Write the messages of the schema check with the file in front and the path without its $.

    Inputs:
        name: the file.
        found: the messages of the schema check, which start with a path.
    Returns:
        The same messages as 'file: path: what is wrong'.
    Calls:
        None.
    """
    out = []
    for text in found:
        place, _, rest = text.partition(": ")
        out.append(f"{name}: {'(top)' if place == '$' else place[2:] if place.startswith('$.') else place}: {rest}")
    return out


def settings_errors(rules: Rules, module: str, settings: Any, path: str) -> List[str]:
    """Check the settings a fleet gives one program against the program's own schema.

    Inputs:
        rules: the rules and the catalogue.
        module: the program.
        settings: what fleet.yaml gives it.
        path: where that is in fleet.yaml.
    Returns:
        One message for each setting the program does not have or cannot take.
    Calls:
        located - Write the messages of the schema check with the file in front and the path without its $.
        schema.problems
    """
    piece = rules.modules[module].schema
    return located("fleet.yaml", list(schema.problems(settings, piece, piece, "$." + path)))


def override_errors(rules: Rules, module: str, cluster: str, override: Any, clusters: Dict[str, Any]) -> List[str]:
    """Check one cluster's line under a program: a state, or a state and settings.

    Inputs:
        rules: the rules and the catalogue.
        module: the program.
        cluster: the cluster the line is for.
        override: the line.
        clusters: the clusters of the fleet.
    Returns:
        One message for each problem.
    Calls:
        located - Write the messages of the schema check with the file in front and the path without its $.
        schema.problems
        settings_errors - Check the settings a fleet gives one program against the program's own schema.
    """
    path = f"modules.{module}.clusters.{cluster}"
    if cluster not in clusters:
        return [f"fleet.yaml: {path}: {cluster!r} is not a cluster of this fleet (the clusters are {', '.join(clusters)})"]
    if isinstance(override, str):
        return located("fleet.yaml", list(schema.problems(override, OVERRIDE["properties"]["state"], OVERRIDE, "$." + path)))
    found = located("fleet.yaml", list(schema.problems(override, OVERRIDE, OVERRIDE, "$." + path))) if isinstance(override, dict) else [
        f"fleet.yaml: {path}: {override!r} is neither a state nor a mapping with a state and settings"]
    return found + (settings_errors(rules, module, override.get("settings"), path + ".settings") if isinstance(override, dict) and override.get("settings") else [])


def module_errors(rules: Rules, fleet: Dict[str, Any]) -> List[str]:
    """Check each program a fleet names against the catalogue: its name, settings and cluster lines.

    A program the catalogue lacks needs a module folder that adds it, a wall (the firewall, the tunnels) is not a module, and a cluster named under a program must be a cluster of the fleet.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, whose shape the schema has passed.
    Returns:
        One message for each problem.
    Calls:
        difflib.get_close_matches
        settings_errors - Check the settings a fleet gives one program against the program's own schema.
        override_errors - Check one cluster's line under a program: a state, or a state and settings.
    """
    found: List[str] = []
    for name, entry in fleet["modules"].items():
        if name in rules.walls:
            found.append(f"fleet.yaml: modules.{name} is not a module: the firewall, the tunnels and the probe follow segments.yaml, and this file cannot switch them off")
        elif name not in rules.modules:
            near = difflib.get_close_matches(name, list(rules.modules), n=1)
            found.append(f"fleet.yaml: modules.{name} is not in the catalogue (iac/shipped/catalogue/catalogue.yaml)" + (f"; did you mean {near[0]!r}?" if near else "")
                         + ": a program the catalogue does not list needs a module folder that adds it")
        elif rules.modules[name].derived:
            found.append(f"fleet.yaml: modules.{name} is not switched here: a cluster whose edge source is {name} gets it, and no other cluster does")
        else:
            found += settings_errors(rules, name, entry.get("settings") or {}, f"modules.{name}.settings")
            for cluster, override in (entry.get("clusters") or {}).items():
                found += override_errors(rules, name, cluster, override, fleet["clusters"])
    return found


def name_errors(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> List[str]:
    """Check what the schema leaves to words: cluster names, substrates, the tool between segments, DNS.

    The schema knows these only as text; the rules and the clusters say which words are right.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, whose shape the schema has passed.
        seg: segments.yaml, whose shape the schema has passed.
    Returns:
        One message for each problem.
    Calls:
        LABEL.match
        ipaddress.ip_address
    """
    found = [f"fleet.yaml: {key} needs at least one entry" for key in ("clusters", "profiles") if not fleet[key]]
    found += [f"fleet.yaml: clusters.{name}: a cluster's name is lowercase letters, digits and dashes, starting with a letter, at most 31 characters" for name in fleet["clusters"] if not LABEL.match(name)]
    found += [f"fleet.yaml: clusters.{name}.substrate: {c['substrate']!r} is not one of {', '.join(rules.substrates)}" for name, c in fleet["clusters"].items() if c["substrate"] not in rules.substrates]
    if seg["encryption"] not in rules.encryption:
        found.append(f"segments.yaml: encryption: {seg['encryption']!r} is not one of {', '.join(rules.encryption)} (one tool for the job)")
    up = fleet["dns"]["upstream"]
    if isinstance(up, str) and up != "none":
        found.append(f"fleet.yaml: dns.upstream {up!r} is not an address: write none, or a list of the addresses of resolvers you run")
    for item in up if isinstance(up, list) else []:
        try:
            ipaddress.ip_address(item)
        except ValueError:
            found.append(f"fleet.yaml: dns.upstream {item!r} is not an address: write the address of a resolver you run, or none")
    return found + ([] if not isinstance(up, list) or up else ["fleet.yaml: dns.upstream is an empty list: write none, or the addresses of resolvers you run"])


def shape_errors(rules: Rules, fleet: Dict[str, Any], seg: Dict[str, Any]) -> List[str]:
    """Run the first stage on both files: old-YAML words, cloud services, schemas, catalogue and names.

    The checks that need the shape to be right run only when the schemas found nothing.

    Inputs:
        rules: the rules and the catalogue.
        fleet: fleet.yaml, as read.
        seg: segments.yaml, as read.
    Returns:
        One message for each problem; the checks that need the shape to be right run only when the schemas found nothing.
    Calls:
        lints.old_yaml
        lints.cloud
        located - Write the messages of the schema check with the file in front and the path without its $.
        schema.validate
        module_errors - Check each program a fleet names against the catalogue: its name, settings and cluster lines.
        name_errors - Check what the schema leaves to words: cluster names, substrates, the tool between segments, DNS.
    """
    found: List[str] = []
    for name, doc in (("fleet.yaml", fleet), ("segments.yaml", seg)):
        found += lints.old_yaml(name, doc) + lints.cloud(name, doc, rules)
    if isinstance(seg.get("segments"), dict):
        found.append(f"segments.yaml: segments is a mapping that gives {', '.join(seg['segments'])} an address range of its own: a segment has none, because every machine sits in one network "
                     "(network.range) and a machine belongs to a segment by its cluster, never by its address, subnet or route. List the names only")
    shaped = located("fleet.yaml", schema.validate(fleet, rules.schemas["fleet"])) + located("segments.yaml", schema.validate(seg, rules.schemas["segments"]))
    if shaped:
        return found + shaped
    return found + module_errors(rules, fleet) + name_errors(rules, fleet, seg)
