"""Making the release folder: the program archive, the seed in parts, the installer, the manifest and the list of hashes."""
from __future__ import annotations

import datetime
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from jdub import MILESTONE, VERSION, JdubError, seed
from jdub.lock import Lock
from jdub.release import BUILDING, INSTALLER, KEY, MANIFEST, PROGRAM, SEED_NAME, SIGNATURE, SUMS, check, tools_part
from jdub.settings import Settings

SKIP_DIRS = {"__pycache__", ".git", "ci-out", "seed-out", "release-out", ".jdub", ".ruff_cache", ".venv", "node_modules"}
SKIP_FILES = (".pyc", ".pyo", ".tar", ".zst", ".part", ".DS_Store")
OWN_CONFIG, KEPT = "iac/config/", "README.md"            # the folder of your files, and the name of the pages of it that are carried
MIB = 1024 * 1024
CHUNK = 8 * MIB
MAX_PARTS = 99
NEEDED = ("RELEASE_PART_MIB", "RELEASE_INCLUDE", "RELEASE_INSTALLER")
ARCH_NAME = re.compile(r"[a-z0-9_]+")


def conf(cfg: Settings, env: Mapping[str, str]) -> Dict[str, str]:
    """Read the settings of the release build from vars/release.env.

    Inputs:
        cfg: the settings.
        env: the environment; a variable of the same name replaces a line.
    Returns:
        The settings by name.
    Calls:
        None.
    """
    found: Dict[str, str] = {}
    path = cfg.root / "vars" / "release.env"
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        name, sep, value = line.partition("=")
        if sep and name.strip() and not name.lstrip().startswith("#"):
            found[name.strip()] = env.get(name.strip(), value.strip())
    return found


def git(cfg: Settings, *argv: str) -> str:
    """Ask Git about the repository folder.

    Inputs:
        cfg: the settings.
        argv: the words after git.
    Returns:
        What Git printed, without the end of line; nothing when Git is not there, the folder is not a repository or the question failed.
    Calls:
        subprocess.run - runs an outside command and waits
    """
    try:
        done = subprocess.run(["git", "-C", str(cfg.root), *argv], capture_output=True, text=True, check=False)
    except OSError:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def listing(cfg: Settings, settings: Mapping[str, str]) -> Tuple[List[str], List[str]]:
    """List the files of the program archive.

    Inputs:
        cfg: the settings.
        settings: the settings of the release build (RELEASE_INCLUDE, RELEASE_EXCLUDE).
    Returns:
        (the files from the repository folder, sorted; the files of your own configuration that were left out).
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        os.walk - lists a folder tree
        Path - builds a filesystem path
    """
    root, found, own = cfg.root, set(), []
    out = tuple(item.rstrip("/") for item in settings.get("RELEASE_EXCLUDE", "").split())
    for item in settings.get("RELEASE_INCLUDE", "").split():
        top = root / item
        if top.is_symlink() or not (top.is_file() or top.is_dir()):
            raise JdubError(f"RELEASE_INCLUDE names {item}, which is not a file or folder of {root}")
        paths = [top]
        if top.is_dir():
            paths = []
            for folder, dirs, files in os.walk(top):
                dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
                paths += [Path(folder) / name for name in sorted(files)]
        for path in paths:
            rel = path.relative_to(root).as_posix()
            if path.name.endswith(SKIP_FILES) or any(rel == name or rel.startswith(name + "/") for name in out):
                continue
            if rel.startswith(OWN_CONFIG) and path.name != KEPT:
                own.append(rel)
            elif path.is_symlink():
                raise JdubError(f"{rel} is a link: the program archive carries files only")
            else:
                found.add(rel)
    return sorted(found), own


