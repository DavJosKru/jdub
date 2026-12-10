"""How the machines are made and kept: FIPS, how long anything lives, replacing nodes, sign-in with a card, the response to an event, and what has not run offline."""
from __future__ import annotations

from jdub.fleet.facts import Facts


def card_errors(facts: Facts, cname: str) -> None:
    """Check sign-in with a card in one cluster: the bundle, the revocation and a door that passes TLS.

    Keycloak needs the certificate authority's bundle, a revocation that works offline, and a gateway that passes TLS through.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
        cname: the cluster.
    Returns:
        Nothing.
    Calls:
        None.
    """
    state, settings = facts.eff[cname]["keycloak"]
    if state != "enabled" or settings.get("x509", "none") == "none":
        return
    errors, gateways = facts.out.errors, facts.fleet.get("gateways") or {}
    if "truststore" not in settings:
        errors.append(f"fleet.yaml: {cname}: keycloak x509 is {settings['x509']} but has no truststore: give the certificate authority's bundle as {{ref: name}}")
    if settings.get("revocation", "crl") == "ocsp" and facts.fleet["fleet"]["airgap"]:
        errors.append(f"fleet.yaml: {cname}: keycloak checks revocation by OCSP, which needs a responder the site can reach: an air-gapped fleet uses crl (lists that arrive by the intake)")
    for line in facts.fleet.get("expose") or []:
        gateway = gateways.get(line["via"])
        if line["cluster"] == cname and line["to"] == "keycloak" and gateway and any(listener["protocol"] != "TLS" for listener in gateway["listeners"]):
            errors.append(f"fleet.yaml: expose {line['cluster']}/{line['name']}: Keycloak has to see the person's card certificate, so it is exposed through a gateway that "
                          f"passes TLS through (protocol TLS), and {line['via']} ends it at the gateway")


def posture_errors(facts: Facts) -> None:
    """Check the nodes and the rotation against the limits, then each cluster's replacing and response.

    A cluster needs a program that replaces nodes; a control plane of one is noted, and so is a response that acts without approval.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        card_errors - Check sign-in with a card in one cluster: the bundle, the revocation and a door that passes TLS.
    """
    fleet, rules, out = facts.fleet, facts.rules, facts.out
    rotation = fleet["rotation"]
    if not fleet["nodes"]["fips"]:
        out.errors.append("fleet.yaml: nodes.fips is false, but encryption is fips: IPsec in FIPS mode needs the operating system of every ops host in FIPS mode")
    if rotation["nodes-days"] > rules.limits["node-days"]:
        out.errors.append(f"fleet.yaml: rotation.nodes-days is {rotation['nodes-days']}: the DoD multi-cluster design's Table 10 says nodes are replaced at least every "
                          f"{rules.limits['node-days']} days (bi-weekly)")
    if rotation["keys-days"] > rules.limits["key-days"]:
        out.errors.append(f"fleet.yaml: rotation.keys-days is {rotation['keys-days']}: NIST SP 800-57 suggests under 2 years ({rules.limits['key-days']} days) for these keys")
    for cname in fleet["clusters"]:
        if not facts.providers(cname, "node-rotation"):
            out.errors.append(f"fleet.yaml: rotation.nodes-days is {rotation['nodes-days']}, but nothing in {cname} replaces nodes (enable node-repave)")
        if any(pool["kind"] == "control-plane" and pool["size"] == 1 for pool in (fleet.get("pools") or {}).get(cname, {}).values()):
            out.notes.append(f"{cname}: its control plane has one member, so replacing it every {rotation['nodes-days']} days stops the cluster's API for as long as that takes; "
                             "running apps keep running")
        card_errors(facts, cname)
        if facts.eff[cname]["soar"][0] == "enabled" and facts.eff[cname]["soar"][1].get("response") == "automatic":
            out.notes.append(f"{cname}: soar may act without approval: decision 28 says a person approves anything that changes a cluster, so this needs the record amended first")


def offline_notes(facts: Facts) -> None:
    """Say which enabled programs are not shown to run with no internet, when the fleet is air-gapped.

    A note, not an error: the images arrive in a bundle, but nobody has shown these programs to run with no internet.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    if not facts.fleet["fleet"]["airgap"]:
        return
    untried = sorted({name for cname in facts.fleet["clusters"] for name, m in facts.rules.modules.items() if m.offline == "untried" and facts.eff[cname][name][0] == "enabled"})
    if untried:
        facts.out.notes.append(f"fleet.airgap is true and {', '.join(untried)} are enabled: their images arrive in a bundle, but none has been shown to run with no internet")
