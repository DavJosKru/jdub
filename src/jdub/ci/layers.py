"""An image saved as an archive, read with no engine: its configuration and the files its layers stack up to."""
from __future__ import annotations

import json
import tarfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

WHITEOUT = ".wh."               # a file of a layer that starts like this deletes the name after it from the layers below
OPAQUE = ".wh..wh..opq"         # a file of this name empties its folder of what the layers below put in it
PASSWD = "etc/passwd"           # the file that names the users: read, to tell who a user name is
LARGEST_PASSWD = 1 << 20        # a bigger one is not read
BROKEN = (tarfile.TarError, OSError, EOFError, zlib.error, KeyError, IndexError, TypeError, json.JSONDecodeError)


class ImageError(ValueError):
    """The archive is not an image, or one this code cannot read; the message says what to do."""


@dataclass(frozen=True)
class Item:
    """One thing the image holds: its path (no slash at the start), what it is (file, dir, link or other), its permission bits and its size."""

    path: str
    kind: str
    mode: int
    size: int


@dataclass(frozen=True)
class Image:
    """What an archive holds: the configuration of the image, the things its layers stack up to (by path) and its /etc/passwd."""

    config: Dict[str, Any]
    items: Dict[str, Item]
    passwd: str


def norm(name: str) -> str:
    """Put the name of an archive member in the form the rules use.

    Inputs:
        name: the name in the archive, such as ./usr/bin/env or /etc/passwd.
    Returns:
        The name with / between the parts and no ./ or / at its start.
    Calls:
        None.
    """
    return "/".join(part for part in name.split("/") if part not in ("", "."))


def read_json(outer: tarfile.TarFile, members: Dict[str, tarfile.TarInfo], name: str) -> Any:
    """Read a JSON file inside the archive.

    Inputs:
        outer: the opened archive.
        members: its members by their normal names.
        name: the file's name in it.
    Returns:
        The parsed content.
    Calls:
        norm - Put the name of an archive member in the form the rules use.
        ImageError - The archive is not an image, or one this code cannot read; the message says what to do.
        json.load - parses JSON from a file
    """
    member = members.get(norm(name))
    handle = outer.extractfile(member) if member is not None else None
    if handle is None:
        raise ImageError(f"the archive holds no file {name}")
    return json.load(handle)


def blob(digest: str) -> str:
    """Give the name of an OCI blob in the archive.

    Inputs:
        digest: such as sha256:ab12.
    Returns:
        blobs/sha256/ab12.
    Calls:
        None.
    """
    algorithm, _, value = digest.partition(":")
    return f"blobs/{algorithm}/{value}"


def describe(outer: tarfile.TarFile, members: Dict[str, tarfile.TarInfo]) -> Tuple[str, List[str]]:
    """Find the configuration and the layers of the image in an archive.

    Inputs:
        outer: the opened archive.
        members: its members by their normal names.
    Returns:
        The name of the configuration file, and the names of the layers from the bottom to the top. An archive with several images gives the first.
    Calls:
        read_json - Read a JSON file inside the archive.
        ImageError - The archive is not an image, or one this code cannot read; the message says what to do.
        blob - Give the name of an OCI blob in the archive.
    """
    if "manifest.json" in members:
        first = read_json(outer, members, "manifest.json")[0]
        return first["Config"], list(first["Layers"])
    if "index.json" not in members:
        raise ImageError("this is not an image archive (it has neither manifest.json nor index.json): save the image with docker save")
    manifest = read_json(outer, members, blob(read_json(outer, members, "index.json")["manifests"][0]["digest"]))
    if "manifests" in manifest:
        manifest = read_json(outer, members, blob(manifest["manifests"][0]["digest"]))
    return blob(manifest["config"]["digest"]), [blob(layer["digest"]) for layer in manifest["layers"]]


def stream(outer: tarfile.TarFile, members: Dict[str, tarfile.TarInfo], name: str) -> tarfile.TarFile:
    """Open one layer to be read from its start to its end.

    Inputs:
        outer: the opened archive.
        members: its members by their normal names.
        name: the layer's name in it.
    Returns:
        The layer as a stream (plain, gzip, bzip2 or xz).
    Calls:
        norm - Put the name of an archive member in the form the rules use.
        ImageError - The archive is not an image, or one this code cannot read; the message says what to do.
        tarfile.open - opens a tar archive
    """
    member = members.get(norm(name))
    handle = outer.extractfile(member) if member is not None else None
    if handle is None:
        raise ImageError(f"the layer {name} is not in the archive")
    try:
        return tarfile.open(fileobj=handle, mode="r|*")
    except tarfile.ReadError:
        raise ImageError(f"the layer {name} cannot be read (one packed with zstd cannot be: save the image with gzip layers)") from None


