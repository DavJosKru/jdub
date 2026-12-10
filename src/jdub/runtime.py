"""The container runtime: JDUB's one place that knows the command line of Docker (and, with the same words, Podman).

Everything the laptop cluster needs from a runtime is a method here. A test replaces `run` to see the exact command a method sends, and
runtime_fake.py is a whole fake with the same methods, so the layers above never touch a real runtime in a test.
"""
from __future__ import annotations

import io
import json
import os
import posixpath
import re
import subprocess
import tarfile
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from jdub import JdubError, proc
from jdub.proc import Result

UNITS = {"b": 1, "kb": 1000, "kib": 1024, "mb": 1000 ** 2, "mib": 1024 ** 2, "gb": 1000 ** 3, "gib": 1024 ** 3, "tb": 1000 ** 4, "tib": 1024 ** 4}


@dataclass(frozen=True)
class ContainerSpec:
    """Everything needed to create one container, in the words of the runtime and not of Kubernetes."""

    name: str
    image: str
    network: str
    command: Tuple[str, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)
    labels: Mapping[str, str] = field(default_factory=dict)
    hostname: str = ""
    privileged: bool = False
    tmpfs: Tuple[str, ...] = ()
    volumes: Tuple[Tuple[str, str, bool], ...] = ()         # (volume name, path inside, read only)
    ports: Tuple[Tuple[str, int, int], ...] = ()            # (host address, host port, container port)
    memory_mb: int = 0
    cgroupns: str = ""
    ulimits: Tuple[str, ...] = ()                           # for example nofile=65535:65535


def parse_size(text: str) -> int:
    """Turn a size such as 12.5MiB or 1.2GB into bytes.

    Inputs:
        text: the size as docker or podman print it.
    Returns:
        The number of bytes, 0 when the text is not a size.
    Calls:
        re.fullmatch - matches a pattern against the whole text
    """
    found = re.fullmatch(r"\s*([0-9.]+)\s*([A-Za-z]*)\s*", text or "")
    if not found or found.group(2).lower() not in UNITS:
        return 0
    return int(float(found.group(1)) * UNITS[found.group(2).lower()])


def labels_args(labels: Mapping[str, str]) -> List[str]:
    """Write labels as --label arguments.

    Inputs:
        labels: name and value of each label.
    Returns:
        The arguments.
    Calls:
        None.
    """
    return [word for key, value in labels.items() for word in ("--label", f"{key}={value}")]


def filter_args(labels: Mapping[str, str]) -> List[str]:
    """Write labels as --filter arguments for a listing.

    Inputs:
        labels: name and value of each label. A label with an empty value matches whatever value it has, so {"io.jdub.cluster": ""} finds
            every object that has that label, whichever cluster it belongs to.
    Returns:
        The arguments.
    Calls:
        None.
    """
    return [word for key, value in labels.items() for word in ("--filter", f"label={key}={value}" if value else f"label={key}")]