def program(cfg: Settings, files: List[str], version: str, epoch: int, dest: Path) -> None:
    """Write the program archive: the same bytes every time for the same files.

    Inputs:
        cfg: the settings.
        files: the files, from the repository folder, sorted.
        version: the version, which names the one folder in the archive.
        epoch: the time every entry is given.
        dest: the archive to write.
    Returns:
        Nothing. Owners are root with no name, permissions are 0644 (0755 for folders, for jdub and for shell scripts), and the compression carries no time.
    Calls:
        Path - builds a filesystem path
        gzip.GzipFile - writes a compressed file
        tarfile.open - opens a tar archive
        tarfile.TarInfo - describes one entry of an archive
    """
    top = f"jdub-{version}"
    folders = sorted({str(parent) for rel in files for parent in Path(rel).parents if str(parent) != "."})
    with dest.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as zipped:
        with tarfile.open(fileobj=zipped, mode="w", format=tarfile.GNU_FORMAT) as tar:
            for name in [""] + folders + files:
                path = cfg.root / name
                info = tarfile.TarInfo(f"{top}/{name}" if name else top)
                info.mtime, info.uid, info.gid, info.uname, info.gname = epoch, 0, 0, "", ""
                if not name or path.is_dir():
                    info.type, info.mode = tarfile.DIRTYPE, 0o755
                    tar.addfile(info)
                    continue
                info.size = path.stat().st_size
                info.mode = 0o755 if name == "jdub" or name.endswith(".sh") else 0o644
                with path.open("rb") as handle:
                    tar.addfile(info, handle)


