"""Reading a release folder the way the installer does: the list of hashes, the manifest, the program archive, the seeds, the signature and the key."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from jdub import seed
from jdub.release import INSTALLER, KEY, MANIFEST, PROGRAM, SIGNATURE, SUMS, TOOLS, tools_part

LINE = re.compile(r"([0-9a-f]{64}) [ *](\S.*)")
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
VERSION_LINE = re.compile(r'^VERSION = "([^"]+)"', re.MULTILINE)


def fingerprint(path: Path) -> str:
    """Name a public key by the SHA-256 of its file.

    This is what a person compares with the fingerprint that is published apart from the release.

    Inputs:
        path: the key file.
    Returns:
        64 hex digits; `sha256sum cosign.pub` prints the same, and the first 16 are what a person is asked to compare.
    Calls:
        seed.sha256_file
    """
    return seed.sha256_file(path)


def parse_sums(text: str) -> Tuple[Dict[str, str], List[str]]:
    """Read a list of hashes in the form `sha256sum -c` reads.

    Inputs:
        text: the lines of "hash  name".
    Returns:
        (the hash of each name, the problems: a line that is not of the form, a name that could leave the folder, a name twice).
    Calls:
        LINE.fullmatch
        SAFE.fullmatch
    """
    found: Dict[str, str] = {}
    problems: List[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        match = LINE.fullmatch(line)
        if not match:
            problems.append(f"{SUMS} line {number} is not of the form 'hash  name'")
        elif not SAFE.fullmatch(match[2]) or match[2] in (SUMS, SIGNATURE):
            problems.append(f"{SUMS} line {number} names {match[2]!r}, which is not a file name of a release")
        elif match[2] in found:
            problems.append(f"{SUMS} names {match[2]} twice")
        else:
            found[match[2]] = match[1]
    return found, problems


def signature_problem(folder: Path) -> Optional[str]:
    """Check the signature of the list of hashes with the public key of the release.

    OpenSSL does it, and needs no network.

    Inputs:
        folder: the release folder, holding SHA256SUMS, SHA256SUMS.sig and cosign.pub.
    Returns:
        None when the signature is right, else what is wrong with it.
    Calls:
        base64.b64decode - decodes base64 text
        tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
        Path - builds a filesystem path
        subprocess.run - runs an outside command and waits
    """
    try:
        raw = base64.b64decode((folder / SIGNATURE).read_bytes())
    except (binascii.Error, OSError):
        return f"{SIGNATURE} cannot be read as the base64 text cosign writes"
    with tempfile.TemporaryDirectory() as scratch:
        decoded = Path(scratch) / "signature"
        decoded.write_bytes(raw)
        try:
            done = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(folder / KEY), "-signature", str(decoded), str(folder / SUMS)],
                                  capture_output=True, text=True, check=False)
        except OSError:
            return "openssl is not on this computer, so the signature cannot be checked"
    return None if done.returncode == 0 else f"{SIGNATURE} is not a signature of {SUMS} made by the key {KEY} of this release"


def program_problems(folder: Path, manifest: Dict[str, Any]) -> List[str]:
    """Read the program archive and say what is wrong with it.

    Inputs:
        folder: the release folder.
        manifest: RELEASE.json.
    Returns:
        The problems: an entry outside the one folder, a link or device, the jdub command missing or not runnable, a different number of files than the
        manifest says, or a version inside that is not the release's.
    Calls:
        tarfile.open - opens a tar archive
        Path - builds a filesystem path
        VERSION_LINE.findall
    """
    name, top, found, count = manifest["program"]["name"], manifest["program"]["folder"], [], 0
    seen: Dict[str, int] = {}
    inside = ""
    try:
        with tarfile.open(folder / name, "r:gz") as tar:
            for member in tar:
                parts = Path(member.name).parts
                if not parts or parts[0] != top or ".." in parts or member.name.startswith("/"):
                    found.append(f"{name} holds {member.name}, which is outside its one folder, {top}")
                elif not (member.isfile() or member.isdir()):
                    found.append(f"{name} holds {member.name}, which is a link or a device and not a file")
                count += member.isfile()
                seen[member.name] = member.mode
                if member.name == f"{top}/src/jdub/__init__.py":
                    inside = tar.extractfile(member).read().decode("utf-8", "replace")  # type: ignore[union-attr]
    except (tarfile.TarError, OSError, EOFError) as bad:
        return [f"{name} cannot be read as a tar.gz archive ({bad})"]
    if not seen.get(f"{top}/jdub", 0) & 0o111:
        found.append(f"{name} has no runnable {top}/jdub")
    if count != manifest["program"]["files"]:
        found.append(f"{name} holds {count} files and {MANIFEST} says {manifest['program']['files']}")
    versions = VERSION_LINE.findall(inside)
    if versions != [manifest["version"]]:
        found.append(f"{name} holds the program of version {versions[0] if versions else 'none'} and the release is version {manifest['version']}")
    return found


def seed_problems(folder: Path, manifest: Dict[str, Any], sums: Dict[str, str]) -> List[str]:
    """Say what is wrong with the seeds of a release.

    A part that is not listed, parts that do not join into the file the manifest hashes, a different SEED.json.

    Inputs:
        folder: the release folder.
        manifest: RELEASE.json.
        sums: the hashes of SHA256SUMS.
    Returns:
        The problems.
    Calls:
        json.loads - parses JSON text
        hashlib.sha256 - hashes bytes with SHA-256
    """
    found: List[str] = []
    for entry in manifest["seeds"]:
        label = f"the seed of {entry['arch']}"
        try:
            made = json.loads((folder / entry["manifest"]["name"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found.append(f"{label} has no readable {entry['manifest']['name']}")
            continue
        if sums.get(entry["manifest"]["name"]) != entry["manifest"]["sha256"]:
            found.append(f"{entry['manifest']['name']} is not the file {MANIFEST} describes")
        if made.get("arch") != entry["arch"] or made.get("jdub") != manifest["version"]:
            found.append(f"{label} was built for {made.get('arch')} by JDUB {made.get('jdub')}")
        for name, item in sorted(entry["files"].items()):
            whole, total = hashlib.sha256(), 0
            for part in item["parts"]:
                if sums.get(part["name"]) != part["sha256"]:
                    found.append(f"{part['name']} is not listed in {SUMS} with the hash {MANIFEST} gives it")
                    continue
                try:
                    with (folder / part["name"]).open("rb") as handle:
                        for block in iter(lambda: handle.read(1 << 20), b""):
                            whole.update(block)
                            total += len(block)
                except OSError:
                    found.append(f"{part['name']} cannot be read")
            if whole.hexdigest() != item["sha256"] or total != item["bytes"]:
                found.append(f"the parts of {name} in {label} do not join into the file {MANIFEST} describes")
            if (made.get("files") or {}).get(name, {}).get("sha256") != item["sha256"]:
                found.append(f"{name} in {label} is not the file its SEED.json describes")
    return found


def shape(manifest: Any) -> List[str]:
    """Say what is missing from RELEASE.json before anything is read from it.

    Inputs:
        manifest: what json parsed.
    Returns:
        The problems; empty when every field that the other checks read is there.
    Calls:
        PROGRAM.format
        TOOLS.format
    """
    if not isinstance(manifest, dict) or manifest.get("schemaVersion") != 1:
        return [f"{MANIFEST} is not a manifest of schema version 1"]
    found = [f"{MANIFEST} has no {name}" for name in ("version", "program", "installer", "seeds", "source") if name not in manifest]
    if found:
        return found
    try:
        if manifest["program"]["name"] != PROGRAM.format(version=manifest["version"]):
            found.append(f"{MANIFEST} names the program {manifest['program']['name']}, and the program of version {manifest['version']} is {PROGRAM.format(version=manifest['version'])}")
        if manifest["installer"]["name"] != INSTALLER:
            found.append(f"{MANIFEST} names the installer {manifest['installer']['name']}, and it is {INSTALLER}")
        for entry in manifest["seeds"]:
            if not (entry["arch"] and entry["manifest"]["name"] and all(item["parts"] for item in entry["files"].values())):
                found.append(f"{MANIFEST} describes a seed that has no parts")
        manifest["program"]["files"], manifest["program"]["folder"], manifest["source"]["commit"]
        carried = manifest.get("tools")
        if carried and (carried["name"] != TOOLS.format(version=manifest["version"]) or not carried["sha256"] or not isinstance(carried["locks"], dict) or not isinstance(carried["python"], list)):
            found.append(f"{MANIFEST} describes the tools file as {carried['name']}, and the tools file of version {manifest['version']} is {TOOLS.format(version=manifest['version'])}")
        if manifest.get("key") and (manifest["key"]["name"] != KEY or not manifest["key"]["sha256"]):
            found.append(f"{MANIFEST} describes the key as {manifest['key']['name']}, and it is {KEY}")
    except (KeyError, TypeError, AttributeError):
        found.append(f"{MANIFEST} lacks a field that every release has")
    return found


def trust(folder: Path, manifest: Dict[str, Any], wanted: str, require: bool) -> Tuple[List[str], List[str]]:
    """Check the signature, and the key against the fingerprint that was published apart.

    Inputs:
        folder: the release folder.
        manifest: RELEASE.json.
        wanted: the fingerprint the person was given: 16 or more hex digits, with or without colons and spaces; empty compares nothing.
        require: True makes a release with no signature a problem and not a note.
    Returns:
        (problems, notes).
    Calls:
        fingerprint - Name a public key by the SHA-256 of its file.
        re.sub - replaces pattern matches
        signature_problem - Check the signature of the list of hashes with the public key of the release.
    """
    problems: List[str] = []
    notes: List[str] = []
    has_key, has_sig = (folder / KEY).is_file(), (folder / SIGNATURE).is_file()
    prints = fingerprint(folder / KEY) if has_key else ""
    if has_key and not manifest.get("key"):
        problems.append(f"{KEY} is in the folder and {MANIFEST} does not describe it")
    if manifest.get("key") and not has_key:
        problems.append(f"{MANIFEST} describes the key {KEY}, and it is not in the folder")
    if wanted:
        digits = re.sub(r"[^0-9a-f]", "", wanted.lower())
        if len(digits) < 16 or not has_key or not prints.startswith(digits):
            problems.append(f"the fingerprint of {KEY} is {prints[:16] or 'not there'} and the one you gave is {wanted}: do not trust this release until they agree")
    elif has_key:
        notes.append(f"the key {KEY} has the fingerprint {prints[:16]}: compare it with the one published apart from the release, or give it with --fingerprint")
    if has_sig and not has_key:
        problems.append(f"{SIGNATURE} is there and the public key {KEY} is not")
    elif has_sig:
        bad = signature_problem(folder)
        problems += [bad] if bad else []
        notes += [] if bad else [f"signed: {SUMS} carries a good signature of the key {prints[:16]}"]
    elif require:
        problems.append(f"the release is not signed ({SIGNATURE} is not there)")
    else:
        notes.append(f"not signed: {SIGNATURE} is not there, so nothing says who made these files; fine for a test, not for a release")
    return problems, notes


def about(manifest: Dict[str, Any]) -> List[str]:
    """Say, in words, what this release is and is not.

    Inputs:
        manifest: RELEASE.json.
    Returns:
        Notes: the source it was made from when that is not a clean commit, a release with no seed, and what was done to the images of each seed.
    Calls:
        None.
    """
    notes: List[str] = []
    source = manifest["source"]
    if source.get("dirty"):
        notes.append(f"made from files that differ from the commit {source.get('commit')}: not a clean build")
    elif source.get("commit") in (None, "", "unknown"):
        notes.append("the commit this was made from is not known")
    if not manifest["seeds"]:
        notes.append("no seed: it holds the program alone, and a cluster needs a seed (jdub seed build, then jdub seed load)")
    if not manifest.get("tools"):
        notes.append("no tools file: the scanners cannot be put on a computer with no internet from this release (jdub release tools, then jdub release build --tools)")
    for entry in manifest["seeds"]:
        if not (entry.get("assurance") or {}).get("scanned"):
            notes.append(f"seed {entry['arch']}: {seed.SAYING}")
    return notes


def check(folder: Path, wanted: str = "", require: bool = False) -> Tuple[List[str], List[str]]:
    """Read a release folder the way the installer does.

    Inputs:
        folder: the release folder.
        wanted: the fingerprint of the public key as it was published apart from the release; empty compares nothing.
        require: True makes a release that is not signed a problem.
    Returns:
        (problems, notes). A problem means the release must not be installed; a note is something the person should know.
    Calls:
        parse_sums - Read a list of hashes in the form `sha256sum -c` reads.
        seed.sha256_file
        json.loads - parses JSON text
        shape - Say what is missing from RELEASE.json before anything is read from it.
        program_problems - Read the program archive and say what is wrong with it.
        seed_problems - Say what is wrong with the seeds of a release.
        tools_part.problems
        trust - Check the signature, and the key against the fingerprint that was published apart.
        about - Say, in words, what this release is and is not.
    """
    if not (folder / SUMS).is_file():
        return [f"{SUMS} is not in {folder}: it is not a release, or it is damaged"], []
    sums, problems = parse_sums((folder / SUMS).read_text(encoding="utf-8", errors="replace"))
    here = sorted(path for path in folder.iterdir() if path.name not in (SUMS, SIGNATURE))
    problems += [f"{path.name} is in the folder and a release does not have it: {SUMS} does not list it" for path in here if path.name not in sums]
    for name, wanted_hash in sorted(sums.items()):
        if not (folder / name).is_file():
            problems.append(f"{name} is listed in {SUMS} and is not there")
        elif seed.sha256_file(folder / name) != wanted_hash:
            problems.append(f"{name} does not match its hash: the copy is damaged or was changed")
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return problems + [f"{MANIFEST} is missing or cannot be read"], []
    bad = shape(manifest)
    if bad:
        return problems + bad, []
    for item in [manifest["program"], manifest["installer"]] + ([manifest["key"]] if manifest.get("key") else []) + ([manifest["tools"]] if manifest.get("tools") else []):
        if sums.get(item["name"]) != item["sha256"]:
            problems.append(f"{item['name']} is not listed in {SUMS} with the hash {MANIFEST} gives it")
    try:
        if (folder / manifest["program"]["name"]).is_file():
            problems += program_problems(folder, manifest)
        problems += seed_problems(folder, manifest, sums)
        problems += tools_part.problems(folder, manifest)
    except (KeyError, TypeError, AttributeError, ValueError):
        problems.append(f"{MANIFEST} is not shaped as the manifest of a release is")
    more, notes = trust(folder, manifest, wanted, require)
    return problems + more, notes + about(manifest)
