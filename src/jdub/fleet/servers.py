"""The name servers: the machines that answer for the zone of each cluster, and the check that there are some and not more than the limit."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub.fleet.facts import Facts


def name_servers(fleet: Dict[str, Any], cname: str) -> List[str]:
    """List the machines that answer for the zone of a cluster, each as its kind of machine.

    The ops host comes first when dns.answer-on has it, then one entry for each member of the control plane. They are called ns1, ns2 and so on, in this order.

    Inputs:
        fleet: fleet.yaml, as read.
        cname: the cluster.
    Returns:
        One word for each name server, ops or control-plane. Empty when the cluster has no machine of the kinds that dns.answer-on lists.
    Calls:
        None.
    """
    kinds = fleet["dns"]["answer-on"]
    found = ["ops"] if "ops" in kinds else []
    if "control-plane" in kinds:
        pools = (fleet.get("pools") or {}).get(cname) or {}
        found += ["control-plane"] * sum(pool["size"] for pool in pools.values() if pool["kind"] == "control-plane")
    return found


def dns_errors(facts: Facts) -> None:
    """Check that every cluster has name servers, and not too many, and note a cluster that has one.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        name_servers - List the machines that answer for the zone of a cluster, each as its kind of machine.
    """
    limit, kinds = facts.rules.limits["name-servers"], ", ".join(facts.fleet["dns"]["answer-on"])
    for cname in facts.fleet["clusters"]:
        count = len(name_servers(facts.fleet, cname))
        if count == 0:
            facts.out.errors.append(f"fleet.yaml: dns.answer-on is {kinds}, but {cname} lists no control-plane pool, so no machine answers for its zone: "
                                    f"list the pool under pools.{cname}, or add ops to dns.answer-on")
        elif count > limit:
            facts.out.errors.append(f"fleet.yaml: {cname} would have {count} name servers, and the limit is {limit} (limits.name-servers in iac/shipped/catalogue/rules.yaml)")
        elif count == 1:
            facts.out.notes.append(f"{cname}: one machine answers for its zone, so the names of {cname} go when it does; each control-plane node in dns.answer-on is one more name server")
