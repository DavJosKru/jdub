"""The `nodes` contract: what every adapter (containers, SSH, AWS ...) gives the layers above it, and the test every adapter must pass.

An adapter's only job is to produce machines: a name, a role, an address, a way to run commands, and disks. It also makes the one private
network a cluster lives in. Nothing above the adapter knows whether a machine is a container or a virtual machine, and nothing above it may name
a provider (scripts and the provider-neutral lint see to that).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from jdub.proc import Result


@dataclass(frozen=True)
class Disk:
    """A place where a machine keeps data that outlives it: a volume for a container, a block disk for a virtual machine."""

    name: str
    path: str                       # where it appears inside the machine
    size_gb: int = 0                # 0: as large as needed


@dataclass(frozen=True)
class File:
    """A file to put into a machine before it starts: its contents, or a file on this computer to copy (for the large ones)."""

    path: str
    data: bytes = b""
    source: str = ""
    mode: int = 0o644


@dataclass(frozen=True)
class Spec:
    """A request for one machine. Neutral words only; an adapter reads `hints` when it knows them and ignores them when it does not."""

    name: str
    role: str                       # server, agent, registry, object-store, dns ...
    image: str                      # the node image (a container image here, an imported machine image elsewhere)
    command: Tuple[str, ...] = ()
    env: Mapping[str, str] = field(default_factory=dict)
    files: Tuple[File, ...] = ()
    disks: Tuple[Disk, ...] = ()
    ports: Tuple[Tuple[str, int, int], ...] = ()    # (host address, host port, machine port)
    memory_mb: int = 0
    hints: Mapping[str, object] = field(default_factory=dict)       # privileged, tmpfs, ulimits: read by the container adapter only


@dataclass(frozen=True)
class Access:
    """The way to run a command on a machine: exec on a container, or SSH to a virtual machine."""

    kind: str                       # exec or ssh
    target: str                     # the container's name, or the address to connect to


@dataclass(frozen=True)
class Machine:
    """One machine an adapter made or found."""

    name: str
    role: str
    state: str                      # running or stopped
    address: str                    # on the cluster's private network ("" while it is stopped)
    access: Access
    disks: Tuple[Disk, ...] = ()
    ports: Tuple[str, ...] = ()     # host ports it answers on, for example 127.0.0.1:6443


class Nodes:
    """The interface of an adapter. Every method is safe to repeat: making what exists, or removing what is gone, changes nothing."""

    name = "abstract"

    def create(self, cluster: str, specs: Sequence[Spec], start: bool = True) -> List[Machine]:
        """Make the cluster's private network and the machines asked for, and start them.

        Inputs:
            cluster: the cluster's name.
            specs: the machines, in order.
            start: False makes them without starting them.
        Returns:
            The machines, in the order asked. A machine that already exists is kept as it is.
        Calls:
            None.
        """
        raise NotImplementedError

    def machines(self, cluster: str) -> List[Machine]:
        """List the machines of a cluster, running or not.

        Inputs:
            cluster: the cluster's name.
        Returns:
            The machines, sorted by name; none for a cluster that does not exist.
        Calls:
            None.
        """
        raise NotImplementedError

    def clusters(self) -> List[str]:
        """List the clusters that have machines on this computer, running or not.

        Inputs:
            None.
        Returns:
            Their names, sorted. A cluster whose machines are all removed is not listed, even when its disks are kept.
        Calls:
            None.
        """
        raise NotImplementedError

    def start(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Start machines that are stopped.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines of the cluster afterwards.
        Calls:
            None.
        """
        raise NotImplementedError

    def stop(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Stop machines and keep their disks. Stopping one is how a node failure is made.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines of the cluster afterwards.
        Calls:
            None.
        """
        raise NotImplementedError

    def destroy(self, cluster: str, purge: bool = False) -> List[str]:
        """Remove the machines and the network of a cluster. The disks stay unless purge is true.

        Inputs:
            cluster: the cluster's name.
            purge: True removes the disks too.
        Returns:
            The names of what was removed.
        Calls:
            None.
        """
        raise NotImplementedError

    def disks(self, cluster: str) -> List[str]:
        """List the disks a cluster still has, with or without machines.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Their names, sorted.
        Calls:
            None.
        """
        raise NotImplementedError

    def run(self, machine: Machine, argv: Sequence[str], timeout: Optional[float] = 60, stdin: Optional[str] = None) -> Result:
        """Run a command on a machine.

        Inputs:
            machine: the machine.
            argv: the command and its words.
            timeout: seconds to wait.
            stdin: text for its input.
        Returns:
            The Result: code, output and error output.
        Calls:
            None.
        """
        raise NotImplementedError

    def put(self, machine: Machine, path: str, data: bytes, mode: int = 0o644) -> None:
        """Write a file on a machine.

        Inputs:
            machine: the machine.
            path: the file's path on the machine.
            data: the contents.
            mode: the permissions.
        Returns:
            Nothing.
        Calls:
            None.
        """
        raise NotImplementedError

    def usage(self, cluster: str) -> Dict[str, int]:
        """Read how much memory each running machine uses right now.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Machine name to bytes, for the running machines only. The memory table (jdub measure) is made from this.
        Calls:
            None.
        """
        raise NotImplementedError

    def logs(self, machine: Machine, tail: int = 20) -> str:
        """Read the last lines the machine's main program wrote.

        Inputs:
            machine: the machine.
            tail: how many lines.
        Returns:
            The text.
        Calls:
            None.
        """
        raise NotImplementedError


def check_contract(adapter: Nodes, cluster: str, specs: Sequence[Spec]) -> List[str]:
    """Run the contract test on an adapter: every adapter must pass it, and a fake needs no cloud.

    Inputs:
        adapter: the adapter to test.
        cluster: a cluster name that nothing uses.
        specs: at least two machine requests, the first with a disk, that the adapter can make.
    Returns:
        The problems found; an empty list means the adapter keeps the contract.
    Calls:
        None.
    """
    bad: List[str] = []
    names = [spec.name for spec in specs]
    made = adapter.create(cluster, specs)
    if [m.name for m in made] != names:
        bad.append("create must return the machines in the order they were asked for")
    for machine in made:
        if machine.state != "running":
            bad.append(f"{machine.name}: a machine made with start=True must be running, and it is {machine.state}")
        if machine.access.kind not in ("exec", "ssh") or not machine.access.target:
            bad.append(f"{machine.name}: needs a way to run commands (exec or ssh) and the place to reach it")
        if not machine.address:
            bad.append(f"{machine.name}: a running machine needs an address")
    if [m.name for m in adapter.create(cluster, specs)] != names or len(adapter.machines(cluster)) != len(specs):
        bad.append("making the same machines twice must change nothing")
    if adapter.machines(cluster + "-other"):
        bad.append("a cluster must not see the machines of another cluster")
    if cluster not in adapter.clusters() or cluster + "-other" in adapter.clusters():
        bad.append("clusters must list the cluster that has machines, and no cluster that has none")
    first = made[0]
    said = adapter.run(first, ["echo", "hi"])
    if said.code != 0 or "hi" not in said.out:
        bad.append(f"run: echo hi gave code {said.code} and {said.out!r}")
    adapter.put(first, "/tmp/jdub-contract", b"data")    # noqa: S108  (a path inside the machine under test, not on this computer)
    if adapter.run(first, ["cat", "/tmp/jdub-contract"]).out != "data":    # noqa: S108  (the same path inside the machine)
        bad.append("put and then cat must give back the same bytes")
    used = adapter.usage(cluster)
    if set(used) != set(names) or any(not isinstance(v, int) or v < 0 for v in used.values()):
        bad.append("usage must give the memory in bytes (a whole number) of every running machine, and of no other")
    stopped = adapter.stop(cluster, [names[1]])
    if set(adapter.usage(cluster)) != set(names) - {names[1]}:
        bad.append("usage must leave out a machine that is stopped")
    if {m.name: m.state for m in stopped} != {n: ("stopped" if n == names[1] else "running") for n in names}:
        bad.append("stop with a name must stop that machine only")
    if adapter.run([m for m in stopped if m.name == names[1]][0], ["echo", "hi"]).code == 0:
        bad.append("a stopped machine must not run commands")
    if any(m.state != "running" for m in adapter.start(cluster, [names[1]])):
        bad.append("start must bring a stopped machine back")
    kept = adapter.disks(cluster)
    if not kept:
        bad.append("a machine with a disk must leave a disk behind")
    adapter.stop(cluster)
    if any(m.state != "stopped" for m in adapter.machines(cluster)) or len(adapter.machines(cluster)) != len(specs):
        bad.append("stop with no names must stop every machine and remove none")
    removed = adapter.destroy(cluster)
    if adapter.machines(cluster) or not set(names) <= set(removed) or adapter.disks(cluster) != kept:
        bad.append("destroy without purge must remove the machines and keep the disks")
    if cluster in adapter.clusters():
        bad.append("a cluster whose machines are all removed must not be listed by clusters, even when its disks are kept")
    if [m.name for m in adapter.create(cluster, specs)] != names or adapter.disks(cluster) != kept:
        bad.append("making the machines again must reuse the disks that were kept")
    adapter.destroy(cluster, purge=True)
    if adapter.disks(cluster) or adapter.machines(cluster):
        bad.append("destroy with purge must remove the disks too")
    adapter.destroy(cluster, purge=True)
    return bad