def cut(source: Path, size: int, dest: Path, stem: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Copy a file into the release, whole when it fits a file of the forge and in parts when it does not.

    Inputs:
        source: the file.
        size: the most bytes a file of the release may have.
        dest: the release folder.
        stem: the name of the file in the release; a part is called stem.part01, stem.part02 and so on.
    Returns:
        (the SHA-256 of the whole file, one entry for each file written with its name, hash and size).
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        hashlib.sha256 - hashes bytes with SHA-256
    """
    total = source.stat().st_size
    count = 1 if total <= size else -(-total // size)
    if count > MAX_PARTS:
        raise JdubError(f"{source.name} would be cut into {count} parts, and {MAX_PARTS} is the most the names allow: raise RELEASE_PART_MIB")
    whole, entries = hashlib.sha256(), []
    with source.open("rb") as handle:
        for number in range(1, count + 1):
            name = stem if count == 1 else f"{stem}.part{number:02d}"
            part, left = hashlib.sha256(), (total if count == 1 else min(size, total - (number - 1) * size))
            with (dest / name).open("wb") as out:
                while left:
                    chunk = handle.read(min(CHUNK, left))
                    if not chunk:
                        raise JdubError(f"{source} ended before the {total} bytes it had when it was measured: it is being written to; build it again")
                    out.write(chunk)
                    part.update(chunk)
                    whole.update(chunk)
                    left -= len(chunk)
            entries.append({"name": name, "sha256": part.hexdigest(), "bytes": (dest / name).stat().st_size})
    return whole.hexdigest(), entries


def clear(out: Path) -> None:
    """Make the release folder ready: new, or the folder of an earlier release emptied.

    Inputs:
        out: the folder.
    Returns:
        Nothing. A folder that holds anything but a release is refused, so that a wrong --out never removes a person's files.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        shutil.rmtree - deletes a folder tree
    """
    if out.exists() and any(out.iterdir()):
        if not ((out / MANIFEST).is_file() or (out / BUILDING).is_file()):
            raise JdubError(f"{out} has files in it and is not the folder of a release ({MANIFEST} is not there): name an empty or new folder with --out")
        try:
            shutil.rmtree(out)
        except OSError as bad:
            raise JdubError(f"the earlier release in {out} cannot be removed ({bad.strerror or bad}): remove it, or name another folder with --out") from None
    out.mkdir(parents=True, exist_ok=True)


def stamp(cfg: Settings, env: Mapping[str, str], now: Callable[[], datetime.datetime]) -> int:
    """Choose the time given to every entry of the program archive.

    The same files then make the same archive.

    Inputs:
        cfg: the settings.
        env: the environment; SOURCE_DATE_EPOCH, when it holds seconds, is used.
        now: the time.
    Returns:
        The seconds since 1970: SOURCE_DATE_EPOCH, else the time of the last commit, else now.
    Calls:
        git - Ask Git about the repository folder.
    """
    given = env.get("SOURCE_DATE_EPOCH", "")
    if given.isdigit():
        return int(given)
    when = git(cfg, "log", "-1", "--format=%ct")
    return int(when) if when.isdigit() else int(now().timestamp())


def provenance(cfg: Settings, commit: str) -> Dict[str, Any]:
    """Say which source the release was made from.

    Inputs:
        cfg: the settings.
        commit: the commit the person or the workflow names; empty asks Git.
    Returns:
        commit (the id, or "unknown") and dirty (True when files differ from the commit, False when they do not, None when Git cannot say).
    Calls:
        git - Ask Git about the repository folder.
    """
    inside = git(cfg, "rev-parse", "--is-inside-work-tree") == "true"
    return {"commit": commit or git(cfg, "rev-parse", "HEAD") or "unknown", "dirty": bool(git(cfg, "status", "--porcelain")) if inside else None}


def inspect(folder: Path, lock: Lock) -> Dict[str, Any]:
    """Check a seed the way the installer will, before anything is made.

    Inputs:
        folder: the folder `jdub seed build` made.
        lock: the versions the program of this release pins.
    Returns:
        What SEED.json says: arch, files (name to hash and size), images and assurance. Any difference from this release is an error that lists them all.
    Calls:
        json.loads - parses JSON text
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        ARCH_NAME.fullmatch
        seed.sha256_file
    """
    try:
        made = json.loads((folder / seed.MANIFEST).read_text(encoding="utf-8"))
        architecture, listed, images = str(made["arch"]), dict(made["files"]), dict(made["images"])
    except (OSError, ValueError, KeyError, TypeError):
        raise JdubError(f"{folder} is not a seed: it has no readable {seed.MANIFEST} (make one with 'jdub seed build')") from None
    if not ARCH_NAME.fullmatch(architecture):
        raise JdubError(f"the seed in {folder} names the processor family {architecture!r}, which cannot be part of a file name")
    bad = [] if made.get("jdub") == VERSION else [f"it was built by JDUB {made.get('jdub')} and this is {VERSION}"]
    for key in lock.keys():
        have, digest = images.get(key) or {}, lock.entry(key).get("digest", "")
        if have.get("ref") != lock.image(key) or (digest and have.get("digest") != digest):
            bad.append(f"its image {key} is not the one bundles/lock.json pins")
    bad += [f"it does not list {name}" for name in (seed.IMAGES, f"k3s-airgap-images-{architecture}.tar.zst") if name not in listed]
    for name, wanted in sorted(listed.items()):
        if "/" in name or not (folder / name).is_file() or seed.sha256_file(folder / name) != wanted.get("sha256"):
            bad.append(f"{name} is missing or does not match its hash")
    if bad:
        raise JdubError(f"the seed in {folder} cannot go into this release: " + "; ".join(bad) + ". Build it again with 'jdub seed build'")
    return {"arch": architecture, "files": listed, "images": images, "assurance": made.get("assurance", {})}


def pack_seed(folder: Path, info: Dict[str, Any], out: Path, size: int, emit: Callable[[str], None]) -> Dict[str, Any]:
    """Copy a seed into the release, each file in parts when it is too big for a file of the forge.

    Inputs:
        folder: the folder `jdub seed build` made.
        info: what inspect said about it.
        out: the release folder.
        size: the most bytes a file of the release may have.
        emit: shows a line of progress.
    Returns:
        The seed's entry of RELEASE.json: its processor family, what was done to its images, and each file with its whole hash and its parts.
    Calls:
        SEED_NAME.format
        cut - Copy a file into the release, whole when it fits a file of the forge and in parts when it does not.
        shutil.copyfile
        seed.sha256_file
    """
    architecture = info["arch"]
    prefix = SEED_NAME.format(version=VERSION, arch=architecture)
    entry: Dict[str, Any] = {"arch": architecture, "prefix": prefix, "assurance": info["assurance"], "files": {}}
    for name in sorted(info["files"]):
        emit(f"seed {architecture}: {name} ({(folder / name).stat().st_size // MIB} MiB)")
        whole, parts = cut(folder / name, size, out, f"{prefix}.{name}")
        entry["files"][name] = {"sha256": whole, "bytes": (folder / name).stat().st_size, "parts": parts}
    shutil.copyfile(folder / seed.MANIFEST, out / f"{prefix}.{seed.MANIFEST}")
    entry["manifest"] = {"name": f"{prefix}.{seed.MANIFEST}", "sha256": seed.sha256_file(out / f"{prefix}.{seed.MANIFEST}")}
    return entry


def describe(path: Path) -> Dict[str, Any]:
    """Name a file of the release by its hash and size, for RELEASE.json.

    Inputs:
        path: the file.
    Returns:
        name, sha256 and bytes.
    Calls:
        seed.sha256_file
    """
    return {"name": path.name, "sha256": seed.sha256_file(path), "bytes": path.stat().st_size}


def settings_for(cfg: Settings, env: Mapping[str, str]) -> Tuple[Dict[str, str], int]:
    """Read vars/release.env and make sure that what the build needs is in it and makes sense.

    Inputs:
        cfg: the settings.
        env: the environment, whose RELEASE_* names replace lines.
    Returns:
        (the settings, the most bytes a file of the release may have).
    Calls:
        conf - Read the settings of the release build from vars/release.env.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    settings = conf(cfg, env)
    lacking = [name for name in NEEDED if not settings.get(name)]
    if lacking:
        raise JdubError(f"vars/release.env does not give {', '.join(lacking)}")
    try:
        size = int(float(settings["RELEASE_PART_MIB"]) * MIB)
    except ValueError:
        size = 0
    if size < 1024:
        raise JdubError(f"RELEASE_PART_MIB is {settings['RELEASE_PART_MIB']!r}, and it must be a number of MiB of at least 0.001")
    if not (cfg.root / settings["RELEASE_INSTALLER"]).is_file():
        raise JdubError(f"the installer {settings['RELEASE_INSTALLER']} (RELEASE_INSTALLER) is not there")
    return settings, size


def build(cfg: Settings, seeds: List[Path], out: Path, emit: Callable[[str], None], expect: str = "", commit: str = "", env: Optional[Mapping[str, str]] = None,
          now: Callable[[], datetime.datetime] = lambda: datetime.datetime.now(datetime.timezone.utc), tools: Optional[Path] = None) -> Path:
    """Make the release folder and check it the way the installer will.

    Inputs:
        cfg: the settings.
        seeds: the folders `jdub seed build` made, one for each processor family; none makes a release of the program alone.
        out: the folder to make; an earlier release in it is replaced.
        emit: shows a line of progress.
        expect: the version the tag says; a different VERSION in this copy of JDUB is an error. A leading v is taken off.
        commit: the commit the release is made from; empty asks Git.
        env: the environment (RELEASE_* names replace lines of vars/release.env; SOURCE_DATE_EPOCH fixes the time of the archive); None takes the real one.
        now: the time (tests replace it).
        tools: the folder `jdub release tools` made; its programs and wheels go into the release as the tools file. None makes a release with no tools file.
    Returns:
        The release folder. It holds the program archive, the seeds in parts, the tools file when there is one, the installer, the public key when there is one,
        RELEASE.json and SHA256SUMS; the signature is made afterwards, by the person or workflow that holds the private key.
    Calls:
        settings_for - Read vars/release.env and make sure that what the build needs is in it and makes sense.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        listing - List the files of the program archive.
        Lock.read
        inspect - Check a seed the way the installer will, before anything is made.
        tools_part.inspect
        clear - Make the release folder ready: new, or the folder of an earlier release emptied.
        PROGRAM.format
        stamp - Choose the time given to every entry of the program archive.
        program - Write the program archive: the same bytes every time for the same files.
        pack_seed - Copy a seed into the release, each file in parts when it is too big for a file of the forge.
        tools_part.add
        shutil.copyfile
        provenance - Say which source the release was made from.
        describe - Name a file of the release by its hash and size, for RELEASE.json.
        check.fingerprint - Name a public key by the hash of its file.
        json.dumps - writes JSON text
        seed.sha256_file
        check.check - Read a release folder the way the installer does.
    """
    env = os.environ if env is None else env
    settings, size = settings_for(cfg, env)
    wanted = expect[1:] if expect.startswith("v") else expect
    if wanted and wanted != VERSION:
        raise JdubError(f"the release is for version {wanted} and this copy of JDUB is version {VERSION}: tag the commit that says {wanted}, or change VERSION in src/jdub/__init__.py")
    files, own = listing(cfg, settings)
    lock = Lock.read(cfg)
    infos = [inspect(folder, lock) for folder in seeds]
    gathered = tools_part.inspect(tools, cfg) if tools else None
    arches = [info["arch"] for info in infos]
    if len(set(arches)) != len(arches):
        raise JdubError("two of the seeds are for the same processor family: a release carries one seed for each")
    clear(out)
    (out / BUILDING).write_text("a release is being made in this folder; if this file is still here, the build stopped halfway and the next one replaces it\n", encoding="utf-8")
    archive = out / PROGRAM.format(version=VERSION)
    epoch = stamp(cfg, env, now)
    program(cfg, files, VERSION, epoch, archive)
    if archive.stat().st_size > size:
        raise JdubError(f"the program archive is {archive.stat().st_size // 1024} KiB and a file of the release may be {size // 1024} KiB: raise RELEASE_PART_MIB")
    emit(f"program: {archive.name}, {len(files)} files, {archive.stat().st_size // 1024} KiB" + (f" (left out {len(own)} of your own files under iac/config)" if own else ""))
    entries = [pack_seed(folder, info, out, size, emit) for folder, info in sorted(zip(seeds, infos), key=lambda pair: pair[1]["arch"])]
    carried = tools_part.add(tools, gathered, out, size, epoch, emit) if tools and gathered else None
    shutil.copyfile(cfg.root / settings["RELEASE_INSTALLER"], out / INSTALLER)
    (out / INSTALLER).chmod(0o755)
    key = cfg.root / settings.get("RELEASE_PUBLIC_KEY", "")
    if settings.get("RELEASE_PUBLIC_KEY") and key.is_file():
        shutil.copyfile(key, out / KEY)
    manifest: Dict[str, Any] = {"schemaVersion": 1, "name": "jdub", "version": VERSION, "milestone": MILESTONE, "created": now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "source": provenance(cfg, commit), "program": {**describe(archive), "files": len(files), "folder": f"jdub-{VERSION}"},
                                "installer": describe(out / INSTALLER), "key": None, "seeds": entries, "tools": carried}
    if (out / KEY).is_file():
        manifest["key"] = {**describe(out / KEY), "fingerprint": check.fingerprint(out / KEY)}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / BUILDING).unlink()
    names = sorted(path.name for path in out.iterdir() if path.name not in (SUMS, SIGNATURE))
    (out / SUMS).write_text("".join(f"{seed.sha256_file(out / name)}  {name}\n" for name in names), encoding="utf-8")
    problems, notes = check.check(out)
    if problems:
        raise JdubError("the release that was just made does not check out, and that is a fault in JDUB: " + "; ".join(problems))
    for note in notes:
        emit(f"note: {note}")
    emit(f"the release is in {out}: {len(names) + 1} files, {sum((out / n).stat().st_size for n in names) // MIB} MiB. Sign {SUMS} to make it a signed release ('jdub release check {out}' reads it)")
    return out
