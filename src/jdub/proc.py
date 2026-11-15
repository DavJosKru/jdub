"""Run an outside program and give back what it said: one small function, so tests can replace it."""
from __future__ import annotations

import subprocess
from typing import Mapping, NamedTuple, Optional, Sequence

NOT_FOUND = 127     # the program is not installed
TIMED_OUT = 124     # the program did not finish in time


class Result(NamedTuple):
    """What a program did: its exit code and the text it wrote."""

    code: int
    out: str
    err: str


def run(argv: Sequence[str], timeout: Optional[float] = None, stdin: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None) -> Result:
    """Run a program and wait for it.

    Inputs:
        argv: the program and its words.
        timeout: seconds to wait; None waits for ever.
        stdin: text to write to the program's input.
        env: the environment to give it (default: this one).
    Returns:
        The Result. A program that is not installed gives code 127 and a program that takes too long gives code 124, so a caller never has to
        catch an exception to find out.
    Calls:
        subprocess.run - runs an outside command and waits
        Result - What a program did: its exit code and the text it wrote.
    """
    try:
        done = subprocess.run(list(argv), input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=dict(env) if env is not None else None)
    except FileNotFoundError:
        return Result(NOT_FOUND, "", f"{argv[0]}: not found")
    except subprocess.TimeoutExpired as late:
        text = late.stdout.decode("utf-8", "replace") if isinstance(late.stdout, bytes) else (late.stdout or "")
        return Result(TIMED_OUT, text, f"{argv[0]}: did not finish in {timeout:g} seconds")
    except OSError as bad:
        return Result(NOT_FOUND, "", f"{argv[0]}: {bad}")
    return Result(done.returncode, done.stdout or "", done.stderr or "")


def missing_tool(done: Result) -> bool:
    """Say whether a command failed because the program is not in the image.

    Inputs:
        done: what the command gave.
    Returns:
        True for exit codes 126 and 127 and for the words every runtime uses when it cannot find a program.
    Calls:
        None.
    """
    said = (done.err + done.out).lower()
    return done.code in (126, 127) or "executable file not found" in said or "applet not found" in said or "not found in $path" in said
