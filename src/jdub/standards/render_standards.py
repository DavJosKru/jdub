"""Write the standards page: what FedRAMP and the standards say, how JDUB fits, what an assessor can be handed and what changes with no internet."""
from __future__ import annotations

from typing import Any, Dict, List

from jdub.standards import common, data as source, render_families

TITLE = "Standards and FedRAMP"
Blocks = List[Any]


def bullets(rows: List[Dict[str, Any]], links: Dict[str, Dict[str, Any]]) -> List[str]:
    """Write statements as a list, each ending with the link it rests on.

    Inputs:
        rows: statements that each have says and a link.
        links: link id to link.
    Returns:
        The lines.
    Calls:
        common.link - Write one link of docs/data/links.json as Markdown.
    """
    return [f"- {row['says']} ({common.link(links[row['link']])})" for row in rows]


def opening(data: source.Data, links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write the first blocks: what the page is, how far to trust it, and the short version.

    Inputs:
        data: what source.load gave.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        common.day - Write a date the way the pages do.
        bullets - Write statements as a list, each ending with the link it rests on.
    """
    book = data["fedramp"]
    return [book["what"],
            f"**Designed, not tested.** Nothing on this page has been assessed by anyone, and no part of JDUB has been run against FedRAMP's rules. The rules were read on {common.day(book['read'])}. "
            "The [apps table](APPS.md) is made from the same data.",
            "## The short version", bullets(book["stance"], links)]


def assessor(data: source.Data) -> Blocks:
    """Write what an assessor can be handed, with the state of each item.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks.
    Calls:
        common.table - Write a Markdown table.
    """
    book = data["fedramp"]
    rows = [(row["what"], f"`{row['state']}`", row["where"]) for row in book["assessor"]]
    legend = [(f"`{state}`", text) for state, text in book["assessor_states"].items()]
    return ["## What you can hand an assessor", "These are the things JDUB is meant to leave behind that an assessor can look at. The state says whether each exists.",
            common.table(["What", "State", "Where it is"], rows), common.table(["State", "It means"], legend)]


def standards(data: source.Data, links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write the table of the standards the pages map to.

    Inputs:
        data: what source.load gave.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        common.links_md - Write several links in a row.
        common.table - Write a Markdown table.
    """
    rows = [(f"**{row['name']}**", row["version"], row["says"], common.links_md(row["links"], links)) for row in data["fedramp"]["standards"]]
    return ["## The standards this page maps to", common.table(["Standard", "Version", "How JDUB uses it", "Read it"], rows)]


def rules(data: source.Data, links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write what the rules say now: facts, baselines, DoD levels and days to fix a flaw.

    Inputs:
        data: what source.load gave.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        bullets - Write statements as a list, each ending with the link it rests on.
        common.table - Write a Markdown table.
        common.link - Write one link of docs/data/links.json as Markdown.
        render_families.indicators - Write the table of the ten themes of FedRAMP's key security indicators.
    """
    book = data["fedramp"]
    base, vdr = book["baselines"], book["vdr"]
    count = [("Low", base["nist"]["low"], base["fedramp_rev5"]["low"]), ("Moderate", base["nist"]["moderate"], base["fedramp_rev5"]["moderate"]),
             ("High", base["nist"]["high"], base["fedramp_rev5"]["high"])]
    levels = [(f"**{row['level']}**", row["for"], row["needs"]) for row in book["il"]]
    days = [(row[0], *[f"{n} days" for n in row[1:]]) for row in vdr["rows"]]
    return ["## What the rules say now", bullets(book["facts"], links),
            "### Baselines", common.table(["Baseline", "NIST SP 800-53B controls", "FedRAMP Rev 5 controls"], count),
            f"{base['nist']['says']} {base['fedramp_rev5']['says']} ({common.link(links[base['fedramp_rev5']['link']])}; {common.link(links[base['nist_link']])})",
            "### DoD impact levels", common.table(["Level", "For", "Needs"], levels),
            f"{book['il_notes']['says']} ({common.link(links[book['il_notes']['link']])})",
            "### Days to fix a vulnerability", vdr["says"],
            common.table(["Potential Agency Impact", *vdr["columns"]], days), vdr["terms"],
            *render_families.indicators(data)]


def tail(data: source.Data, links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write the last sections: no internet, OSCAL and what this page does not say.

    Inputs:
        data: what source.load gave.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        common.links_md - Write several links in a row.
    """
    book = data["fedramp"]
    offline = [f"- **{row['topic']}.** {row['says']}" + (f" ({common.links_md(row['links'], links)})" if row["links"] else "") for row in book["offline"]]
    oscal = book["oscal"]
    return ["## What changes with no internet",
            "A site with no internet cannot do what FedRAMP's rules assume as a matter of course: fetch fresh scan data, send a report, receive a message. These are the places where that shows.",
            offline, f"## OSCAL: {oscal['state']}", f"{oscal['says']} ({common.links_md(oscal['links'], links)})",
            "## What this page does not say", [f"- {row['says']}" for row in book["gaps"]]]


def sources(data: source.Data, links: Dict[str, Dict[str, Any]]) -> Blocks:
    """Write every address the page rests on, with the title its page gave and the day it was opened.

    Inputs:
        data: what source.load gave.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        source.walk_links - Collect the link ids that data files name.
        common.day - Write a date the way the pages do.
    """
    lines = []
    for name in sorted(source.walk_links(data, ("fedramp",)), key=lambda each: links[each]["name"].casefold()):
        row = links[name]
        if row["kind"] == "web":
            lines.append(f"- [{row['name']}]({row['url']}): the page said \"{row['title']}\". Opened on {common.day(row['read'])}." + (f" {row['note']}" if row.get("note") else ""))
    return ["## Sources", "Every address was opened on the day shown, and the title is what the page said it was. A page that could not be opened is not listed, and the text that needed it says so.", lines]


def page(data: source.Data) -> str:
    """Write the whole standards page.

    Inputs:
        data: what source.load gave.
    Returns:
        The text of the page.
    Calls:
        source.by_id - Index rows by their id.
        common.Page - The lines of a Markdown page, built a block at a time with one blank line between blocks.
        opening - Write the first blocks: what the page is, how far to trust it, and the short version.
        assessor - Write what an assessor can be handed, with the state of each item.
        standards - Write the table of the standards the pages map to.
        rules - Write what the rules say now: facts, baselines, DoD levels and days to fix a flaw.
        render_families.families - Write the whole section of the families.
        tail - Write the last sections: no internet, OSCAL and what this page does not say.
        sources - Write every address the page rests on, with the title its page gave and the day it was opened.
    """
    links, out = source.by_id(data["links"]["links"]), common.Page()
    out.put_blocks(f"# {TITLE}")
    out.put_blocks(*opening(data, links), *assessor(data), *standards(data, links), *rules(data, links), *render_families.families(data), *tail(data, links), *sources(data, links))
    return out.text()
