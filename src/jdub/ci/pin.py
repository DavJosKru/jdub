"""Pin the tools: look up the newest release of each, record the hash of what is downloaded and write the lock files.

`jdub ci pin` reads vars/tools.env (what is wanted: latest, or an exact tag) and writes vars/tools.lock (each program: its tag, its address and its SHA-256) and
vars/tools-python.lock (each Python tool: its version). It is for the person who builds JDUB and has a network: a release carries the lock files and never pins.
The hash is the one of the file the vendor serves the first time a tag is locked (trust on first use), so compare it with the vendor's own checksum when you need
more than that. Everything that uses the network is given to this module (the real one is in jdub/ci/tools.py), so the tests run without it.
"""
from __future__ import annotations

import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple, TypeVar
from urllib.parse import unquote

from jdub import JdubError, toolbox
from jdub.settings import Settings

ENV = "vars/tools.env"                  # what is wanted
PYTHON_FLOOR = "3.10"                   # the oldest Python of JDUB: a Python tool must install on it
TRIES = 3                               # how often a lookup or a download is tried, with a longer wait each time
PAUSE = 2.0                             # seconds
HEADER = f"# Written by jdub ci pin from {ENV}: do not edit by hand, change that file and run it again. Docs: docs/dev/TOOLS.md."
COLUMNS = "# name|tag|download url|sha256|path inside archive (- for a raw binary)"
T = TypeVar("T")


@dataclass(frozen=True)
class Want:
    """One line of vars/tools.env: name=version|address|path|repository."""

    name: str
    version: str     # latest, or the exact tag (the exact version for a Python tool)
    address: str     # the download, with {tag}, {version} and {minor} in it; the word pypi for a Python tool
    inner: str       # the file inside the download; empty for a file that is not in an archive
    repo: str        # OWNER/NAME on GitHub, when the address does not show it


@dataclass
class Net:
    """What pinning asks of the network: the real one is in jdub/ci/tools.py, and a test gives its own."""

    final_url: Callable[[str], str]                  # where the redirects of an address end
    json: Callable[[str], Mapping[str, object]]      # an address that answers with JSON
    download: toolbox.Fetch                          # an address into a file
    sleep: Callable[[float], None] = time.sleep


def real_net() -> Net:
    """Make the network that pinning uses: the one of jdub/ci/tools.py.

    Inputs:
        None.
    Returns:
        The lookups and the download, which use the internet.
    Calls:
        Net - What pinning asks of the network: the real one is in jdub/ci/tools.py, and a test gives its own.
    """
    from jdub.ci import tools
    return Net(tools.final_url, tools.json_of, tools.fetch)


