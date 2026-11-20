#!/usr/bin/env python3
"""Write docs/APPS.md and docs/STANDARDS.md from the data files in docs/data, or check that they are what the data makes.

    python3 scripts/gen_standards.py            check the data, then write the two pages (a page that is already right is left alone)
    python3 scripts/gen_standards.py --check    change nothing; print what is wrong and exit 1 when the data or a page is not right

The pages are made, never edited: change the data and run this. The same check runs as `jdub lint standards`.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from jdub import JdubError  # noqa: E402
from jdub.standards import data as source, pages, verify  # noqa: E402


def main(argv: Optional[List[str]] = None) -> int:
    """Check the data and write the pages, or only check.

    Inputs:
        argv: the words after the script's name; --check changes nothing.
    Returns:
        0 when everything is right (and, without --check, written), 1 when the data or a page is wrong, 2 when the words are not understood.
    Calls:
        source.present - Say whether the repository has the data of the standards pages at all.
        verify.everything - Check the data, and when it is sound, the two pages.
        source.load - Read the six data files.
        verify.problems - Check the data files.
        pages.write - Write both pages into docs.
    """
    words = list(sys.argv[1:] if argv is None else argv)
    if words not in ([], ["--check"]):
        print(__doc__)
        return 2
    if not source.present(ROOT):
        print("docs/data/apps.json is not there: there is nothing to make the pages from")
        return 1
    try:
        if words:
            found = verify.everything(ROOT)
        else:
            data = source.load(ROOT)
            found = verify.problems(ROOT, data)
            if not found:
                for name in pages.write(ROOT, data):
                    print(f"wrote docs/{name}")
    except JdubError as bad:
        found = [str(bad)]
    for line in found:
        print(line)
    print("standards: OK" if not found else f"standards: {len(found)} problem(s)")
    return 0 if not found else 1


if __name__ == "__main__":
    raise SystemExit(main())
