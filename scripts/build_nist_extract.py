#!/usr/bin/env python3
"""Write docs/data/nist-800-53r5.json from NIST's OSCAL catalog and its three baseline profiles.

    python3 scripts/build_nist_extract.py CATALOG.json PROFILE_FOLDER OUT.json [--read 2026-11-16]

The catalog and the profiles are files that NIST publishes (the addresses are in the output's `source` and `profiles`). They are not in this
repository and the script never fetches them: download them on a machine that has internet and carry them in, as everything else comes in.
The output is small (the ids, titles and lowest baseline of each control) and every page of the standards check reads it instead of the catalog.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

BASE = "https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/"
NAMES = ("low", "moderate", "high")
WHAT = ("The ids and titles of NIST SP 800-53 Rev 5.2.0, and for each the lowest NIST baseline (SP 800-53B) that holds it: L (Low, so also Moderate and High), "
        "M (Moderate and High), H (High only), - (none of the three) or W (withdrawn). These are NIST's baselines. FedRAMP's are larger.")


def included(profile: Dict[str, Any], version: str, name: str) -> Set[str]:
    """Read the ids a baseline profile includes.

    Inputs:
        profile: the parsed profile file.
        version: the version of the catalog, which the profile must have too.
        name: the baseline's name, for the message.
    Returns:
        The control ids.
    Calls:
        ValueError
    """
    body = profile["profile"]
    if body["metadata"]["version"] != version:
        raise ValueError(f"the {name} profile is version {body['metadata']['version']} and the catalog is {version}")
    found: List[str] = []
    for imported in body["imports"]:
        for include in imported.get("include-controls", []):
            found += include.get("with-ids", [])
    return set(found)


def where(control: Dict[str, Any], baselines: Dict[str, Set[str]]) -> str:
    """Say which baseline a control starts in.

    Inputs:
        control: a control of the catalog.
        baselines: the ids of the low, moderate and high baselines.
    Returns:
        W for withdrawn, L, M or H for the lowest baseline that holds it, and - for none of them.
    Calls:
        None.
    """
    props = {item["name"]: item.get("value") for item in control.get("props", [])}
    if props.get("status") == "withdrawn":
        return "W"
    for letter, name in (("L", "low"), ("M", "moderate"), ("H", "high")):
        if control["id"] in baselines[name]:
            return letter
    return "-"


def collect(control: Dict[str, Any], baselines: Dict[str, Set[str]], into: Dict[str, List[str]]) -> None:
    """Add a control and its enhancements to the result.

    Inputs:
        control: a control of the catalog.
        baselines: the ids of the low, moderate and high baselines.
        into: id to [title, where]; the new entries are added to it.
    Returns:
        Nothing.
    Calls:
        where - Say which baseline a control starts in.
        collect - Add a control and its enhancements to the result.
    """
    into[control["id"]] = [control["title"], where(control, baselines)]
    for sub in control.get("controls", []):
        collect(sub, baselines, into)


def build(raw: bytes, profiles: Dict[str, Dict[str, Any]], read: str) -> str:
    """Make the text of the extract.

    Inputs:
        raw: the bytes of the catalog file, which are hashed so that the output says exactly what it was made from.
        profiles: the parsed low, moderate and high profile files, by name.
        read: the day the files were read, as 2026-11-16.
    Returns:
        The JSON text, with one control on each line so that a change shows as one line in a diff.
    Calls:
        json.loads - parses JSON text
        included - Read the ids a baseline profile includes.
        ValueError
        collect - Add a control and its enhancements to the result.
        json.dumps - writes JSON text
        hashlib.sha256 - hashes bytes with SHA-256
    """
    catalog = json.loads(raw)["catalog"]
    meta = catalog["metadata"]
    baselines = {name: included(profiles[name], meta["version"], name) for name in NAMES}
    if not baselines["low"] <= baselines["moderate"] <= baselines["high"]:
        raise ValueError("the baselines do not nest: every control of Low must be in Moderate, and every control of Moderate in High")
    controls: Dict[str, List[str]] = {}
    families: Dict[str, str] = {}
    for group in catalog["groups"]:
        families[group["id"]] = group["title"]
        for control in group.get("controls", []):
            collect(control, baselines, controls)
    missing = set().union(*baselines.values()) - set(controls)
    if missing:
        raise ValueError(f"a baseline holds ids that the catalog does not: {sorted(missing)[:5]}")
    if any(controls[name][1] == "W" for name in baselines["high"]):
        raise ValueError("a baseline holds a withdrawn control")
    head = ["{", ' "schema": "jdub-nist/1",', f' "what": {json.dumps(WHAT)},', f' "version": {json.dumps(meta["version"])},',
            f' "last_modified": {json.dumps(meta["last-modified"][:10])},', f' "read": {json.dumps(read)},',
            f' "source": {json.dumps(BASE + "NIST_SP-800-53_rev5_catalog.json")},', f' "source_sha256": {json.dumps(hashlib.sha256(raw).hexdigest())},',
            f' "source_bytes": {len(raw)},',
            f' "profiles": {json.dumps({name: BASE + f"NIST_SP-800-53_rev5_{name.upper()}-baseline_profile.json" for name in NAMES})},',
            f' "baseline_sizes": {json.dumps({name: len(baselines[name]) for name in NAMES})},', f' "families": {json.dumps(families)},', ' "controls": {']
    items = list(controls.items())
    body = [f"  {json.dumps(name)}: {json.dumps(value, ensure_ascii=False)}" + ("," if number < len(items) - 1 else "") for number, (name, value) in enumerate(items)]
    return "\n".join(head + body + [" }", "}"]) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    """Read the files and write the extract.

    Inputs:
        argv: the words after the script's name: the catalog file, the folder of the three profiles, the output file, and optionally --read DAY.
    Returns:
        0 when the extract was written, 2 when the words were not understood, 1 when a file is missing or does not fit together.
    Calls:
        datetime.date.today
        Path - builds a filesystem path
        json.loads - parses JSON text
        build - Make the text of the extract.
    """
    words = list(sys.argv[1:] if argv is None else argv)
    read = datetime.date.today().isoformat()
    if len(words) == 5 and words[3] == "--read":
        read, words = words[4], words[:3]
    if len(words) != 3:
        print(__doc__)
        return 2
    catalog, folder, out = Path(words[0]), Path(words[1]), Path(words[2])
    try:
        profiles = {name: json.loads((folder / f"NIST_SP-800-53_rev5_{name.upper()}-baseline_profile.json").read_text(encoding="utf-8")) for name in NAMES}
        text = build(catalog.read_bytes(), profiles, read)
    except (OSError, ValueError, KeyError) as bad:
        print(f"cannot make the extract: {bad}")
        return 1
    out.write_text(text, encoding="utf-8", newline="\n")
    made = json.loads(text)
    print(f"{len(made['controls'])} controls in {len(made['families'])} families; baselines {made['baseline_sizes']}; {len(text)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
