"""Small helpers that both page writers share: control ids as NIST prints them, tables, links, dates and the lines of a page."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Sequence, Tuple, Union

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
START = {"L": "Low", "M": "Moderate", "H": "High", "-": "none of the three"}
Block = Union[str, List[str]]


def human(control: str) -> str:
    """Write an OSCAL control id the way NIST prints it.

    Inputs:
        control: the id, such as ac-2.1.
    Returns:
        For example AC-2(1); ac-2 gives AC-2.
    Calls:
        None.
    """
    base, _, enhancement = control.partition(".")
    return base.upper() + (f"({enhancement})" if enhancement else "")


def natural(text: str) -> List[Tuple[int, int, str]]:
    """Make a sort key that puts A.5.2 before A.5.10 and ac-2 before ac-10.

    Inputs:
        text: an id.
    Returns:
        A list that compares numbers as numbers and the rest as text.
    Calls:
        re.split - splits text on a pattern
    """
    return [(0, int(part), "") if part.isdigit() else (1, 0, part) for part in re.split(r"(\d+)", text) if part]


def cell(text: Any) -> str:
    """Make text fit in one cell of a table.

    Inputs:
        text: anything; it is written as text.
    Returns:
        The words on one line, with a bar written as \\| so that it does not end the cell.
    Calls:
        None.
    """
    return " ".join(str(text).split()).replace("|", "\\|")


def table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> List[str]:
    """Write a Markdown table.

    Inputs:
        headers: the column names.
        rows: the cells of each row.
    Returns:
        The lines of the table.
    Calls:
        cell - Make text fit in one cell of a table.
    """
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return lines


def day(iso: str) -> str:
    """Write a date the way the pages do.

    Inputs:
        iso: a date as 2026-11-16.
    Returns:
        For example 16 Nov 2026.
    Calls:
        None.
    """
    year, month, date = iso.split("-")
    return f"{int(date)} {MONTHS[int(month) - 1]} {year}"


def link(entry: Dict[str, Any]) -> str:
    """Write one link of docs/data/links.json as Markdown.

    Inputs:
        entry: the link: a web address or a guide of this repository.
    Returns:
        The link text and the address, in the Markdown way.
    Calls:
        None.
    """
    return f"[{entry['name']}]({entry['url'] if entry['kind'] == 'web' else entry['path']})"


def links_md(ids: Iterable[str], book: Dict[str, Dict[str, Any]]) -> str:
    """Write several links in a row.

    Inputs:
        ids: ids of links.
        book: link id to link.
    Returns:
        The links, apart by semicolons; a dash when there are none.
    Calls:
        link - Write one link of docs/data/links.json as Markdown.
    """
    return "; ".join(link(book[name]) for name in ids) or "-"


def jobs_text(names: Iterable[str], pipeline: Dict[str, Tuple[str, str]]) -> str:
    """Say what the jobs of an app are in the pinned pipeline.

    Inputs:
        names: job names.
        pipeline: job name to (stage, mode) from the pinned pipeline file.
    Returns:
        For example grype (scan-image, gate); a dash when there are none.
    Calls:
        None.
    """
    return "; ".join(f"{name} ({pipeline[name][0]}, {pipeline[name][1]})" for name in names) or "-"


class Page:
    """The lines of a Markdown page, built a block at a time with one blank line between blocks."""

    def __init__(self) -> None:
        """Start an empty page.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.lines: List[str] = []

    def put_blocks(self, *blocks: Block) -> None:
        """Add blocks, each one a line or a list of lines.

        Inputs:
            blocks: what to add.
        Returns:
            Nothing.
        Calls:
            self.lines.append
        """
        for block in blocks:
            self.lines += block if isinstance(block, list) else [block]
            self.lines.append("")

    def text(self) -> str:
        """Give the page as text.

        Inputs:
            None.
        Returns:
            The lines with a newline at the end of each, and no blank line at the end of the page.
        Calls:
            None.
        """
        lines = list(self.lines)
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines) + "\n"