def kind_of(member: tarfile.TarInfo) -> str:
    """Say what an archive member is.

    Inputs:
        member: the member.
    Returns:
        file (a hard link counts as a file), dir, link (a symbolic link) or other.
    Calls:
        None.
    """
    return "file" if member.isreg() or member.islnk() else "dir" if member.isdir() else "link" if member.issym() else "other"


def hidden(path: str, gone: set, emptied: set) -> bool:
    """Say whether a layer hides a path of the layers below it.

    Inputs:
        path: a path from a lower layer.
        gone: what the layer deletes, each with everything inside it.
        emptied: the folders the layer empties of what the layers below put in them ("" is the root).
    Returns:
        True when the path or a folder it is in is deleted, or a folder it is in is emptied.
    Calls:
        None.
    """
    parts = path.split("/")
    return any("/".join(parts[:i]) in gone for i in range(1, len(parts) + 1)) or any("/".join(parts[:i]) in emptied for i in range(len(parts)))


def apply(final: Dict[str, Item], outer: tarfile.TarFile, members: Dict[str, tarfile.TarInfo], name: str, found: Dict[str, str]) -> Dict[str, Item]:
    """Lay one layer over the things of the layers below it.

    Inputs:
        final: the things so far.
        outer: the opened archive.
        members: its members by their normal names.
        name: the layer's name in it.
        found: where the text of /etc/passwd is kept, under passwd, when this layer holds one.
    Returns:
        The things with the layer on top.
    Calls:
        stream - Open one layer to be read from its start to its end.
        norm - Put the name of an archive member in the form the rules use.
        Item - One thing the image holds: its path (no slash at the start), what it is (file, dir, link or other), its permission bits and its size.
        kind_of - Say what an archive member is.
        hidden - Say whether a layer hides a path of the layers below it.
    """
    added: List[Item] = []
    gone: set = set()
    emptied: set = set()
    with stream(outer, members, name) as layer:
        for member in layer:
            path = norm(member.name)
            folder, _, base = path.rpartition("/")
            if base == OPAQUE:
                emptied.add(folder)
            elif base.startswith(WHITEOUT):
                gone.add(f"{folder}/{base[len(WHITEOUT):]}" if folder else base[len(WHITEOUT):])
            elif path:
                added.append(Item(path, kind_of(member), member.mode & 0o7777, member.size if member.isreg() else 0))
                if path == PASSWD and member.isreg() and member.size <= LARGEST_PASSWD:
                    handle = layer.extractfile(member)
                    found["passwd"] = handle.read().decode("utf-8", "replace") if handle is not None else ""
    if gone or emptied:
        final = {path: item for path, item in final.items() if not hidden(path, gone, emptied)}
    final.update({item.path: item for item in added})
    return final


def read(path: Path) -> Image:
    """Read an image saved with docker save (or podman save, or an OCI layout) from its file.

    Inputs:
        path: the archive.
    Returns:
        The image: its configuration, what its layers stack up to and its /etc/passwd. Nothing is unpacked, no link is followed and no engine is asked.
    Calls:
        tarfile.open - opens a tar archive
        norm - Put the name of an archive member in the form the rules use.
        describe - Find the configuration and the layers of the image in an archive.
        read_json - Read a JSON file inside the archive.
        apply - Lay one layer over the things of the layers below it.
        ImageError - The archive is not an image, or one this code cannot read; the message says what to do.
        Image - What an archive holds: the configuration of the image, the things its layers stack up to (by path) and its /etc/passwd.
    """
    found: Dict[str, str] = {}
    try:
        with tarfile.open(path, "r:*") as outer:
            members = {norm(member.name): member for member in outer.getmembers()}
            config_name, layers = describe(outer, members)
            config = dict(read_json(outer, members, config_name))
            final: Dict[str, Item] = {}
            for name in layers:
                final = apply(final, outer, members, name, found)
    except ImageError:
        raise
    except BROKEN as exc:
        raise ImageError(f"{path} cannot be read as an image ({type(exc).__name__}: {exc})") from exc
    return Image(config, final, found.get("passwd", "") if PASSWD in final else "")
