#!/usr/bin/env python3
"""Pin the pipeline JDUB shares with SAM: write pipelines/shared/PINNED from the files as they are now (Python 3.10+, standard library only).

    python3 scripts/pin_pipeline.py            write the pin file
    python3 scripts/pin_pipeline.py --check    only check it (the same as: jdub lint pin)

Run it after taking a newer pipeline over from SAM on purpose: copy the new pipeline.env into pipelines/shared/, update
pipelines/definition.yaml for any job that is new, then run this and read the difference in Git before you commit it. The tools are not part of it: they are
JDUB's own list (vars/tools.env).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from jdub import settings  # noqa: E402  (the path above makes it importable)
from jdub.lint import pin  # noqa: E402


def main(argv: list) -> int:
    """Write the pin file, or check it.

    Inputs:
        argv: the words after the program name.
    Returns:
        0 when done or when the check passes, else 1.
    Calls:
        settings.load
        Path - builds a filesystem path
        pin.check
        pin.write
    """
    cfg = settings.load(Path(__file__).resolve().parent.parent)
    if "--check" in argv:
        problems = pin.check(cfg)
        print("\n".join(problems) if problems else "pin: OK")
        return 1 if problems else 0
    print(f"wrote {pin.write(cfg)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
