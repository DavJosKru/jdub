"""Entry point of `python -m jdub`: check the Python version, then hand over to the command line."""
from __future__ import annotations

import sys


def start() -> int:
    """Run the command line, or say in plain words that Python is too old.

    Inputs:
        None.
    Returns:
        The exit code of the command.
    Calls:
        sys.stderr.write
        cli.main
    """
    if sys.version_info < (3, 10):
        sys.stderr.write("jdub: Python 3.10 or newer is needed, and this is %d.%d\n" % sys.version_info[:2])
        return 1
    from jdub import cli
    return cli.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(start())