def read_env(path: Path) -> List[Want]:
    """Read vars/tools.env.

    Inputs:
        path: the file.
    Returns:
        The tools, in the order of the file.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Want - One line of vars/tools.env: name=version|address|path|repository.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as bad:
        raise JdubError(f"{ENV} cannot be read: {bad}") from None
    found: List[Want] = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, equals, rest = line.partition("=")
        parts = [part.strip() for part in rest.split("|")]
        if not equals or not name.strip() or len(parts) < 2 or len(parts) > 4 or not parts[0] or not parts[1]:
            raise JdubError(f"{ENV} line {number}: write name=version|address|path|repository, with latest or a tag as the version (see the top of the file)")
        if any(name.strip() == other.name for other in found):
            raise JdubError(f"{ENV} line {number}: {name.strip()} is there twice")
        found.append(Want(name.strip(), parts[0], parts[1], parts[2] if len(parts) > 2 else "", parts[3] if len(parts) > 3 else ""))
    return found


def release_number(tag: str) -> str:
    """Take the version out of a tag: v1.2 gives 1.2, and docker-v29.9.2 gives 29.9.2.

    A tag with no v is its own version.

    Inputs:
        tag: the tag of a release.
    Returns:
        The version.
    Calls:
        re.sub - replaces pattern matches
    """
    return re.sub(r"^v", "", re.sub(r"^.*v([0-9])", r"\1", tag))


def fill(text: str, tag: str) -> str:
    """Put a tag into an address or a path: {tag}, {version} and {minor} are replaced.

    {version} is the tag without its v, and {minor} is the first two numbers of the version.

    Inputs:
        text: the address or the path.
        tag: the tag of the release.
    Returns:
        The text with the tag in it.
    Calls:
        release_number - Take the version out of a tag: v1.2 gives 1.2, and docker-v29.9.2 gives 29.9.2.
    """
    version = release_number(tag)
    return text.replace("{tag}", tag).replace("{version}", version).replace("{minor}", ".".join(version.split(".")[:2]))


def attempt(net: Net, call: Callable[[str], T], argument: str) -> T:
    """Try a lookup or a download up to TRIES times, waiting longer each time, and raise the last failure.

    Inputs:
        net: the network (its sleep is the wait).
        call: what to try.
        argument: what to give it.
    Returns:
        What the call returned.
    Calls:
        AssertionError
    """
    for number in range(TRIES):
        try:
            return call(argument)
        except (JdubError, OSError, ValueError):
            if number == TRIES - 1:
                raise
            net.sleep(PAUSE * (number + 1))
    raise AssertionError("unreachable")


def latest_tag(repo: str, net: Net) -> str:
    """Find the tag of the newest release of a GitHub repository.

    The page of the latest release redirects to it, and the API of GitHub says it when that fails.

    Inputs:
        repo: OWNER/NAME.
        net: the network.
    Returns:
        The tag, or an empty text when neither way found one.
    Calls:
        attempt - Try a lookup or a download up to TRIES times, waiting longer each time, and raise the last failure.
        unquote - Decode the %20 escapes of an address.
    """
    try:
        end = attempt(net, net.final_url, f"https://github.com/{repo}/releases/latest")
        if "/tag/" in end:
            return unquote(end.rsplit("/tag/", 1)[1])
    except (JdubError, OSError, ValueError):
        pass
    try:
        return str(attempt(net, net.json, f"https://api.github.com/repos/{repo}/releases/latest").get("tag_name") or "")
    except (JdubError, OSError, ValueError):
        return ""


def numbers(text: str) -> Optional[Tuple[int, ...]]:
    """Read a release number such as 3.10 or 1.2.3 as whole numbers.

    Inputs:
        text: the version.
    Returns:
        The numbers, or None when it holds anything else (a, b, rc, dev, post, a local part): those are not stable releases.
    Calls:
        re.fullmatch - matches a pattern against the whole text
    """
    text = text.strip()
    return tuple(int(part) for part in text.split(".")) if re.fullmatch(r"[0-9]+(\.[0-9]+)*", text) else None


def padded(left: Sequence[int], right: Sequence[int]) -> Tuple[Tuple[int, ...], Tuple[int, ...]]:
    """Give two release numbers the same length with zeros, so that 3.10 and 3.10.0 are equal.

    Inputs:
        left: one number.
        right: the other.
    Returns:
        Both, as tuples of the same length.
    Calls:
        None.
    """
    size = max(len(left), len(right))
    return tuple(left) + (0,) * (size - len(left)), tuple(right) + (0,) * (size - len(right))


def allows(spec: str, python: Tuple[int, ...]) -> bool:
    """Say whether a Requires-Python text lets a Python of this version in.

    The text is like >=3.9, >=3.8,<4, ~=3.8 or !=3.0.*.

    Inputs:
        spec: the text of the release.
        python: the version of Python, as numbers.
    Returns:
        True when every part of the text allows it; False when one does not, and for a text that cannot be read (old releases have some).
    Calls:
        re.fullmatch - matches a pattern against the whole text
        padded - Give two release numbers the same length with zeros, so that 3.10 and 3.10.0 are equal.
    """
    for clause in (part.strip() for part in spec.split(",")):
        if not clause:
            continue
        found = re.fullmatch(r"(~=|==|!=|<=|>=|<|>)\s*([0-9]+(?:\.[0-9]+)*)(\.\*)?", clause)
        if not found:
            return False
        operator, wanted = found.group(1), tuple(int(part) for part in found.group(2).split("."))
        have, want = padded(python, wanted)
        if found.group(3):
            if operator not in ("==", "!="):
                return False
            same = have[:len(wanted)] == wanted
            ok = same if operator == "==" else not same
        elif operator == "~=":
            ok = len(wanted) > 1 and have >= want and have[:len(wanted) - 1] == want[:len(wanted) - 1]
        else:
            ok = {"==": have == want, "!=": have != want, "<=": have <= want, ">=": have >= want, "<": have < want, ">": have > want}[operator]
        if not ok:
            return False
    return True


def newest(releases: Mapping[str, object], floor: str) -> str:
    """Find the newest stable release of a PyPI package that installs on the oldest Python of JDUB.

    Inputs:
        releases: the releases of the package as PyPI gives them: each version with the list of its files.
        floor: the oldest Python, such as 3.10.
    Returns:
        The version, or an empty text when none fits. Releases that are not stable, that are yanked, or that need another Python do not count.
    Calls:
        numbers - Read a release number such as 3.10 or 1.2.3 as whole numbers.
        allows - Say whether a Requires-Python text lets a Python of this version in.
        padded - Give two release numbers the same length with zeros, so that 3.10 and 3.10.0 are equal.
    """
    python = numbers(floor)
    best: Optional[Tuple[Tuple[int, ...], str]] = None
    for version, files in releases.items():
        parsed = numbers(version)
        usable = [one for one in files if isinstance(one, dict) and not one.get("yanked")] if isinstance(files, list) else []
        if parsed is None or python is None or not usable:
            continue
        if not any(not one.get("requires_python") or allows(str(one["requires_python"]), python) for one in usable):
            continue
        if best is not None:
            mine, theirs = padded(parsed, best[0])
            if mine <= theirs:
                continue
        best = (parsed, version)
    return best[1] if best else ""


def row(tool: toolbox.Tool) -> str:
    """Write a program as a line of the lock file.

    Inputs:
        tool: the program.
    Returns:
        name|tag|address|sha256|path inside the download.
    Calls:
        None.
    """
    return "|".join([tool.name, tool.tag, tool.url, tool.sha256, tool.inner])


def repository(want: Want) -> str:
    """Name the GitHub repository of a program: its fourth field, or the one its address shows.

    Inputs:
        want: the line of vars/tools.env.
    Returns:
        OWNER/NAME, or an empty text for an address that is not on GitHub and names no repository.
    Calls:
        re.match - matches a pattern at the start of text
    """
    found = re.match(r"https://github\.com/([^/]+/[^/]+)/", want.address)
    return want.repo or (found.group(1) if found else "")


def keep(want: Want, old: str, why: str, emit: Callable[[str], None]) -> Tuple[str, str]:
    """Deal with a tool that could not be resolved.

    One that is wanted as latest keeps the line that is locked, and a tag that was typed has nothing to fall back to.

    Inputs:
        want: the line of vars/tools.env.
        old: the line of the lock file now, or an empty text.
        why: what went wrong.
        emit: shows a line.
    Returns:
        (the line to lock and what to show in the table), or two empty texts when the tool is lost: then the lock files are not written.
    Calls:
        None.
    """
    if want.version == "latest" and old:
        emit(f"pin: {want.name}: {why}; the locked release stays")
        return old, "kept as it is locked"
    emit(f"pin: ERROR {want.name}: {why}" + ("" if want.version == "latest" else f" (you pinned {want.version}: there is no other one to take)"))
    return "", ""


def pin_program(want: Want, old: Optional[toolbox.Tool], net: Net, emit: Callable[[str], None], scratch: Path) -> Tuple[str, str]:
    """Resolve a program: its tag, its address and the hash of its download.

    Inputs:
        want: the line of vars/tools.env.
        old: the program as the lock file has it, or None.
        net: the network.
        emit: shows a line.
        scratch: a folder for the download.
    Returns:
        (the line to lock and what to show in the table); two empty texts when it could not be resolved. A release that is locked already is not downloaded again.
    Calls:
        row - Write a program as a line of the lock file.
        repository - Name the GitHub repository of a program: its fourth field, or the one its address shows.
        latest_tag - Find the tag of the newest release of a GitHub repository.
        keep - Deal with a tool that could not be resolved.
        fill - Put a tag into an address or a path: {tag}, {version} and {minor} are replaced.
        attempt - Try a lookup or a download up to TRIES times, waiting longer each time, and raise the last failure.
        toolbox.Tool - One program of the lock file: where to get it, its hash and where it is inside the download.
        toolbox.sha256_of - Hash a file as the lock files do.
    """
    old_line = row(old) if old else ""
    tag = want.version
    if want.version == "latest":
        found = repository(want)
        tag = latest_tag(found, net) if found else ""
        if not tag:
            return keep(want, old_line, f"could not look up the latest release of {found or 'a repository (give it in the fourth field)'}", emit)
    url, inner = fill(want.address, tag), fill(want.inner, tag) or "-"
    if old and (old.tag, old.url, old.inner) == (tag, url, inner):
        return old_line, tag
    emit(f"pin: downloading {want.name} {tag} to record its hash")
    target = scratch / want.name
    try:
        attempt(net, lambda address: net.download(address, target), url)
    except (JdubError, OSError) as bad:
        return keep(want, old_line, f"the download of {url} failed: {bad}", emit)
    return row(toolbox.Tool(want.name, tag, url, toolbox.sha256_of(target), inner)), f"{tag}  (new)"


def pin_python(want: Want, old: str, net: Net, emit: Callable[[str], None]) -> Tuple[str, str]:
    """Resolve a Python tool: the newest stable release that installs on the oldest Python of JDUB.

    A version that was typed is taken as it is.

    Inputs:
        want: the line of vars/tools.env.
        old: the line of the lock file now (name==version), or an empty text.
        net: the network.
        emit: shows a line.
    Returns:
        (the line to lock and what to show in the table); two empty texts when it could not be resolved.
    Calls:
        attempt - Try a lookup or a download up to TRIES times, waiting longer each time, and raise the last failure.
        newest - Find the newest stable release of a PyPI package that installs on the oldest Python of JDUB.
        keep - Deal with a tool that could not be resolved.
    """
    version = want.version
    if version == "latest":
        try:
            releases = attempt(net, net.json, f"https://pypi.org/pypi/{want.name}/json").get("releases")
            version = newest(releases, PYTHON_FLOOR) if isinstance(releases, dict) else ""
        except (JdubError, OSError, ValueError):
            version = ""
        if not version:
            return keep(want, old, f"no release that installs on Python {PYTHON_FLOOR} could be looked up", emit)
    return f"{want.name}=={version}", version


def write(path: Path, lines: List[str]) -> None:
    """Write a lock file whole: a new file is put in its place, so a failure leaves the old one.

    Inputs:
        path: the lock file.
        lines: its lines.
    Returns:
        Nothing.
    Calls:
        os.replace - moves a file over another, atomically
    """
    fresh = path.with_name(path.name + ".new")
    fresh.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    os.replace(fresh, path)


def pin(cfg: Settings, names: List[str], emit: Callable[[str], None], net: Optional[Net] = None) -> int:
    """Write vars/tools.lock and vars/tools-python.lock from vars/tools.env.

    Every tool wanted as latest gets its newest release; a release that is locked already is not downloaded again. Naming tools pins only those and leaves
    the lines of the others as they are. If one tool cannot be resolved nothing is written, so the lock files never lose a tool.

    Inputs:
        cfg: the settings.
        names: the tools to pin (default: all of them).
        emit: shows a line.
        net: the network (default: the internet; a test gives its own).
    Returns:
        0 when the lock files were written, 1 when they were not (and the reason is shown).
    Calls:
        read_env - Read vars/tools.env.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        real_net - Make the network that pinning uses: the one of jdub/ci/tools.py.
        toolbox.locked - Read both lock files of JDUB's tools.
        tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
        row - Write a program as a line of the lock file.
        pin_python - Resolve a Python tool: the newest stable release that installs on the oldest Python of JDUB.
        pin_program - Resolve a program: its tag, its address and the hash of its download.
        Path - builds a filesystem path
        write - Write a lock file whole: a new file is put in its place, so a failure leaves the old one.
    """
    wants = read_env(cfg.root / ENV)
    unknown = [name for name in names if name not in [want.name for want in wants]]
    if unknown:
        raise JdubError(f"{', '.join(unknown)} is not in {ENV}: it holds {', '.join(want.name for want in wants)}")
    net = net or real_net()
    old_programs, old_pythons = toolbox.locked(cfg)
    programs: List[str] = []
    pythons: List[str] = []
    table: List[str] = []
    lost: List[str] = []
    width = max([len(want.name) for want in wants] + [4])
    with tempfile.TemporaryDirectory(prefix="jdub-pin-") as scratch:
        for want in wants:
            python = want.address == "pypi"
            old = old_pythons.get(want.name, "") if python else (row(old_programs[want.name]) if want.name in old_programs else "")
            if names and want.name not in names and old:
                line, note = old, "kept as it is locked"
            elif python:
                line, note = pin_python(want, old, net, emit)
            else:
                line, note = pin_program(want, old_programs.get(want.name), net, emit, Path(scratch))
            if not line:
                lost.append(want.name)
                continue
            (pythons if python else programs).append(line)
            table.append(f"{want.name:<{width}} {want.version:<9} {note}")
    emit("\n".join(["", f"{'TOOL':<{width}} {'WANTED':<9} LOCKED", *table]))
    if lost:
        emit(f"pin: the lock files are NOT written, because {', '.join(lost)} could not be resolved (see above)")
        return 1
    write(cfg.root / toolbox.LOCK, [HEADER, COLUMNS, *programs])
    write(cfg.root / toolbox.PYTHON_LOCK, [HEADER, *pythons])
    emit(f"pin: wrote {toolbox.LOCK} ({len(programs)} programs) and {toolbox.PYTHON_LOCK} ({len(pythons)} Python tools)")
    return 0
