"""The one use of the network in the pipeline: it downloads the programs of vars/tools.lock.

What is downloaded and how it is checked and put in place is jdub/toolbox.py, which the program of a release carries too. A release does not carry this
file: a computer that runs JDUB gets the same programs from a folder of downloads instead, and never asks the internet. Every download is checked against
its hash before it is used, and a download is kept under that hash, so a second run fetches nothing.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess  # noqa: S404  (a Python tool is installed with pip, which toolbox.py starts)
import urllib.request
from pathlib import Path
from typing import Callable, Mapping, List, Optional

from jdub import JdubError, toolbox
from jdub.settings import Settings


def fetch(url: str, dest: Path) -> None:
    """Download a file.

    Inputs:
        url: the address (https, or file for a test).
        dest: where to write it.
    Returns:
        Nothing.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        urllib.request.urlopen
        open
        shutil.copyfileobj
    """
    if not url.startswith(("https://", "file://")):
        raise JdubError(f"{url} is not an https address: the pipeline downloads nothing else")
    try:
        with urllib.request.urlopen(url, timeout=120) as reply, open(dest, "wb") as out:    # noqa: S310  (https or file only, checked above)
            shutil.copyfileobj(reply, out)
    except OSError as bad:
        raise JdubError(f"the download of {url} failed: {bad}") from None


def listens(host: str, port: int, seconds: float) -> bool:
    """Say whether something accepts a connection at a host and a port (nothing is sent through it).

    Inputs:
        host: the name or address of the computer.
        port: the port.
        seconds: how long the connection may take.
    Returns:
        True when the connection was made, False when it was refused, timed out or could not be tried.
    Calls:
        socket.create_connection - opens a network connection
    """
    try:
        with socket.create_connection((host, port), timeout=seconds):
            return True
    except (OSError, ValueError, OverflowError):
        return False


def final_url(url: str) -> str:
    """Follow the redirects of an address and say where they end.

    The page of the latest release of a project ends at the page of its tag.

    Inputs:
        url: the address (https).
    Returns:
        The address that the answer came from. The page itself is not read.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        urllib.request.urlopen
    """
    if not url.startswith("https://"):
        raise JdubError(f"{url} is not an https address: the pipeline looks up nothing else")
    try:
        with urllib.request.urlopen(url, timeout=60) as reply:      # noqa: S310  (https only, checked above)
            return str(reply.geturl())
    except OSError as bad:
        raise JdubError(f"the lookup of {url} failed: {bad}") from None


def json_of(url: str) -> Mapping[str, object]:
    """Fetch an address that answers with JSON: the API of GitHub, or PyPI.

    GITHUB_TOKEN, when there is one, goes to GitHub only, so that the limit for strangers does not stop it.

    Inputs:
        url: the address (https).
    Returns:
        What it said, as a dictionary.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        os.environ.get - reads an environment variable
        urllib.request.urlopen
        urllib.request.Request
        json.loads - parses JSON text
    """
    if not url.startswith("https://"):
        raise JdubError(f"{url} is not an https address: the pipeline looks up nothing else")
    headers = {"Accept": "application/json"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as reply:      # noqa: S310  (https only, checked above)
            said = json.loads(reply.read().decode("utf-8"))
    except (OSError, ValueError) as bad:
        raise JdubError(f"the lookup of {url} failed: {bad}") from None
    if not isinstance(said, dict):
        raise JdubError(f"{url} did not answer with a JSON object")
    return said


def install(cfg: Settings, names: List[str], env: Mapping[str, str], emit: Callable[[str], None], get: Optional[toolbox.Fetch] = None,
            run: Optional[Callable[..., "subprocess.CompletedProcess[str]"]] = None) -> int:
    """Install the tools that are named, downloading what is not there yet.

    Inputs:
        cfg: the settings.
        names: the tools.
        env: the environment.
        emit: shows a line.
        get: downloads a file (a test replaces it).
        run: starts a program (a test replaces it).
    Returns:
        0 when the tools are there, 127 when they could not be put there (and the reason is shown).
    Calls:
        toolbox.install - Install the tools that are named.
    """
    return toolbox.install(cfg, names, env, emit, get or fetch, run)
