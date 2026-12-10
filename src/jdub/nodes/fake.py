"""The fake adapter: machines that are entries in a dict and answer `echo` and `cat`, so the contract test needs no container and no cloud."""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from jdub.nodes.contract import Access, Disk, Machine, Nodes, Spec
from jdub.proc import Result


class FakeNodes(Nodes):
    """Machines kept in memory, with the same behaviour a real adapter promises."""

    name = "fake"

    def __init__(self) -> None:
        """Start with no clusters.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.boxes: Dict[str, Dict[str, dict]] = {}
        self.volumes: Dict[str, List[str]] = {}
        self.files: Dict[str, Dict[str, bytes]] = {}

    def create(self, cluster: str, specs: Sequence[Spec], start: bool = True) -> List[Machine]:
        """Make the machines that do not exist yet.

        Inputs:
            cluster: the cluster's name.
            specs: the machines, in order.
            start: whether they start.
        Returns:
            The machines, in the order asked.
        Calls:
            self.boxes.setdefault
            self.volumes.setdefault
            self.machines - List the machines of a cluster.
        """
        mine = self.boxes.setdefault(cluster, {})
        for number, spec in enumerate(specs, 1):
            if spec.name not in mine:
                mine[spec.name] = {"spec": spec, "state": "stopped", "address": f"10.0.0.{number + 1}"}
                self.volumes.setdefault(cluster, [])
                for disk in spec.disks:
                    name = f"{spec.name}-{disk.name}"
                    if name not in self.volumes[cluster]:
                        self.volumes[cluster].append(name)
            if start:
                mine[spec.name]["state"] = "running"
        by_name = {m.name: m for m in self.machines(cluster)}
        return [by_name[spec.name] for spec in specs]

    def machines(self, cluster: str) -> List[Machine]:
        """List the machines of a cluster.

        Inputs:
            cluster: the cluster's name.
        Returns:
            The machines, sorted by name.
        Calls:
            Machine - One machine an adapter made or found.
            Access - The way to run a command on a machine: exec on a container, or SSH to a virtual machine.
            Disk
            self.boxes.get - Give one setting as text.
        """
        return [Machine(name, box["spec"].role, box["state"], box["address"] if box["state"] == "running" else "", Access("exec", name),
                        tuple(Disk(d.name, d.path, d.size_gb) for d in box["spec"].disks))
                for name, box in sorted(self.boxes.get(cluster, {}).items())]

    def clusters(self) -> List[str]:
        """List the clusters that have machines.

        Inputs:
            None.
        Returns:
            Their names, sorted.
        Calls:
            self.boxes.items - Give one setting as a list of items separated by commas, each trimmed.
        """
        return sorted(name for name, boxes in self.boxes.items() if boxes)

    def start(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Start machines.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines afterwards.
        Calls:
            self.boxes.get - Give one setting as text.
            self.machines - List the machines of a cluster.
        """
        for name, box in self.boxes.get(cluster, {}).items():
            if names is None or name in names:
                box["state"] = "running"
        return self.machines(cluster)

    def stop(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Stop machines.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines afterwards.
        Calls:
            self.boxes.get - Give one setting as text.
            self.machines - List the machines of a cluster.
        """
        for name, box in self.boxes.get(cluster, {}).items():
            if names is None or name in names:
                box["state"] = "stopped"
        return self.machines(cluster)

    def destroy(self, cluster: str, purge: bool = False) -> List[str]:
        """Remove the machines, and the disks when asked.

        Inputs:
            cluster: the cluster's name.
            purge: True removes the disks too.
        Returns:
            The names removed.
        Calls:
            self.boxes.pop
            self.volumes.pop
        """
        gone = sorted(self.boxes.pop(cluster, {}))
        if purge:
            gone += self.volumes.pop(cluster, [])
        return gone

    def disks(self, cluster: str) -> List[str]:
        """List the disks of a cluster.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Their names, sorted.
        Calls:
            self.volumes.get - Give one setting as text.
        """
        return sorted(self.volumes.get(cluster, []))

    def run(self, machine: Machine, argv: Sequence[str], timeout: Optional[float] = 60, stdin: Optional[str] = None) -> Result:
        """Run echo or cat on a running machine.

        Inputs:
            machine: the machine.
            argv: the command.
            timeout: ignored.
            stdin: ignored.
        Returns:
            The Result; 127 for any other command.
        Calls:
            self.boxes.items - Give one setting as a list of items separated by commas, each trimmed.
            Result
            self.files.get - Give one setting as text.
        """
        for cluster, boxes in self.boxes.items():
            if machine.name in boxes and boxes[machine.name]["state"] != "running":
                return Result(1, "", f"{machine.name} is not running")
        words = list(argv)
        if words[:1] == ["echo"]:
            return Result(0, " ".join(words[1:]) + "\n", "")
        if words[:1] == ["cat"] and len(words) == 2:
            data = self.files.get(machine.name, {}).get(words[1])
            return Result(0, data.decode("utf-8"), "") if data is not None else Result(1, "", "no such file")
        return Result(127, "", "not found")

    def put(self, machine: Machine, path: str, data: bytes, mode: int = 0o644) -> None:
        """Keep a file for a machine.

        Inputs:
            machine: the machine.
            path: the file's path.
            data: the contents.
            mode: ignored.
        Returns:
            Nothing.
        Calls:
            self.files.setdefault
        """
        self.files.setdefault(machine.name, {})[path] = data

    def usage(self, cluster: str) -> Dict[str, int]:
        """Give a made-up memory use of 64 MiB for each running machine.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Machine name to bytes.
        Calls:
            self.boxes.get - Give one setting as text.
        """
        return {name: 64 * 1024 * 1024 for name, box in sorted(self.boxes.get(cluster, {}).items()) if box["state"] == "running"}

    def logs(self, machine: Machine, tail: int = 20) -> str:
        """Give a line that says the machine is fake.

        Inputs:
            machine: the machine.
            tail: ignored.
        Returns:
            The text.
        Calls:
            None.
        """
        return f"(fake log of {machine.name})"