class CliRuntime:
    """Docker or Podman, driven through their command line."""

    def __init__(self, binary: str = "docker", run: Optional[Callable[..., Result]] = None,
                 popen: Optional[Callable[..., Any]] = None, clock: Callable[[], float] = time.time, copy_timeout: float = 600) -> None:
        """Choose the program and how it is run.

        Inputs:
            binary: docker or podman (a name on the PATH, or a path).
            run: runs a program and gives a Result (default: jdub.proc.run; tests replace it).
            popen: starts a program with pipes (default: subprocess.Popen; tests replace it).
            clock: the time since 1970, for the date inside copied files.
            copy_timeout: seconds one file may take to go into a container.
        Returns:
            Nothing.
        Calls:
            os.path.basename
        """
        self.binary = binary
        self.name = os.path.basename(binary).replace(".exe", "")
        self.run = run or proc.run
        self.popen = popen or subprocess.Popen
        self.clock = clock
        self.copy_timeout = copy_timeout

    def call(self, *args: str, timeout: Optional[float] = 120, stdin: Optional[str] = None) -> Result:
        """Run the runtime program with some words.

        Inputs:
            args: the words after the program name.
            timeout: seconds to wait.
            stdin: text for its input.
        Returns:
            The Result.
        Calls:
            self.run
        """
        return self.run([self.binary, *args], timeout=timeout, stdin=stdin)

    def check(self, *args: str, timeout: Optional[float] = 120, stdin: Optional[str] = None) -> str:
        """Run the runtime program and insist that it worked.

        Inputs:
            args: the words after the program name.
            timeout: seconds to wait.
            stdin: text for its input.
        Returns:
            What it printed.
        Calls:
            self.call - Run the runtime program with some words.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        done = self.call(*args, timeout=timeout, stdin=stdin)
        if done.code != 0:
            why = (done.err.strip() or done.out.strip() or f"it ended with code {done.code}").splitlines()[-1]
            raise JdubError(f"{self.name} {args[0]} failed: {why}")
        return done.out

    def info(self) -> Dict[str, Any]:
        """Ask the runtime about itself.

        Inputs:
            None.
        Returns:
            A dict: engine, version, cgroup ("1" or "2"), memory_bytes, cpus, os, arch and rootless.
        Calls:
            self.call - Run the runtime program with some words.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            json.loads - parses JSON text
        """
        done = self.call("info", "--format", "{{json .}}", timeout=60)
        if done.code == proc.NOT_FOUND:
            raise JdubError(f"{self.name} is not installed (or not on the PATH): install Docker Desktop or Podman, then try again")
        if done.code != 0:
            why = (done.err.strip() or "no answer").splitlines()[-1]
            raise JdubError(f"{self.name} does not answer ({why}): start Docker Desktop (or the Podman service), then try again")
        try:
            data = json.loads(done.out)
        except ValueError:
            raise JdubError(f"{self.name} info printed something that is not JSON") from None
        host = data.get("host", {}) if self.name == "podman" else data
        cgroup = str(host.get("cgroupVersion", "")).lstrip("v") if self.name == "podman" else str(data.get("CgroupVersion", ""))
        return {"engine": self.name, "version": str(data.get("version", {}).get("Version", "")) if self.name == "podman" else str(data.get("ServerVersion", "")),
                "cgroup": cgroup, "memory_bytes": int(host.get("memTotal" if self.name == "podman" else "MemTotal", 0) or 0),
                "cpus": int(host.get("cpus" if self.name == "podman" else "NCPU", 0) or 0), "os": str(host.get("os" if self.name == "podman" else "OperatingSystem", "")),
                "arch": str(host.get("arch" if self.name == "podman" else "Architecture", "")),
                "rootless": bool(host.get("security", {}).get("rootless")) if self.name == "podman" else "name=rootless" in (data.get("SecurityOptions") or [])}

    def network_create(self, name: str, labels: Mapping[str, str], internal: bool = False, subnet: str = "") -> None:
        """Make a private network for one cluster.

        Inputs:
            name: the network's name.
            labels: labels that mark it as JDUB's.
            internal: True makes a network with no way out, so nothing on it can reach the internet.
            subnet: an address range such as 172.28.0.0/24 (empty: the runtime chooses).
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
            labels_args - Write labels as --label arguments.
        """
        self.check("network", "create", *labels_args(labels), *(["--internal"] if internal else []), *(["--subnet", subnet] if subnet else []), name)

    def network_exists(self, name: str) -> bool:
        """Say whether a network exists.

        Inputs:
            name: the network's name.
        Returns:
            True when it does.
        Calls:
            self.call - Run the runtime program with some words.
        """
        return self.call("network", "inspect", name, timeout=30).code == 0

    def network_internal(self, name: str) -> bool:
        """Say whether a network has no way out.

        Inputs:
            name: the network's name.
        Returns:
            True when the runtime says it is internal.
        Calls:
            self.call - Run the runtime program with some words.
            json.loads - parses JSON text
        """
        done = self.call("network", "inspect", name, timeout=30)
        try:
            return bool(json.loads(done.out)[0].get("Internal"))
        except (ValueError, IndexError, AttributeError):
            return False

    def network_remove(self, name: str) -> None:
        """Remove a network (a network that is not there is not an error).

        Inputs:
            name: the network's name.
        Returns:
            Nothing.
        Calls:
            self.call - Run the runtime program with some words.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        done = self.call("network", "rm", name, timeout=60)
        if done.code != 0 and "No such" not in done.err and "not found" not in done.err:
            raise JdubError(f"the network {name} could not be removed: {done.err.strip().splitlines()[-1] if done.err.strip() else done.code}")

    def volume_create(self, name: str, labels: Mapping[str, str]) -> None:
        """Make a volume, which stands in for a disk.

        Inputs:
            name: the volume's name.
            labels: labels that mark it as JDUB's.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
            labels_args - Write labels as --label arguments.
        """
        self.check("volume", "create", *labels_args(labels), name)

    def volume_exists(self, name: str) -> bool:
        """Say whether a volume exists.

        Inputs:
            name: the volume's name.
        Returns:
            True when it does.
        Calls:
            self.call - Run the runtime program with some words.
        """
        return self.call("volume", "inspect", name, timeout=30).code == 0

    def volumes(self, labels: Mapping[str, str]) -> List[str]:
        """List the volumes that carry labels.

        Inputs:
            labels: the labels to match; a label with an empty value matches any value.
        Returns:
            The names.
        Calls:
            filter_args - Write labels as --filter arguments for a listing.
            self.check - Run the runtime program and insist that it worked.
        """
        filters = filter_args(labels)
        return [line.strip() for line in self.check("volume", "ls", *filters, "--format", "{{.Name}}", timeout=60).splitlines() if line.strip()]

    def volume_remove(self, name: str) -> None:
        """Remove a volume (one that is not there is not an error).

        Inputs:
            name: the volume's name.
        Returns:
            Nothing.
        Calls:
            self.call - Run the runtime program with some words.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        done = self.call("volume", "rm", "-f", name, timeout=60)
        if done.code != 0 and "No such" not in done.err:
            raise JdubError(f"the volume {name} could not be removed: {done.err.strip().splitlines()[-1] if done.err.strip() else done.code}")

    def create(self, spec: ContainerSpec) -> None:
        """Create a container without starting it, never pulling its image.

        Inputs:
            spec: what to create.
        Returns:
            Nothing.
        Calls:
            labels_args - Write labels as --label arguments.
            self.check - Run the runtime program and insist that it worked.
        """
        args = ["create", "--name", spec.name, "--network", spec.network, "--pull=never", "--restart", "no", *labels_args(spec.labels)]
        args += ["--hostname", spec.hostname] if spec.hostname else []
        args += ["--privileged"] if spec.privileged else []
        args += ["--memory", f"{spec.memory_mb}m"] if spec.memory_mb else []
        args += ["--cgroupns", spec.cgroupns] if spec.cgroupns else []
        for key, value in spec.env.items():
            args += ["-e", f"{key}={value}"]
        for path in spec.tmpfs:
            args += ["--tmpfs", path]
        for limit in spec.ulimits:
            args += ["--ulimit", limit]
        for volume, path, read_only in spec.volumes:
            args += ["-v", f"{volume}:{path}{':ro' if read_only else ''}"]
        for host, port, inside in spec.ports:
            args += ["-p", f"{host}:{port}:{inside}"]
        self.check(*args, spec.image, *spec.command)

    def start(self, name: str) -> None:
        """Start a container.

        Inputs:
            name: the container's name.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("start", name, timeout=120)

    def stop(self, name: str, seconds: int = 10) -> None:
        """Stop a container, giving it some seconds to finish.

        Inputs:
            name: the container's name.
            seconds: how long to wait before it is killed.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("stop", "-t", str(seconds), name, timeout=seconds + 60)

    def remove(self, name: str) -> None:
        """Remove a container and keep its volumes (one that is not there is not an error).

        Inputs:
            name: the container's name.
        Returns:
            Nothing.
        Calls:
            self.call - Run the runtime program with some words.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        done = self.call("rm", "-f", name, timeout=120)
        if done.code != 0 and "No such" not in done.err:
            raise JdubError(f"the container {name} could not be removed: {done.err.strip().splitlines()[-1] if done.err.strip() else done.code}")

    def exec(self, name: str, argv: Sequence[str], timeout: Optional[float] = 60, stdin: Optional[str] = None) -> Result:
        """Run a command inside a running container.

        Inputs:
            name: the container's name.
            argv: the command and its words.
            timeout: seconds to wait.
            stdin: text for its input.
        Returns:
            The Result of the command.
        Calls:
            self.call - Run the runtime program with some words.
        """
        return self.call("exec", *(["-i"] if stdin is not None else []), name, *argv, timeout=timeout, stdin=stdin)

    def copy_in(self, name: str, dest: str, data: bytes = b"", source: str = "", mode: int = 0o644) -> None:
        """Put one file into a container that is not running yet, through a tar stream.

        Inputs:
            name: the container's name.
            dest: the absolute path of the file inside the container (missing folders are made).
            data: the contents, when source is empty.
            source: a file on this machine to stream instead (for the large ones).
            mode: the permissions.
        Returns:
            Nothing.
        Calls:
            tarfile.TarInfo
            posixpath.normpath
            self.clock
            os.path.getsize
            open
            io.BytesIO
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            self.popen
            os.path.basename
            tarfile.open - opens a tar archive
        """
        member = tarfile.TarInfo(posixpath.normpath(dest).lstrip("/"))
        member.mode, member.mtime = mode, int(self.clock())
        try:
            member.size = os.path.getsize(source) if source else len(data)
            handle = open(source, "rb") if source else io.BytesIO(data)
        except OSError as bad:
            raise JdubError(f"{source} cannot be read, so it cannot be copied into {name}: {bad}") from None
        with handle:
            try:
                job = self.popen([self.binary, "cp", "-", f"{name}:/"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            except OSError as bad:
                raise JdubError(f"{self.name} could not be started to copy {os.path.basename(dest)} into {name}: {bad}") from None
            try:
                with tarfile.open(fileobj=job.stdin, mode="w|") as archive:
                    archive.addfile(member, handle)
            except (BrokenPipeError, OSError):
                pass        # the runtime stopped reading: its own message, read below, says why
            try:
                _, err = job.communicate(timeout=self.copy_timeout)     # this flushes and closes the pipe itself: closing it first is an error
            except subprocess.TimeoutExpired:
                job.kill()
                job.communicate()
                raise JdubError(f"copying {os.path.basename(dest)} into {name} did not finish in {self.copy_timeout:g} seconds and was stopped") from None
        if job.returncode != 0:
            raise JdubError(f"copying {os.path.basename(dest)} into {name} failed: {(err or b'').decode('utf-8', 'replace').strip() or job.returncode}")

    def inspect(self, name: str) -> Optional[Dict[str, Any]]:
        """Read what the runtime knows about one container.

        Inputs:
            name: the container's name.
        Returns:
            The runtime's own record (Name, Config.Labels, State, NetworkSettings, Mounts), or None when there is no such container.
        Calls:
            self.call - Run the runtime program with some words.
            json.loads - parses JSON text
        """
        done = self.call("inspect", "--type", "container", name, timeout=30)
        if done.code != 0:
            return None
        try:
            record = json.loads(done.out)[0]
        except (ValueError, IndexError):
            return None
        record["Name"] = str(record.get("Name", name)).lstrip("/")
        return record

    def containers(self, labels: Mapping[str, str]) -> List[Dict[str, Any]]:
        """List the containers that carry labels, stopped ones included.

        Inputs:
            labels: the labels to match; a label with an empty value matches any value.
        Returns:
            Their records, sorted by name.
        Calls:
            filter_args - Write labels as --filter arguments for a listing.
            self.check - Run the runtime program and insist that it worked.
            self.inspect - Read what the runtime knows about one container.
        """
        filters = filter_args(labels)
        names = [line.strip() for line in self.check("ps", "-a", *filters, "--format", "{{.Names}}", timeout=60).splitlines() if line.strip()]
        found = [self.inspect(name) for name in sorted(names)]
        return [record for record in found if record]

    def image_exists(self, ref: str) -> bool:
        """Say whether an image is on this machine.

        Inputs:
            ref: the image, such as rancher/k3s:v1.37.2-k3s1.
        Returns:
            True when it is.
        Calls:
            self.call - Run the runtime program with some words.
        """
        return self.call("image", "inspect", ref, timeout=30).code == 0

    def image_digest(self, ref: str) -> str:
        """Read the digest a registry gave an image when it was pulled.

        Inputs:
            ref: the image.
        Returns:
            The digest (sha256:...), or "" when the image was not pulled from a registry.
        Calls:
            self.call - Run the runtime program with some words.
            json.loads - parses JSON text
        """
        done = self.call("image", "inspect", "--format", "{{json .RepoDigests}}", ref, timeout=30)
        try:
            digests = json.loads(done.out) or []
        except ValueError:
            return ""
        return str(digests[0]).split("@", 1)[1] if digests and "@" in str(digests[0]) else ""

    def image_pull(self, ref: str) -> None:
        """Pull an image from its registry (only a builder does this).

        Inputs:
            ref: the image, by name and tag or by digest.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("pull", ref, timeout=1800)

    def image_tag(self, ref: str, tag: str) -> None:
        """Give an image another name.

        Inputs:
            ref: the image as it is known now.
            tag: the new name.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("tag", ref, tag, timeout=60)

    def image_save(self, refs: Sequence[str], path: str) -> None:
        """Write images into one archive file.

        Inputs:
            refs: the images.
            path: the file to write.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("save", "-o", path, *refs, timeout=1800)

    def image_load(self, path: str) -> None:
        """Read images from an archive file made by image_save.

        Inputs:
            path: the file.
        Returns:
            Nothing.
        Calls:
            self.check - Run the runtime program and insist that it worked.
        """
        self.check("load", "-i", path, timeout=1800)

    def stats(self, names: Sequence[str]) -> List[Dict[str, Any]]:
        """Read the memory and processor use of running containers once.

        Inputs:
            names: the containers.
        Returns:
            One dict each: name, memory_bytes and cpu_percent.
        Calls:
            self.check - Run the runtime program and insist that it worked.
            json.loads - parses JSON text
            parse_size - Turn a size such as 12.5MiB or 1.2GB into bytes.
        """
        if not names:
            return []
        rows = []
        for line in self.check("stats", "--no-stream", "--format", "{{json .}}", *names, timeout=120).splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            used = str(row.get("MemUsage", "")).split("/")[0]
            rows.append({"name": str(row.get("Name", "")), "memory_bytes": parse_size(used),
                         "cpu_percent": float(str(row.get("CPUPerc", "0")).rstrip("%") or 0)})
        return rows

    def logs(self, name: str, tail: int = 20) -> str:
        """Read the last lines a container wrote.

        Inputs:
            name: the container's name.
            tail: how many lines.
        Returns:
            The lines (the output and the error output together).
        Calls:
            self.call - Run the runtime program with some words.
        """
        done = self.call("logs", "--tail", str(tail), name, timeout=30)
        return (done.out + done.err).strip()
