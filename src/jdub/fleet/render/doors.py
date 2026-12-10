"""The front door: the Gateway of each cluster that exposes something, its certificates, the pool of a floating address, and the rule for new namespaces."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub.fleet.render import emit
from jdub.fleet.render.model import Context, Plan
from jdub.fleet.render.names import edge_address, zone_name

GATEWAY = "front-door"
NAMESPACE = "istio-ingress"
ISSUER = "jdub-ca"
LABEL = "jdub.io/network"
MARK = "Written by `jdub fleet render`: change fleet.yaml and render again, never this file."


def listener_name(host: str, port: int) -> str:
    """Name the listener of a gateway that serves a host on a port.

    Inputs:
        host: the host, as the first label of the name.
        port: the port.
    Returns:
        The name, which the routes use to say which listener they are on.
    Calls:
        None.
    """
    return f"{host}-{port}"


def listeners(ctx: Context, cname: str) -> List[Dict[str, Any]]:
    """Write the listeners of a cluster's Gateway, one for each port of each page it exposes.

    A name that ends in HTTPS is ended at the gateway with a certificate; a TLS name is passed through, so that the program behind it sees the person's card.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The listeners, in the order of expose.
    Calls:
        listener_name - Name the listener of a gateway that serves a host on a port.
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
    """
    out = []
    for line in ctx.fleet.get("expose") or []:
        if line["cluster"] != cname:
            continue
        for spec in ctx.fleet["gateways"][line["via"]]["listeners"]:
            item: Dict[str, Any] = {"name": listener_name(line["host"], spec["port"]), "port": spec["port"], "protocol": spec["protocol"]}
            if spec["protocol"] != "TCP":
                item["hostname"] = f"{line['host']}.{zone_name(ctx, cname)}"
            if spec["protocol"] == "HTTPS":
                item["tls"] = {"mode": "Terminate", "certificateRefs": [{"kind": "Secret", "name": f"{line['host']}-tls"}]}
            elif spec["protocol"] == "TLS":
                item["tls"] = {"mode": "Passthrough"}
            item["allowedRoutes"] = {"namespaces": {"from": "All"}}
            out.append(item)
    return out


def gateway(ctx: Context, cname: str) -> str:
    """Write the Gateway of a cluster.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text.
    Calls:
        edge_address - Give the address of a cluster's front door when the files fix it: the first of a pool, or the address that is given.
        listeners - Write the listeners of a cluster's Gateway, one for each port of each page it exposes.
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    edge = (ctx.fleet.get("edge") or {})[cname]
    spec: Dict[str, Any] = {"gatewayClassName": "istio"}
    fixed = edge_address(edge)
    if fixed:
        spec["addresses"] = [{"type": "IPAddress", "value": fixed}]
    spec["listeners"] = listeners(ctx, cname)
    doc = {"apiVersion": "gateway.networking.k8s.io/v1", "kind": "Gateway",
           "metadata": {"name": GATEWAY, "namespace": NAMESPACE, "annotations": {"jdub.io/edge": edge["source"]}}, "spec": spec}
    head = (f"The one Gateway of {cname}, with a listener for each name it exposes. {MARK}\n"
            "A dns edge needs the gateway to listen on the host network of each worker, and a metallb or byo edge needs a Service with the address above;\n"
            "which one is made is up to the program's own files (annotation jdub.io/edge), and none of it has been tried on a cluster.")
    return emit.dump(doc, head)


def routes(ctx: Context, cname: str) -> str:
    """Write the table of what the names of a cluster lead to and who may reach each.

    Each row gives the program that answers, the listeners it is on and who may reach it.

    The files that install a program read this to make the program's route and its access policy; the service and the port of a program belong to those files, not here.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text, one row for each line of expose that is about the cluster, in the order of expose.
    Calls:
        zone_name - Name the zone of a cluster: its name under the domain of the fleet.
        listener_name - Name the listener of a gateway that serves a host on a port.
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    rows = [{"name": line["name"], "host": f"{line['host']}.{zone_name(ctx, cname)}", "program": line["to"], "gateway": line["via"],
             "listeners": [listener_name(line["host"], spec["port"]) for spec in ctx.fleet["gateways"][line["via"]]["listeners"]], "who": line["who"]}
            for line in ctx.fleet.get("expose") or [] if line["cluster"] == cname]
    head = (f"What the names of {cname} lead to. {MARK}\n"
            "program is the one that answers (tenant-apps means whatever the tenants run), and who is the people that may reach it; the files that install the program make\n"
            "its route on the listeners named here and its access policy from who. None of that is built yet.")
    return emit.dump({"routes": rows}, head)


def certificates(ctx: Context, cname: str) -> str:
    """Write the certificates of the listeners that end TLS at the gateway.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text, a List of Certificates; or an empty string when no listener ends TLS.
    Calls:
        listeners - Write the listeners of a cluster's Gateway, one for each port of each page it exposes.
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    hours = ctx.fleet["rotation"]["service-certs-days"] * 24
    items = [{"apiVersion": "cert-manager.io/v1", "kind": "Certificate", "metadata": {"name": one["tls"]["certificateRefs"][0]["name"], "namespace": NAMESPACE},
              "spec": {"secretName": one["tls"]["certificateRefs"][0]["name"], "dnsNames": [one["hostname"]], "duration": f"{hours}h",
                       "issuerRef": {"name": ISSUER, "kind": "ClusterIssuer"}}} for one in listeners(ctx, cname) if one.get("tls", {}).get("mode") == "Terminate"]
    head = (f"The certificates of {cname}'s gateway, which last as long as rotation.service-certs-days says. {MARK}\n"
            f"The issuer {ISSUER} is the one the program step-ca makes; none of it has been tried on a cluster.")
    return emit.dump({"apiVersion": "v1", "kind": "List", "items": items}, head) if items else ""


