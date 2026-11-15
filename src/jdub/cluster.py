"""The cluster module for k3s: what turns machines into a Kubernetes cluster, written against the `nodes` contract and nothing below it.

It asks the adapter for servers (the first one starts the cluster, the others join it), waits until the nodes say Ready, and reads the
cluster's kubeconfig. k3s is what runs in a container node today; RKE2 in a container is unproven and is the next experiment (docs/dev/M1.md).
"""
from __future__ import annotations

import json
import os
import re
import secrets as randomness
import shutil
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from jdub import JdubError
from jdub.lock import Lock
from jdub.nodes.contract import Disk, File, Machine, Nodes, Spec
from jdub.profile import Profile
from jdub.settings import Settings

DATA = "/var/lib/rancher/k3s"
KUBECTL = ["k3s", "kubectl"]


def secrets_file(cfg: Settings, cluster: str) -> Path:
    """Name the file that keeps a cluster's keys.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
    Returns:
        The path (in the state folder).
    Calls:
        None.
    """
    return cfg.state_dir() / cluster / "secrets.json"


def secrets(cfg: Settings, cluster: str) -> Dict[str, str]:
    """Read a cluster's keys, making them the first time.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
    Returns:
        token (joins nodes to the cluster), garage_rpc_secret and garage_admin_token. They live in the state folder, never in the repository, and
        stay the same while the cluster's volumes exist.
    Calls:
        secrets_file - Name the file that keeps a cluster's keys.
        json.loads - parses JSON text
        randomness.token_hex
        json.dumps - writes JSON text
        os.chmod - changes file permissions
    """
    path = secrets_file(cfg, cluster)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    made = {"token": randomness.token_hex(24), "garage_rpc_secret": randomness.token_hex(32), "garage_admin_token": randomness.token_hex(24)}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(made), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return made


def forget(cfg: Settings, cluster: str) -> None:
    """Remove what JDUB keeps about a cluster on this machine, once its volumes are gone.

    That is the cluster's keys and its kubeconfig.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
    Returns:
        Nothing.
    Calls:
        shutil.rmtree - deletes a folder tree
    """
    shutil.rmtree(cfg.state_dir() / cluster, ignore_errors=True)


def node_names(cluster: str, count: int) -> List[str]:
    """Name the nodes of a cluster.

    Inputs:
        cluster: the cluster's name.
        count: how many nodes.
    Returns:
        For example jdub-a-node-1, jdub-a-node-2.
    Calls:
        None.
    """
    return [f"{cluster}-node-{number}" for number in range(1, count + 1)]


def server_specs(profile: Profile, cfg: Settings, lock: Lock, token: str, airgap: Path) -> List[Spec]:
    """Describe the k3s servers of the cluster: the first starts it and the rest join it.

    Inputs:
        profile: the profile (how many nodes).
        cfg: the settings.
        lock: the versions.
        token: the cluster's join key.
        airgap: the k3s system images from the seed, put into each node so that it never pulls them.
    Returns:
        One Spec per node. With three nodes every node is a control-plane node that also runs workloads, so the cluster survives the loss of one.
    Calls:
        node_names - Name the nodes of a cluster.
        Spec - A request for one machine. Neutral words only; an adapter reads `hints` when it knows them and ignores them when it does not.
        File - A file to put into a machine before it starts: its contents, or a file on this computer to copy (for the large ones).
        Disk - A place where a machine keeps data that outlives it: a volume for a container, a block disk for a virtual machine.
    """
    names = node_names(profile.name, profile.nodes)
    base = ["server", "--write-kubeconfig-mode=644", "--tls-san=127.0.0.1", "--tls-san=localhost"]
    base += [f"--disable={item}" for item in cfg.words("JDUB_K3S_DISABLE")] + cfg.words("JDUB_K3S_ARGS")
    port = cfg.as_int("JDUB_API_PORT", 1, 65535)
    found = []
    for number, name in enumerate(names):
        command = base + [f"--node-name={name}", f"--tls-san={name}"]
        if profile.ha:
            command.append("--cluster-init" if number == 0 else f"--server=https://{names[0]}:6443")
        found.append(Spec(
            name=name, role="server", image=lock.image("k3s"), command=tuple(command), env={"K3S_TOKEN": token},
            files=(File(f"{DATA}/agent/images/{airgap.name}", source=str(airgap)),), disks=(Disk("data", DATA),),
            ports=(("127.0.0.1", port + number, 6443),), memory_mb=profile.node_memory_mb,
            hints={"privileged": True, "tmpfs": ["/run", "/var/run"], "ulimits": ["nofile=65535:65535", "nproc=65535"]}))
    return found


