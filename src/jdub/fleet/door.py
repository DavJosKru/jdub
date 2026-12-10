"""The front door: what is exposed and through which gateway, how far the door reaches at the fleet's level, and where each cluster's door address comes from."""
from __future__ import annotations

import ipaddress
from typing import Any, Dict, List, Tuple

from jdub.fleet.facts import Facts


def expose_errors(facts: Facts) -> None:
    """Check each line of expose against the clusters, the gateways and the programs.

    Each line names a cluster, a gateway and a program that exist; the cluster has a door and an edge; and a host name is used once in a cluster.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    fleet, errors = facts.fleet, facts.out.errors
    gateways, seen = fleet.get("gateways") or {}, set()
    for index, line in enumerate(fleet.get("expose") or []):
        where = f"fleet.yaml: expose[{index}] ({line['cluster']}/{line['name']})"
        if line["cluster"] not in fleet["clusters"]:
            errors.append(f"{where}: cluster {line['cluster']!r} is not defined")
            continue
        if line["via"] not in gateways:
            errors.append(f"{where}: gateway {line['via']!r} is not defined under gateways")
        if line["to"] != "tenant-apps":
            if line["to"] not in facts.rules.modules:
                errors.append(f"{where}: {line['to']!r} is not a module")
            elif facts.eff[line["cluster"]][line["to"]][0] == "disabled":
                errors.append(f"{where}: {line['to']} is disabled in {line['cluster']}, so there is nothing to reach")
        if not facts.providers(line["cluster"], "gateway"):
            errors.append(f"{where}: {line['cluster']} has no front door: nothing in it provides a gateway (enable istio)")
        if line["cluster"] not in (fleet.get("edge") or {}):
            errors.append(f"{where}: {line['cluster']} has no edge entry, so its front door has no address to come from")
        if line["host"] in facts.rules.reserved:
            errors.append(f"{where}: host {line['host']!r} is a name that every cluster's DNS keeps for itself ({', '.join(sorted(facts.rules.reserved))}): choose another")
        if (line["cluster"], line["host"]) in seen:
            errors.append(f"{where}: host {line['host']!r} is used twice in {line['cluster']}")
        seen.add((line["cluster"], line["host"]))


def gateway_errors(facts: Facts) -> None:
    """Check that each gateway has one listener for each port.

    A listener is made for each name that is exposed through the gateway, and is named after the name and the port, so two on one port would be two of the same name.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    for name, gateway in (facts.fleet.get("gateways") or {}).items():
        ports = [listener["port"] for listener in gateway["listeners"]]
        for port in sorted({port for port in ports if ports.count(port) > 1}):
            facts.out.errors.append(f"fleet.yaml: gateways.{name}: port {port} has more than one listener: a gateway has one listener for each port")


def port_errors(facts: Facts) -> None:
    """Check that the names of one cluster can share the ports they are given.

    Names share a port only when the name that is asked for tells them apart, so several HTTPS names or several TLS names can; a TCP name has the port to itself, and a port is
    not both HTTP and HTTPS.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    gateways = facts.fleet.get("gateways") or {}
    used: Dict[Tuple[str, int], List[Tuple[str, str]]] = {}
    for line in facts.fleet.get("expose") or []:
        for spec in (gateways.get(line["via"]) or {}).get("listeners", []):
            used.setdefault((line["cluster"], spec["port"]), []).append((line["host"], spec["protocol"]))
    for (cname, port), users in sorted(used.items()):
        protocols = {protocol for _, protocol in users}
        if "TCP" in protocols and len(users) > 1:
            facts.out.errors.append(f"fleet.yaml: expose: in {cname} the names {', '.join(sorted(host for host, _ in users))} all ask for port {port}, "
                                    "and a TCP listener has no name to tell them apart: give each its own port")
        elif "HTTP" in protocols and protocols & {"HTTPS", "TLS"}:
            facts.out.errors.append(f"fleet.yaml: expose: in {cname} port {port} is asked for as HTTP and as {'HTTPS' if 'HTTPS' in protocols else 'TLS'}: a port serves one of them")


def level_errors(facts: Facts) -> None:
    """Check what the level and the air gap allow a front door to be.

    Il6 is a closed network, so it must be air-gapped; a public door is for il2, on a fleet that is not air-gapped.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    level, air = facts.fleet["fleet"]["level"], facts.fleet["fleet"]["airgap"]
    if level == "il6" and not air:
        facts.out.errors.append("fleet.yaml: fleet.airgap is false at level il6: an il6 site is a closed network, so airgap must be true")
    for cname, edge in (facts.fleet.get("edge") or {}).items():
        if cname not in facts.fleet["clusters"] or edge.get("reach", "private") != "public":
            continue
        if level != "il2":
            facts.out.errors.append(f"fleet.yaml: edge.{cname}: a public front door is allowed at il2 only: at {level} the fleet is reached over the customer's own link "
                                    "(NIPRNet for il4 and il5, SIPRNet for il6), so keep reach: private")
        if air:
            facts.out.errors.append(f"fleet.yaml: edge.{cname}: a public front door is reached from the internet, and the fleet is air-gapped (fleet.airgap: true)")
        if level == "il2" and not air:
            facts.out.notes.append(f"{cname}: its front door is public: the provider's adapter gives the edge workers, and only them, an address the internet can reach, "
                                   "and the network one internet gateway and a route to it; no other machine gets either")


