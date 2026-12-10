"""CaiN, containers as an infrastructure node: the `nodes-container` adapter, which makes a cluster's machines out of containers.

A node in Kubernetes is only a machine that runs the node software, so the machine can be a container, provided it gets what a machine has: its
own address, a disk, a way to run commands (exec in place of SSH) and the kernel features Kubernetes needs (a privileged container).
This adapter makes one private network per cluster, one volume per disk and one container per machine, and labels all of them so that
JDUB finds exactly its own again. It is not a security boundary: a privileged container is root-equivalent on the host.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from jdub import JdubError
from jdub.nodes.contract import Access, Disk, Machine, Nodes, Spec
from jdub.proc import Result, missing_tool
from jdub.runtime import ContainerSpec
from jdub.settings import Settings

CLUSTER = "io.jdub.cluster"
ROLE = "io.jdub.role"
MANAGED = "io.jdub.managed"
NODE_INTERFACE = "eth0"      # the network interface of a container that is on one network
NODE_ROLES = ("server", "agent")        # the machines that run Kubernetes


class ContainerNodes(Nodes):
    """The container adapter: machines are containers on one private network."""

    name = "container"

    def __init__(self, runtime: Any, cfg: Settings) -> None:
        """Keep the runtime and the settings.

        Inputs:
            runtime: a runtime.CliRuntime or a runtime_fake.FakeRuntime.
            cfg: the settings.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.rt = runtime
        self.cfg = cfg

    def network(self, cluster: str) -> str:
        """Name the private network of a cluster.

        Inputs:
            cluster: the cluster's name.
        Returns:
            The network's name.
        Calls:
            None.
        """
        return f"{cluster}-net"

    def labels(self, cluster: str, role: str = "") -> Dict[str, str]:
        """Make the labels that mark an object as this cluster's.

        Inputs:
            cluster: the cluster's name.
            role: the machine's role, when it is a machine.
        Returns:
            The labels.
        Calls:
            None.
        """
        found = {MANAGED: "true", CLUSTER: cluster}
        if role:
            found[ROLE] = role
        return found

    def container_spec(self, cluster: str, spec: Spec) -> ContainerSpec:
        """Turn a request for a machine into the words of the runtime.

        Inputs:
            cluster: the cluster's name.
            spec: the request.
        Returns:
            The ContainerSpec. Ports are left out on a network with no way out, since nothing can be published from one.
        Calls:
            self.cfg.as_bool - Give one setting as yes or no: 1, true or yes mean yes; 0, false, no or nothing mean no.
            ContainerSpec - Everything needed to create one container, in the words of the runtime and not of Kubernetes.
            self.network - Name the private network of a cluster.
            self.labels - Make the labels that mark an object as this cluster's.
            self.cfg.get - Give one setting as text.
        """
        privileged = bool(spec.hints.get("privileged"))
        isolated = self.cfg.as_bool("JDUB_NETWORK_INTERNAL")
        return ContainerSpec(
            name=spec.name, image=spec.image, network=self.network(cluster), command=tuple(spec.command), env=dict(spec.env),
            labels=self.labels(cluster, spec.role), hostname=spec.name, privileged=privileged,
            tmpfs=tuple(spec.hints.get("tmpfs") or ()), ulimits=tuple(spec.hints.get("ulimits") or ()),
            volumes=tuple((f"{spec.name}-{disk.name}", disk.path, False) for disk in spec.disks),
            ports=() if isolated else tuple(spec.ports), memory_mb=spec.memory_mb,
            cgroupns=self.cfg.get("JDUB_NODE_CGROUPNS") if privileged else "")

    def create(self, cluster: str, specs: Sequence[Spec], start: bool = True) -> List[Machine]:
        """Make the network, the volumes and the containers that do not exist yet, and start the containers.

        Inputs:
            cluster: the cluster's name.
            specs: the machines, in order.
            start: False makes them without starting them.
        Returns:
            The machines, in the order asked.
        Calls:
            self.network - Name the private network of a cluster.
            self.rt.network_exists - Say whether a network exists.
            self.rt.network_create
            self.labels - Make the labels that mark an object as this cluster's.
            self.cfg.as_bool - Give one setting as yes or no: 1, true or yes mean yes; 0, false, no or nothing mean no.
            self.cfg.get - Give one setting as text.
            self.rt.inspect
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            self.fill - Put the files of a machine into its container, which has not started yet.
            self.rt.volume_exists - Say whether a volume exists.
            self.rt.volume_create
            self.rt.create
            self.container_spec - Turn a request for a machine into the words of the runtime.
            self.rt.start
            self.wants_route - Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.
            self.give_route - Give a machine on a network with no way out the default route that its software waits for.
            self.machines - List the containers of a cluster, running or not.
        """
        net = self.network(cluster)
        if not self.rt.network_exists(net):
            self.rt.network_create(net, self.labels(cluster), self.cfg.as_bool("JDUB_NETWORK_INTERNAL"), self.cfg.get("JDUB_NETWORK_SUBNET"))
        for spec in specs:
            known = self.rt.inspect(spec.name)
            if known is not None:
                if known.get("Config", {}).get("Labels", {}).get(CLUSTER) != cluster:
                    raise JdubError(f"a container named {spec.name} already exists and does not belong to the cluster {cluster}: remove it or use another name")
                if known.get("State", {}).get("Status") == "created":
                    self.fill(spec)      # an earlier run stopped after making it and before it had its files: put them in again, which is harmless when they are there
                continue
            for disk in spec.disks:
                if not self.rt.volume_exists(f"{spec.name}-{disk.name}"):
                    self.rt.volume_create(f"{spec.name}-{disk.name}", self.labels(cluster, spec.role))
            self.rt.create(self.container_spec(cluster, spec))
            self.fill(spec)
        if start:
            for spec in specs:
                record = self.rt.inspect(spec.name)
                if record is not None and not record.get("State", {}).get("Running"):
                    self.rt.start(spec.name)
                if self.wants_route(cluster, spec.role):
                    self.give_route(spec.name)
        by_name = {m.name: m for m in self.machines(cluster)}
        return [by_name[spec.name] for spec in specs]

    def wants_route(self, cluster: str, role: str) -> bool:
        """Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.

        Inputs:
            cluster: the cluster's name.
            role: the machine's role.
        Returns:
            True for a server or an agent when the cluster's network was made with no way out. The network is asked, not the settings, since a network
            keeps the way it was made whatever the settings say later.
        Calls:
            self.rt.network_internal - Say whether a network has no way out.
            self.network - Name the private network of a cluster.
        """
        return role in NODE_ROLES and self.rt.network_internal(self.network(cluster))

    def give_route(self, name: str) -> None:
        """Give a machine on a network with no way out the default route that its software waits for.

        k3s looks for a default route to find the machine's own address, waits 60 seconds for one to appear, and then stops. A network made with no way
        out gives its containers none, so one is added here, right after the machine starts: a route through the machine's only interface, which leads
        nowhere, as the network does. It is added again after every start (a route lives as long as the container's network does) and adding it twice is
        harmless.

        Inputs:
            name: the container.
        Returns:
            Nothing. A machine that has already stopped is left alone, since the wait for it says why it stopped.
        Calls:
            self.rt.exec
            missing_tool - Say whether a command failed because the program is not in the image.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        said = ""
        for tool in (["ip"], ["busybox", "ip"]):
            done = self.rt.exec(name, tool + ["route", "add", "default", "dev", NODE_INTERFACE], 30)
            said = done.err.strip() or done.out.strip() or f"it ended with code {done.code}"
            lower = said.lower()
            if done.code == 0 or "file exists" in lower or "is not running" in lower or "stopped" in lower or "no such container" in lower:
                return
            if not missing_tool(done):
                break
        raise JdubError(f"{name} is on a network with no way out, and k3s needs a default route in its node (it waits 60 seconds for one and then stops). "
                        f"JDUB tried to add one with 'ip route add default dev {NODE_INTERFACE}' inside {name} and it did not work: {said}. "
                        "Leave out --isolated to use a network with a way out, or see docs/TROUBLESHOOTING.md")

    def fill(self, spec: Spec) -> None:
        """Put the files of a machine into its container, which has not started yet.

        Inputs:
            spec: the machine.
        Returns:
            Nothing.
        Calls:
            self.rt.copy_in
        """
        for item in spec.files:
            self.rt.copy_in(spec.name, item.path, item.data, item.source, item.mode)

    def describe(self, record: Mapping[str, Any], cluster: str) -> Machine:
        """Turn the runtime's record of a container into a Machine.

        Inputs:
            record: what the runtime says about the container.
            cluster: the cluster's name.
        Returns:
            The Machine.
        Calls:
            self.network - Name the private network of a cluster.
            Disk - A place where a machine keeps data that outlives it: a volume for a container, a block disk for a virtual machine.
            Machine - One machine an adapter made or found.
            Access - The way to run a command on a machine: exec on a container, or SSH to a virtual machine.
        """
        name = str(record["Name"])
        running = bool(record.get("State", {}).get("Running"))
        address = record.get("NetworkSettings", {}).get("Networks", {}).get(self.network(cluster), {}).get("IPAddress", "") if running else ""
        ports = sorted(f"{p['HostIp']}:{p['HostPort']}" for bound in (record.get("NetworkSettings", {}).get("Ports") or {}).values() for p in (bound or []))
        disks = tuple(Disk(str(m["Name"]).replace(f"{name}-", "", 1), str(m["Destination"])) for m in record.get("Mounts", []) if m.get("Type") == "volume")
        return Machine(name, record.get("Config", {}).get("Labels", {}).get(ROLE, ""), "running" if running else "stopped", address, Access("exec", name), disks, tuple(ports))

    def machines(self, cluster: str) -> List[Machine]:
        """List the containers of a cluster, running or not.

        Inputs:
            cluster: the cluster's name.
        Returns:
            The machines, sorted by name.
        Calls:
            self.describe - Turn the runtime's record of a container into a Machine.
            self.rt.containers
        """
        return [self.describe(record, cluster) for record in self.rt.containers({CLUSTER: cluster})]

    def clusters(self) -> List[str]:
        """List the clusters that have containers on this computer, running or not.

        Inputs:
            None.
        Returns:
            Their names, sorted.
        Calls:
            self.rt.containers
        """
        found = {str(record.get("Config", {}).get("Labels", {}).get(CLUSTER, "")) for record in self.rt.containers({CLUSTER: ""})}
        return sorted(name for name in found if name)

    def start(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Start containers that are stopped.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines afterwards.
        Calls:
            self.machines - List the containers of a cluster, running or not.
            self.rt.start
            self.wants_route - Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.
            self.give_route - Give a machine on a network with no way out the default route that its software waits for.
        """
        for machine in self.machines(cluster):
            if machine.state != "running" and (names is None or machine.name in names):
                self.rt.start(machine.name)
                if self.wants_route(cluster, machine.role):
                    self.give_route(machine.name)
        return self.machines(cluster)

    def stop(self, cluster: str, names: Optional[Sequence[str]] = None) -> List[Machine]:
        """Stop containers, the last made first, and keep their volumes.

        Inputs:
            cluster: the cluster's name.
            names: which ones (default: all).
        Returns:
            The machines afterwards.
        Calls:
            self.machines - List the containers of a cluster, running or not.
            self.rt.stop
            self.cfg.as_int - Give one setting as a whole number inside optional limits.
        """
        for machine in reversed(self.machines(cluster)):
            if machine.state == "running" and (names is None or machine.name in names):
                self.rt.stop(machine.name, self.cfg.as_int("JDUB_STOP_SECONDS", 0, 600))
        return self.machines(cluster)

    def destroy(self, cluster: str, purge: bool = False) -> List[str]:
        """Remove the containers and the network of a cluster, and its volumes when asked.

        Inputs:
            cluster: the cluster's name.
            purge: True removes the volumes too.
        Returns:
            The names removed.
        Calls:
            self.stop - Stop containers, the last made first, and keep their volumes.
            self.machines - List the containers of a cluster, running or not.
            self.rt.remove
            self.rt.network_exists - Say whether a network exists.
            self.network - Name the private network of a cluster.
            self.rt.network_remove
            self.rt.volumes - List the volumes that carry labels.
            self.rt.volume_remove
        """
        self.stop(cluster)
        gone = []
        for machine in reversed(self.machines(cluster)):
            self.rt.remove(machine.name)
            gone.append(machine.name)
        if self.rt.network_exists(self.network(cluster)):
            self.rt.network_remove(self.network(cluster))
        if purge:
            for volume in self.rt.volumes({CLUSTER: cluster}):
                self.rt.volume_remove(volume)
                gone.append(volume)
        return gone

    def disks(self, cluster: str) -> List[str]:
        """List the volumes of a cluster.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Their names, sorted.
        Calls:
            self.rt.volumes - List the volumes that carry labels.
        """
        return sorted(self.rt.volumes({CLUSTER: cluster}))

    def run(self, machine: Machine, argv: Sequence[str], timeout: Optional[float] = 60, stdin: Optional[str] = None) -> Result:
        """Run a command inside a container.

        Inputs:
            machine: the machine.
            argv: the command and its words.
            timeout: seconds to wait.
            stdin: text for its input.
        Returns:
            The Result.
        Calls:
            self.rt.exec
        """
        return self.rt.exec(machine.access.target, argv, timeout, stdin)

    def put(self, machine: Machine, path: str, data: bytes, mode: int = 0o644) -> None:
        """Write a file inside a container.

        Inputs:
            machine: the machine.
            path: the file's path inside.
            data: the contents.
            mode: the permissions.
        Returns:
            Nothing.
        Calls:
            self.rt.copy_in
        """
        self.rt.copy_in(machine.access.target, path, data, "", mode)

    def usage(self, cluster: str) -> Dict[str, int]:
        """Read the memory the runtime says each running container of the cluster uses.

        Inputs:
            cluster: the cluster's name.
        Returns:
            Container name to bytes.
        Calls:
            self.machines - List the containers of a cluster, running or not.
            self.rt.stats
        """
        running = [m.name for m in self.machines(cluster) if m.state == "running"]
        return {row["name"]: int(row["memory_bytes"]) for row in self.rt.stats(running) if row["name"] in running}

    def logs(self, machine: Machine, tail: int = 20) -> str:
        """Read the last lines a container wrote.

        Inputs:
            machine: the machine.
            tail: how many lines.
        Returns:
            The text.
        Calls:
            self.rt.logs
        """
        return self.rt.logs(machine.access.target, tail)
