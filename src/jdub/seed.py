"""The seed: everything JDUB needs to make a cluster, as one folder that can be carried on a drive to a machine with no internet.

`jdub seed build` is the only thing in JDUB that uses the network (the builder's one job): it pulls the images in bundles/lock.json, saves them
into one archive, downloads the k3s system images, and checks every file against its hash. `jdub seed load` is what an air-gapped machine runs:
it checks the same hashes and loads the images. `jdub up` never pulls; when the seed is not there it says so and names the next command.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from jdub import VERSION, JdubError
from jdub.lock import Lock, arch
from jdub.settings import Settings

Download = Callable[[str, Path, Callable[[str], None]], str]
IMAGES = "images.tar"
MANIFEST = "SEED.json"
# What the seed's images have had done to them, in words that a person and a program can both read. Only the first is true until milestone M8 (the release gate).
ASSURANCE = {"pinned_by_digest": True, "signatures_checked": False, "scanned": False, "hardened": False, "evidence": False, "release_gate": "milestone M8"}
SAYING = ("the images are the projects' own, pinned by digest and nothing more: not scanned, not hardened, no signature checked and no evidence written "
          "(the release gate that does these is milestone M8)")
BRIEF = "note: the images are pinned by digest only, not scanned or hardened yet (milestone M8)"


def seed_dir(cfg: Settings) -> Path:
    """Name the folder where this machine keeps its seed.

    Inputs:
        cfg: the settings.
    Returns:
        JDUB_SEED_DIR, or the folder seed inside the state folder.
    Calls:
        Path - builds a filesystem path
    """
    given = cfg.get("JDUB_SEED_DIR")
    return Path(given).expanduser() if given else cfg.state_dir() / "seed"


def airgap_name(cfg: Settings) -> str:
    """Name the archive of k3s's system images for this machine's processor.

    Inputs:
        cfg: the settings.
    Returns:
        For example k3s-airgap-images-amd64.tar.zst.
    Calls:
        arch - Say which processor family this machine has, in the words release files use.
    """
    return f"k3s-airgap-images-{arch(cfg)}.tar.zst"


def airgap_path(cfg: Settings) -> Path:
    """Name the place where `jdub up` looks for the k3s system images.

    Inputs:
        cfg: the settings.
    Returns:
        The file's path inside the seed folder.
    Calls:
        seed_dir - Name the folder where this machine keeps its seed.
        airgap_name - Name the archive of k3s's system images for this machine's processor.
    """
    return seed_dir(cfg) / airgap_name(cfg)


def sha256_file(path: Path) -> str:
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


def download(url: str, dest: Path, emit: Callable[[str], None]) -> str:
    """Download a file and hash it as it arrives (the builder's only use of the network).

    Inputs:
        url: the address.
        dest: where to write the file.
        emit: shows a line of progress.
    Returns:
        The file's SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
        urllib.request.urlopen
        open
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    digest, done, shown = hashlib.sha256(), 0, 0
    try:
        with urllib.request.urlopen(url, timeout=60) as reply, open(dest, "wb") as out:    # noqa: S310  (a pinned https address from the lock file)
            total = int(reply.headers.get("Content-Length") or 0)
            for block in iter(lambda: reply.read(1 << 20), b""):
                out.write(block)
                digest.update(block)
                done += len(block)
                if total and done * 10 // total > shown:
                    shown = done * 10 // total
                    emit(f"downloading {dest.name}: {shown * 10}%")
    except (urllib.error.URLError, OSError) as bad:
        raise JdubError(f"the download of {url} failed: {bad}. A seed is built on a machine with internet; copy the finished folder to this one instead") from None
    return digest.hexdigest()


def wanted_sum(sums_text: str, name: str) -> str:
    """Find a file's hash in a sha256sum list.

    Inputs:
        sums_text: the list, lines of "hash  name".
        name: the file's name.
    Returns:
        The hash, or "" when the list does not hold it.
    Calls:
        None.
    """
    for line in sums_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            return parts[0].lower()
    return ""


def status(cfg: Settings, rt: Any, lock: Lock) -> Dict[str, Any]:
    """Say what of the seed is on this machine.

    Inputs:
        cfg: the settings.
        rt: the container runtime.
        lock: the versions.
    Returns:
        images (key to whether it is loaded), airgap (the k3s system images are in the seed folder), manifest (SEED.json is there) and ready.
    Calls:
        airgap_path - Name the place where `jdub up` looks for the k3s system images.
        seed_dir - Name the folder where this machine keeps its seed.
    """
    images = {key: rt.image_exists(ref) for key, ref in lock.refs().items()}
    airgap = airgap_path(cfg).is_file()
    return {"images": images, "airgap": airgap, "manifest": (seed_dir(cfg) / MANIFEST).is_file(), "ready": all(images.values()) and airgap}


def require(cfg: Settings, rt: Any, lock: Lock, keys: List[str]) -> None:
    """Insist that the images a cluster needs and the k3s system images are on this machine.

    Inputs:
        cfg: the settings.
        rt: the container runtime.
        lock: the versions.
        keys: the images this cluster needs.
    Returns:
        Nothing. When something is missing the error says what, and which command makes it right.
    Calls:
        status - Say what of the seed is on this machine.
        airgap_name - Name the archive of k3s's system images for this machine's processor.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    state = status(cfg, rt, lock)
    missing = [lock.image(key) for key in keys if not state["images"].get(key)]
    if state["airgap"] and not missing:
        return
    if not state["airgap"]:
        missing.append(f"the k3s system images ({airgap_name(cfg)})")
    raise JdubError("this machine does not have what a cluster is made from: " + ", ".join(missing) + ". JDUB never downloads while it makes a cluster. "
                    "On a machine with internet run 'jdub seed build' (on this one, if it has internet, that is all you need); on one without, copy the "
                    "folder it makes here and run 'jdub seed load FOLDER'")


def build(cfg: Settings, rt: Any, lock: Lock, emit: Callable[[str], None], fetch: Download = download,
          now: Callable[[], datetime.datetime] = lambda: datetime.datetime.now(datetime.timezone.utc)) -> Path:
    """Build the seed: save the images, download and check the k3s system images, write the manifest.

    Inputs:
        cfg: the settings.
        rt: the container runtime.
        lock: the versions; digests found for the first time are written into it.
        emit: shows a line of progress.
        fetch: downloads a file and returns its hash (tests replace it).
        now: the time (tests replace it).
    Returns:
        The seed folder. A digest in the lock that a pull does not give is an error: a tag that moved is not accepted quietly.
    Calls:
        seed_dir - Name the folder where this machine keeps its seed.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        airgap_name - Name the archive of k3s's system images for this machine's processor.
        arch - Say which processor family this machine has, in the words release files use.
        urllib.parse.quote
        wanted_sum - Find a file's hash in a sha256sum list.
        sha256_file - Hash a file, reading it in pieces.
        json.dumps - writes JSON text
    """
    out = seed_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    found: Dict[str, Any] = {}
    for key in lock.keys():
        emit(f"pulling {lock.pull_ref(key)}")
        rt.image_pull(lock.pull_ref(key))
        if lock.pull_ref(key) != lock.image(key):
            rt.image_tag(lock.pull_ref(key), lock.image(key))
        digest = rt.image_digest(lock.image(key)) or lock.entry(key).get("digest", "")
        if lock.entry(key).get("digest") and digest != lock.entry(key)["digest"]:
            raise JdubError(f"{lock.image(key)} has the digest {digest}, and bundles/lock.json pins {lock.entry(key)['digest']}: the tag was moved or the lock is wrong")
        if digest and not lock.entry(key).get("digest"):
            lock.set_digest(key, digest)
            emit(f"recorded the digest of {key}: {digest}")
        found[key] = {"ref": lock.image(key), "digest": digest}
    emit("saving the images into one archive")
    rt.image_save(list(lock.refs().values()), str(out / IMAGES))
    entry, name, architecture = lock.file("k3s-airgap"), airgap_name(cfg), arch(cfg)
    words = {"release": urllib.parse.quote(entry["release"], safe=""), "arch": architecture}
    sums_path = out / "sha256sum.txt"
    fetch(entry["sums_url"].format(**words), sums_path, emit)
    expected = wanted_sum(sums_path.read_text(encoding="utf-8"), name)
    sums_path.unlink()
    if not expected:
        raise JdubError(f"the k3s release does not list {name} in its sha256 file, so the download cannot be checked")
    if entry["sha256"].get(architecture) and entry["sha256"][architecture] != expected:
        raise JdubError(f"the k3s release's hash for {name} differs from the one pinned in bundles/lock.json ({entry['sha256'][architecture]})")
    got = fetch(entry["url"].format(**words), out / name, emit)
    if got != expected:
        (out / name).unlink()
        raise JdubError(f"{name} was downloaded but its hash is {got} and the release says {expected}: it was removed")
    entry["sha256"][architecture] = expected
    files = {n: {"sha256": sha256_file(out / n), "bytes": (out / n).stat().st_size} for n in (IMAGES, name)}
    assurance = {**ASSURANCE, "pinned_by_digest": all(item["digest"] for item in found.values())}
    manifest = {"schemaVersion": 1, "created": now().strftime("%Y-%m-%dT%H:%M:%SZ"), "jdub": VERSION, "arch": architecture, "images": found, "files": files,
                "assurance": assurance}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    lock.save()
    emit(SAYING)
    emit(f"the seed is in {out}: {sum(f['bytes'] for f in files.values()) // (1024 * 1024)} MiB")
    return out


def load(cfg: Settings, rt: Any, lock: Lock, source: Path, emit: Callable[[str], None]) -> Path:
    """Load a seed built elsewhere: check every hash, load the images, keep the system images.

    The k3s system images stay where `jdub up` looks for them.

    Inputs:
        cfg: the settings.
        rt: the container runtime.
        lock: the versions.
        source: the folder `jdub seed build` made.
        emit: shows a line of progress.
    Returns:
        The seed folder of this machine. Nothing is loaded when any hash differs.
    Calls:
        json.loads - parses JSON text
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        sha256_file - Hash a file, reading it in pieces.
        seed_dir - Name the folder where this machine keeps its seed.
        airgap_name - Name the archive of k3s's system images for this machine's processor.
        shutil.copy2 - copies a file with its timestamps
    """
    try:
        manifest = json.loads((source / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise JdubError(f"{source} is not a seed: it has no readable {MANIFEST}") from None
    for name, wanted in manifest["files"].items():
        have = source / name
        if not have.is_file() or sha256_file(have) != wanted["sha256"]:
            raise JdubError(f"{name} in {source} is missing or does not match its hash: the copy is damaged, so nothing was loaded")
        emit(f"checked {name}")
    emit("loading the images")
    rt.image_load(str(source / IMAGES))
    lacking = [ref for ref in lock.refs().values() if not rt.image_exists(ref)]
    if lacking:
        raise JdubError(f"the seed was loaded but these images are still missing: {', '.join(lacking)}. It was built for other versions than bundles/lock.json names")
    here = seed_dir(cfg)
    if source.resolve() != here.resolve():
        here.mkdir(parents=True, exist_ok=True)
        for name in (airgap_name(cfg), MANIFEST):
            shutil.copy2(source / name, here / name)
    emit(f"the seed is ready in {here}")
    return here


def describe(cfg: Settings, state: Dict[str, Any]) -> Optional[str]:
    """Write what the seed lacks, or nothing when it is complete.

    Inputs:
        cfg: the settings.
        state: what status gave.
    Returns:
        A sentence, or None.
    Calls:
        airgap_name - Name the archive of k3s's system images for this machine's processor.
    """
    lacking = [key for key, there in state["images"].items() if not there] + ([] if state["airgap"] else [airgap_name(cfg)])
    return None if not lacking else "not on this machine: " + ", ".join(lacking)
