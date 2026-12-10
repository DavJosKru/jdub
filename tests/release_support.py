"""What the release tests share: a small repository to make a release from, a seed that fits its lock, and ways to change a release folder and seal it again."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import subprocess
import tarfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

from tests import support
from jdub import VERSION, seed
from jdub.release import KEY, MANIFEST, SIGNATURE, SUMS, build
from jdub.runtime_fake import FAKE_AIRGAP

REPO = support.REPO
SETTINGS = ("RELEASE_OUT=release-out\nRELEASE_PART_MIB=1\nRELEASE_INCLUDE=jdub jdub.cmd README.md src bundles iac vars docs\n"
            "RELEASE_EXCLUDE=src/jdub/ci src/jdub/release vars/ci.env vars/release.env\nRELEASE_INSTALLER=installer/jdub-setup.sh\nRELEASE_PUBLIC_KEY=release/cosign.pub\n"
            "RELEASE_TOOLS_OUT=tools-out\nRELEASE_TOOLS_PYTHON=3.10 3.11 3.12\n")
PRESENT = {"jdub": "#!/bin/sh\necho jdub\n", "jdub.cmd": "@echo off\n", "README.md": "# JDUB\n", "src/jdub/__init__.py": f'VERSION = "{VERSION}"\n',
           "src/jdub/cli.py": "# the program\n", "src/jdub/ci/__init__.py": "# the pipeline: left out\n", "src/jdub/release/__init__.py": "# the release build: left out\n",
           "src/jdub/__pycache__/cli.cpython-310.pyc": "bytes", "iac/config/README.md": "# config\n", "iac/config/overlays/README.md": "# overlays\n",
           "iac/config/all.yaml": "mine: true\n", "docs/README.md": "# guides\n"}


def have(tool: str) -> bool:
    """Say whether a program is installed on this computer.

    Inputs:
        tool: its name.
    Returns:
        True when it is on the path.
    Calls:
        shutil.which - finds a program on PATH
    """
    return shutil.which(tool) is not None


def small_repo(lab: Any, **files: str) -> None:
    """Write a small repository into a lab: the program in miniature and the settings of a build.

    It holds the real installer and the real lock.

    Inputs:
        lab: the lab (made from the parts vars and bundles).
        files: files to add or change, with / written as __ in the name (src__jdub__cli.py).
    Returns:
        Nothing.
    Calls:
        shutil.copyfile - copies a file
    """
    wanted = {**PRESENT, **{name.replace("__", "/"): text for name, text in files.items()}}
    for name, text in wanted.items():
        (lab.root / name).parent.mkdir(parents=True, exist_ok=True)
        (lab.root / name).write_text(text, encoding="utf-8")
    (lab.root / "jdub").chmod(0o755)
    (lab.root / "installer").mkdir(exist_ok=True)
    shutil.copyfile(REPO / "installer" / "jdub-setup.sh", lab.root / "installer" / "jdub-setup.sh")
    (lab.root / "vars" / "release.env").write_text(SETTINGS, encoding="utf-8")


def make_seed(folder: Path, lock_file: Path, pad: int = 0, arch: str = "amd64", version: str = VERSION) -> Path:
    """Make a seed folder by hand that fits a lock.

    The images are written as the stand-in runtime writes them, and the system images are a few bytes.

    Inputs:
        folder: the folder to make.
        lock_file: the bundles/lock.json it must fit.
        pad: extra bytes in the images file, so that it is big enough to be cut into parts.
        arch: the processor family.
        version: the version of JDUB that built it.
    Returns:
        The folder.
    Calls:
        json.loads - parses JSON text
        json.dumps - writes JSON text
        hashlib.sha256 - hashes bytes with SHA-256
    """
    entries = json.loads(lock_file.read_text(encoding="utf-8"))["images"]
    refs = {key: f"{item['repo']}:{item['tag']}" for key, item in entries.items()}
    folder.mkdir(parents=True, exist_ok=True)
    safe = "".join(char if char.isalnum() else "_" for char in arch)
    data = {seed.IMAGES: json.dumps({"fake_images": list(refs.values()), "pad": "x" * pad}).encode(), f"k3s-airgap-images-{safe}.tar.zst": FAKE_AIRGAP + arch.encode()}
    files = {}
    for name, content in data.items():
        (folder / name).write_bytes(content)
        files[name] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
    made = {"schemaVersion": 1, "created": "2026-12-04T12:00:00Z", "jdub": version, "arch": arch, "files": files, "assurance": dict(seed.ASSURANCE),
            "images": {key: {"ref": ref, "digest": entries[key].get("digest", "")} for key, ref in refs.items()}}
    (folder / seed.MANIFEST).write_text(json.dumps(made, indent=2) + "\n", encoding="utf-8")
    return folder


def release(lab: Any, name: str = "out", seeds: Optional[List[Path]] = None, **env: str) -> Path:
    """Make a release in a lab, the way `jdub release build` does, with nothing from the real world in it.

    Inputs:
        lab: the lab, with a small repository in it.
        name: the folder to make, inside the lab.
        seeds: the seed folders (default: one made for the lab's lock).
        env: RELEASE_* settings for this build.
    Returns:
        The release folder.
    Calls:
        make_seed - Make a seed folder by hand that fits a lock.
        build.build - Make the release folder and check it the way the installer will.
    """
    seeds = seeds if seeds is not None else [make_seed(lab.path / f"seed-{name}", lab.root / "bundles" / "lock.json")]
    return build.build(lab.cfg, seeds, lab.path / name, lambda line: None, commit="abc123", env={"SOURCE_DATE_EPOCH": "1764849600", **env})


def relist(folder: Path) -> None:
    """Write SHA256SUMS again for the files that are in a folder, and nothing else.

    Inputs:
        folder: the release folder.
    Returns:
        Nothing. The manifest is left as it is, so a change to it stays a change.
    Calls:
        seed.sha256_file - Hash a file, reading it in pieces.
    """
    names = sorted(path.name for path in folder.iterdir() if path.name not in (SUMS, SIGNATURE))
    (folder / SUMS).write_text("".join(f"{seed.sha256_file(folder / name)}  {name}\n" for name in names), encoding="utf-8")


def seal(folder: Path) -> None:
    """Write RELEASE.json and SHA256SUMS again for a changed folder.

    Only the change is then wrong, and not the bookkeeping.

    Inputs:
        folder: the release folder.
    Returns:
        Nothing. The program, the installer, the key and the tools file are described again by what they are now, and every file is listed.
    Calls:
        json.loads - parses JSON text
        seed.sha256_file - Hash a file, reading it in pieces.
        json.dumps - writes JSON text
        relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
    """
    made = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    for field in ("program", "installer", "key", "tools"):
        if made.get(field):
            path = folder / made[field]["name"]
            made[field].update({"sha256": seed.sha256_file(path), "bytes": path.stat().st_size})
    (folder / MANIFEST).write_text(json.dumps(made, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    relist(folder)


def replace_program(folder: Path, entries: Dict[str, Optional[bytes]], links: Optional[Dict[str, str]] = None, keep_jdub: bool = True) -> None:
    """Replace the program archive of a release by one with chosen entries, and seal the folder.

    Inputs:
        folder: the release folder.
        entries: name to content; a content of None makes a folder.
        links: name to what a symbolic link of that name points at.
        keep_jdub: True adds a runnable jdub and the version file, unless the entries have them.
    Returns:
        Nothing.
    Calls:
        json.loads - parses JSON text
        tarfile.open - opens a tar archive
        tarfile.TarInfo
        io.BytesIO - holds bytes as a file
        json.dumps - writes JSON text
        seal - Write RELEASE.json and SHA256SUMS again for a changed folder.
    """
    made = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    top = made["program"]["folder"]
    base: Dict[str, Optional[bytes]] = {f"{top}/jdub": b"#!/bin/sh\n", f"{top}/src/jdub/__init__.py": f'VERSION = "{made["version"]}"\n'.encode()} if keep_jdub else {}
    wanted = {**base, **entries}
    with tarfile.open(folder / made["program"]["name"], "w:gz") as tar:
        for name, content in wanted.items():
            info = tarfile.TarInfo(name)
            if content is None:
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                tar.addfile(info)
            else:
                info.size, info.mode = len(content), 0o755 if name.endswith("/jdub") else 0o644
                tar.addfile(info, io.BytesIO(content))
        for name, target in (links or {}).items():
            link = tarfile.TarInfo(name)
            link.type, link.linkname = tarfile.SYMTYPE, target
            tar.addfile(link)
    made["program"]["files"] = sum(1 for content in wanted.values() if content is not None)
    (folder / MANIFEST).write_text(json.dumps(made, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    seal(folder)


def make_keys(folder: Path) -> Path:
    """Make an ECDSA key pair of the kind cosign makes, with OpenSSL.

    Inputs:
        folder: where to put cosign.key (the private half, as PEM) and cosign.pub.
    Returns:
        The public key's path.
    Calls:
        subprocess.run - runs an outside command and waits
    """
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(folder / "cosign.key")], check=True, capture_output=True)
    subprocess.run(["openssl", "ec", "-in", str(folder / "cosign.key"), "-pubout", "-out", str(folder / KEY)], check=True, capture_output=True)
    return folder / KEY


def sign_with(release_folder: Path, private: Path) -> None:
    """Sign SHA256SUMS the way cosign does it: ECDSA over SHA-256, written as base64 text.

    Inputs:
        release_folder: the release folder.
        private: the private key made by make_keys.
    Returns:
        Nothing. SHA256SUMS.sig is written.
    Calls:
        subprocess.run - runs an outside command and waits
        base64.b64encode - encodes bytes as base64
    """
    done = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(private), str(release_folder / SUMS)], check=True, capture_output=True)
    (release_folder / SIGNATURE).write_bytes(base64.b64encode(done.stdout) + b"\n")


class Case(unittest.TestCase):
    """A small repository in a lab, and Git that says nothing."""

    def setUp(self) -> None:
        """Make the lab, write the small repository into it and silence Git.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            small_repo - Write a small repository into a lab: the program in miniature and the settings of a build.
            mock.patch
        """
        self.lab = support.Lab(parts=("vars", "bundles"))
        self.addCleanup(self.lab.close)
        small_repo(self.lab)
        patcher = mock.patch("jdub.release.build.git", return_value="")
        patcher.start()
        self.addCleanup(patcher.stop)

    def lock(self) -> Path:
        """Name the lock of the lab.

        Inputs:
            None.
        Returns:
            The path of bundles/lock.json in the lab.
        Calls:
            None.
        """
        return self.lab.root / "bundles" / "lock.json"

    def made(self, **env: Any) -> Path:
        """Make a release in the lab.

        Inputs:
            env: RELEASE_* settings for the build; name and seeds of release() too.
        Returns:
            The release folder.
        Calls:
            release - Make a release in a lab, the way `jdub release build` does, with nothing from the real world in it.
        """
        return release(self.lab, **env)

    def manifest(self, folder: Path) -> Dict[str, Any]:
        """Read the manifest of a release folder.

        Inputs:
            folder: the release folder.
        Returns:
            What RELEASE.json says.
        Calls:
            json.loads - parses JSON text
        """
        return json.loads((folder / MANIFEST).read_text(encoding="utf-8"))

    def write_manifest(self, folder: Path, made: Dict[str, Any]) -> None:
        """Write the manifest of a release folder and list the files again.

        Only what changed in the manifest is then wrong.

        Inputs:
            folder: the release folder.
            made: the manifest.
        Returns:
            Nothing.
        Calls:
            json.dumps - writes JSON text
            relist - Write SHA256SUMS again for the files that are in a folder, and nothing else.
        """
        (folder / MANIFEST).write_text(json.dumps(made, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        relist(folder)
