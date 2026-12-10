"""The names: the zone of each cluster and the CoreDNS file that serves the zones a cluster needs, from JDUB's own DNS and nothing else."""
from __future__ import annotations

import ipaddress
from typing import Any, Dict, List, Optional

from jdub.fleet.render.model import Context, Plan
from jdub.fleet.servers import name_servers


def zone_name(ctx: Context, cname: str) -> str:
    """Name the zone of a cluster: its name under the domain of the fleet.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The name, without the dot at the end.
    Calls:
        None.
    """
    return f"{cname}.{ctx.fleet['fleet']['domain']}"


def edge_address(edge: Optional[Dict[str, Any]]) -> Optional[str]:
    """Give the address of a cluster's front door when the files fix it.

    It is the first address of a pool, or the address that is given.

    Inputs:
        edge: the cluster's line under edge, or None.
    Returns:
        The address, or None for a dns edge, whose address is the list of Ready workers and changes.
    Calls:
        ipaddress.ip_network
        ipaddress.ip_interface
    """
    if not edge or edge["source"] == "dns":
        return None
    if edge["source"] == "metallb":
        return str(next(ipaddress.ip_network(edge["pool"], strict=False).hosts()))
    return str(ipaddress.ip_interface(edge["address"]).ip)


def hosts(ctx: Context, cname: str) -> List[str]:
    """List the names a zone answers besides the ones it keeps for itself.

    They are the hosts that are exposed in the cluster and the machines an opening names in it.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The names, in alphabetical order.
    Calls:
        None.
    """
    names = {line["host"] for line in ctx.fleet.get("expose") or [] if line["cluster"] == cname}
    names |= {flow.host for flow in ctx.flows if flow.dst == cname and flow.host not in ("-", "ops")}
    return sorted(names)


def who(servers: List[str]) -> str:
    """Say in words which machine each name server is.

    Inputs:
        servers: the kinds of machine that answer, in the order of their names (ns1 first).
    Returns:
        The text, such as 'ns1 is the ops host, and ns2 to ns4 are control-plane nodes'.
    Calls:
        dict.fromkeys
    """
    parts = []
    for kind in dict.fromkeys(servers):
        numbers = [number for number, found in enumerate(servers, 1) if found == kind]
        what = "the ops host" if kind == "ops" else "a control-plane node" if len(numbers) == 1 else "control-plane nodes"
        parts.append(f"ns{numbers[0]} is {what}" if len(numbers) == 1 else f"ns{numbers[0]} to ns{numbers[-1]} are {what}")
    return ", and ".join(parts)


def zone(ctx: Context, cname: str) -> str:
    """Write the zone of a cluster as a template that each name server fills in.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text.
    Calls:
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
        edge_address - Give the address of a cluster's front door when the files fix it.
        name_servers - List the machines that answer for the zone of a cluster, each as its kind of machine.
        who - Say in words which machine each name server is.
        hosts - List the names a zone answers besides the ones it keeps for itself.
    """
    ttl, origin = ctx.fleet["dns"]["ttl"], zone_name(ctx, cname) + "."
    fixed = edge_address((ctx.fleet.get("edge") or {}).get(cname))
    servers = name_servers(ctx.fleet, cname)
    numbers = range(1, len(servers) + 1)
    out = [f"; The zone of {cname}. Written by `jdub fleet render`: change fleet.yaml and render again, never this file.",
           "; Every name server of the cluster fills in the words below from the inventory of machines, each by itself, so that any one of them can answer alone",
           "; (none does yet: they are not built). Each word is written as its name in braces after a dollar sign:",
           "; SERIAL counts up each time the list changes, OPS_ADDRESS is the address of the ops host, and EDGE_RECORDS is one line 'edge IN A <address>' for each Ready worker.",
           f"; NS1_ADDRESS and the words like it are the addresses of the name servers: {who(servers)}, in the order of the inventory.",
           "; The resolvers of the site, or the delegation to this zone, list those addresses, so each keeps its address when its machine is replaced (not built yet).",
           f"$ORIGIN {origin}", f"$TTL {ttl}",
           f"@ IN SOA ns1.{origin} hostmaster.{origin} ( ${{SERIAL}} 3600 600 86400 {ttl} )"]
    out += [f"@ IN NS ns{number}.{origin}" for number in numbers] + [f"ns{number} IN A ${{NS{number}_ADDRESS}}" for number in numbers]
    out += ["ops IN A ${OPS_ADDRESS}", f"edge IN A {fixed}" if fixed else "${EDGE_RECORDS}"]
    return "\n".join(out + [f"{host} IN CNAME edge" for host in hosts(ctx, cname)]) + "\n"


def served(ctx: Context, cname: str) -> List[str]:
    """List the zones the DNS of a cluster serves.

    They are its own, and those of the clusters it may start a flow to.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The clusters, its own first and then the others in the order of segments.yaml.
    Calls:
        None.
    """
    targets = {flow.dst for flow in ctx.flows if flow.src == cname}
    return [cname] + [other for other in ctx.segs if other in targets]


def corefile(ctx: Context, cname: str) -> str:
    """Write the CoreDNS file of a cluster.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text.
    Calls:
        who - Say in words which machine each name server is.
        name_servers - List the machines that answer for the zone of a cluster, each as its kind of machine.
        served - List the zones the DNS of a cluster serves.
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
    """
    ttl, upstream = ctx.fleet["dns"]["ttl"], ctx.fleet["dns"]["upstream"]
    out = [f"# CoreDNS of {cname}, on each of its name servers: {who(name_servers(ctx.fleet, cname))}. Written by `jdub fleet render`: change fleet.yaml and render again, never this file.",
           "# Each serves the zone of the cluster and the zones of the clusters it may start a flow to, from the files that it makes from the templates,",
           "# and shuffles the order of the addresses it gives, so that clients that take the first one spread over the Ready workers."]
    for other in served(ctx, cname):
        name = zone_name(ctx, other)
        out += [f"{name} {{", f"    file /etc/coredns/{name}.zone {{", f"        reload {ttl}s", "    }", "    loadbalance", "    errors", "}"]
    if isinstance(upstream, list):
        out += [". {", f"    forward . {' '.join(upstream)}", "    errors", "}"]
    else:
        out.append("# dns.upstream is none: a name outside these zones is refused.")
    return "\n".join(out) + "\n"


def add(ctx: Context, plan: Plan) -> None:
    """Add the CoreDNS file and the zone templates of every cluster to the plan.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing.
    Calls:
        corefile - Write the CoreDNS file of a cluster.
        served - List the zones the DNS of a cluster serves.
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
        zone - Write the zone of a cluster as a template that each name server fills in.
    """
    for cname in ctx.fleet["clusters"]:
        plan.add(f"clusters/{cname}/dns/Corefile", corefile(ctx, cname))
        for other in served(ctx, cname):
            plan.add(f"clusters/{cname}/dns/{zone_name(ctx, other)}.zone.tmpl", zone(ctx, other))