def kubectl(nodes: Nodes, machine: Machine, words: Sequence[str], timeout: float = 20) -> Optional[str]:
    """Run kubectl inside a node.

    Inputs:
        nodes: the adapter.
        machine: the node.
        words: what follows kubectl.
        timeout: seconds to wait.
    Returns:
        What it printed, or None when it failed.
    Calls:
        None.
    """
    done = nodes.run(machine, KUBECTL + list(words), timeout)
    return done.out if done.code == 0 else None


def view(nodes: Nodes, cluster: str) -> Dict[str, Any]:
    """Ask the cluster how it is, through the first server that is running.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
    Returns:
        serving (the API answers), nodes (name to Ready or NotReady), ready (how many are Ready), coredns (cluster DNS is up) and via
        (the server that answered).
    Calls:
        kubectl - Run kubectl inside a node.
    """
    state: Dict[str, Any] = {"serving": False, "nodes": {}, "ready": 0, "coredns": False, "via": ""}
    for machine in nodes.machines(cluster):
        if machine.role != "server" or machine.state != "running":
            continue
        answer = kubectl(nodes, machine, ["get", "nodes", "--no-headers"])
        if answer is None:
            continue
        for line in answer.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                state["nodes"][parts[0]] = "Ready" if parts[1].split(",")[0] == "Ready" else "NotReady"
        state["ready"] = sum(1 for value in state["nodes"].values() if value == "Ready")
        state["serving"] = (kubectl(nodes, machine, ["get", "--raw", "/readyz"]) or "").strip() == "ok"
        state["coredns"] = (kubectl(nodes, machine, ["-n", "kube-system", "get", "deploy", "coredns", "-o", "jsonpath={.status.readyReplicas}"]) or "").strip() not in ("", "0")
        state["via"] = machine.name
        break
    return state


def wait_ready(nodes: Nodes, cluster: str, expect: int, cfg: Settings, emit: Callable[[str], None],
               clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep, dns: bool = True) -> None:
    """Wait until the expected number of nodes are Ready and, when asked, the cluster's DNS is up.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
        expect: how many nodes must be Ready.
        cfg: the settings (JDUB_UP_WAIT, JDUB_POLL_SECONDS).
        emit: shows a line of progress.
        clock: a steady clock (tests replace it).
        sleep: waits (tests replace it).
        dns: False does not wait for the cluster's DNS (the first node of a cluster of three is waited for before the others start).
    Returns:
        Nothing. When time runs out the error names what is missing and shows the last lines a node wrote, since that is where the reason is.
    Calls:
        view - Ask the cluster how it is, through the first server that is running.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    deadline = clock() + cfg.as_int("JDUB_UP_WAIT", 10)
    last = ""
    while True:
        state = view(nodes, cluster)
        line = (f"waiting for the cluster: {state['ready']} of {expect} node(s) ready" + ("" if state["coredns"] or not dns else ", cluster DNS not up yet")
                if state["serving"] else "waiting for the cluster: the API does not answer yet")
        if line != last:
            emit(line)
            last = line
        if state["serving"] and state["ready"] >= expect and (state["coredns"] or not dns):
            return
        if clock() > deadline:
            running = [m for m in nodes.machines(cluster) if m.role == "server"]
            tail = nodes.logs(running[0], 15) if running else ""
            raise JdubError(f"the cluster was not ready after {cfg.get('JDUB_UP_WAIT')} seconds ({line}). The first node's last lines:\n{tail}\n"
                            "It is still there: 'jdub status' shows how it is, and JDUB_UP_WAIT gives it more time")
        sleep(cfg.as_int("JDUB_POLL_SECONDS", 1, 60))


def kubeconfig(nodes: Nodes, cluster: str, context: str) -> Optional[str]:
    """Read the cluster's kubeconfig and point it at the port the first server publishes on this machine.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
        context: the name to give the cluster, user and context inside the file.
    Returns:
        The file's text, or None when no running server publishes its API port (a network with no way out publishes nothing).
    Calls:
        re.sub - replaces pattern matches
    """
    for machine in nodes.machines(cluster):
        if machine.role != "server" or machine.state != "running" or not machine.ports:
            continue
        done = nodes.run(machine, ["cat", "/etc/rancher/k3s/k3s.yaml"], 20)
        if done.code != 0:
            continue
        port = machine.ports[0].rsplit(":", 1)[1]
        text = re.sub(r"https://127\.0\.0\.1:\d+", f"https://127.0.0.1:{port}", done.out)
        return re.sub(r"(?m)^([ \t]*(?:- )?(?:name|cluster|user)|current-context):[ \t]*default[ \t]*$", rf"\1: {context}", text)
    return None
