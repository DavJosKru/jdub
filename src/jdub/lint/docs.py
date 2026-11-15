"""The documents check: every link works, every guide is in its index, and a guide for people does not point at source files."""
from __future__ import annotations

import re
from pathlib import Path
from typing import List

from jdub import lint
from jdub.settings import Settings

NAME = "docs"
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"```.*?```", re.DOTALL)
GUIDE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*\.md$")


def prose(path: Path) -> str:
    """Read a Markdown file without its fenced code blocks, which show examples and are not links.

    Inputs:
        path: the file.
    Returns:
        The text.
    Calls:
        FENCE.sub
    """
    return FENCE.sub("", path.read_text(encoding="utf-8", errors="replace"))


def broken_links(cfg: Settings) -> List[str]:
    """Find links to files that do not exist.

    Inputs:
        cfg: the settings.
    Returns:
        One problem for each. Links to a web address, a mail address or a heading of the same file are not looked at.
    Calls:
        lint.files - List the text files of the repository that match patterns, skipping the folders no check enters.
        LINK.findall
        prose - Read a Markdown file without its fenced code blocks, which show examples and are not links.
        re.match - matches a pattern at the start of text
        lint.relative - Write a path as the check messages show it.
    """
    problems = []
    for path in lint.files(cfg, ["*.md", "**/*.md"]):
        for target in LINK.findall(prose(path)):
            if re.match(r"^(https?:|mailto:|#)", target):
                continue
            there = (cfg.root / target.split("#")[0].lstrip("/")) if target.startswith("/") else (path.parent / target.split("#")[0])
            if not there.exists():
                problems.append(f"{lint.relative(cfg, path)}: the link {target} goes nowhere")
    return problems


def check(cfg: Settings) -> List[str]:
    """Check the links, the two indexes, the guides' names and titles, and the words a guide avoids.

    Inputs:
        cfg: the settings.
    Returns:
        The problems. docs/README.md must link every guide in docs, and docs/dev/README.md every record in docs/dev.
    Calls:
        broken_links - Find links to files that do not exist.
        lint.config - Read the settings of the checks.
        LINK.findall
        prose - Read a Markdown file without its fenced code blocks, which show examples and are not links.
        GUIDE.match
    """
    problems = broken_links(cfg)
    forbidden = [word.strip() for word in lint.config(cfg)["LINT_DOC_FORBIDDEN"].split(",") if word.strip()]
    for folder in (cfg.root / "docs", cfg.root / "docs" / "dev"):
        index = folder / "README.md"
        if not index.is_file():
            problems.append(f"{index.relative_to(cfg.root).as_posix()} is missing: it is the index of the folder")
            continue
        listed = set(LINK.findall(prose(index)))
        for page in sorted(folder.glob("*.md")):
            if page.name != "README.md" and page.name not in listed:
                problems.append(f"{index.relative_to(cfg.root).as_posix()} does not link {page.name}")
            if folder.name == "docs" and not GUIDE.match(page.name):
                problems.append(f"docs/{page.name}: the name must be letters, digits, dots, dashes and underscores (SAM lists the guides by their names)")
            if not page.read_text(encoding="utf-8").startswith("# "):
                problems.append(f"{page.relative_to(cfg.root).as_posix()}: the first line must be the title, '# ...'")
    for page in sorted((cfg.root / "docs").glob("*.md")):
        text = page.read_text(encoding="utf-8")
        problems += [f"docs/{page.name}: a guide for people must not say '{word}' (it names source files or build steps)" for word in forbidden if word in text]
    return problems
