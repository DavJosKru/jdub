"""Find what is wrong in the FedRAMP data: a family that does not match NIST's, a count that does not add up, a piece JDUB does not have."""
from __future__ import annotations

from typing import Any, Dict, List, Set

from jdub.standards import check, data as source

BASELINES = (("low", "L"), ("moderate", "LM"), ("high", "LMH"))
FAMILY_FIELDS = ["id", "name", "verdict", "provides", "left", "evidence", "links"]       # offline is optional: a family where nothing changes has none


def expected_families(data: source.Data) -> List[str]:
    """List the families that NIST's three baselines draw on.

    Inputs:
        data: what source.load gave.
    Returns:
        The family ids that have at least one control in the Low, Moderate or High baseline, in catalog order.
    Calls:
        None.
    """
    drawn = {name.split("-")[0] for name, (_, level) in data["nist"]["controls"].items() if level in "LMH"}
    return [family for family in data["nist"]["families"] if family in drawn]


def baselines(data: source.Data) -> List[str]:
    """Check the figures of the baselines against NIST's file, counted again from its controls.

    Inputs:
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        None.
    """
    out, book, nist = [], data["fedramp"]["baselines"], data["nist"]
    levels = [level for _, level in nist["controls"].values()]
    for name, members in BASELINES:
        counted = sum(1 for level in levels if level in members)
        if nist["baseline_sizes"].get(name) != counted:
            out.append(f"docs/data/nist-800-53r5.json: the {name} baseline says {nist['baseline_sizes'].get(name)} and its controls count {counted}")
        if book["nist"].get(name) != counted:
            out.append(f"docs/data/fedramp.json: the NIST {name} baseline is {book['nist'].get(name)} and NIST's file counts {counted}")
        if not isinstance(book["fedramp_rev5"].get(name), int) or book["fedramp_rev5"][name] < counted:
            out.append(f"docs/data/fedramp.json: FedRAMP's {name} baseline must be a number at least as big as NIST's {counted}")
    return out


def family(row: Dict[str, Any], data: source.Data, known: Set[str], apps: Set[str]) -> List[str]:
    """Check one control family.

    Inputs:
        row: the family.
        data: what source.load gave.
        known: the ids of the links.
        apps: the ids of the apps.
    Returns:
        The problems.
    Calls:
        check.missing - List the fields of a row that are not there or hold nothing.
        check.controls - Check control ids against NIST's catalog.
    """
    where = f"family {str(row.get('id', '')).upper()}"
    out = check.missing(row, FAMILY_FIELDS, where)
    if row.get("verdict") not in check.VERDICTS:
        out.append(f"{where}: the verdict must be one of {', '.join(check.VERDICTS)}")
    if row.get("name") != data["nist"]["families"].get(row.get("id")):
        out.append(f"{where}: the name is not the one NIST gives")
    out += [f"{where}: {name} is not an app of docs/data/apps.json" for name in row.get("jdub") or [] if name not in apps]
    out += [f"{where}: the link {name} is not in docs/data/links.json" for name in row.get("links") or [] if name not in known]
    for key in ("helps", "stays"):
        check.controls(out, row.get(key) or [], data, f"{where} {key}", str(row.get("id")))
    if set(row.get("helps") or []) & set(row.get("stays") or []):
        out.append(f"{where}: a control cannot be both something JDUB helps with and something that stays")
    if row.get("verdict") == "stays" and (row.get("helps") or row.get("jdub")):
        out.append(f"{where}: a family that stays with the operator names no JDUB piece and no control JDUB helps with")
    if row.get("verdict") in ("provides", "partly") and not (row.get("helps") and row.get("jdub")):
        out.append(f"{where}: a family that JDUB provides or partly provides names its pieces and the controls it helps with")
    return out


