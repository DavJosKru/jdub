"""The third stage: where each program may run, what must not be typed into its settings, and whether every need of every enabled program is met."""
from __future__ import annotations

from jdub.fleet import lints
from jdub.fleet.facts import Facts


def scope_errors(facts: Facts) -> None:
    """Find a program that is on in a kind of cluster it is not made for.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    for name, module in facts.rules.modules.items():
        for cname, cluster in facts.fleet["clusters"].items():
            state = facts.eff[cname][name][0]
            if state != "disabled" and cluster["profile"] not in module.scope:
                facts.out.errors.append(f"fleet.yaml: module {name} is {state} in {cname}, but it is not meant for a cluster of kind {cluster['profile']} "
                                        f"(it is for {', '.join(sorted(module.scope))})")


def typed_errors(facts: Facts) -> None:
    """Find a host name or an address typed into a setting, and a secret typed as a value.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        lints.walk - Visit every value of a document that is not a mapping or a list.
        lints.looks_like_address - Say whether a value is an IP address or a host name.
        lints.SECRET_KEY.search
    """
    for name, entry in facts.fleet["modules"].items():
        blocks = [(f"modules.{name}.settings", entry.get("settings") or {})]
        blocks += [(f"modules.{name}.clusters.{cname}.settings", over.get("settings") or {}) for cname, over in (entry.get("clusters") or {}).items() if isinstance(over, dict)]
        for base, settings in blocks:
            for path, value in lints.walk(settings, base):
                key = path.split(".")[-1].split("[")[0]
                if lints.looks_like_address(value):
                    facts.out.errors.append(f"fleet.yaml: {path} = {value!r} looks like a hostname or an address: names are built from fleet.domain and expose, "
                                            "and addresses come from edge or byo")
                if lints.SECRET_KEY.search(key) and isinstance(value, str):
                    facts.out.errors.append(f"fleet.yaml: {path} is a secret typed as a value: write it as {{ref: name}}")


def overlay_errors(facts: Facts) -> None:
    """Check the overlays: each has a reason, names a program that exists and a cluster that exists.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    for index, overlay in enumerate(facts.fleet.get("overlays") or []):
        where = f"fleet.yaml: overlays[{index}] ({overlay['name']})"
        if len((overlay.get("reason") or "").strip()) < 12:
            facts.out.errors.append(f"{where}: an overlay needs a reason of at least 12 characters, because it is the one place the file lets you step round its own rules")
        if overlay["target"] not in facts.rules.modules:
            facts.out.errors.append(f"{where}: target {overlay['target']!r} is not a module")
        if overlay.get("cluster") and overlay["cluster"] not in facts.fleet["clusters"]:
            facts.out.errors.append(f"{where}: cluster {overlay['cluster']!r} is not defined")


def need_errors(facts: Facts) -> None:
    """Check that every need of every enabled program is met, in its cluster or through the manager.

    A need can be met in the cluster, or by the manager cluster through the opening that sign-in and security events use.

    A need that a program can do without is a note, and so is a program that is paused.

    Inputs:
        facts: the two files and what each cluster runs; the findings are added to it.
    Returns:
        Nothing.
    Calls:
        None.
    """
    rules, out = facts.rules, facts.out
    managers = [name for name, c in facts.fleet["clusters"].items() if c["profile"] == rules.manager]
    who = lambda cap: [name for name, m in rules.modules.items() if cap in m.provides]
    for cname in facts.fleet["clusters"]:
        for name, module in rules.modules.items():
            state = facts.eff[cname][name][0]
            if state == "paused":
                out.notes.append(f"{cname}: {name} is paused: it keeps running as it is and is not updated or changed until it is enabled again")
            if state != "enabled":
                continue
            for hard, caps in ((True, sorted(module.requires)), (False, sorted(module.uses))):
                for cap in caps:
                    if facts.providers(cname, cap):
                        continue
                    if cap in rules.remote and managers and cname != managers[0] and facts.providers(managers[0], cap):
                        if (rules.remote[cap], cname, managers[0]) not in facts.flows:
                            (out.errors if hard else out.notes).append(
                                f"{cname}: {name} {'needs' if hard else 'can use'} {cap}, which {managers[0]} provides, and segments.yaml has no {rules.remote[cap]!r} opening "
                                f"from {cname} to {managers[0]}")
                    elif hard:
                        out.errors.append(f"{cname}: {name} is enabled and needs {cap}, but nothing in {cname} provides it (modules that do: {', '.join(who(cap)) or 'none'}; or give it under byo)")
                    else:
                        out.notes.append(f"{cname}: {name} can use {cap}, which nothing in {cname} provides, so it runs without it (optional, not an error)")
