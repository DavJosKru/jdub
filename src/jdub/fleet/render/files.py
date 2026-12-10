"""Writing a plan into a folder: the same files every time, a manifest of them, and a way to ask whether the folder is up to date."""
from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from jdub import JdubError
from jdub.fleet.render.model import Plan

MANIFEST = "MANIFEST.sha256"
LINE = re.compile(r"^([0-9a-f]{64})  (\S.*)$")


@dataclass
class Diff:
    """What a write changes, or would change: the files it adds, the files whose text differs, the files it takes away, and how many stay as they are."""

    added: List[str] = field(default_factory=list)
    changed: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    same: int = 0

    @property
    def clean(self) -> bool:
        """Say whether the folder already holds exactly what the plan says.

        Inputs:
            None.
        Returns:
            True when no file would be added, changed or removed.
        Calls:
            None.
        """
        return not (self.added or self.changed or self.removed)


def manifest(files: Dict[str, str]) -> str:
    """Write the manifest of a set of files in the form that `sha256sum -c` reads.

    Inputs:
        files: the text of each file, by path; the manifest does not list itself.
    Returns:
        One line for each file in alphabetical order: the SHA-256 of its text, two spaces, and its path.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
    """
    return "".join(f"{hashlib.sha256(text.encode('utf-8')).hexdigest()}  {path}\n" for path, text in sorted(files.items()))


def previous(folder: Path) -> Optional[Dict[str, str]]:
    """Read the manifest that an earlier render left in a folder.

    Inputs:
        folder: the folder.
    Returns:
        Path to digest, or None when the folder has no manifest. A line that is not a digest and a path, or a path that leaves the folder, is an error.
    Calls:
        LINE.match
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    where = folder / MANIFEST
    if not where.is_file():
        return None
    found: Dict[str, str] = {}
    for number, line in enumerate(where.read_text(encoding="utf-8").splitlines(), 1):
        got = LINE.match(line)
        if not got or got[2].startswith("/") or ".." in got[2].split("/"):
            raise JdubError(f"{where} line {number} is not a SHA-256 and a path inside the folder: JDUB did not write this file, so it will not change the folder")
        found[got[2]] = got[1]
    return found


def compare(plan: Plan, folder: Path) -> Diff:
    """Say what writing a plan into a folder would change.

    Inputs:
        plan: the files.
        folder: where they go.
    Returns:
        The Diff. A folder that holds files and no manifest is not JDUB's, and a link in the way is not written through: both are errors.
    Calls:
        manifest - Write the manifest of a set of files in the form that `sha256sum -c` reads.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        previous - Read the manifest that an earlier render left in a folder.
        Diff - What a write changes, or would change: the files it adds, the files whose text differs, the files it takes away, and how many stay as they are.
    """
    files = dict(plan.files)
    files[MANIFEST] = manifest(plan.files)
    if folder.exists() and not folder.is_dir():
        raise JdubError(f"{folder} is not a folder")
    old = previous(folder)
    if old is None and folder.is_dir() and any(folder.iterdir()):
        raise JdubError(f"{folder} holds files and no {MANIFEST}, so JDUB did not make it and will not write into it: name an empty folder or one that does not exist yet")
    diff = Diff()
    for path, text in sorted(files.items()):
        target = folder / path
        if any(part.is_symlink() for part in [target, *target.parents] if folder in part.parents or part == target):
            raise JdubError(f"{target} is, or lies in, a link: JDUB does not write through links")
        if not target.is_file():
            diff.added.append(path)
        elif target.read_bytes() != text.encode("utf-8"):
            diff.changed.append(path)
        else:
            diff.same += 1
    diff.removed = sorted(path for path in old or {} if path not in files and (folder / path).is_file())
    return diff


def put(target: Path, text: str) -> None:
    """Write one file so that nobody ever reads half of it: to a name beside it, then over it.

    Inputs:
        target: the file.
        text: what it holds.
    Returns:
        Nothing.
    Calls:
        os.replace - moves a file over another, atomically
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    part.write_bytes(text.encode("utf-8"))
    os.replace(part, target)


def write(plan: Plan, folder: Path) -> Diff:
    """Write a plan into a folder, then take away what an earlier render wrote and this one does not.

    What is new or different is written first, then the manifest, and then what an earlier render wrote and this one does not is taken away.

    Inputs:
        plan: the files.
        folder: where they go; it is made when it is not there.
    Returns:
        The Diff of what was done.
    Calls:
        compare - Say what writing a plan into a folder would change.
        manifest - Write the manifest of a set of files in the form that `sha256sum -c` reads.
        put - Write one file so that nobody ever reads half of it: to a name beside it, then over it.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    diff = compare(plan, folder)
    files = dict(plan.files)
    files[MANIFEST] = manifest(plan.files)
    try:
        for path in sorted(set(diff.added + diff.changed) - {MANIFEST}):
            put(folder / path, files[path])
        for path in diff.removed:
            (folder / path).unlink()
            for parent in (folder / path).parents:
                if parent == folder or any(parent.iterdir()):
                    break
                parent.rmdir()
        if MANIFEST in diff.added + diff.changed:
            put(folder / MANIFEST, files[MANIFEST])
    except OSError as bad:
        raise JdubError(f"JDUB could not write into {folder}: {bad}") from None
    return diff
