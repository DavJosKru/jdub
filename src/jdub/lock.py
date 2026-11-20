"""The lock file bundles/lock.json: which versions of which images and files JDUB runs, and the digests they were pinned to."""
from __future__ import annotations

import json
import platform
from pathlib import Path
from typing import Any, Dict, List

from jdub import JdubError
from jdub.settings import Settings

ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}


class Lock:
    """The versions JDUB runs. Digests start empty and are recorded the first time a builder pulls (`jdub seed build`)."""

    def __init__(self, data: Dict[str, Any], path: Path) -> None:
        """Keep the data and where it came from.

        Inputs:
            data: the parsed file.
            path: the file.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.data = data
        self.path = path

    @classmethod
    def read(cls, cfg: Settings) -> "Lock":
        """Read bundles/lock.json.

        Inputs:
            cfg: the settings.
        Returns:
            The Lock.
        Calls:
            open
            cls
            json.load - parses JSON from a file
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        path = cfg.root / "bundles" / "lock.json"
        try:
            with open(path, encoding="utf-8") as handle:
                return cls(json.load(handle), path)
        except (OSError, ValueError) as bad:
            raise JdubError(f"bundles/lock.json cannot be read: {bad}") from None

    def keys(self) -> List[str]:
        """List the images the lock names.

        Inputs:
            None.
        Returns:
            Their keys, in file order.
        Calls:
            None.
        """
        return list(self.data["images"])

    def entry(self, key: str) -> Dict[str, Any]:
        """Give the lock's entry for one image.

        Inputs:
            key: k3s, registry, garage or coredns.
        Returns:
            The entry.
        Calls:
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        if key not in self.data["images"]:
            raise JdubError(f"bundles/lock.json has no image {key!r}")
        return self.data["images"][key]

    def image(self, key: str) -> str:
        """Give the name a container is made from: repository and tag.

        Inputs:
            key: the image's key.
        Returns:
            For example docker.io/rancher/k3s:v1.37.2-k3s1.
        Calls:
            self.entry - Give the lock's entry for one image.
        """
        found = self.entry(key)
        return f"{found['repo']}:{found['tag']}"

    def pull_ref(self, key: str) -> str:
        """Give the name a builder pulls: by digest when one is recorded, else by tag.

        Inputs:
            key: the image's key.
        Returns:
            repository@digest, or repository:tag.
        Calls:
            self.entry - Give the lock's entry for one image.
            self.image - Give the name a container is made from: repository and tag.
        """
        found = self.entry(key)
        return f"{found['repo']}@{found['digest']}" if found.get("digest") else self.image(key)

    def refs(self) -> Dict[str, str]:
        """Give every image's run name.

        Inputs:
            None.
        Returns:
            Key to name.
        Calls:
            self.image - Give the name a container is made from: repository and tag.
            self.keys - List the images the lock names.
        """
        return {key: self.image(key) for key in self.keys()}

    def set_digest(self, key: str, digest: str) -> None:
        """Record the digest a registry gave an image.

        Inputs:
            key: the image's key.
            digest: sha256:...
        Returns:
            Nothing.
        Calls:
            self.entry - Give the lock's entry for one image.
        """
        self.entry(key)["digest"] = digest

    def file(self, key: str) -> Dict[str, Any]:
        """Give the lock's entry for one downloaded file.

        Inputs:
            key: for example k3s-airgap.
        Returns:
            The entry.
        Calls:
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        if key not in self.data["files"]:
            raise JdubError(f"bundles/lock.json has no file {key!r}")
        return self.data["files"][key]

    def save(self) -> None:
        """Write the lock back, in the same shape.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            open
            json.dump - writes JSON to a file
        """
        with open(self.path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(self.data, handle, indent=2)
            handle.write("\n")


def arch(cfg: Settings) -> str:
    """Say which processor family this machine has, in the words release files use.

    Inputs:
        cfg: the settings (JDUB_ARCH overrides the guess).
    Returns:
        amd64 or arm64.
    Calls:
        platform.machine
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    given = cfg.get("JDUB_ARCH") or platform.machine().lower()
    if given not in ARCH:
        raise JdubError(f"the processor {given!r} is not one JDUB has files for (amd64 and arm64 are); set JDUB_ARCH if this is a mistake")
    return ARCH[given]
