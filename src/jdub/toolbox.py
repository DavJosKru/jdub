"""The programs that scan, check and sign, and the one way they are put on a computer.

vars/tools.lock gives each program its tag, its address and its SHA-256, and vars/tools-python.lock gives each Python tool its version. The pipeline that builds
JDUB downloads by them (jdub/ci/tools.py is the one place that does). The program of a release carries this module and the two lock files, and puts the same
programs in place from the tools file of a release (jdub-VERSION-tools.tar: the programs as they were downloaded and the wheels of the Python tools) or from a
folder laid out the same way, checking each program by the same hash. Nothing in this module uses the network.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess  # noqa: S404  (the Python tools are installed with pip, in a folder of their own)
import sys
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any, Callable, Dict, List, Mapping, NoReturn, Optional, Tuple

from jdub import JdubError
from jdub.settings import Settings

Fetch = Callable[[str, Path], None]
Run = Callable[..., "subprocess.CompletedProcess[str]"]
LOCK = "vars/tools.lock"                     # the programs: name|tag|address|sha256|path inside the download
PYTHON_LOCK = "vars/tools-python.lock"       # the Python tools: name==version
ON_DEMAND = ("checkov",)                     # large: each gets an environment of its own, made only when it is asked for
TOOLS_JSON = "TOOLS.json"                    # inside a tools file or tools folder: the programs, the wheels, the Python versions of the wheels, the hashes of the two lock files
RELEASE_MANIFEST = "RELEASE.json"            # the manifest of a release folder (jdub.release.MANIFEST, which the program of a release does not carry: a test holds the two names together)
WHEEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*\.whl")


@dataclass(frozen=True)
class Tool:
    """One program of the lock file: where to get it, its hash and where it is inside the download."""

    name: str
    tag: str
    url: str
    sha256: str
    inner: str


def home(cfg: Settings, env: Mapping[str, str]) -> Path:
    """Name the folder where the tools are kept between runs.

    Inputs:
        cfg: the settings.
        env: the environment (CI_HOME, XDG_CACHE_HOME).
    Returns:
        CI_HOME, or jdub-ci in the cache folder of the person.
    Calls:
        Path - builds a filesystem path
        Path.home
    """
    if env.get("CI_HOME"):
        return Path(env["CI_HOME"]).expanduser()
    return Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdub-ci"


def supported() -> bool:
    """Say whether this computer is the kind the pinned programs are built for: Linux on x86-64.

    Inputs:
        None.
    Returns:
        True on Linux with an x86-64 processor (the machines of the forges, and WSL 2 on Windows).
    Calls:
        platform.system
        platform.machine
    """
    return platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")


def parse_lock(text: str, label: str) -> Dict[str, Tool]:
    """Read the text of a lock file of programs: name|tag|url|sha256|path inside the download.

    Inputs:
        text: the lines.
        label: the name of the file, for the message when a line is wrong.
    Returns:
        The programs by name.
    Calls:
        JdubError
        Tool - One program of the lock file: where to get it, its hash and where it is inside the download.
    """
    found: Dict[str, Tool] = {}
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            parts = line.split("|")
            if len(parts) != 5 or len(parts[3]) != 64:
                raise JdubError(f"{label} has a line that is not name|tag|url|sha256|path: {line[:60]}")
            found[parts[0]] = Tool(*parts)
    return found


def read_lock(path: Path) -> Dict[str, Tool]:
    """Read a lock file of programs.

    Inputs:
        path: the file; a missing file holds no tool.
    Returns:
        The programs by name.
    Calls:
        parse_lock - Read the text of a lock file of programs: name|tag|url|sha256|path inside the download.
    """
    return parse_lock(path.read_text(encoding="utf-8"), path.name) if path.is_file() else {}


def parse_python_lock(text: str) -> Dict[str, str]:
    """Read the text of the lock file of the Python tools: one name==version in a line.

    Inputs:
        text: the lines.
    Returns:
        The tools: name to the line to give to pip.
    Calls:
        None.
    """
    lines = [line.strip() for line in text.splitlines()]
    return {line.split("==")[0]: line for line in lines if line and not line.startswith("#") and "==" in line}


def read_python_lock(path: Path) -> Dict[str, str]:
    """Read the lock file of the Python tools.

    Inputs:
        path: the file; a missing file holds no tool.
    Returns:
        The tools: name to the line to give to pip.
    Calls:
        parse_python_lock - Read the text of the lock file of the Python tools: one name==version in a line.
    """
    return parse_python_lock(path.read_text(encoding="utf-8")) if path.is_file() else {}


def locked(cfg: Settings) -> Tuple[Dict[str, Tool], Dict[str, str]]:
    """Read both lock files of JDUB's tools.

    Inputs:
        cfg: the settings.
    Returns:
        (the programs by name, the Python tools by name).
    Calls:
        read_lock - Read a lock file of programs.
        read_python_lock - Read the lock file of the Python tools.
    """
    return read_lock(cfg.root / LOCK), read_python_lock(cfg.root / PYTHON_LOCK)


def everything(cfg: Settings) -> List[str]:
    """Name every tool of the lock files: the programs, the shared Python tools and the large ones.

    Inputs:
        cfg: the settings.
    Returns:
        The names, programs first; python stands for the Python tools that share an environment.
    Calls:
        locked - Read both lock files of JDUB's tools.
    """
    programs, pythons = locked(cfg)
    return [*programs, "python", *[name for name in ON_DEMAND if name in pythons]]


def sha256_of(path: Path) -> str:
    """Hash a file, reading it in pieces.

    Inputs:
        path: the file.
    Returns:
        The SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
        open
    """
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def is_folder(tool: Tool) -> bool:
    """Say whether a row of the lock file is a folder of data and not a program.

    A folder of data has a path inside the download that ends in a slash.

    Inputs:
        tool: the row.
    Returns:
        True for a folder of data, such as the templates of a scanner.
    Calls:
        None.
    """
    return tool.inner.endswith("/")


def place(tool: Tool, where: Path) -> Path:
    """Name where a row is put: a program in bin, a folder of data in data (both in the tools folder).

    Inputs:
        tool: the row.
        where: the tools folder.
    Returns:
        The path of the program or of the folder.
    Calls:
        is_folder - Say whether a row of the lock file is a folder of data and not a program.
    """
    return where / ("data" if is_folder(tool) else "bin") / tool.name


def copy_member(root: Path, prefix: str, name: str, source: IO[bytes]) -> int:
    """Copy one file of an archive into a folder, never outside it.

    The path that leads to the file inside the archive is left off.

    Inputs:
        root: the folder.
        prefix: the path inside the archive that the folder stands for.
        name: the path of the file inside the archive.
        source: its content.
    Returns:
        1 when it was copied, 0 when it is not under the prefix.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        open
        shutil.copyfileobj - copies a stream
    """
    if not name.startswith(prefix) or name == prefix:
        return 0
    destination = (root / name[len(prefix):]).resolve()
    if root.resolve() not in destination.parents:
        raise JdubError(f"{name} would be written outside its folder, so the download was refused")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with open(destination, "wb") as out:
        shutil.copyfileobj(source, out)
    return 1


def unpack_folder(tool: Tool, archive: Path, target: Path) -> None:
    """Take a folder of data out of a download: every file under the path of the lock file.

    That path is left off.

    Inputs:
        tool: the row (its path inside the download ends in a slash).
        archive: the downloaded file.
        target: the folder to make; one that is there is replaced.
    Returns:
        Nothing.
    Calls:
        shutil.rmtree - deletes a folder tree
        zipfile.ZipFile - opens a zip archive
        copy_member - Copy one file of an archive into a folder, never outside it.
        tarfile.open - opens a tar archive
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        os.replace - moves a file over another, atomically
    """
    partial = target.with_name(target.name + ".part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    count = 0
    try:
        if tool.url.endswith(".zip"):
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    if not member.is_dir() and member.filename.startswith(tool.inner):
                        with bundle.open(member) as source:
                            count += copy_member(partial, tool.inner, member.filename, source)
        else:
            with tarfile.open(archive, "r:*") as bundle:
                for item in bundle:
                    source = bundle.extractfile(item) if item.isfile() and item.name.startswith(tool.inner) else None
                    if source is not None:
                        with source:
                            count += copy_member(partial, tool.inner, item.name, source)
        if not count:
            raise JdubError(f"{tool.inner} holds no file in the download of {tool.name}")
    except (JdubError, OSError, zipfile.BadZipFile, tarfile.TarError):
        shutil.rmtree(partial, ignore_errors=True)
        raise
    shutil.rmtree(target, ignore_errors=True)
    os.replace(partial, target)


def unpack(tool: Tool, archive: Path, target: Path) -> None:
    """Take the program out of a download and put it where the jobs find it.

    Inputs:
        tool: the program.
        archive: the downloaded file.
        target: the file to make, which is given the right to run.
    Returns:
        Nothing.
    Calls:
        shutil.copyfile
        zipfile.ZipFile - opens a zip archive
        open
        shutil.copyfileobj - copies a stream
        tarfile.open - opens a tar archive
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        os.replace - moves a file over another, atomically
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    if tool.inner == "-":
        shutil.copyfile(archive, partial)
    elif tool.url.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle, bundle.open(tool.inner) as source, open(partial, "wb") as out:
            shutil.copyfileobj(source, out)
    else:
        with tarfile.open(archive, "r:*") as bundle:
            member = bundle.extractfile(tool.inner)
            if member is None:
                raise JdubError(f"{tool.inner} is not a file in the download of {tool.name}")
            with member, open(partial, "wb") as out:
                shutil.copyfileobj(member, out)
    partial.chmod(partial.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.replace(partial, target)


def has(tool: Tool, where: Path) -> bool:
    """Say whether the right program or folder is in place, by the stamp beside it.

    It is there and the stamp holds the hash of the lock file.

    Inputs:
        tool: the program or the folder of data.
        where: the tools folder.
    Returns:
        True when it is.
    Calls:
        place - Name where a row is put: a program in bin, a folder of data in data (both in the tools folder).
        is_folder - Say whether a row of the lock file is a folder of data and not a program.
    """
    target = place(tool, where)
    stamp = target.parent / f".{tool.name}.sha256"
    there = target.is_dir() if is_folder(tool) else target.is_file()
    return there and stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == tool.sha256


def keep(tool: Tool, where: Path, emit: Callable[[str], None], get: Fetch) -> Path:
    """Keep the download of a program in the downloads folder, under the name of its hash.

    It must be the file the lock file pins.

    A file there that is not what its name says is not trusted: it is removed and got again.

    Inputs:
        tool: the program.
        where: the tools folder.
        emit: shows a line.
        get: gets a file: a download on a computer that builds JDUB, a file of a folder or of a tools file on one that does not.
    Returns:
        The file. A file that comes with another hash is removed and is an error.
    Calls:
        sha256_of - Hash a file, reading it in pieces.
        JdubError
        os.replace - moves a file over another, atomically
    """
    kept = where / "downloads" / tool.sha256
    kept.parent.mkdir(parents=True, exist_ok=True)
    if kept.is_file() and sha256_of(kept) != tool.sha256:
        kept.unlink()
    if not kept.is_file():
        emit(f"getting {tool.name} {tool.tag}")
        partial = kept.with_name(kept.name + ".part")
        try:
            get(tool.url, partial)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        got = sha256_of(partial)
        if got != tool.sha256:
            partial.unlink()
            raise JdubError(f"{tool.name} came with the hash {got}, and the lock file says {tool.sha256}: it was removed")
        os.replace(partial, kept)
    return kept


def program(tool: Tool, where: Path, emit: Callable[[str], None], get: Fetch) -> None:
    """Install one program, unless the right one is already there.

    Inputs:
        tool: the program.
        where: the tools folder.
        emit: shows a line.
        get: gets a file: a download on a computer that builds JDUB, a file of a folder on one that does not.
    Returns:
        Nothing. A file whose hash is not the pinned one is removed and is an error.
    Calls:
        has - Say whether the right program or folder is in place, by the stamp beside it.
        keep - Keep the download of a program in the downloads folder, under the name of its hash.
        place - Name where a row is put: a program in bin, a folder of data in data (both in the tools folder).
        is_folder - Say whether a row of the lock file is a folder of data and not a program.
    """
    if has(tool, where):
        return
    kept = keep(tool, where, emit, get)
    target = place(tool, where)
    (unpack_folder if is_folder(tool) else unpack)(tool, kept, target)
    (target.parent / f".{tool.name}.sha256").write_text(tool.sha256 + "\n", encoding="utf-8")


def python_home(name: str, where: Path) -> Path:
    """Name the environment a Python tool lives in: its own for the large ones, one for the others.

    Inputs:
        name: the tool.
        where: the tools folder.
    Returns:
        The folder.
    Calls:
        None.
    """
    return where / f"venv-{name}" if name in ON_DEMAND else where / "venv"


def python_has(name: str, spec: str, where: Path) -> bool:
    """Say whether a Python tool is installed at the version of the lock file.

    Inputs:
        name: the tool.
        spec: its line of the lock file, name==version.
        where: the tools folder.
    Returns:
        True when the stamp of its environment holds the line.
    Calls:
        python_home - Name the environment a Python tool lives in: its own for the large ones, one for the others.
    """
    stamp = python_home(name, where) / f".{name}.installed"
    return stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == spec


def python_tool(name: str, spec: str, where: Path, emit: Callable[[str], None], run: Run, wheels: Optional[Path] = None) -> None:
    """Install a Python tool into an environment of its own and put its program in the tools folder.

    Inputs:
        name: the tool.
        spec: its line of the lock file, name==version.
        where: the tools folder.
        emit: shows a line.
        run: starts a program.
        wheels: a folder of wheels to install from, with the network not used at all; None lets pip ask the internet (a computer that builds JDUB).
    Returns:
        Nothing.
    Calls:
        python_has - Say whether a Python tool is installed at the version of the lock file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        python_home - Name the environment a Python tool lives in: its own for the large ones, one for the others.
    """
    if python_has(name, spec, where):
        return
    if wheels is not None and not wheels.is_dir():
        raise JdubError(f"the folder has no wheels folder, so {spec} cannot be installed from it")
    env_dir = python_home(name, where)
    emit(f"installing {spec}")
    if not (env_dir / "bin" / "pip").is_file():
        made = run([sys.executable, "-m", "venv", str(env_dir)], capture_output=True, text=True)
        if made.returncode != 0:
            raise JdubError("this computer's python3 cannot make virtual environments, so the Python tools cannot be installed "
                            "(on Ubuntu or Debian: sudo apt install python3-venv)")
    how = ["--no-index", "--find-links", str(wheels)] if wheels is not None else []
    done = run([str(env_dir / "bin" / "pip"), "install", "--disable-pip-version-check", "--no-input", "--quiet", *how, spec], capture_output=True, text=True)
    if done.returncode != 0:
        raise JdubError(f"pip could not install {spec}: {(done.stderr or done.stdout).strip()[-300:]}")
    (env_dir / f".{name}.installed").write_text(spec + "\n", encoding="utf-8")
    entry, link = env_dir / "bin" / name, where / "bin" / name
    if entry.exists() or name in ON_DEMAND:
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(entry)


def install(cfg: Settings, names: List[str], env: Mapping[str, str], emit: Callable[[str], None], get: Fetch, run: Optional[Run] = None,
            wheels: Optional[Path] = None) -> int:
    """Install the tools that are named.

    A tool is a program of the lock file, a Python tool, or python for the ones that share an environment.

    Inputs:
        cfg: the settings.
        names: the tools.
        env: the environment.
        emit: shows a line.
        get: gets a file of a program (a test replaces it).
        run: starts a program (a test replaces it).
        wheels: a folder of wheels for the Python tools, or None to let pip ask the internet.
    Returns:
        0 when the tools are there, 127 when they could not be put there (and the reason is shown).
    Calls:
        locked - Read both lock files of JDUB's tools.
        home - Name the folder where the tools are kept between runs.
        supported - Say whether this computer is the kind the pinned programs are built for: Linux on x86-64.
        platform.system
        platform.machine
        python_tool - Install a Python tool into an environment of its own and put its program in the tools folder.
        program - Install one program, unless the right one is already there.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    programs, pythons = locked(cfg)
    where = home(cfg, env)
    if any(name in programs for name in names) and not supported():
        emit(f"tools: the programs of the lock file are built for Linux on x86-64, and this computer is {platform.system()} {platform.machine()}: "
             "run these jobs on a forge, or in WSL 2, or install the tools yourself and put them on the path")
        return 127
    try:
        for name in names:
            if name == "python":
                for each in [n for n in pythons if n not in ON_DEMAND]:
                    python_tool(each, pythons[each], where, emit, run or subprocess.run, wheels)
            elif name in programs:
                program(programs[name], where, emit, get)
            elif name in pythons:
                python_tool(name, pythons[name], where, emit, run or subprocess.run, wheels)
            else:
                raise JdubError(f"'{name}' is not a tool of the lock files {LOCK} and {PYTHON_LOCK}")
    except JdubError as bad:
        emit(f"tools: the tools could not be installed: {bad}")
        return 127
    return 0


def from_folder(folder: Path, programs: Mapping[str, Tool]) -> Fetch:
    """Make the way to get a program with no network: its file in the downloads of a folder.

    Inputs:
        folder: the folder; its downloads folder holds each download under the name of its hash.
        programs: the programs of the lock file.
    Returns:
        A function that copies the file for an address, or says that the folder does not have it.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        shutil.copyfile
    """
    by_url = {tool.url: tool for tool in programs.values()}

    def get(url: str, dest: Path) -> None:
        """Copy the file of one program out of the folder.

        Inputs:
            url: its address in the lock file.
            dest: where to write it.
        Returns:
            Nothing.
        Calls:
            shutil.copyfile
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        tool = by_url[url]
        found = folder / "downloads" / tool.sha256
        if not found.is_file():
            raise JdubError(f"{tool.name} {tool.tag} is not in {folder} (it should be downloads/{tool.sha256}): this folder is not the one of this release")
        shutil.copyfile(found, dest)

    return get


def from_archive(bundle: tarfile.TarFile, programs: Mapping[str, Tool]) -> Fetch:
    """Make the way to get a program with no network: its download inside the tools file of a release.

    Inputs:
        bundle: the tools file, open.
        programs: the programs of the lock file.
    Returns:
        A function that copies the download for an address, or says that the tools file does not have it.
    Calls:
        JdubError
        open
        shutil.copyfileobj
    """
    by_url = {tool.url: tool for tool in programs.values()}

    def get(url: str, dest: Path) -> None:
        """Copy the download of one program out of the tools file.

        Inputs:
            url: its address in the lock file.
            dest: where to write it.
        Returns:
            Nothing.
        Calls:
            None.
        """
        tool = by_url[url]
        try:
            source = bundle.extractfile(f"downloads/{tool.sha256}")
        except KeyError:
            source = None
        if source is None:
            raise JdubError(f"{tool.name} {tool.tag} is not in the tools file (it should be downloads/{tool.sha256}): this is not the tools file of this release")
        with source, open(dest, "wb") as out:
            shutil.copyfileobj(source, out)

    return get


def read_info(raw: bytes, where: str) -> Dict[str, Any]:
    """Read TOOLS.json of a tools file or a tools folder.

    Inputs:
        raw: the bytes of the file.
        where: what it came from, for the message.
    Returns:
        What it says: python (the Python versions of the wheels), locks (the hash of each lock file), programs and wheels (each with its hash and size).
    Calls:
        json.loads - parses JSON text
        JdubError
    """
    info: Any = None
    try:
        info = json.loads(raw.decode("utf-8"))
        shaped = info["schemaVersion"] == 1 and all(isinstance(info[key], kind) for key, kind in (("python", list), ("locks", dict), ("programs", dict), ("wheels", dict)))
    except (ValueError, KeyError, TypeError):
        shaped = False
    if not shaped:
        raise JdubError(f"{where} holds no readable {TOOLS_JSON}: it was not made by 'jdub release tools'")
    return dict(info)


def same_locks(cfg: Settings, info: Mapping[str, Any]) -> None:
    """Refuse tools that were gathered for other lock files than the ones of this copy of JDUB.

    Inputs:
        cfg: the settings.
        info: TOOLS.json.
    Returns:
        Nothing.
    Calls:
        sha256_of - Hash a file, reading it in pieces.
        JdubError
    """
    for name in (LOCK, PYTHON_LOCK):
        path = cfg.root / name
        if (sha256_of(path) if path.is_file() else "") != info["locks"].get(name, ""):
            raise JdubError(f"these tools were gathered for another {name} than the one of this copy of JDUB: use the tools file of the release that this copy came from")


def wheels_unfit(info: Mapping[str, Any]) -> str:
    """Say why the wheels are not for the Python that is running jdub, or that they are.

    Inputs:
        info: TOOLS.json.
    Returns:
        The reason, in a sentence, when the wheels are for other versions of Python; an empty string when they fit.
    Calls:
        None.
    """
    here = f"{sys.version_info[0]}.{sys.version_info[1]}"
    if here in info["python"]:
        return ""
    return (f"the wheels of the Python tools are for Python {', '.join(info['python']) or 'none'} and jdub is running on Python {here}, so the Python tools were not installed: "
            "run jdub with one of those versions.")


def programs_only(cfg: Settings, names: List[str], env: Mapping[str, str], emit: Callable[[str], None], get: Fetch, why: str) -> NoReturn:
    """Put the programs asked for in place, and then refuse the Python tools for the reason given.

    The programs do not depend on the Python that runs jdub, so they are not held back by it.

    Inputs:
        cfg: the settings.
        names: the tools asked for (none: all of them).
        env: the environment.
        emit: shows a line.
        get: gets the file of a program.
        why: the sentence that says why the Python tools cannot be installed.
    Returns:
        Nothing: it always ends in an error, which says why and, when programs were installed, that they are in place.
    Calls:
        everything - Name every tool of the lock files: the programs, the shared Python tools and the large ones.
        locked - Read both lock files of JDUB's tools.
        put_in_place - Install the tools for a person, who is told why in the one line a failure ends with.
        JdubError
    """
    programs = [name for name in names or everything(cfg) if name in locked(cfg)[0]]
    if programs:
        put_in_place(cfg, programs, env, emit, get, None)
    raise JdubError(why + (" The programs are in place." if programs else ""))


def pythons_missing(cfg: Settings, names: List[str], env: Mapping[str, str]) -> List[str]:
    """List the Python tools that are asked for and are not yet in place at the version of the lock file.

    Inputs:
        cfg: the settings.
        names: the tools asked for (none: all of them).
        env: the environment (CI_HOME).
    Returns:
        The Python tools, which are the ones that need the wheels.
    Calls:
        locked - Read both lock files of JDUB's tools.
        home - Name the folder where the tools are kept between runs.
        everything - Name every tool of the lock files: the programs, the shared Python tools and the large ones.
        dict.fromkeys
        python_has - Say whether a Python tool is installed at the version of the lock file.
    """
    pythons = locked(cfg)[1]
    where = home(cfg, env)
    asked: List[str] = []
    for name in names or everything(cfg):
        asked += [each for each in pythons if each not in ON_DEMAND] if name == "python" else ([name] if name in pythons else [])
    return [each for each in dict.fromkeys(asked) if not python_has(each, pythons[each], where)]


def copy_hashed(source: IO[bytes], dest: Path) -> str:
    """Copy a stream into a file, hashing it on the way.

    Inputs:
        source: what to copy.
        dest: the file to write.
    Returns:
        The SHA-256 of what was copied, as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
        open
    """
    digest = hashlib.sha256()
    with open(dest, "wb") as out:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


def unpack_wheels(bundle: tarfile.TarFile, info: Mapping[str, Any], target: Path) -> None:
    """Take the wheels out of the tools file into a folder, each checked against TOOLS.json.

    Inputs:
        bundle: the tools file, open.
        info: TOOLS.json.
        target: the folder to make; one that is there is replaced.
    Returns:
        Nothing. A wheel that is not listed, is not there or is not the one that was gathered is an error.
    Calls:
        shutil.rmtree - deletes a folder tree
        WHEEL.fullmatch
        JdubError
        copy_hashed - Copy a stream into a file, hashing it on the way.
    """
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name, item in sorted(info["wheels"].items()):
        if not WHEEL.fullmatch(name):
            raise JdubError(f"{TOOLS_JSON} names the wheel {name!r}, which is not the name of a wheel")
        try:
            source = bundle.extractfile(f"wheels/{name}")
        except KeyError:
            source = None
        if source is None:
            raise JdubError(f"the wheel {name} is in {TOOLS_JSON} and is not in the tools file")
        with source:
            got = copy_hashed(source, target / name)
        if got != item.get("sha256"):
            raise JdubError(f"the wheel {name} is not the one that was gathered: its hash is not the one in {TOOLS_JSON}")


def verify_wheels(folder: Path, info: Mapping[str, Any]) -> None:
    """Check the wheels of a tools folder against the hashes in its TOOLS.json.

    Inputs:
        folder: the wheels folder.
        info: TOOLS.json.
    Returns:
        Nothing. A wheel that is not there or is not the one that was gathered is an error.
    Calls:
        WHEEL.fullmatch
        sha256_of - Hash a file, reading it in pieces.
        JdubError
    """
    for name, item in sorted(info["wheels"].items()):
        path = folder / name
        if not WHEEL.fullmatch(name) or not path.is_file() or sha256_of(path) != item.get("sha256"):
            raise JdubError(f"the wheel {name} of {TOOLS_JSON} is not in {folder}, or is not the one that was gathered")


def tools_file(given: Path) -> Optional[Path]:
    """Find the tools file a person named: the file itself, or the one that RELEASE.json of a folder names.

    Inputs:
        given: a tools file, a release folder or a tools folder.
    Returns:
        The tools file; None when what was named is a folder with no RELEASE.json, which is a tools folder.
    Calls:
        json.loads - parses JSON text
        JdubError
        Path - builds a filesystem path
    """
    if given.is_file():
        return given
    manifest = given / RELEASE_MANIFEST
    if not manifest.is_file():
        return None
    try:
        name = str(json.loads(manifest.read_text(encoding="utf-8"))["tools"]["name"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise JdubError(f"{given} is a release with no tools file: it was made without --tools, and its {RELEASE_MANIFEST} names none") from None
    if Path(name).name != name or not (given / name).is_file():
        raise JdubError(f"{RELEASE_MANIFEST} names the tools file {name}, and it is not in {given}")
    return given / name


def install_from_file(cfg: Settings, archive: Path, names: List[str], env: Mapping[str, str], emit: Callable[[str], None]) -> int:
    """Install the tools from the tools file of a release, with the network not used at all.

    The wheels are taken out into a folder that is removed again when the tools are in place.

    Inputs:
        cfg: the settings.
        archive: the tools file.
        names: the tools (none: all of them).
        env: the environment.
        emit: shows a line.
    Returns:
        0 when the tools are there. A failure is an error that says why.
    Calls:
        home - Name the folder where the tools are kept between runs.
        tarfile.open - opens a tar archive
        read_info - Read TOOLS.json of a tools file or a tools folder.
        same_locks - Refuse tools that were gathered for other lock files than the ones of this copy of JDUB.
        pythons_missing - List the Python tools that are asked for and are not yet in place at the version of the lock file.
        wheels_unfit - Say why the wheels are not for the Python that is running jdub, or that they are.
        from_archive - Make the way to get a program with no network: its download inside the tools file of a release.
        locked - Read both lock files of JDUB's tools.
        programs_only - Put the programs asked for in place, and then refuse the Python tools for the reason given.
        unpack_wheels - Take the wheels out of the tools file into a folder, each checked against TOOLS.json.
        put_in_place - Install the tools for a person, who is told why in the one line a failure ends with.
        JdubError
        shutil.rmtree - deletes a folder tree
    """
    scratch = home(cfg, env) / "wheels-from-release"
    try:
        with tarfile.open(archive, "r:") as bundle:
            try:
                listed = bundle.extractfile(TOOLS_JSON)
            except KeyError:
                listed = None
            info = read_info(listed.read(1 << 22) if listed else b"", archive.name)
            same_locks(cfg, info)
            needs = bool(pythons_missing(cfg, names, env))
            unfit = wheels_unfit(info) if needs else ""
            emit(f"tools: from {archive}")
            fetch = from_archive(bundle, locked(cfg)[0])
            if unfit:
                programs_only(cfg, names, env, emit, fetch, unfit)
            if needs:
                unpack_wheels(bundle, info, scratch)
            return put_in_place(cfg, names, env, emit, fetch, scratch if needs else None)
    except (tarfile.TarError, EOFError) as bad:
        raise JdubError(f"{archive} cannot be read as a tools file ({bad})") from None
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def install_from_folder(cfg: Settings, folder: Path, names: List[str], env: Mapping[str, str], emit: Callable[[str], None]) -> int:
    """Install the tools from a tools folder: downloads, wheels and, when it has one, TOOLS.json.

    Inputs:
        cfg: the settings.
        folder: the tools folder.
        names: the tools (none: all of them).
        env: the environment.
        emit: shows a line.
    Returns:
        0 when the tools are there. A failure is an error that says why.
    Calls:
        read_info - Read TOOLS.json of a tools file or a tools folder.
        same_locks - Refuse tools that were gathered for other lock files than the ones of this copy of JDUB.
        pythons_missing - List the Python tools that are asked for and are not yet in place at the version of the lock file.
        wheels_unfit - Say why the wheels are not for the Python that is running jdub, or that they are.
        programs_only - Put the programs asked for in place, and then refuse the Python tools for the reason given.
        from_folder - Make the way to get a program with no network: its file in the downloads of a folder.
        locked - Read both lock files of JDUB's tools.
        verify_wheels - Check the wheels of a tools folder against the hashes in its TOOLS.json.
        put_in_place - Install the tools for a person, who is told why in the one line a failure ends with.
    """
    if (folder / TOOLS_JSON).is_file():
        info = read_info((folder / TOOLS_JSON).read_bytes(), str(folder))
        same_locks(cfg, info)
        if pythons_missing(cfg, names, env):
            unfit = wheels_unfit(info)
            if unfit:
                emit(f"tools: from {folder}")
                programs_only(cfg, names, env, emit, from_folder(folder, locked(cfg)[0]), unfit)
            verify_wheels(folder / "wheels", info)
    emit(f"tools: from {folder}")
    return put_in_place(cfg, names, env, emit, from_folder(folder, locked(cfg)[0]), folder / "wheels")


def state(cfg: Settings, env: Mapping[str, str]) -> List[Dict[str, object]]:
    """Say, for each tool of the lock files, which version it is and whether it is in place.

    Inputs:
        cfg: the settings.
        env: the environment (CI_HOME).
    Returns:
        One entry for each tool: name, tag, kind (program, data or python), sha256 (empty for a Python tool) and installed.
    Calls:
        locked - Read both lock files of JDUB's tools.
        home - Name the folder where the tools are kept between runs.
        is_folder - Say whether a row of the lock file is a folder of data and not a program.
        has - Say whether the right program or folder is in place, by the stamp beside it.
        python_has - Say whether a Python tool is installed at the version of the lock file.
    """
    programs, pythons = locked(cfg)
    where = home(cfg, env)
    rows: List[Dict[str, object]] = [{"name": t.name, "tag": t.tag, "kind": "data" if is_folder(t) else "program", "sha256": t.sha256, "installed": has(t, where)} for t in programs.values()]
    rows += [{"name": n, "tag": spec.split("==", 1)[1], "kind": "python", "sha256": "", "installed": python_has(n, spec, where)} for n, spec in pythons.items()]
    return rows


def show(rows: List[Dict[str, object]], emit: Callable[[str], None]) -> None:
    """Print the tools as a table.

    Inputs:
        rows: what state gave.
        emit: shows a line.
    Returns:
        Nothing.
    Calls:
        None.
    """
    width = max([len(str(row["name"])) for row in rows] + [4])
    emit(f"{'tool'.ljust(width)}  {'version'.ljust(12)}  state")
    for row in rows:
        emit(f"{str(row['name']).ljust(width)}  {str(row['tag']).ljust(12)}  {'installed' if row['installed'] else 'not installed'}")


def put_in_place(cfg: Settings, names: List[str], env: Mapping[str, str], emit: Callable[[str], None], get: Fetch, wheels: Optional[Path]) -> int:
    """Install the tools for a person, who is told why in the one line a failure ends with.

    Inputs:
        cfg: the settings.
        names: the tools (none: all of them).
        env: the environment.
        emit: shows a line.
        get: gets a file of a program.
        wheels: a folder of wheels for the Python tools, or None to let pip ask the internet.
    Returns:
        0 when the tools are there.
    Calls:
        install - Install the tools that are named.
        everything - Name every tool of the lock files: the programs, the shared Python tools and the large ones.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    reasons: List[str] = []

    def say(line: str) -> None:
        """Show a line, except the one that says why it failed: that one is the error.

        Inputs:
            line: what install said.
        Returns:
            Nothing.
        Calls:
            reasons.append
            emit
        """
        for prefix in ("tools: the tools could not be installed: ", "tools: "):
            if line.startswith(prefix):
                reasons.append(line[len(prefix):])
                return
        emit(line)

    if install(cfg, names or everything(cfg), env, say, get, None, wheels):
        raise JdubError("; ".join(reasons) or "the tools could not be installed")
    return 0


def command(cfg: Settings, action: str, names: List[str], source: str, as_json: bool, env: Mapping[str, str], emit: Callable[[str], None]) -> int:
    """Do what `jdub tools ACTION` asks.

    Inputs:
        cfg: the settings.
        action: list, install or path.
        names: install: only these tools (none: all of them).
        source: install: the folder of a release (or its tools file, or a tools folder laid out the same way) to take the tools from, which is the only way on a computer
            that downloads nothing.
        as_json: list: print JSON.
        env: the environment.
        emit: shows a line.
    Returns:
        0 when it went well. A failure is an error that says why.
    Calls:
        home - Name the folder where the tools are kept between runs.
        state - Say, for each tool of the lock files, which version it is and whether it is in place.
        json.dumps - writes JSON text
        show - Print the tools as a table.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Path - builds a filesystem path
        tools_file - Find the tools file a person named: the file itself, or the one that RELEASE.json of a folder names.
        install_from_file - Install the tools from the tools file of a release, with the network not used at all.
        install_from_folder - Install the tools from a tools folder: downloads, wheels and, when it has one, TOOLS.json.
        put_in_place - Install the tools for a person, who is told why in the one line a failure ends with.
    """
    if action == "path":
        emit(str(home(cfg, env) / "bin"))
        return 0
    if action == "list":
        rows = state(cfg, env)
        if as_json:
            emit(json.dumps(rows, indent=2))
        else:
            show(rows, emit)
        return 0
    if action != "install":
        raise JdubError(f"'{action}' is not something jdub tools does; it does list, install and path")
    if source:
        given = Path(source).expanduser()
        archive = tools_file(given)
        if archive is not None:
            return install_from_file(cfg, archive, names, env, emit)
        if not (given / "downloads").is_dir():
            raise JdubError(f"{given} has no downloads folder and is not a release ({RELEASE_MANIFEST} is not there): give the folder of a release")
        return install_from_folder(cfg, given, names, env, emit)
    try:
        from jdub.ci import tools as online
    except ImportError:
        raise JdubError("this copy of JDUB never downloads: give the folder of a release with --from FOLDER") from None
    return put_in_place(cfg, names, env, emit, online.fetch, None)
