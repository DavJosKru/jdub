"""The cluster module for k3s: what turns machines into a Kubernetes cluster, written against the `nodes` contract and nothing below it.

It asks the adapter for servers (the first one starts the cluster, the others join it one at a time), waits until the nodes say Ready, and reads the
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
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from jdub import JdubError
from jdub.lock import Lock
from jdub.nodes.contract import Disk, File, Machine, Nodes, Spec
from jdub.profile import Profile, typed
from jdub.settings import Settings

DATA = "/var/lib/rancher/k3s"
KUBECTL = ["kubectl"]           # not "k3s kubectl": inside the rancher/k3s image that fails with: unknown command "kubectl" for "kubectl" (k3s discussion 8715); the kubectl link is what its maintainer uses
DROPIN = f"{DATA}/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"       # k3s hands this folder to the kubelet (k3s 1.32 and later); its own file there is 00-k3s-defaults.conf
CGROUP_V1_CONF = ("# Written by JDUB because the container runtime uses cgroup v1. Kubernetes 1.35 and later start the kubelet on it only when told to,\n"
                  "# and the project calls that a temporary way out. The lasting answer is a runtime on cgroup v2 (docs/TROUBLESHOOTING.md).\n"
                  "apiVersion: kubelet.config.k8s.io/v1beta1\nkind: KubeletConfiguration\nfailCgroupV1: false\n")
STALL = re.compile(r"waiting for ReadIndex response took too long|Failed to renew lease|leaderelection lost")        # etcd too slow for the leader lease: what a starved first node ends with
REASON = re.compile(r"^Error:|^F\d{4} |level=fatal|Shutdown request received|\bpanic:|leaderelection lost")        # the lines k3s and the kubelet end with; warnings and retries are not among them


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
        For example jdub-local-node-1, jdub-local-node-2.
    Calls:
        None.
    """
    return [f"{cluster}-node-{number}" for number in range(1, count + 1)]


def server_specs(profile: Profile, cfg: Settings, lock: Lock, token: str, airgap: Path, cgroup: str = "") -> List[Spec]:
    """Describe the k3s servers of the cluster: the first starts it and the rest join it.

    Inputs:
        profile: the profile (how many nodes).
        cfg: the settings.
        lock: the versions.
        token: the cluster's join key.
        airgap: the k3s system images from the seed, put into each node so that it never pulls them.
        cgroup: the cgroup version the runtime reports. "1" adds the kubelet's permission to run on it (CGROUP_V1_CONF); Kubernetes 1.35 and later refuse without it.
    Returns:
        One Spec per node. With three nodes every node is a control-plane node that also runs workloads, so the cluster survives the loss of one.
    Calls:
        node_names - Name the nodes of a cluster.
        File - A file to put into a machine before it starts: its contents, or a file on this computer to copy (for the large ones).
        CGROUP_V1_CONF.encode
        Spec - A request for one machine. Neutral words only; an adapter reads `hints` when it knows them and ignores them when it does not.
        Disk - A place where a machine keeps data that outlives it: a volume for a container, a block disk for a virtual machine.
    """
    names = node_names(profile.name, profile.nodes)
    base = ["server", "--write-kubeconfig-mode=644", "--tls-san=127.0.0.1", "--tls-san=localhost"]
    base += [f"--disable={item}" for item in cfg.words("JDUB_K3S_DISABLE")] + cfg.words("JDUB_K3S_ARGS")
    port = cfg.as_int("JDUB_API_PORT", 1, 65535)
    files = (File(f"{DATA}/agent/images/{airgap.name}", source=str(airgap)),) + ((File(DROPIN, CGROUP_V1_CONF.encode("utf-8")),) if cgroup == "1" else ())
    found = []
    for number, name in enumerate(names):
        command = base + [f"--node-name={name}", f"--tls-san={name}"]
        if profile.ha:
            command.append("--cluster-init" if number == 0 else f"--server=https://{names[0]}:6443")
        found.append(Spec(
            name=name, role="server", image=lock.image("k3s"), command=tuple(command), env={"K3S_TOKEN": token},
            files=files, disks=(Disk("data", DATA),),
            ports=(("127.0.0.1", port + number, 6443),), memory_mb=profile.node_memory_mb,
            hints={"privileged": True, "tmpfs": ["/run", "/var/run"], "ulimits": ["nofile=65535:65535", "nproc=65535"]}))
    return found


