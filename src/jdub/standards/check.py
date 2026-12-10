"""Find what is wrong in the data files: a control that is not in NIST's catalog, a link nobody opened, a row with nothing to refer to."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from jdub.standards import data as source

PLACES = ("standard", "local-dev", "DSOP", "development", "staging", "production", "OPS", "PIPE")
MARKS = ("on", "opt", "job", "prod")
STATES = ("built", "in-sam", "partly", "designed")
FITS = ("mechanism", "helps", "use")
VERDICTS = ("provides", "partly", "stays")
ASSESSOR_STATES = ("today", "sam", "design")
LEVELS = ("IL2", "IL4", "IL5", "IL6")
ID = re.compile(r"^[a-z][a-z0-9-]*$")
URL = re.compile(r"^https://[^\s()|<>\[\]]+$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACTIVITY = re.compile(r"^([^:]+): (.+)$")


def empty(value: Any) -> bool:
    """Say whether a value is missing, blank or empty.

    Inputs:
        value: anything from the data.
    Returns:
        True when there is nothing in it.
    Calls:
        None.
    """
    return value is None or (isinstance(value, str) and not value.strip()) or (isinstance(value, (list, dict)) and not value)


def missing(row: Dict[str, Any], keys: List[str], where: str) -> List[str]:
    """List the fields of a row that are not there or hold nothing.

    Inputs:
        row: the row.
        keys: the names it must have.
        where: how a problem names the row.
    Returns:
        One problem for each.
    Calls:
        empty - Say whether a value is missing, blank or empty.
    """
    return [f"{where}: {key} is missing" for key in keys if empty(row.get(key))]


def repeats(rows: List[Dict[str, Any]], what: str) -> List[str]:
    """List the ids that more than one row has.

    Inputs:
        rows: dictionaries that each have an id.
        what: the kind of row, for the message.
    Returns:
        One problem for each id that is repeated.
    Calls:
        None.
    """
    seen, out = set(), []
    for row in rows:
        if row.get("id") in seen:
            out.append(f"{what} {row.get('id')} is there twice")
        seen.add(row.get("id"))
    return out


def vocabulary(data: source.Data) -> List[str]:
    """Check that the files use the words the program knows: places, marks, states, fits and schemas.

    Inputs:
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        source.SCHEMAS.items
    """
    out = [f"docs/data/{source.FILES[name]}: the schema is {data[name].get('schema')!r}, not {want!r}" for name, want in source.SCHEMAS.items() if data[name].get("schema") != want]
    for key, want in (("places", PLACES), ("marks", MARKS), ("states", STATES), ("fits", FITS)):
        if sorted(data["apps"].get(key, {})) != sorted(want):
            out.append(f"docs/data/apps.json: {key} must have exactly {', '.join(want)}")
    if sorted(data["fedramp"].get("verdicts", {})) != sorted(VERDICTS):
        out.append(f"docs/data/fedramp.json: verdicts must have exactly {', '.join(VERDICTS)}")
    if sorted(data["fedramp"].get("assessor_states", {})) != sorted(ASSESSOR_STATES):
        out.append(f"docs/data/fedramp.json: assessor_states must have exactly {', '.join(ASSESSOR_STATES)}")
    return out


def links(root: Path, data: source.Data) -> List[str]:
    """Check the list of links: each was opened, each used one is there and each one there is used.

    Inputs:
        root: the repository folder.
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        repeats - List the ids that more than one row has.
        URL.match
        DAY.match
        empty - Say whether a value is missing, blank or empty.
        re.search - finds a pattern in text
        source.walk_links - Collect every link id that the data files name.
    """
    rows = data["links"].get("links", [])
    out = repeats(rows, "the link")
    for row in rows:
        where = f"link {row.get('id')}"
        if row.get("kind") == "web":
            if not URL.match(str(row.get("url", ""))):
                out.append(f"{where}: the address must be https and hold no space, bracket, parenthesis or bar")
            if row.get("opened") is not True or not DAY.match(str(row.get("read", ""))):
                out.append(f"{where}: a web link must say it was opened and on which day")
            if empty(row.get("title")):
                out.append(f"{where}: the title the page gave is missing")
        elif row.get("kind") == "doc":
            if not (root / "docs" / str(row.get("path", "-"))).is_file():
                out.append(f"{where}: the guide {row.get('path')} is not in docs")
        else:
            out.append(f"{where}: kind must be web or doc")
        if empty(row.get("name")) or re.search(r"[\[\]|]", str(row.get("name"))):
            out.append(f"{where}: the name is missing or holds a bracket or a bar")
    known = {row.get("id") for row in rows}
    used = source.walk_links(data)
    out += [f"the link {name} is used and not in docs/data/links.json" for name in sorted(used - known)]
    out += [f"the link {name} is in docs/data/links.json and nothing uses it" for name in sorted(known - used)]
    return out


def controls(found: List[str], listed: List[str], data: source.Data, where: str, prefix: str = "") -> List[str]:
    """Check control ids against NIST's catalog.

    Inputs:
        found: the problems so far; the new ones are added to it.
        listed: ids in OSCAL form, such as ac-2.1.
        data: what source.load gave.
        where: how a problem names the row.
        prefix: when given, every id must start with it and a dash (the family).
    Returns:
        The same list.
    Calls:
        None.
    """
    catalog = data["nist"]["controls"]
    for name in listed:
        if name not in catalog:
            found.append(f"{where}: the control {name} is not in NIST's catalog")
        elif catalog[name][1] == "W":
            found.append(f"{where}: the control {name} is withdrawn")
        elif prefix and not name.startswith(prefix + "-"):
            found.append(f"{where}: the control {name} is not of the family {prefix.upper()}")
    return found


def app(row: Dict[str, Any], data: source.Data, pipeline: Dict[str, Any], known: set) -> List[str]:
    """Check one app row.

    Inputs:
        row: the row.
        data: what source.load gave.
        pipeline: the jobs of the pinned pipeline, from source.jobs.
        known: the ids of the links in docs/data/links.json.
    Returns:
        The problems.
    Calls:
        missing - List the fields of a row that are not there or hold nothing.
        ID.match
        controls - Check control ids against NIST's catalog.
        ACTIVITY.match
        empty - Say whether a value is missing, blank or empty.
    """
    where = f"app {row.get('id')}"
    out = missing(row, ["id", "name", "group", "licence", "state", "where", "what", "why", "nist", "links", "fit"], where)
    if not ID.match(str(row.get("id", ""))):
        out.append(f"{where}: the id must be lower-case words with dashes")
    apps, groups = data["apps"], {g["id"] for g in data["apps"]["groups"]}
    for key, allowed in (("group", groups), ("state", set(STATES)), ("fit", set(FITS))):
        if row.get(key) not in allowed:
            out.append(f"{where}: {key} {row.get(key)!r} is not one of {', '.join(sorted(allowed))}")
    for place, mark in (row.get("where") or {}).items():
        if place not in apps["places"] or mark not in apps["marks"]:
            out.append(f"{where}: {place}={mark} is not a level with a mark")
    for key in ("what", "why"):
        if not str(row.get(key, "")).endswith("."):
            out.append(f"{where}: {key} must be a sentence that ends with a full stop")
    controls(out, row.get("nist") or [], data, where)
    out += [f"{where}: the ISO control {name} is not in the list" for name in row.get("iso") or [] if name not in data["iso"]["controls"]]
    for entry in row.get("dod") or []:
        found = ACTIVITY.match(entry)
        if not found or found.group(2) not in data["dod"]["phases"].get(found.group(1), []):
            out.append(f"{where}: the DoD activity {entry!r} is not in the guidebook list")
    out += [f"{where}: the link {name} is not in docs/data/links.json" for name in row.get("links") or [] if name not in known]
    out += [f"{where}: the job {name} is not in the pinned pipeline" for name in row.get("jobs") or [] if name not in pipeline]
    if row.get("state") == "in-sam" and empty(row.get("jobs")):
        out.append(f"{where}: a row that SAM's pipeline runs today must name its jobs")
    if row.get("jobs") and row.get("state") != "in-sam":
        out.append(f"{where}: only a row that SAM's pipeline defines may name jobs")
    return out


def apps(root: Path, data: source.Data) -> List[str]:
    """Check the apps file: its groups, every row, the programs you bring and the gaps.

    Inputs:
        root: the repository folder.
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        repeats - List the ids that more than one row has.
        missing - List the fields of a row that are not there or hold nothing.
        source.jobs - Read the jobs of the pinned shared pipeline.
        app - Check one app row.
    """
    book = data["apps"]
    out = repeats(book["groups"], "the group") + repeats(book["apps"], "the app") + repeats(book["brought"], "the brought program") + repeats(book["gaps"], "the gap")
    out += missing(book, ["what", "how", "read"], "docs/data/apps.json")
    for group in book["groups"]:
        out += missing(group, ["id", "title", "about"], f"group {group.get('id')}")
        if not any(row.get("group") == group.get("id") for row in book["apps"]):
            out.append(f"group {group.get('id')}: no app is in it")
    pipeline, known = source.jobs(root), {x["id"] for x in data["links"]["links"]}
    for row in book["apps"]:
        out += app(row, data, pipeline, known)
    for row in book["brought"]:
        out += missing(row, ["id", "name", "licence", "why", "links"], f"brought {row.get('id')}")
        out += [f"brought {row.get('id')}: the link {name} is not in docs/data/links.json" for name in row.get("links") or [] if name not in known]
    for row in book["gaps"]:
        out += missing(row, ["id", "says"], f"gap {row.get('id')}")
    return out
