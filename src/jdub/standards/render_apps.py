"""Write the apps page: every program JDUB brings in, by level, with what and why and how it relates to NIST, ISO and the DoD guidebook."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from jdub.standards import common, data as source
from jdub.standards.check import MARKS, PLACES, STATES

TITLE = "Apps by level"
LABELS = {"on": "On by default", "opt": "Off unless switched on", "job": "Pipeline jobs", "prod": "Production only"}
Rows = List[Dict[str, Any]]


def opened(book: Dict[str, Any], links: Dict[str, Dict[str, Any]]) -> str:
    """Say on which days the addresses of the page were opened.

    Inputs:
        book: the apps file.
        links: link id to link.
    Returns:
        One sentence: the day most were opened, and by name any that were opened on another day.
    Calls:
        common.day - Write a date the way the pages do.
    """
    used = {name for row in book["apps"] + book["brought"] for name in row.get("links") or []}
    by_day: Dict[str, List[str]] = {}
    for name in sorted(used):
        if links[name].get("kind") == "web":
            by_day.setdefault(links[name]["read"], []).append(links[name]["name"])
    main = max(by_day, key=lambda one: (len(by_day[one]), one)) if by_day else book["read"]
    text = f"Every address below was opened on {common.day(main)}"
    for later in sorted(day for day in by_day if day != main):
        names = sorted(by_day[later])
        text += ", except " + (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])
        text += f", which {'were' if len(names) > 1 else 'was'} opened on {common.day(later)}"
    return text + "."


def opening(book: Dict[str, Any], count: Counter, links: Dict[str, Dict[str, Any]]) -> List[Any]:
    """Write the first blocks of the page: what it is, and how far to trust it.

    Inputs:
        book: the apps file.
        count: how many apps are in each state.
        links: link id to link.
    Returns:
        The blocks.
    Calls:
        opened - Say on which days the addresses of the page were opened.
    """
    total = len(book["apps"])
    return [
        book["what"],
        (f"**Designed, not tested.** Of the {total} programs below, {count['built']} run in the first milestone and passed its acceptance run on one computer, "
         f"{count['in-sam']} are defined in SAM's pipeline (a job may be switched off, and the tables say which), {count['partly']} are partly built and "
         f"{count['designed']} are design only. The id of a control beside a program is a reading of what the program does for it. It never says the control "
         f"is met, and nobody has assessed any of it. The same data makes the [Standards and FedRAMP](STANDARDS.md) page."),
        opened(book, links),
    ]


def keys(book: Dict[str, Any], count: Counter) -> List[Any]:
    """Write how to read the page: the levels, the marks, the states and what fit means.

    Inputs:
        book: the apps file.
        count: how many apps are in each state.
    Returns:
        The blocks.
    Calls:
        common.table - Write a Markdown table.
    """
    return [
        "## How to read this page", book["how"],
        "### The levels", common.table(["Level", "Where it is"], [(f"`{place}`", book["places"][place]) for place in PLACES]),
        "### The marks", common.table(["Mark", "It means"], [(f"`{mark}`", book["marks"][mark]) for mark in MARKS]),
        "### The states", common.table(["State", "Apps", "It means"], [(f"`{state}`", count[state], book["states"][state]) for state in STATES]),
        "### How a standard is cited",
        "Each row names controls of NIST SP 800-53 Rev 5, controls of ISO/IEC 27002:2022 and activities of the DoD DevSecOps guidebook. The word in the Fit column says how.",
        common.table(["Fit", "It means"], [(f"`{fit}`", text) for fit, text in book["fits"].items()]),
    ]


def levels(book: Dict[str, Any]) -> List[Any]:
    """Write what runs at each level.

    Inputs:
        book: the apps file.
    Returns:
        The blocks: a heading, the place and a list for each level.
    Calls:
        None.
    """
    blocks: List[Any] = ["## What runs at each level",
                         "This is where the design runs each program, not what runs today. Each count says how many of the programs in the list are built today; the state of every program is in the tables below."]
    for place in PLACES:
        blocks += [f"### Level {place}", book["places"][place]]
        lines = []
        for mark in MARKS:
            rows = [row for row in book["apps"] if row["where"].get(place) == mark]
            if rows:
                built = sum(1 for row in rows if row["state"] == "built")
                lines.append(f"- **{LABELS[mark]} ({len(rows)}; {built} built today):** " + ", ".join(row["name"] for row in rows))
        blocks.append(lines)
    return blocks


def group(heading: Dict[str, Any], rows: Rows, data: source.Data, pipeline: Dict[str, Any]) -> List[Any]:
    """Write one group of apps as three tables and the notes under them.

    Inputs:
        heading: the group: its id, title and what it is about.
        rows: the apps of the group.
        data: what source.load gave.
        pipeline: the jobs of the pinned pipeline.
    Returns:
        The blocks.
    Calls:
        common.jobs_text - Say what the jobs of an app are in the pinned pipeline.
        common.human - Write an OSCAL control id the way NIST prints it.
        common.links_md - Write several links in a row.
        common.table - Write a Markdown table.
    """
    book = {x["id"]: x for x in data["links"]["links"]}
    with_jobs = any(row.get("jobs") for row in rows)
    where = [(f"**{r['name']}**", r["licence"], f"`{r['state']}`", *[r["where"].get(p, "") for p in PLACES]) + ((common.jobs_text(r.get("jobs", []), pipeline),) if with_jobs else ()) for r in rows]
    cites = [(f"**{r['name']}**", ", ".join(common.human(c) for c in r["nist"]), ", ".join(r["iso"]) or "-", "; ".join(r["dod"]) or "-", f"`{r['fit']}`",
              common.links_md(r["links"], book)) for r in rows]
    blocks: List[Any] = [f"### {heading['title']}", heading["about"],
                         common.table(["App", "What it does", "Why it is there"], [(f"**{r['name']}**", r["what"], r["why"]) for r in rows]),
                         common.table(["App", "Licence", "State", *PLACES] + (["SAM's pipeline jobs (stage, mode)"] if with_jobs else []), where),
                         common.table(["App", "NIST SP 800-53", "ISO 27002", "DoD guidebook", "Fit", "Documentation"], cites)]
    notes = [f"- **{r['name']}.** {r['note']}" for r in rows if r.get("note")]
    return blocks + ([notes] if notes else [])


def cited(data: source.Data) -> Dict[str, Dict[str, List[str]]]:
    """Collect which apps cite each control, ISO control and DoD activity.

    Inputs:
        data: what source.load gave.
    Returns:
        Three dictionaries, nist, iso and dod, from the id to the names of the apps that cite it.
    Calls:
        None.
    """
    found: Dict[str, Dict[str, List[str]]] = {"nist": {}, "iso": {}, "dod": {}}
    for row in data["apps"]["apps"]:
        for kind in found:
            for name in row[kind]:
                found[kind].setdefault(name, []).append(row["name"])
    return found


def appendix(data: source.Data) -> List[Any]:
    """Write the controls the apps cite, each with the apps that cite it.

    Inputs:
        data: what source.load gave.
    Returns:
        The blocks: a table for NIST, one for ISO and one for the DoD guidebook.
    Calls:
        cited - Collect which apps cite each control, ISO control and DoD activity.
        common.human - Write an OSCAL control id the way NIST prints it.
        common.table - Write a Markdown table.
    """
    found, phases = cited(data), list(data["dod"]["phases"])
    nist = [(common.human(c), data["nist"]["controls"][c][0], common.START[data["nist"]["controls"][c][1]], ", ".join(found["nist"][c])) for c in sorted(found["nist"], key=common.natural)]
    iso = [(c, data["iso"]["controls"][c][0], ", ".join(found["iso"][c])) for c in sorted(found["iso"], key=common.natural)]
    order = sorted(found["dod"], key=lambda e: (phases.index(e.split(": ", 1)[0]), data["dod"]["phases"][e.split(": ", 1)[0]].index(e.split(": ", 1)[1])))
    dod = [(e, ", ".join(found["dod"][e])) for e in order]
    return ["## The controls named on this page",
            f"{len(nist)} controls of NIST SP 800-53 Rev 5, {len(iso)} controls of ISO/IEC 27002:2022 and {len(dod)} activities of the DoD guidebook are cited above. Each is shown with the apps that cite it.",
            "### NIST SP 800-53 Rev 5", common.table(["Control", "Title", "Lowest NIST baseline", "Apps"], nist),
            "### ISO/IEC 27002:2022", common.table(["Control", "Title", "Apps"], iso),
            "### DoD DevSecOps activities", common.table(["Activity", "Apps"], dod)]


def page(root: Path, data: source.Data) -> str:
    """Write the whole apps page.

    Inputs:
        root: the repository folder (the pinned pipeline file is read from it).
        data: what source.load gave.
    Returns:
        The text of the page.
    Calls:
        common.Page - The lines of a Markdown page, built a block at a time with one blank line between blocks.
        Counter
        source.jobs - Read the jobs of the pinned shared pipeline.
        opening - Write the first blocks of the page: what it is, and how far to trust it.
        keys - Write how to read the page: the levels, the marks, the states and what fit means.
        levels - Write what runs at each level.
        group - Write one group of apps as three tables and the notes under them.
        common.table - Write a Markdown table.
        common.links_md - Write several links in a row.
        appendix - Write the controls the apps cite, each with the apps that cite it.
    """
    book, out = data["apps"], common.Page()
    count = Counter(row["state"] for row in book["apps"])
    out.put_blocks(f"# {TITLE}")
    pipeline, links = source.jobs(root), {x["id"]: x for x in data["links"]["links"]}
    out.put_blocks(*opening(book, count, links), *keys(book, count), *levels(book), "## The apps")
    for heading in book["groups"]:
        out.put_blocks(*group(heading, [r for r in book["apps"] if r["group"] == heading["id"]], data, pipeline))
    out.put_blocks("## What you bring yourself", "JDUB does not carry a container engine. One of these has to be on the computer first.",
            common.table(["Program", "Licence", "Why", "Note", "Documentation"], [(f"**{r['name']}**", r["licence"], r["why"], r.get("note", "-"), common.links_md(r["links"], links)) for r in book["brought"]]))
    out.put_blocks("## What this page does not say", [f"- {r['says']}" for r in book["gaps"]])
    out.put_blocks(*appendix(data))
    return out.text()
