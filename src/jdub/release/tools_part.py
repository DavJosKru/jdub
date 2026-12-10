"""The tools file of a release: the programs that JDUB's pipeline downloads and the wheels of its Python tools, gathered once so that no network is needed to install them.

`jdub release tools` gathers them into a folder (with a network: the one step besides the seed build that needs one), `jdub release build --tools FOLDER` packs the folder
into jdub-VERSION-tools.tar, and `jdub release check` reads the file inside a release the way `jdub tools install --from` does. The side of the customer is jdub/toolbox.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess  # noqa: S404  (the wheels are fetched by pip, the one program here that asks the network for them)
import sys
import tarfile
from pathlib import Path
from typing import IO, Any, Callable, Dict, Iterable, List, Mapping, Optional, Tuple

from jdub import VERSION, JdubError, toolbox
from jdub.release import MANIFEST, TOOLS
from jdub.settings import Settings

PLATFORMS = ("manylinux2014_x86_64", "manylinux_2_17_x86_64", "manylinux_2_28_x86_64")   # Linux on x86-64 with glibc 2.28 or later: the computers the pinned programs are built for
PYTHON_WORD = re.compile(r"3\.(1[0-9]|[2-9][0-9])")                                      # Python 3.10 or later: JDUB does not run on an older one
HEX = re.compile(r"[0-9a-f]{64}")
MIB = 1 << 20
Which = Callable[[str], Optional[str]]


def lock_hash(path: Path) -> str:
    """Hash a lock file; an empty text for one that is not there.

    Inputs:
        path: the file.
    Returns:
        The SHA-256 as hex.
    Calls:
        toolbox.sha256_of
    """
    return toolbox.sha256_of(path) if path.is_file() else ""


def versions(settings: Mapping[str, str]) -> List[str]:
    """Read RELEASE_TOOLS_PYTHON: the Python versions that the wheels are gathered for.

    Inputs:
        settings: the settings of the release build.
    Returns:
        The versions, oldest first, each as 3.10 or 3.12.
    Calls:
        PYTHON_WORD.fullmatch
        JdubError
    """
    words = settings.get("RELEASE_TOOLS_PYTHON", "").split()
    if not words or not all(PYTHON_WORD.fullmatch(word) for word in words):
        raise JdubError(f"RELEASE_TOOLS_PYTHON is {' '.join(words)!r}: vars/release.env lists the Python versions of the wheels, such as 3.10 3.11 3.12 (3.10 is the oldest JDUB runs on)")
    return sorted(set(words), key=lambda word: int(word.split(".")[1]))


def interpreters(wanted: List[str], which: Which) -> Dict[str, str]:
    """Find the Python of each version on this computer.

    The wheels of a Python tool are made for the Python that downloads them, so each version needs its own.

    Inputs:
        wanted: the versions.
        which: finds a program on the path (a test replaces it).
    Returns:
        The program of each version: python3.12 on the path, or the Python that runs jdub when it is that version.
    Calls:
        JdubError
    """
    here = f"{sys.version_info[0]}.{sys.version_info[1]}"
    found = {version: which(f"python{version}") or (sys.executable if version == here else "") for version in wanted}
    gone = [f"python{version}" for version, path in found.items() if not path]
    if gone:
        raise JdubError(f"{', '.join(gone)} is not on this computer, and RELEASE_TOOLS_PYTHON lists it: install it, or take it out of the list in vars/release.env "
                        "(a wheel is made for the Python that downloads it, and markers in a tool's dependencies differ between versions)")
    return found


def groups(pythons: Mapping[str, str]) -> List[List[str]]:
    """Split the Python tools as they are installed: the shared environment, and each large tool alone.

    Each group is resolved on its own, because that is how it is installed.

    Inputs:
        pythons: the Python tools of the lock file, name to name==version.
    Returns:
        The groups of lines for pip; none is empty.
    Calls:
        None.
    """
    shared = [spec for name, spec in pythons.items() if name not in toolbox.ON_DEMAND]
    return [group for group in [shared] + [[pythons[name]] for name in toolbox.ON_DEMAND if name in pythons] if group]


def normal(text: str) -> str:
    """Write a project name the way wheel names do.

    Lower case, with a single underscore for each run of - _ and .

    Inputs:
        text: the name.
    Returns:
        The name.
    Calls:
        re.sub - replaces pattern matches
    """
    return re.sub(r"[-_.]+", "_", text).lower()


def without_wheel(pythons: Mapping[str, str], names: Iterable[str]) -> List[str]:
    """Name the Python tools of the lock file that have no wheel among the given wheels.

    Inputs:
        pythons: the Python tools of the lock file, name to name==version.
        names: the file names of the wheels.
    Returns:
        The lines (name==version) that no wheel is for.
    Calls:
        normal - Write a project name the way wheel names do.
    """
    have = {(normal(name.split("-")[0]), name.split("-")[1]) for name in names if name.count("-") >= 4}
    return [spec for name, spec in pythons.items() if (normal(name), spec.split("==", 1)[1]) not in have]


def pip_command(python: str, specs: List[str], dest: Path) -> List[str]:
    """Write the command that downloads the wheels of some tools and everything they need.

    Inputs:
        python: the Python of one version.
        specs: the lines name==version.
        dest: the folder for the wheels.
    Returns:
        The words of the command: binary wheels only, for the platforms of PLATFORMS, and no wheel built here.
    Calls:
        None.
    """
    platforms = [word for name in PLATFORMS for word in ("--platform", name)]
    return [python, "-m", "pip", "download", "--disable-pip-version-check", "--no-input", "--quiet", "--only-binary=:all:", *platforms, "--dest", str(dest), *specs]


def survey(cfg: Settings, folder: Path, wanted: List[str]) -> Dict[str, Any]:
    """Describe a tools folder as TOOLS.json does: every program and wheel by its hash and size.

    Inputs:
        cfg: the settings.
        folder: the tools folder.
        wanted: the Python versions of the wheels.
    Returns:
        What TOOLS.json holds: schemaVersion, jdub, python, locks, programs and wheels.
    Calls:
        toolbox.locked
        toolbox.sha256_of
        lock_hash - Hash a lock file; an empty text for one that is not there.
    """
    programs = toolbox.locked(cfg)[0]
    wheels = {path.name: {"sha256": toolbox.sha256_of(path), "bytes": path.stat().st_size} for path in sorted((folder / "wheels").glob("*.whl"))}
    return {"schemaVersion": 1, "jdub": VERSION, "python": wanted, "wheels": wheels,
            "locks": {name: lock_hash(cfg.root / name) for name in (toolbox.LOCK, toolbox.PYTHON_LOCK)},
            "programs": {name: {"tag": tool.tag, "sha256": tool.sha256, "bytes": (folder / "downloads" / tool.sha256).stat().st_size} for name, tool in programs.items()}}


def gather(cfg: Settings, out: Path, wanted: List[str], emit: Callable[[str], None], get: Optional[toolbox.Fetch] = None, run: Optional[toolbox.Run] = None,
           which: Which = shutil.which) -> Dict[str, Any]:
    """Gather the programs of the lock file and the wheels of the Python tools into a folder.

    A release carries what is gathered here.

    Each program is downloaded and checked against the hash of the lock file, and the wheels are downloaded by the Python of each version with the network.

    Inputs:
        cfg: the settings.
        out: the folder to make or fill; what an earlier gathering left there that the lock files no longer pin is removed.
        wanted: the Python versions of the wheels.
        emit: shows a line.
        get: gets a file (a test replaces it); default is the download of the pipeline.
        run: starts a program (a test replaces it).
        which: finds a program on the path (a test replaces it).
    Returns:
        What TOOLS.json says, which is also written into the folder.
    Calls:
        toolbox.locked
        JdubError
        toolbox.supported
        interpreters - Find the Python of each version on this computer.
        toolbox.keep
        shutil.rmtree - deletes a folder tree
        groups - Split the Python tools as they are installed: the shared environment, and each large tool alone.
        pip_command - Write the command that downloads the wheels of some tools and everything they need.
        without_wheel - Name the Python tools of the lock file that have no wheel among the given wheels.
        survey - Describe a tools folder as TOOLS.json does: every program and wheel by its hash and size.
        json.dumps - writes JSON text
    """
    programs, pythons = toolbox.locked(cfg)
    if not programs and not pythons:
        raise JdubError(f"{toolbox.LOCK} and {toolbox.PYTHON_LOCK} pin no tool: run 'jdub ci pin' first")
    if not toolbox.supported():
        raise JdubError("the tools are gathered on Linux with an x86-64 processor (a forge, or WSL 2 on Windows): the markers in a tool's dependencies are read on the computer that downloads them")
    if out.is_dir() and any(out.iterdir()) and not ((out / toolbox.TOOLS_JSON).is_file() or (out / "downloads").is_dir()):
        raise JdubError(f"{out} has files in it and is not a tools folder ({toolbox.TOOLS_JSON} is not there): name an empty or new folder")
    pythons_found = interpreters(wanted, which) if pythons else {}
    fetch = get
    if fetch is None:
        from jdub.ci import tools as online
        fetch = online.fetch
    downloads = out / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    pinned = {tool.sha256 for tool in programs.values()}
    for old in sorted(downloads.iterdir()):
        if old.is_file() and old.name not in pinned:
            old.unlink()
    for tool in programs.values():
        toolbox.keep(tool, out, emit, fetch)
    wheels = out / "wheels"
    shutil.rmtree(wheels, ignore_errors=True)
    wheels.mkdir()
    for version, python in pythons_found.items():
        for specs in groups(pythons):
            emit(f"wheels for Python {version}: {' '.join(specs)}")
            done = (run or subprocess.run)(pip_command(python, specs, wheels), capture_output=True, text=True)
            if done.returncode != 0:
                raise JdubError(f"pip could not get the wheels of {' '.join(specs)} for Python {version}: {(done.stderr or done.stdout).strip()[-400:]}")
    gone = without_wheel(pythons, [path.name for path in wheels.glob("*.whl")])
    if gone:
        raise JdubError(f"pip left no wheel of {', '.join(gone)}")
    info = survey(cfg, out, wanted if pythons else [])
    (out / toolbox.TOOLS_JSON).write_text(json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return info


def inspect(folder: Path, cfg: Settings) -> Dict[str, Any]:
    """Check a tools folder the way the installer will, before anything is made from it.

    Inputs:
        folder: the folder `jdub release tools` made.
        cfg: the settings, whose lock files are the ones this release carries.
    Returns:
        What its TOOLS.json says. Any difference from this release is an error that lists them all.
    Calls:
        toolbox.read_info
        JdubError
        toolbox.locked
        lock_hash - Hash a lock file; an empty text for one that is not there.
        toolbox.sha256_of
        toolbox.WHEEL.fullmatch
        without_wheel - Name the Python tools of the lock file that have no wheel among the given wheels.
    """
    try:
        info = toolbox.read_info((folder / toolbox.TOOLS_JSON).read_bytes(), str(folder))
    except OSError:
        raise JdubError(f"{folder} is not a tools folder: it has no readable {toolbox.TOOLS_JSON} (make one with 'jdub release tools')") from None
    programs, pythons = toolbox.locked(cfg)
    bad = [] if info.get("jdub") == VERSION else [f"it was gathered by JDUB {info.get('jdub')} and this is {VERSION}"]
    bad += [f"it was gathered for another {name} than this one" for name in (toolbox.LOCK, toolbox.PYTHON_LOCK) if info["locks"].get(name, "") != lock_hash(cfg.root / name)]
    for name, tool in programs.items():
        path = folder / "downloads" / tool.sha256
        if not path.is_file() or toolbox.sha256_of(path) != tool.sha256 or (info["programs"].get(name) or {}).get("sha256") != tool.sha256:
            bad.append(f"the download of {name} {tool.tag} is missing, is not the file the lock pins, or TOOLS.json does not describe it")
    stray = sorted(path.name for path in (folder / "downloads").glob("*") if path.name not in {tool.sha256 for tool in programs.values()})
    bad += [f"downloads holds {', '.join(stray)}, which no program of the lock file has"] if stray else []
    for name, item in sorted(info["wheels"].items()):
        path = folder / "wheels" / name
        if not toolbox.WHEEL.fullmatch(name) or not path.is_file() or toolbox.sha256_of(path) != (item or {}).get("sha256"):
            bad.append(f"the wheel {name} is missing or is not the one TOOLS.json describes")
    loose = sorted(path.name for path in (folder / "wheels").glob("*") if path.name not in info["wheels"])
    bad += [f"wheels holds {', '.join(loose)}, which TOOLS.json does not list"] if loose else []
    bad += [f"there is no wheel of {spec}" for spec in without_wheel(pythons, info["wheels"])]
    if bad:
        raise JdubError(f"the tools in {folder} cannot go into this release: " + "; ".join(bad) + ". Gather them again with 'jdub release tools'")
    return info


def pack(folder: Path, info: Mapping[str, Any], dest: Path, epoch: int) -> None:
    """Write the tools file: the same bytes every time for the same tools.

    Inputs:
        folder: the tools folder.
        info: what inspect said about it.
        dest: the file to write.
        epoch: the time every entry is given.
    Returns:
        Nothing. It holds TOOLS.json, then downloads/HASH for each program and wheels/NAME for each wheel; owners are root with no name and permissions are 0644.
    Calls:
        tarfile.open - opens a tar archive
        tarfile.TarInfo
    """
    members = [(toolbox.TOOLS_JSON, folder / toolbox.TOOLS_JSON)]
    members += [(f"downloads/{digest}", folder / "downloads" / digest) for digest in sorted({item["sha256"] for item in info["programs"].values()})]
    members += [(f"wheels/{name}", folder / "wheels" / name) for name in sorted(info["wheels"])]
    with dest.open("wb") as raw, tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as bundle:
        for name, path in members:
            entry = tarfile.TarInfo(name)
            entry.size, entry.mtime, entry.mode = path.stat().st_size, epoch, 0o644
            entry.uid, entry.gid, entry.uname, entry.gname = 0, 0, "", ""
            with path.open("rb") as handle:
                bundle.addfile(entry, handle)


def add(folder: Path, info: Mapping[str, Any], out: Path, size: int, epoch: int, emit: Callable[[str], None]) -> Dict[str, Any]:
    """Put the tools file into the release folder and describe it for RELEASE.json.

    Inputs:
        folder: the tools folder.
        info: what inspect said about it.
        out: the release folder.
        size: the most bytes a file of the release may have.
        epoch: the time every entry is given.
        emit: shows a line.
    Returns:
        The entry of RELEASE.json: name, sha256, bytes, python (the versions of the wheels), programs and wheels (how many) and locks (the hash of each lock file).
    Calls:
        TOOLS.format
        pack - Write the tools file: the same bytes every time for the same tools.
        JdubError
        toolbox.sha256_of
    """
    name = TOOLS.format(version=VERSION)
    emit(f"tools: {len(info['programs'])} programs and {len(info['wheels'])} wheels for Python {' '.join(info['python']) or 'none'}")
    pack(folder, info, out / name, epoch)
    total = (out / name).stat().st_size
    if total > size:
        raise JdubError(f"the tools file is {total // MIB} MiB and a file of the release may be {size // MIB} MiB: raise RELEASE_PART_MIB")
    return {"name": name, "sha256": toolbox.sha256_of(out / name), "bytes": total, "python": list(info["python"]), "programs": len(info["programs"]), "wheels": len(info["wheels"]),
            "locks": dict(info["locks"])}


def program_locks(archive: Path, top: str) -> Dict[str, bytes]:
    """Read the two lock files out of the program archive of a release.

    Inputs:
        archive: the program archive.
        top: the one folder in it.
    Returns:
        Each lock file that is there, by its path in the program: the bytes. Nothing when the archive cannot be read.
    Calls:
        tarfile.open - opens a tar archive
    """
    found: Dict[str, bytes] = {}
    try:
        with tarfile.open(archive, "r:gz") as bundle:
            for name in (toolbox.LOCK, toolbox.PYTHON_LOCK):
                try:
                    handle = bundle.extractfile(f"{top}/{name}")
                except KeyError:
                    continue
                if handle is not None:
                    found[name] = handle.read(1 << 22)
    except (tarfile.TarError, OSError, EOFError):
        return {}
    return found


def digest_of(handle: IO[bytes]) -> str:
    """Hash a stream, reading it in pieces.

    Inputs:
        handle: the stream.
    Returns:
        The SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
    """
    digest = hashlib.sha256()
    for block in iter(lambda: handle.read(MIB), b""):
        digest.update(block)
    return digest.hexdigest()


def contents(path: Path) -> Tuple[bytes, Dict[str, Tuple[int, str]], Dict[str, Tuple[int, str]], List[str]]:
    """Read a tools file once from end to end.

    It gives TOOLS.json, and the size and hash of each download and each wheel.

    Inputs:
        path: the tools file.
    Returns:
        (the bytes of TOOLS.json, the downloads by hash, the wheels by name, the problems: an entry that is not a file or not one of the three kinds, or a name twice).
    Calls:
        tarfile.open - opens a tar archive
        HEX.fullmatch
        digest_of - Hash a stream, reading it in pieces.
        toolbox.WHEEL.fullmatch
    """
    raw, downloads, wheels, found = b"", {}, {}, []
    with tarfile.open(path, "r:") as bundle:
        for member in bundle:
            name = member.name
            handle = bundle.extractfile(member) if member.isfile() else None
            if handle is None:
                found.append(f"{path.name} holds {name}, which is not a file")
            elif name == toolbox.TOOLS_JSON:
                raw = handle.read(1 << 22)
            elif name.startswith("downloads/") and HEX.fullmatch(name[10:]) and name[10:] not in downloads:
                downloads[name[10:]] = (member.size, digest_of(handle))
            elif name.startswith("wheels/") and toolbox.WHEEL.fullmatch(name[7:]) and name[7:] not in wheels:
                wheels[name[7:]] = (member.size, digest_of(handle))
            else:
                found.append(f"{path.name} holds {name}, which a tools file does not have (or holds it twice)")
    return raw, downloads, wheels, found


def problems(folder: Path, manifest: Mapping[str, Any]) -> List[str]:
    """Read the tools file of a release and say what is wrong with it.

    It must hold what the lock files in the program archive pin, and only that.

    Inputs:
        folder: the release folder.
        manifest: RELEASE.json.
    Returns:
        The problems: a file that is not one of the three kinds, a hash that is not the one of the lock file or of TOOLS.json, a program or a wheel that is missing or
        that nothing asks for, TOOLS.json or RELEASE.json saying something else. Nothing for a release that has no tools file.
    Calls:
        contents - Read a tools file once from end to end.
        toolbox.read_info
        program_locks - Read the two lock files out of the program archive of a release.
        hashlib.sha256 - hashes bytes with SHA-256
        toolbox.parse_lock
        without_wheel - Name the Python tools of the lock file that have no wheel among the given wheels.
        toolbox.parse_python_lock
    """
    entry = manifest.get("tools")
    if not entry or not (folder / entry["name"]).is_file():
        return []
    name = entry["name"]
    try:
        raw, downloads, wheels, found = contents(folder / name)
    except (tarfile.TarError, OSError, EOFError) as bad:
        return [f"{name} cannot be read as a tar archive ({bad})"]
    try:
        info = toolbox.read_info(raw, name)
    except JdubError as bad:
        return found + [str(bad)]
    if info.get("jdub") != manifest["version"]:
        found.append(f"{name} was gathered by JDUB {info.get('jdub')} and the release is version {manifest['version']}")
    if info["python"] != entry.get("python") or info["locks"] != entry.get("locks"):
        found.append(f"{toolbox.TOOLS_JSON} in {name} is not what {MANIFEST} says of the tools file")
    locks = program_locks(folder / manifest["program"]["name"], manifest["program"]["folder"])
    texts: Dict[str, str] = {}
    for lock in (toolbox.LOCK, toolbox.PYTHON_LOCK):
        if lock not in locks:
            found.append(f"the program archive has no {lock}, so {name} cannot be compared with it")
        elif hashlib.sha256(locks[lock]).hexdigest() != info["locks"].get(lock):
            found.append(f"{name} was gathered for another {lock} than the one in the program archive")
        else:
            texts[lock] = locks[lock].decode("utf-8", "replace")
    rows: Dict[str, toolbox.Tool] = {}
    if toolbox.LOCK in texts:
        try:
            rows = toolbox.parse_lock(texts[toolbox.LOCK], toolbox.LOCK)
        except JdubError as bad:
            found.append(str(bad))
    for tool in rows.values():
        have, listed = downloads.get(tool.sha256), info["programs"].get(tool.name) or {}
        if have is None:
            found.append(f"{name} does not hold the download of {tool.name} {tool.tag}")
        elif have[1] != tool.sha256:
            found.append(f"downloads/{tool.sha256} in {name} is not the file with that hash")
        elif listed.get("sha256") != tool.sha256 or listed.get("bytes") != have[0]:
            found.append(f"{toolbox.TOOLS_JSON} does not describe the download of {tool.name} as it is in {name}")
    if rows:
        found += [f"{name} holds downloads/{digest}, which no program of the lock file has" for digest in sorted(set(downloads) - {tool.sha256 for tool in rows.values()})]
    for wheel, item in sorted(info["wheels"].items()):
        if wheels.get(wheel) != ((item or {}).get("bytes"), (item or {}).get("sha256")):
            found.append(f"the wheel {wheel} of {toolbox.TOOLS_JSON} is not in {name}, or is not the file it describes")
    found += [f"{name} holds the wheel {wheel}, which {toolbox.TOOLS_JSON} does not list" for wheel in sorted(set(wheels) - set(info["wheels"]))]
    if toolbox.PYTHON_LOCK in texts:
        found += [f"{name} holds no wheel of {spec}" for spec in without_wheel(toolbox.parse_python_lock(texts[toolbox.PYTHON_LOCK]), wheels)]
    return found