def families(data: source.Data) -> List[str]:
    """Check the families together, and the themes of the key indicators.

    Inputs:
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        check.repeats - List the ids that more than one row has.
        expected_families - List the families that NIST's three baselines draw on.
        family - Check one control family.
        check.missing
    """
    book = data["fedramp"]
    known, apps = {x["id"] for x in data["links"]["links"]}, {x["id"] for x in data["apps"]["apps"]}
    out = check.repeats(book["families"], "the family")
    want = expected_families(data)
    if [row.get("id") for row in book["families"]] != want:
        out.append(f"docs/data/fedramp.json: the families must be {', '.join(f.upper() for f in want)}, in that order")
    for row in book["families"]:
        out += family(row, data, known, apps)
    themes = book["ksi"]
    if sum(row.get("count", 0) for row in themes) != 46 or len(themes) != 10:
        out.append("docs/data/fedramp.json: the key indicators must be 46 in 10 themes")
    for row in themes:
        out += check.missing(row, ["theme", "count", "verdict", "says"], f"theme {row.get('theme')}")
        out += [f"theme {row.get('theme')}: {name} is not an app of docs/data/apps.json" for name in row.get("jdub") or [] if name not in apps]
        if row.get("verdict") not in check.VERDICTS:
            out.append(f"theme {row.get('theme')}: the verdict must be one of {', '.join(check.VERDICTS)}")
    return out


def facts(data: source.Data) -> List[str]:
    """Check the statements, levels, table of days, assessor list, offline topics and gaps.

    Inputs:
        data: what source.load gave.
    Returns:
        The problems.
    Calls:
        check.repeats - List the ids that more than one row has.
        check.missing - List the fields of a row that are not there or hold nothing.
    """
    book = data["fedramp"]
    known = {x["id"] for x in data["links"]["links"]}
    out: List[str] = []
    for key in ("stance", "facts", "gaps", "standards"):
        out += check.repeats(book[key], f"the {key} entry")
        for row in book[key]:
            out += check.missing(row, ["id", "says"], f"{key} {row.get('id')}")
    for row in book["stance"] + book["facts"]:
        if row.get("link") not in known:
            out.append(f"{row.get('id')}: the link {row.get('link')} is not in docs/data/links.json")
    agree = {"nist": data["nist"].get("version"), "dod-devsecops": data["dod"].get("version")}
    for row in book["standards"]:
        out += check.missing(row, ["name", "version", "links"], f"standard {row.get('id')}")
        out += [f"standard {row.get('id')}: the link {name} is not in docs/data/links.json" for name in row.get("links") or [] if name not in known]
        if row.get("id") in agree and str(agree[row.get("id")]) not in str(row.get("version")):
            out.append(f"standard {row.get('id')}: the version {row.get('version')!r} does not say {agree[row.get('id')]}, which is the version of its data file")
    if [row.get("level") for row in book["il"]] != list(check.LEVELS):
        out.append(f"docs/data/fedramp.json: the impact levels must be {', '.join(check.LEVELS)}")
    for row in book["il"]:
        out += check.missing(row, ["for", "needs"], f"level {row.get('level')}")
    vdr = book["vdr"]
    if len(vdr["columns"]) != 3 or not vdr["rows"] or any(len(r) != 4 or not all(isinstance(n, int) and n > 0 for n in r[1:]) for r in vdr["rows"]):
        out.append("docs/data/fedramp.json: the table of days needs three columns and a positive number of days in each row")
    for place, row in (("vdr", vdr), ("il_notes", book["il_notes"])):
        if row.get("link") not in known:
            out.append(f"{place}: the link {row.get('link')} is not in docs/data/links.json")
    for row in book["assessor"]:
        out += check.missing(row, ["what", "state", "where"], f"assessor item {str(row.get('what'))[:30]!r}")
        if row.get("state") not in check.ASSESSOR_STATES:
            out.append(f"assessor item {str(row.get('what'))[:30]!r}: the state must be one of {', '.join(check.ASSESSOR_STATES)}")
    for row in book["offline"]:
        out += check.missing(row, ["topic", "says"], f"offline {row.get('topic')}")
        out += [f"offline {row.get('topic')}: the link {name} is not in docs/data/links.json" for name in row.get("links") or [] if name not in known]
    out += check.missing(book["oscal"], ["state", "says", "links"], "oscal")
    out += [f"oscal: the link {name} is not in docs/data/links.json" for name in book["oscal"].get("links") or [] if name not in known]
    return out


def problems(data: source.Data) -> List[str]:
    """Check the whole FedRAMP file.

    Inputs:
        data: what source.load gave.
    Returns:
        The problems, from the figures to the families to the rest.
    Calls:
        baselines - Check the figures of the baselines against NIST's file, counted again from its controls.
        families - Check the families together, and the themes of the key indicators.
        facts - Check the statements, levels, table of days, assessor list, offline topics and gaps.
    """
    return baselines(data) + families(data) + facts(data)
