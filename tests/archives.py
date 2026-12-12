"""A saved image made on the spot for the tests of the jobs that read one: layers of things with modes, a configuration, and the two layouts engines write."""
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

Entry = Tuple[Any, ...]     # (name, kind, mode) and, for a file its text, for a link what it points to: kind is file, dir, link, hard or other

CONFIG: Dict[str, Any] = {
    "architecture": "amd64", "os": "linux",
    "config": {"User": "10001", "Env": ["PATH=/usr/local/bin:/usr/bin", "HOME=/home/jdub"], "Labels": {"org.opencontainers.image.title": "jdub-toolbox"}},
    "history": [{"created_by": "/bin/sh -c #(nop) ADD file:abc in / "}, {"created_by": "RUN /bin/sh -c echo hello # buildkit"}],
}


def layer(entries: Sequence[Entry], compress: bool = False) -> bytes:
    """Make the bytes of one layer.

    Inputs:
        entries: the things in it, each (name, kind, mode[, text or target]).
        compress: whether to pack it with gzip.
    Returns:
        The tar (or the gzip of it).
    Calls:
        io.BytesIO
        tarfile.open - opens a tar archive
        tarfile.TarInfo - the header of a tar member
        gzip.compress - packs bytes
    """
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for entry in entries:
            name, kind, mode = entry[0], entry[1], entry[2]
            extra = entry[3] if len(entry) > 3 else b""
            info = tarfile.TarInfo(name)
            info.mode = mode
            if kind == "dir":
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            elif kind in ("link", "hard"):
                info.type = tarfile.SYMTYPE if kind == "link" else tarfile.LNKTYPE
                info.linkname = str(extra)
                tar.addfile(info)
            elif kind == "other":
                info.type = tarfile.FIFOTYPE
                tar.addfile(info)
            else:
                data = extra if isinstance(extra, bytes) else str(extra).encode()
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return gzip.compress(raw.getvalue()) if compress else raw.getvalue()


def add(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    """Put a file in an archive.

    Inputs:
        tar: the archive.
        name: the file's name.
        data: what is in it.
    Returns:
        Nothing.
    Calls:
        tarfile.TarInfo - the header of a tar member
        io.BytesIO
    """
    info = tarfile.TarInfo(name)
    info.size = len(data)
    tar.addfile(info, io.BytesIO(data))


def save(path: Path, layers: Sequence[bytes], config: Optional[Dict[str, Any]] = None, style: str = "docker") -> Path:
    """Write an image as an archive.

    Inputs:
        path: the file.
        layers: the layers from the bottom to the top.
        config: the configuration of the image (CONFIG when none).
        style: docker (manifest.json, what docker save writes) or oci (index.json and blobs).
    Returns:
        The path.
    Calls:
        json.dumps - writes JSON text
        tarfile.open - opens a tar archive
        add - Put a file in an archive.
        hashlib.sha256 - hashes bytes with SHA-256
    """
    text = json.dumps(config if config is not None else CONFIG).encode()
    with tarfile.open(path, "w") as tar:
        if style == "docker":
            names = [f"layer{n}/layer.tar" for n in range(len(layers))]
            add(tar, "manifest.json", json.dumps([{"Config": "config.json", "RepoTags": ["jdub-toolbox:ci"], "Layers": names}]).encode())
            add(tar, "config.json", text)
            for name, data in zip(names, layers):
                add(tar, name, data)
        else:
            def digest(data: bytes) -> str:
                """Give the digest of some bytes."""
                return "sha256:" + hashlib.sha256(data).hexdigest()

            def blob(data: bytes) -> str:
                """Put bytes in the blobs and give their digest."""
                add(tar, "blobs/sha256/" + digest(data).partition(":")[2], data)
                return digest(data)

            manifest = json.dumps({"config": {"digest": blob(text)}, "layers": [{"digest": blob(data)} for data in layers]}).encode()
            add(tar, "index.json", json.dumps({"manifests": [{"digest": blob(manifest)}]}).encode())
    return path


def config_with(**inner: Any) -> Dict[str, Any]:
    """Make a configuration with other settings in its config part.

    Inputs:
        inner: the entries of the config part to set (User, Env, Labels, ExposedPorts, Healthcheck); None takes one out.
    Returns:
        A copy of CONFIG with them.
    Calls:
        json.loads - parses JSON text
        json.dumps - writes JSON text
    """
    config = json.loads(json.dumps(CONFIG))
    for key, value in inner.items():
        if value is None:
            config["config"].pop(key, None)
        else:
            config["config"][key] = value
    return config


def with_history(config: Dict[str, Any], *steps: str) -> Dict[str, Any]:
    """Give a configuration other build steps.

    Inputs:
        config: the configuration.
        steps: the text of each step.
    Returns:
        The configuration with them as its history.
    Calls:
        None.
    """
    config["history"] = [{"created_by": step} for step in steps]
    return config


GOOD: List[Entry] = [("etc", "dir", 0o755), ("etc/passwd", "file", 0o644, "root:x:0:0:root:/root:/bin/bash\njdub:x:10001:10001:JDUB:/home/jdub:/bin/bash\n"),
                     ("usr", "dir", 0o755), ("usr/bin", "dir", 0o755), ("usr/bin/jdub", "file", 0o755, "#!/bin/sh\n"), ("tmp", "dir", 0o1777)]