def probe(nodes: Nodes, machine: Machine, words: Sequence[str], timeout: float = 20) -> Tuple[Optional[str], str]:
    """Run kubectl inside a node and keep what it said when it failed.

    Inputs:
        nodes: the adapter.
        machine: the node.
        words: what follows kubectl.
        timeout: seconds to wait.
    Returns:
        What it printed and an empty text, or None and the words it failed with (its error text, else its output, else its exit code). A command that
        did not finish in time says so in those words.
    Calls:
        None.
    """
    done = nodes.run(machine, KUBECTL + list(words), timeout)
    if done.code == 0:
        return done.out, ""
    return None, done.err.strip() or done.out.strip() or f"it ended with code {done.code}"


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
        probe - Run kubectl inside a node and keep what it said when it failed.
    """
    return probe(nodes, machine, words, timeout)[0]


def view(nodes: Nodes, cluster: str) -> Dict[str, Any]:
    """Ask the cluster how it is, through the first server that is running.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
    Returns:
        serving (the API answers), nodes (name to Ready or NotReady), ready (how many are Ready), coredns (cluster DNS is up), via
        (the server that answered) and said (what kubectl said when the API did not answer, from the last server asked; empty when it did).
    Calls:
        probe - Run kubectl inside a node and keep what it said when it failed.
        kubectl - Run kubectl inside a node.
    """
    state: Dict[str, Any] = {"serving": False, "nodes": {}, "ready": 0, "coredns": False, "via": "", "said": ""}
    for machine in nodes.machines(cluster):
        if machine.role != "server" or machine.state != "running":
            continue
        answer, said = probe(nodes, machine, ["get", "nodes", "--no-headers"])
        if answer is None:
            state["said"] = said
            continue
        for line in answer.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                state["nodes"][parts[0]] = "Ready" if parts[1].split(",")[0] == "Ready" else "NotReady"
        state["ready"] = sum(1 for value in state["nodes"].values() if value == "Ready")
        ready, said = probe(nodes, machine, ["get", "--raw", "/readyz"])
        state["serving"] = (ready or "").strip() == "ok"
        if not state["serving"]:
            state["said"] = said or f"/readyz answered {(ready or '').strip()[:200]!r}, not 'ok'"
        state["coredns"] = (kubectl(nodes, machine, ["-n", "kube-system", "get", "deploy", "coredns", "-o", "jsonpath={.status.readyReplicas}"]) or "").strip() not in ("", "0")
        state["via"] = machine.name
        break
    return state


def reasons(text: str, limit: int = 3) -> List[str]:
    """Pick the lines of a node's log that say why it failed.

    Inputs:
        text: the log.
        limit: how many lines at most.
    Returns:
        The first lines that end a node's own program (an Error: line, a fatal line, a shutdown request), each cut at 600 characters. Warnings and
        the retries before them are not among them.
    Calls:
        REASON.search
    """
    return [line.strip()[:600] for line in text.splitlines() if REASON.search(line)][:limit]


def advice(text: str, cluster: str = "") -> str:
    """Give the next step when a node's log shows a cause that JDUB knows.

    Inputs:
        text: the node's log.
        cluster: the cluster's name, for the commands the step names (empty: the cluster a profile makes when no name is given).
    Returns:
        A sentence, or an empty text when the cause is not one JDUB knows.
    Calls:
        typed
        STALL.search
    """
    if "default route" in text:
        return ("k3s needs a default route inside the node to find its own address, and a network with no way out gives it none. JDUB adds one each time it starts "
                "a node on such a network ('ip route add default dev eth0'), so a node that shows this was started some other way (docker start, or an earlier "
                f"JDUB) or did not take the route: '{typed(cluster, 'up')}' starts it again with its route, and 'docker exec NODE ip route' shows what the node has "
                "(docs/TROUBLESHOOTING.md)")
    if "cgroup v1" in text:
        return ("That is Kubernetes 1.35 and later refusing a runtime on cgroup v1. JDUB gives the node the permission when it makes it (JDUB_CGROUP_V1=allow), "
                f"so a node that an earlier run made without it has to be made again: '{typed(cluster, 'destroy')}' and then '{typed(cluster, 'up')}' (its data is kept). "
                "The lasting answer is a runtime on cgroup v2 (docs/TROUBLESHOOTING.md)")
    if STALL.search(text):
        return ("etcd answered too slowly for Kubernetes: Kubernetes' controllers lost their leader lease while it waited, and k3s stops itself when that happens. "
                "That means the disk or the processors of this computer were too busy for a moment (a node that is joining unpacks its system images). "
                f"'{typed(cluster, 'destroy --purge')}' and then '{typed(cluster, 'up')}' starts again from nothing, with the nodes started one at a time; if it happens again, "
                "close what else is running and see docs/TROUBLESHOOTING.md")
    return ""


def account(nodes: Nodes, machine: Machine, what: str, said: str = "", cluster: str = "") -> str:
    """Write what kubectl and a node said for an error message: the reason, the last lines, the next step.

    The reason comes before the last lines because a node writes a lot after it fails.

    Inputs:
        nodes: the adapter.
        machine: the node.
        what: the first sentence: what happened.
        said: what kubectl said inside the node when the API did not answer (empty: nothing to add).
        cluster: the cluster's name, for the commands the next step names (empty: the cluster a profile makes when no name is given).
    Returns:
        The text. The reason comes first because a node writes a lot after it fails, and the last lines alone then hide it.
    Calls:
        reasons - Pick the lines of a node's log that say why it failed.
        advice - Give the next step when a node's log shows a cause that JDUB knows.
    """
    log = nodes.logs(machine, 300)
    why = reasons(log)
    parts = [what]
    if said:
        parts.append(f"What kubectl said inside {machine.name}:\n" + "\n".join(f"  {line.strip()[:300]}" for line in said.splitlines() if line.strip())[:1200])
    if why:
        parts.append("What it said:\n" + "\n".join(f"  {line}" for line in why))
    parts.append(f"The last lines of {machine.name}:\n" + "\n".join(log.splitlines()[-8:]))
    note = advice(log, cluster)
    if note:
        parts.append(note)
    return "\n".join(parts)


def beside(nodes: Nodes, servers: Sequence[Machine], skip: Machine, lines: int = 6) -> str:
    """Show the last lines of the other servers, since one server's end is often caused in another.

    Inputs:
        nodes: the adapter.
        servers: the servers of the cluster.
        skip: the server that was already shown.
        lines: how many lines of each.
    Returns:
        One block for each other server whose log has lines, each cut at 300 characters a line; an empty text when there is none.
    Calls:
        None.
    """
    found = []
    for machine in servers:
        if machine.name == skip.name:
            continue
        tail = [line.strip()[:300] for line in nodes.logs(machine, 60).splitlines() if line.strip()][-lines:]
        if tail:
            found.append(f"The last lines of {machine.name} ({machine.state}):\n" + "\n".join(tail))
    return ("\n" + "\n".join(found)) if found else ""


def start_in_turn(nodes: Nodes, cluster: str, specs: Sequence[Spec], cfg: Settings, emit: Callable[[str], None],
                  clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep) -> None:
    """Make a new cluster's servers, then start them one at a time, each Ready before the next.

    etcd takes one new member at a time (its guide to changing members says to configure a single member at a time and check that it started
    before the next), and a node that joins is heavy for a while: its system images are copied in and then unpacked. When the second and the third node
    were made and started together, the first had to keep etcd's heartbeats and Kubernetes' leader lease going through all of that, missed them, and k3s
    stopped it (the first real three-node start, 4 Dec 2026). So every container is made first, while nothing runs, and the starts follow in turn.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
        specs: the servers, the first of which starts the cluster.
        cfg: the settings.
        emit: shows a line of progress.
        clock: a steady clock (tests replace it).
        sleep: waits (tests replace it).
    Returns:
        Nothing. The last server is started and not waited for here: the caller waits for the whole cluster, DNS included.
    Calls:
        wait_ready - Wait until the expected number of nodes are Ready and, when asked, the cluster's DNS is up.
    """
    emit("making " + ", ".join(spec.name for spec in specs))
    nodes.create(cluster, specs, start=False)
    for number, spec in enumerate(specs, 1):
        emit(f"starting {spec.name}")
        nodes.start(cluster, [spec.name])
        if number < len(specs):
            wait_ready(nodes, cluster, number, cfg, emit, clock, sleep, dns=False)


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
        Nothing. A node that has stopped by itself cannot start again (nodes are made to stay stopped), so when fewer servers are running than
        are expected the error comes at once, with the lines that say why. When time runs out instead, the error names what is missing and shows the same.
    Calls:
        view - Ask the cluster how it is, through the first server that is running.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        account - Write what kubectl and a node said for an error message: the reason, the last lines, the next step.
        beside - Show the last lines of the other servers, since one server's end is often caused in another.
        typed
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
        servers = [m for m in nodes.machines(cluster) if m.role == "server"]
        stopped = [m for m in servers if m.state != "running"]
        if stopped and len(servers) - len(stopped) < expect:
            raise JdubError(account(nodes, stopped[0], f"{stopped[0].name} stopped by itself, so the cluster cannot become ready ({line}).", "", cluster)
                            + beside(nodes, servers, stopped[0])
                            + f"\nIt is left as it is: '{typed(cluster, 'status')}' shows how it is, and '{typed(cluster, 'destroy --purge')}' removes it "
                            f"so that '{typed(cluster, 'up')}' starts from nothing")
        if clock() > deadline:
            text = f"the cluster was not ready after {cfg.get('JDUB_UP_WAIT')} seconds ({line})."
            raise JdubError((account(nodes, servers[0], text, state["said"], cluster) if servers else text)
                            + f"\nIt is still there: '{typed(cluster, 'status')}' shows how it is, and JDUB_UP_WAIT gives it more time")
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
