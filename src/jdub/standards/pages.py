"""Make the two pages from the data, write them into docs, and say which pages in docs are not what the data makes."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

from jdub.standards import data as source, render_apps, render_standards

NAMES = ("APPS.md", "STANDARDS.md")


def make(root: Path, data: source.Data) -> Dict[str, str]:
    """Make both pages.

    Inputs:
        root: the repository folder.
        data: what source.load gave, which must have passed the checks.
    Returns:
        The file name of each page to its text.
    Calls:
        render_apps.page - Write the whole apps page.
        render_standards.page - Write the whole standards page.
    """
    return {"APPS.md": render_apps.page(root, data), "STANDARDS.md": render_standards.page(data)}


def stale(root: Path, data: source.Data) -> List[str]:
    """Name the pages in docs that are not what the data makes.

    Inputs:
        root: the repository folder.
        data: what source.load gave, which must have passed the checks.
    Returns:
        One problem for each page that is missing or different.
    Calls:
        make - Make both pages.
    """
    out = []
    for name, text in make(root, data).items():
        path = root / "docs" / name
        if not path.is_file():
            out.append(f"docs/{name} is missing: the data makes it, and the page script writes it (scripts/gen_standards.py)")
        elif path.read_text(encoding="utf-8") != text:
            out.append(f"docs/{name} is not what the data in docs/data makes: write it again with scripts/gen_standards.py, and do not edit it by hand")
    return out


def write(root: Path, data: source.Data) -> List[str]:
    """Write both pages into docs.

    Inputs:
        root: the repository folder.
        data: what source.load gave, which must have passed the checks.
    Returns:
        The names of the pages that changed.
    Calls:
        make - Make both pages.
    """
    changed = []
    for name, text in make(root, data).items():
        path = root / "docs" / name
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            changed.append(name)
    return changed