def address_pool(ctx: Context, cname: str) -> str:
    """Write the pool of floating addresses of a cluster whose edge is metallb.

    Inputs:
        ctx: the files and what follows from them.
        cname: the cluster.
    Returns:
        The text, a List of an IPAddressPool and an L2Advertisement.
    Calls:
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    pool = ctx.fleet["edge"][cname]["pool"]
    items = [{"apiVersion": "metallb.io/v1beta1", "kind": "IPAddressPool", "metadata": {"name": GATEWAY, "namespace": "metallb-system"},
              "spec": {"addresses": [pool], "autoAssign": True}},
             {"apiVersion": "metallb.io/v1beta1", "kind": "L2Advertisement", "metadata": {"name": GATEWAY, "namespace": "metallb-system"},
              "spec": {"ipAddressPools": [GATEWAY]}}]
    return emit.dump({"apiVersion": "v1", "kind": "List", "items": items}, f"The floating addresses of {cname}'s front door. {MARK}")


def isolation() -> str:
    """Write the rule that gives a namespace that carries the label a default-deny network policy.

    It lets the pods reach the cluster's DNS and each other, which are the two things a namespace cannot do without; anything more is for the program that lives in it.

    Inputs:
        None.
    Returns:
        The text, one Kyverno ClusterPolicy.
    Calls:
        emit.dump - Write a mapping or a list as YAML, with comment lines first.
    """
    pick = {"any": [{"resources": {"kinds": ["Namespace"], "selector": {"matchLabels": {LABEL: "isolate"}}}}]}
    here = "{{request.object.metadata.name}}"

    def rule(name: str, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Make one rule that generates a network policy in the namespace."""
        return {"name": name, "match": pick, "generate": {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "name": name, "namespace": here,
                                                          "synchronize": True, "data": {"spec": spec}}}
    dns = [{"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}],
            "ports": [{"protocol": "UDP", "port": 53}, {"protocol": "TCP", "port": 53}]}]
    rules = [rule("default-deny", {"podSelector": {}, "policyTypes": ["Ingress", "Egress"]}),
             rule("allow-dns", {"podSelector": {}, "policyTypes": ["Egress"], "egress": dns}),
             rule("allow-same-namespace", {"podSelector": {}, "policyTypes": ["Ingress", "Egress"], "ingress": [{"from": [{"podSelector": {}}]}],
                                           "egress": [{"to": [{"podSelector": {}}]}]})]
    doc = {"apiVersion": "kyverno.io/v1", "kind": "ClusterPolicy", "metadata": {"name": "jdub-isolate-namespaces"}, "spec": {"rules": rules}}
    head = (f"Every namespace that carries the label {LABEL}: isolate gets a default-deny network policy that lets its pods reach the DNS of the cluster and each other.\n"
            f"{MARK}\nThe namespaces the platform makes for tenants carry the label; the namespaces of the programs do not, and bring their own policies. Not tried on a cluster.")
    return emit.dump(doc, head)


def add(ctx: Context, plan: Plan) -> None:
    """Add the front door of every cluster that has one, its certificates, pool and namespace policy.

    Inputs:
        ctx: the files and what follows from them.
        plan: the files so far; this adds to them.
    Returns:
        Nothing. A cluster whose Kyverno is disabled gets a warning instead of the policy.
    Calls:
        gateway - Write the Gateway of a cluster.
        routes - Write the table of what the names of a cluster lead to and who may reach each.
        certificates - Write the certificates of the listeners that end TLS at the gateway.
        address_pool - Write the pool of floating addresses of a cluster whose edge is metallb.
        isolation - Write the rule that gives a namespace that carries the label a default-deny network policy.
    """
    exposing = {line["cluster"] for line in ctx.fleet.get("expose") or []}
    for cname in ctx.fleet["clusters"]:
        if cname in exposing:
            plan.add(f"clusters/{cname}/front-door/gateway.yaml", gateway(ctx, cname))
            plan.add(f"clusters/{cname}/front-door/routes.yaml", routes(ctx, cname))
            if certificates(ctx, cname):
                plan.add(f"clusters/{cname}/front-door/certificates.yaml", certificates(ctx, cname))
        if (ctx.fleet.get("edge") or {}).get(cname, {}).get("source") == "metallb":
            plan.add(f"clusters/{cname}/front-door/address-pool.yaml", address_pool(ctx, cname))
        if ctx.eff[cname]["kyverno"][0] != "disabled":
            plan.add(f"clusters/{cname}/policies/isolate-namespaces.yaml", isolation())
        else:
            plan.warnings.append(f"{cname}: kyverno is disabled, so nothing gives a new namespace a default-deny network policy")
