"""Write the part of the standards page that goes family by family: the verdicts, the controls of each family, and the indicator themes."""
from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

from jdub.standards import check_fedramp, common, data as source

WORDS = {"provides": "JDUB provides", "partly": "JDUB partly provides", "stays": "Stays with you"}
ORDER = ("provides", "partly", "stays")
Blocks = List[Any]


def named(data: source.Data) -> Set[str]:
    """Collect every control that the family lists and the apps table name.

    Inputs:
        data: what source.load gave.
    Returns:
        The control ids.
    Calls:
        None.
    """
    found: Set[str] = set()
    for row in data["fedramp"]["families"]:
        found.update(row["helps"], row["stays"])
    for row in data["apps"]["apps"]:
        found.update(row["nist"])
    return found


def reach(data: source.Data) -> Tuple[int, int]:
    """Count how much of NIST's biggest baseline the pages name.

    Inputs:
        data: what source.load gave.
    Returns:
        The number of controls of the High baseline (which holds the other two) that are named, and the size of that baseline.
    Calls:
        named - Collect every control that the family lists and the apps table name.
    """
    baseline = [name for name, (_, level) in data["nist"]["controls"].items() if level in ("L", "M", "H")]
    have = named(data)
    return sum(1 for name in baseline if name in have), len(baseline)


def intro(data: source.Data) -> Blocks:
    """Write the opening of the families section: what is covered and what the verdicts mean.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks.
    Calls:
        check_fedramp.expected_families - List the families that NIST's three baselines draw on.
        reach - Count how much of NIST's biggest baseline the pages name.
        common.table - Write a Markdown table.
    """
    book, nist = data["fedramp"], data["nist"]["families"]
    kept = check_fedramp.expected_families(data)
    left = [f"{name.upper()} ({nist[name]})" for name in nist if name not in kept]
    got, total = reach(data)
    rows = [(f"**{WORDS[key]}**", book["verdicts"][key]) for key in ORDER]
    return ["## The control families",
            (f"NIST's three baselines draw on {len(kept)} of the {len(nist)} families of SP 800-53, and this section takes those {len(kept)} one at a time. "
             f"The other {len(left)} are {' and '.join(left)}: no control of theirs is in a baseline, so they are left out. FedRAMP's own baselines are larger than "
             "NIST's and their lists were not read, so a family may hold a control that FedRAMP asks for and this page does not name."),
            (f"The mapping is a start. Together the family lists and the [apps table](APPS.md) name {got} of the {total} controls of NIST's High baseline, "
             "which holds the other two. The rest have not been mapped. Each family has one of three verdicts, and each is a reading of the design: nothing has been tried or assessed."),
            common.table(["Verdict", "What it says"], rows)]


def summary(data: source.Data) -> Blocks:
    """Write the one-table summary of the families.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks: a table with a row for each family.
    Calls:
        source.by_id
        common.table - Write a Markdown table.
    """
    apps = source.by_id(data["apps"]["apps"])
    rows = [(f"**{row['id'].upper()}** {row['name']}", WORDS[row["verdict"]], ", ".join(apps[name]["name"] for name in row["jdub"]) or "-") for row in data["fedramp"]["families"]]
    return [common.table(["Family", "Verdict", "JDUB pieces"], rows)]


def controls(names: List[str], data: source.Data) -> List[str]:
    """Write a table of controls with their titles and the lowest NIST baseline that holds each.

    Inputs:
        names: control ids.
        data: what source.load gave.
    Returns:
        The lines of the table.
    Calls:
        common.table - Write a Markdown table.
        common.human - Write an OSCAL control id the way NIST prints it.
    """
    catalog = data["nist"]["controls"]
    return common.table(["Control", "Title", "Lowest NIST baseline"], [(common.human(name), catalog[name][0], common.START[catalog[name][1]]) for name in names])


def family(row: Dict[str, Any], data: source.Data, apps: Dict[str, Dict[str, Any]], links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write one family: its verdict, what JDUB brings and what stays, and the controls.

    Inputs:
        row: the family.
        data: what source.load gave.
        apps: app id to app.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        common.links_md - Write several links in a row.
        controls - Write a table of controls with their titles and the lowest NIST baseline that holds each.
    """
    catalog = data["nist"]["controls"]
    held = [name for name, (_, level) in catalog.items() if name.startswith(row["id"] + "-") and level in ("L", "M", "H")]
    named_here = [name for name in row["helps"] + row["stays"] if name in held]
    bullets = [f"- **JDUB pieces:** {', '.join(apps[name]['name'] for name in row['jdub']) or 'none'}.",
               f"- **What JDUB brings:** {row['provides']}", f"- **What stays with you:** {row['left']}",
               f"- **What you can hand an assessor:** {row['evidence']}"] + ([f"- **With no internet:** {row['offline']}"] if row["offline"] else []) + [
               f"- **Read more:** {common.links_md(row['links'], links)}"]
    blocks: Blocks = [f"### {row['id'].upper()}: {row['name']}", f"**{WORDS[row['verdict']]}.** {data['fedramp']['verdicts'][row['verdict']]}", bullets]
    if row["helps"]:
        blocks += [f"**Controls JDUB helps with ({len(row['helps'])}):**", controls(row["helps"], data)]
    if row["stays"]:
        blocks += [f"**Controls that stay with you ({len(row['stays'])}):**", controls(row["stays"], data)]
    blocks.append(f"NIST's baselines hold {len(held)} controls of this family. This page names {len(named_here)} of them; the rest are not mapped.")
    return blocks


def families(data: source.Data) -> Blocks:
    """Write the whole section of the families.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks.
    Calls:
        source.by_id - Index rows by their id.
        intro - Write the opening of the families section: what is covered and what the verdicts mean.
        summary - Write the one-table summary of the families.
        family - Write one family: its verdict, what JDUB brings and what stays, and the controls.
    """
    apps, links = source.by_id(data["apps"]["apps"]), source.by_id(data["links"]["links"])
    blocks = intro(data) + summary(data)
    for row in data["fedramp"]["families"]:
        blocks += family(row, data, apps, links)
    return blocks


def indicators(data: source.Data) -> Blocks:
    """Write the table of the ten themes of FedRAMP's key security indicators.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks.
    Calls:
        source.by_id - Index rows by their id.
        common.table - Write a Markdown table.
    """
    book, apps = data["fedramp"], source.by_id(data["apps"]["apps"])
    rows = [(row["theme"], row["count"], ", ".join(apps[name]["name"] for name in row["jdub"]) or "-", WORDS[row["verdict"]], row["says"]) for row in book["ksi"]]
    return ["### The key security indicators", common.table(["Theme", "Indicators", "JDUB pieces", "Verdict", "What it says"], rows), book["ksi_says"]]
