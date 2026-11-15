"""The life of a laptop cluster: up, down, destroy and kubectl, written against the `nodes` contract, so none of it knows what a machine is made of."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence

from jdub import JdubError, cluster, ops, profile as profiles, seed
from jdub.lock import Lock
from jdub.nodes import adapter_for
from jdub.nodes.contract import Nodes
from jdub.profile import Profile
from jdub.settings import Settings

GIB = 1024 ** 3


@dataclass
class Context:
    """Everything one command needs: the settings, the profile, the runtime, the adapter and the ways to show a line, wait and tell the time."""

    cfg: Settings
    profile: Profile
    rt: Any
    nodes: Nodes
    lock: Lock
    emit: Callable[[str], None] = print
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    flags: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        """Give the cluster's name.

        Inputs:
            None.
        Returns:
            The name that prefixes its containers, network and volumes.
        Calls:
            None.
        """
        return self.profile.name

    def kubeconfig_path(self) -> Path:
        """Name the file the cluster's kubeconfig is written to.

        Inputs:
            None.
        Returns:
            A path in the state folder.
        Calls:
            self.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
        """
        return self.cfg.state_dir() / self.name / "kubeconfig"


def record_path(cfg: Settings, name: str) -> Path:
    """Name the file that remembers which variant a cluster was made as.

    Inputs:
        cfg: the settings.
        name: the cluster's name.
    Returns:
        The path, in the state folder.
    Calls:
        None.
    """
    return cfg.state_dir() / name / "cluster.json"


def recorded(cfg: Settings, name: str) -> str:
    """Read the variant a cluster was made as.

    Inputs:
        cfg: the settings.
        name: the cluster's name.
    Returns:
        A1 or A3, or an empty text when nothing was recorded.
    Calls:
        json.loads - parses JSON text
        record_path - Name the file that remembers which variant a cluster was made as.
    """
    try:
        return str(json.loads(record_path(cfg, name).read_text(encoding="utf-8")).get("variant", ""))
    except (OSError, ValueError):
        return ""


def build_context(cfg: Settings, rt: Any, wanted: str = "", name: str = "", emit: Callable[[str], None] = print,
                  sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> Context:
    """Read the profile and the lock, pick the adapter the profile names, and bring them together.

    Inputs:
        cfg: the settings.
        rt: the container runtime.
        wanted: A, A1 or A3. When empty, the variant the cluster was made as, else JDUB_PROFILE.
        name: a cluster name to use in place of the profile's own.
        emit: shows a line.
        sleep: waits (tests replace it).
        clock: a steady clock (tests replace it).
    Returns:
        The Context.
    Calls:
        profiles.load
        recorded - Read the variant a cluster was made as.
        Context - Everything one command needs: the settings, the profile, the runtime, the adapter and the ways to show a line, wait and tell the time.
        adapter_for
        Lock.read
    """
    chosen = profiles.load(cfg, wanted, name)
    before = recorded(cfg, chosen.name)
    if not wanted and before and before != chosen.variant:
        chosen = profiles.load(cfg, before, name)
    return Context(cfg, chosen, rt, adapter_for(chosen.substrate, rt, cfg), Lock.read(cfg), emit, sleep, clock)


def needed_images(profile: Profile) -> List[str]:
    """List the images a profile's cluster is made from.

    Inputs:
        profile: the profile.
    Returns:
        The keys of the lock: k3s, and one for each ops service.
    Calls:
        None.
    """
    return ["k3s"] + [{"registry": "registry", "garage": "garage", "dns": "coredns"}[s] for s in profile.services]


def check_runtime(ctx: Context) -> str:
    """Ask the runtime about itself, say what it found, and warn about a small machine or cgroup v1.

    Inputs:
        ctx: the context.
    Returns:
        The cgroup version the runtime reports ("1", "2", or an empty text when it did not say). On cgroup v1 the cluster's nodes are given the kubelet's
        permission to run on it, unless JDUB_CGROUP_V1 is refuse, which stops here and says how to move to cgroup v2. Any other value is an error.
    Calls:
        JdubError
    """
    info = ctx.rt.info()
    gib = info["memory_bytes"] / GIB
    ctx.emit(f"container runtime: {info['engine']} {info['version']}, cgroup v{info['cgroup'] or '?'}, {gib:.1f} GB for containers, {info['cpus']} processors")
    if info["memory_bytes"] and gib < ctx.cfg.as_int("JDUB_MIN_MEMORY_MB", 0) / 1024:
        ctx.emit(f"warning: the runtime offers {gib:.1f} GB and a cluster is happier with at least {ctx.cfg.as_int('JDUB_MIN_MEMORY_MB') / 1024:.1f} GB "
                 "(Docker Desktop sets it in Settings, Resources on a Mac, and in the .wslconfig file on Windows)")
    mode = ctx.cfg.get("JDUB_CGROUP_V1")
    if mode not in ("allow", "refuse"):
        raise JdubError(f"JDUB_CGROUP_V1 is '{mode}': it must be allow or refuse")
    if info["cgroup"] == "1":
        if mode == "refuse":
            raise JdubError("the runtime uses cgroup v1 and JDUB_CGROUP_V1 is refuse, so no cluster is made. Move the runtime to cgroup v2 "
                            "(docs/TROUBLESHOOTING.md says how, on Windows with WSL and on Linux), or set JDUB_CGROUP_V1=allow")
        ctx.emit("warning: the runtime uses cgroup v1, which Kubernetes 1.35 and later refuse unless told otherwise. JDUB tells the kubelet to accept it "
                 "(JDUB_CGROUP_V1=allow), and cgroup v2 is the lasting answer: docs/TROUBLESHOOTING.md")
    return str(info["cgroup"] or "")


def up(ctx: Context) -> None:
    """Make the cluster, or start it again: the ops containers, the nodes, and the wait until ready.

    A cluster that was stopped is started again with its data.

    Inputs:
        ctx: the context.
    Returns:
        Nothing. It never downloads: a seed that is not there is an error that names the next command. Data from an earlier run is reused.
    Calls:
        profiles.describe
        check_runtime - Ask the runtime about itself, say what it found, and warn about a small machine or cgroup v1.
        seed.require - Insist that the images a cluster needs and the k3s system images are on this machine.
        needed_images - List the images a profile's cluster is made from.
        profiles.other_shape - Say, when a cluster that exists has another shape than the profile asks for, what to do.
        recorded - Read the variant a cluster was made as.
        JdubError
        cluster.secrets - Read a cluster's keys, making them the first time.
        record_path - Name the file that remembers which variant a cluster was made as.
        json.dumps - writes JSON text
        ops.service_specs - Describe the ops host containers the profile asks for.
        ops.watch
        cluster.server_specs - Describe the machines of the cluster: k3s servers, the first of which starts the cluster and the rest of which join it.
        seed.airgap_path
        cluster.wait_ready - Wait until the expected number of nodes are Ready and, when asked, the cluster's DNS is up.
        write_kubeconfig - Write the kubeconfig of a running cluster to the state folder and say how to use it.
    """
    p, emit = ctx.profile, ctx.emit
    emit(f"profile: {profiles.describe(p)}")
    cgroup = check_runtime(ctx)
    seed.require(ctx.cfg, ctx.rt, ctx.lock, needed_images(p))
    emit(seed.BRIEF)
    found = [m for m in ctx.nodes.machines(p.name) if m.role == "server"]
    wrong = profiles.other_shape(len(found), p) if found else None
    before = recorded(ctx.cfg, p.name)
    if wrong or (before and before != p.variant and (found or ctx.nodes.disks(p.name))):
        raise JdubError(wrong or f"the cluster {p.name} was made as {before} and keeps its data: run 'jdub destroy --purge' first to make it {p.variant}")
    keys = cluster.secrets(ctx.cfg, p.name)
    record_path(ctx.cfg, p.name).write_text(json.dumps({"profile": p.id, "variant": p.variant, "nodes": p.nodes}) + "\n", encoding="utf-8")
    services = ops.service_specs(p, ctx.cfg, ctx.lock, keys)
    if services:
        emit("starting the ops host: " + ", ".join(s.role for s in services))
        ctx.nodes.create(p.name, services)
        ops.watch(ctx.nodes, p.name, [s.name for s in services], emit, ctx.sleep)
    specs = cluster.server_specs(p, ctx.cfg, ctx.lock, keys["token"], seed.airgap_path(ctx.cfg), cgroup)
    if found or len(specs) == 1:
        # One server, or a cluster that was made before: its servers already know each other, and three of them need two running before any answers,
        # so a first server started alone would wait for ever. They start together.
        emit("starting " + ", ".join(s.name for s in specs))
        ctx.nodes.create(p.name, specs)
    else:
        emit(f"starting {specs[0].name}")
        ctx.nodes.create(p.name, specs[:1])
        cluster.wait_ready(ctx.nodes, p.name, 1, ctx.cfg, emit, ctx.clock, ctx.sleep, dns=False)
        emit("starting " + ", ".join(s.name for s in specs[1:]))
        ctx.nodes.create(p.name, specs[1:])
    cluster.wait_ready(ctx.nodes, p.name, p.nodes, ctx.cfg, emit, ctx.clock, ctx.sleep)
    write_kubeconfig(ctx)
    emit("cluster ready")


def write_kubeconfig(ctx: Context) -> Optional[Path]:
    """Write the kubeconfig of a running cluster to the state folder and say how to use it.

    Inputs:
        ctx: the context.
    Returns:
        The file's path, or None when the cluster publishes no API port (a network with no way out does not): 'jdub kubectl' still works.
    Calls:
        cluster.kubeconfig - Read the cluster's kubeconfig and point it at the port the first server publishes on this machine.
    """
    text = cluster.kubeconfig(ctx.nodes, ctx.name, ctx.name)
    if text is None:
        ctx.emit("no kubeconfig was written: the cluster's network has no way out, so no port is published on this computer. 'jdub kubectl get nodes' works")
        return None
    path = ctx.kubeconfig_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    ctx.emit(f"kubeconfig: {path}")
    return path


def down(ctx: Context) -> None:
    """Stop the cluster's machines and keep their data.

    Inputs:
        ctx: the context.
    Returns:
        Nothing. Stopping a cluster that does not exist is not an error.
    Calls:
        None.
    """
    found = ctx.nodes.machines(ctx.name)
    if not found:
        ctx.emit(f"there is no cluster {ctx.name}: nothing to stop")
        return
    running = [m.name for m in found if m.state == "running"]
    ctx.nodes.stop(ctx.name)
    ctx.emit(f"stopped {len(running)} of {len(found)} machine(s) of {ctx.name}; their data is kept and 'jdub up' starts them again")


def destroy(ctx: Context, purge: bool = False) -> None:
    """Remove the cluster's machines and network. The data is kept unless purge is true.

    Inputs:
        ctx: the context.
        purge: True removes the volumes (the nodes' data, the registry and the object store) and the cluster's keys too.
    Returns:
        Nothing. Removing a cluster that does not exist is not an error. A last backup and scaling the apps down come with milestones M4 and M5;
        until then there is nothing in the cluster to save.
    Calls:
        cluster.forget - Remove what JDUB keeps about a cluster on this machine (its keys and kubeconfig), once its volumes are gone.
    """
    if not ctx.nodes.machines(ctx.name) and not ctx.nodes.disks(ctx.name):
        ctx.emit(f"there is no cluster {ctx.name}: nothing to remove")
        return
    gone = ctx.nodes.destroy(ctx.name, purge)
    ctx.kubeconfig_path().unlink(missing_ok=True)
    if purge:
        cluster.forget(ctx.cfg, ctx.name)
    ctx.emit(f"removed {len(gone)} thing(s) of {ctx.name}" + ("; all its data is gone" if purge else "; its data volumes are kept ('jdub destroy --purge' removes them)"))


def kubectl(ctx: Context, words: Sequence[str]) -> int:
    """Run kubectl inside the first running server and show what it says.

    Inputs:
        ctx: the context.
        words: what follows kubectl.
    Returns:
        kubectl's exit code. This works when no kubeconfig was written, and needs no kubectl on this computer.
    Calls:
        sys.stderr.write
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    for machine in ctx.nodes.machines(ctx.name):
        if machine.role == "server" and machine.state == "running":
            done = ctx.nodes.run(machine, cluster.KUBECTL + list(words), ctx.cfg.as_int("JDUB_KUBECTL_TIMEOUT", 1, 3600))
            print(done.out, end="")
            if done.err:
                import sys
                sys.stderr.write(done.err if done.err.endswith("\n") else done.err + "\n")
            return done.code
    raise JdubError(f"no server of {ctx.name} is running: start it with 'jdub up'")