def inside(facts: Facts, cname: str, label: str, value: str, taken: List[Tuple[str, Any]]) -> None:
    """Check that an address or a pool is inside the network and overlaps no other cluster's pool.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
        cname: the cluster.
        label: pool or address.
        value: what the file says.
        taken: the pools given so far, as (cluster, network); this one is added.
    Returns:
        Nothing.
    Calls:
        ipaddress.ip_network
    """
    try:
        x = ipaddress.ip_network(value, strict=False)
    except ValueError:
        facts.out.errors.append(f"fleet.yaml: edge.{cname}.{label} {value!r} is not an address")
        return
    if x.version != facts.rng.version or not x.subnet_of(facts.rng):
        facts.out.errors.append(f"fleet.yaml: edge.{cname}.{label} {value} is outside the network range ({facts.rng})")
        return
    for other, pool in taken:
        if x.overlaps(pool):
            facts.out.errors.append(f"fleet.yaml: edge.{cname}.{label} {value} overlaps the pool of {other} ({pool}): two clusters cannot hand out the same address")
    taken.append((cname, x))


def edge_errors(facts: Facts) -> None:
    """Check each cluster's edge: where its front-door address comes from.

    A floating address needs a network that allows one and a pool of its own; a bring-your-own edge needs an address; a DNS edge needs neither.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        inside - Check that an address or a pool is inside the network and overlaps no other cluster's pool.
    """
    errors, taken = facts.out.errors, []
    for cname, edge in (facts.fleet.get("edge") or {}).items():
        if cname not in facts.fleet["clusters"]:
            errors.append(f"fleet.yaml: edge.{cname}: cluster is not defined")
            continue
        substrate, source = facts.fleet["clusters"][cname]["substrate"], edge["source"]
        if source == "metallb":
            if not facts.rules.substrates[substrate]:
                errors.append(f"fleet.yaml: edge.{cname}: source metallb needs a network where a program can announce an address, and {cname} runs on {substrate}, "
                              "which cannot announce one: use dns or byo")
            if "pool" not in edge:
                errors.append(f"fleet.yaml: edge.{cname}: source metallb needs a pool, the range it may hand out, inside the segment of {cname}")
            else:
                inside(facts, cname, "pool", edge["pool"], taken)
            if "address" in edge:
                errors.append(f"fleet.yaml: edge.{cname}: source metallb takes a pool, not an address")
        elif source == "byo":
            if "address" not in edge:
                errors.append(f"fleet.yaml: edge.{cname}: source byo needs an address, the one your own load balancer or router gives, inside the segment of {cname}")
            else:
                inside(facts, cname, "address", edge["address"], taken)
            if "pool" in edge:
                errors.append(f"fleet.yaml: edge.{cname}: source byo takes an address, not a pool")
        elif "pool" in edge or "address" in edge:
            errors.append(f"fleet.yaml: edge.{cname}: source dns takes neither a pool nor an address: the name lists the Ready workers")
