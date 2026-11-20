"""Check every data file of the standards pages, and say whether the pages in docs are what the data makes."""
from __future__ import annotations

from pathlib import Path
from typing import List

from jdub import JdubError
from jdub.standards import check, check_fedramp, data as source, pages


def problems(root: Path, data: source.Data) -> List[str]:
    """Check the data files.

    Inputs:
        root: the repository folder.
        data: what source.load gave.
    Returns:
        The problems of the vocabulary, the links, the apps and the FedRAMP file; empty when the data is sound.
    Calls:
        check.vocabulary - Check that the files use the words this program knows: the places, marks, states and fits, and the schema names.
        check.links - Check the list of links: each one was opened, each one that is used is there, and each one that is there is used.
        check.apps - Check the apps file: its groups, every row, the programs you bring and the gaps.
        check_fedramp.problems - Check the whole FedRAMP file.
    """
    out = check.vocabulary(data)
    if out:
        return out
    return check.links(root, data) + check.apps(root, data) + check_fedramp.problems(data)


def everything(root: Path) -> List[str]:
    """Check the data, and when it is sound, the two pages.

    Inputs:
        root: the repository folder.
    Returns:
        The problems; a page is compared only when the data has none, since a page cannot be made from a broken file.
    Calls:
        source.present - Say whether the repository has the data of the standards pages at all.
        source.load - Read the six data files.
        problems - Check the data files.
        pages.stale - Name the pages in docs that are not what the data makes.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if not source.present(root):
        return []
    try:
        data = source.load(root)
        found = problems(root, data)
        return found if found else pages.stale(root, data)
    except (KeyError, TypeError, AttributeError) as bad:
        raise JdubError(f"docs/data holds a file of the wrong shape: {bad!r}") from bad
