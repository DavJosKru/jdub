"""A whole container runtime made of a Python dict, with the same methods as runtime.CliRuntime.

It lets every layer above the runtime run in a test, and `JDUB_RUNTIME=fake jdub up` shows the whole flow on a machine with no Docker.
Its state can live in a JSON file, so separate runs of `jdub` (up, then status, then down) see each other, as they would with a real runtime.
What it does NOT do is prove anything about Docker, k3s or a kernel: it answers the way those are documented to answer.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from jdub import JdubError
from jdub.proc import Result
from jdub.runtime import ContainerSpec

MIB = 1024 * 1024
USE = {"server": 520, "agent": 260, "registry": 14, "object-store": 38, "dns": 12}      # what a fake container "uses", in MiB
KUBECONFIG = ("apiVersion: v1\nkind: Config\nclusters:\n- name: default\n  cluster:\n    server: https://127.0.0.1:6443\n    certificate-authority-data: ZmFrZQ==\n"
              "contexts:\n- name: default\n  context:\n    cluster: default\n    user: default\ncurrent-context: default\nusers:\n- name: default\n  user:\n    token: fake\n")


FAKE_AIRGAP = b"fake k3s system images"
KUBELET_DIR = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/"       # where k3s reads the kubelet's settings from (k3s 1.32 and later)
REFUSAL = ("Error: failed to validate kubelet configuration, error: kubelet is configured to not run on a host using cgroup v1. "
           "cgroup v1 support is unsupported and will be removed in a future release, path: &TypeMeta{Kind:,APIVersion:,}")
# What the rancher/k3s image answers to `k3s kubectl ...` (seen in the second real run; k3s discussion 8715): the `kubectl` link inside the image is the form that works.
REFUSES_K3S_KUBECTL = 'error: unknown command "kubectl" for "kubectl"'
# What k3s 1.36 wrote on a cgroup v1 host (shortened, from a real log): warnings and a retry first, then the kubelet's refusal and the shutdown it
# causes, then a long tail of lines about something else, so that a test sees the reason is not among the last lines.
K3S_REFUSES = (
    'time="2026-11-15T05:23:48Z" level=info msg="Starting k3s v1.36.6+k3s1 (fa45d6a5)"',
    'time="2026-11-15T05:23:50Z" level=error msg="Sending HTTP/1.1 503 response to 127.0.0.1:60180: runtime core not ready"',
    'time="2026-11-15T05:23:51Z" level=warning msg="Disabling CPU quotas due to missing cpu controller or cpu.cfs_period_us"',
    'time="2026-11-15T05:23:51Z" level=info msg="Running kubelet --cloud-provider=external --config-dir=/var/lib/rancher/k3s/agent/etc/kubelet.conf.d"',
    REFUSAL,
    'time="2026-11-15T05:23:54Z" level=error msg="Shutdown request received: \\"kubelet exited: ' + REFUSAL[len("Error: "):] + '\\""',
) + tuple(f'time="2026-11-15T05:23:54Z" level=info msg="Imported docker.io/rancher/mirrored-image-{number}"' for number in range(24))

# What a k3s node wrote on a network with no way out, which gives it no default route (seen in the first real `jdub accept`): it waits 60 seconds for one
# to appear and then ends. The fake does not wait: a node nobody gave a route has ended by the next look at it.
K3S_NO_ROUTE = (
    'time="2026-11-15T06:56:45Z" level=warning msg="cgroup2 is not mounted. cgroup2 evacuation is discarded."',
    'time="2026-11-15T06:56:45Z" level=info msg="Node address auto-detection requires default route but no default route is available, waiting up to 60 seconds for it to appear..."',
    'time="2026-11-15T06:57:45Z" level=info msg="Shutdown request received"',
    'time="2026-11-15T06:57:45Z" level=fatal msg="Error: context deadline exceeded\\nno default routes found in \\"/proc/net/route\\" or \\"/proc/net/ipv6_route\\""',
)
NO_IP = 'OCI runtime exec failed: exec failed: unable to start container process: exec: "ip": executable file not found in $PATH: unknown'


def carries(mine: Mapping[str, str], labels: Mapping[str, str]) -> bool:
    """Say whether an object's labels include the ones asked for, as the real runtime's label filter does.

    Inputs:
        mine: the labels the object has.
        labels: the labels to match; one with an empty value matches any value.
    Returns:
        True when every one of them matches.
    Calls:
        None.
    """
    return all(key in mine and (not value or mine[key] == value) for key, value in labels.items())


def fake_download(url: str, dest: Any, emit: Any) -> str:
    """Stand in for the builder's download: write a small file and give back the archive's hash.

    The file is a sha256 list when the address ends in .txt, else the archive.

    Inputs:
        url: the address that would be fetched (a sha256sum list ends in .txt).
        dest: where to write the file.
        emit: ignored.
    Returns:
        The file's SHA-256 as hex.
    Calls:
        hashlib.sha256 - hashes bytes with SHA-256
        re.search - finds a pattern in text
        open
    """
    digest = hashlib.sha256(FAKE_AIRGAP).hexdigest()
    if url.endswith(".txt"):
        arch = (re.search(r"sha256sum-(\w+)\.txt", url) or re.search(r"()", url)).group(1)
        text = f"{digest}  k3s-airgap-images-{arch}.tar.zst\n"
        with open(dest, "w", encoding="utf-8") as handle:
            handle.write(text)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    with open(dest, "wb") as handle:
        handle.write(FAKE_AIRGAP)
    return digest


class FakeRuntime:
    """Docker in a dict: networks, volumes, containers and images, with the answers a real k3s node would give."""

    name = "fake"

    def __init__(self, path: str = "", images: Iterable[str] = (), fail: Iterable[str] = (), ready_after: int = 0, never_ready: bool = False,
                 cgroup: str = "2", kubectl_says: str = "", ip: str = "ip") -> None:
        """Start empty, or from the state file.

        Inputs:
            path: a JSON file that keeps the state between runs (empty: in memory only).
            images: images that are "on the machine" from the start.
            fail: things to break, each "operation" or "operation:name" (create:registry, start, exec, pull, load).
            ready_after: how many times the nodes are asked about before they say Ready.
            never_ready: True makes the nodes never become Ready.
            cgroup: the cgroup version the runtime reports. With "1" a k3s node stops as soon as it starts, as Kubernetes 1.35 and later do, unless its
                kubelet was given permission (a .conf file in the kubelet's drop-in folder that sets failCgroupV1 to false).
            kubectl_says: when it is not empty, every kubectl command in a node fails with these words, as when the node runs but kubectl cannot
                use it (the real first run did this).
            ip: which program in the images adds a route: "ip" (the program itself), "busybox" (only busybox's applet: `busybox ip`) or "none".
        Returns:
            Nothing.
        Calls:
            self.load - Read the state file, when there is one.
        """
        self.cgroup, self.kubectl_says, self.ip_tool = cgroup, kubectl_says, ip
        self.path, self.fail, self.ready_after, self.never_ready = path, set(fail), ready_after, never_ready
        self.state: Dict[str, Any] = {"networks": {}, "volumes": {}, "containers": {}, "images": sorted(images), "polls": {}, "next_ip": 2}
        self.calls: List[str] = []
        self.load()

    def load(self) -> None:
        """Read the state file, when there is one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            os.path.isfile - checks for a regular file
            open
            self.state.update
            json.load - parses JSON from a file
        """
        if self.path and os.path.isfile(self.path):
            with open(self.path, encoding="utf-8") as handle:
                self.state.update(json.load(handle))

    def save(self) -> None:
        """Write the state file, when there is one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            os.makedirs - creates a folder and its parents
            os.path.dirname
            os.path.abspath
            open
            json.dump - writes JSON to a file
            os.replace - moves a file over another, atomically
        """
        if self.path:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump(self.state, handle)
            os.replace(self.path + ".tmp", self.path)

    def step(self, what: str, name: str = "") -> None:
        """Note a call and break it when a test asked for that.

        Inputs:
            what: the operation (create, start, stop, exec, pull, load ...).
            name: what it is about.
        Returns:
            Nothing.
        Calls:
            self.load - Read the state file, when there is one.
            self.calls.append
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        self.load()
        self.calls.append(f"{what} {name}".strip())
        if what in self.fail or f"{what}:{name}" in self.fail or any(f.startswith(what + ":") and f.split(":", 1)[1] in name for f in self.fail):
            raise JdubError(f"{self.name} {what} failed: injected failure for {name or what}")

    def info(self) -> Dict[str, Any]:
        """Describe the fake machine: 8 GB, 4 processors and the cgroup version it was given (v2).

        Inputs:
            None.
        Returns:
            The same dict as CliRuntime.info.
        Calls:
            self.step - Note a call and break it when a test asked for that.
        """
        self.step("info")
        return {"engine": "fake", "version": "0.0", "cgroup": self.cgroup, "memory_bytes": 8 * 1024 * MIB, "cpus": 4, "os": "Fake OS", "arch": "x86_64", "rootless": False}

    def network_create(self, name: str, labels: Mapping[str, str], internal: bool = False, subnet: str = "") -> None:
        """Make a network.

        Inputs:
            name: its name.
            labels: its labels.
            internal: whether it has no way out.
            subnet: the address range asked for.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("network", name)
        self.state["networks"][name] = {"labels": dict(labels), "internal": internal, "subnet": subnet}
        self.save()

    def network_exists(self, name: str) -> bool:
        """Say whether a network exists.

        Inputs:
            name: its name.
        Returns:
            True when it does.
        Calls:
            self.load - Read the state file, when there is one.
        """
        self.load()
        return name in self.state["networks"]

    def network_internal(self, name: str) -> bool:
        """Say whether a network has no way out.

        Inputs:
            name: its name.
        Returns:
            True when it was made internal.
        Calls:
            self.load - Read the state file, when there is one.
        """
        self.load()
        return bool(self.state["networks"].get(name, {}).get("internal"))

    def network_remove(self, name: str) -> None:
        """Remove a network.

        Inputs:
            name: its name.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("network-rm", name)
        self.state["networks"].pop(name, None)
        self.save()

    def volume_create(self, name: str, labels: Mapping[str, str]) -> None:
        """Make a volume.

        Inputs:
            name: its name.
            labels: its labels.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("volume", name)
        self.state["volumes"].setdefault(name, dict(labels))
        self.save()

    def volume_exists(self, name: str) -> bool:
        """Say whether a volume exists.

        Inputs:
            name: its name.
        Returns:
            True when it does.
        Calls:
            self.load - Read the state file, when there is one.
        """
        self.load()
        return name in self.state["volumes"]

    def volumes(self, labels: Mapping[str, str]) -> List[str]:
        """List the volumes that carry labels.

        Inputs:
            labels: the labels to match; a label with an empty value matches any value.
        Returns:
            The names, sorted.
        Calls:
            self.load - Read the state file, when there is one.
            carries - Say whether an object's labels include the ones asked for, as the real runtime's label filter does.
        """
        self.load()
        return sorted(n for n, mine in self.state["volumes"].items() if carries(mine, labels))

    def volume_remove(self, name: str) -> None:
        """Remove a volume.

        Inputs:
            name: its name.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("volume-rm", name)
        self.state["volumes"].pop(name, None)
        self.save()

    def create(self, spec: ContainerSpec) -> None:
        """Create a container; its image must already be on the machine, as with --pull=never.

        Inputs:
            spec: what to create.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            self.save - Write the state file, when there is one.
        """
        self.step("create", spec.name)
        if spec.name in self.state["containers"]:
            raise JdubError(f"{self.name} create failed: the name {spec.name} is already in use")
        if spec.image not in self.state["images"]:
            raise JdubError(f"{self.name} create failed: Unable to find image '{spec.image}' locally")
        if spec.network not in self.state["networks"]:
            raise JdubError(f"{self.name} create failed: network {spec.network} not found")
        for volume, _, _ in spec.volumes:
            self.state["volumes"].setdefault(volume, {})
        address = "172.28.0.%d" % self.state["next_ip"]
        self.state["next_ip"] += 1
        self.state["containers"][spec.name] = {"image": spec.image, "command": list(spec.command), "env": dict(spec.env), "labels": dict(spec.labels),
                                               "network": spec.network, "volumes": [list(v) for v in spec.volumes], "ports": [list(p) for p in spec.ports],
                                               "privileged": spec.privileged, "memory_mb": spec.memory_mb, "state": "created", "files": {}, "ip": address}
        self.save()

    def move(self, name: str, state: str) -> Dict[str, Any]:
        """Change the state of a container.

        Inputs:
            name: its name.
            state: running or exited.
        Returns:
            The container's record.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            self.save - Write the state file, when there is one.
        """
        self.step({"running": "start", "exited": "stop"}[state], name)
        box = self.state["containers"].get(name)
        if box is None:
            raise JdubError(f"{self.name} failed: No such container: {name}")
        box["state"] = state
        self.save()
        return box

    def start(self, name: str) -> None:
        """Start a container; a k3s node on cgroup v1 without the kubelet's permission stops at once.

        Inputs:
            name: its name.
        Returns:
            Nothing. The refusal is what k3s with Kubernetes 1.35 or later does on cgroup v1: the kubelet exits, k3s shuts down, and the log says why
            followed by a long tail about something else. A real one takes a few seconds to get there; here it is done by the time start returns.
        Calls:
            self.move - Change the state of a container.
            self.refuse_on_cgroup_v1 - Stop a k3s node on cgroup v1 whose kubelet has no permission, as Kubernetes 1.35 and later do.
            self.save - Write the state file, when there is one.
        """
        box = self.move(name, "running")
        box["route"] = not self.state["networks"].get(box["network"], {}).get("internal")        # a network with no way out gives no default route
        box["waiting"] = False
        if box["labels"].get("io.jdub.role") in ("server", "agent"):
            if box["route"]:
                self.refuse_on_cgroup_v1(box)
            else:
                box["waiting"] = True
        self.save()

    def refuse_on_cgroup_v1(self, box: Dict[str, Any]) -> None:
        """Stop a k3s node on cgroup v1 whose kubelet has no permission, as Kubernetes 1.35 and later do.

        Inputs:
            box: the container's record.
        Returns:
            Nothing.
        Calls:
            self.permits_cgroup_v1 - Say whether a node's kubelet was given permission to run on cgroup v1.
        """
        if self.cgroup == "1" and not self.permits_cgroup_v1(box):
            box["state"], box["log"] = "exited", list(K3S_REFUSES)

    def expire(self, name: str) -> None:
        """End a k3s node that has been waiting for a default route nobody gave it, at the first look at it.

        Inputs:
            name: the container.
        Returns:
            Nothing. Real k3s waits 60 seconds and then ends with the lines in K3S_NO_ROUTE.
        Calls:
            self.save - Write the state file, when there is one.
        """
        box = self.state["containers"].get(name)
        if box is not None and box.get("waiting") and box["state"] == "running":
            box["waiting"] = False
            box["state"], box["log"] = "exited", list(K3S_NO_ROUTE)
            self.save()

    def permits_cgroup_v1(self, box: Dict[str, Any]) -> bool:
        """Say whether a node's kubelet was given permission to run on cgroup v1.

        Inputs:
            box: the container's record.
        Returns:
            True when a file that ends in .conf, in the kubelet's drop-in folder, sets failCgroupV1 to false: that is how k3s hands settings to its kubelet.
        Calls:
            re.search - finds a pattern in text
            base64.b64decode
        """
        return any(path.startswith(KUBELET_DIR) and path.endswith(".conf")
                   and re.search(r"(?m)^failCgroupV1:\s*false\s*$", base64.b64decode(data).decode("utf-8", "replace")) is not None
                   for path, data in box["files"].items())

    def stop(self, name: str, seconds: int = 10) -> None:
        """Stop a container.

        Inputs:
            name: its name.
            seconds: how long a real runtime would wait.
        Returns:
            Nothing.
        Calls:
            self.move - Change the state of a container.
        """
        self.move(name, "exited")

    def remove(self, name: str) -> None:
        """Remove a container; its volumes stay.

        Inputs:
            name: its name.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("rm", name)
        self.state["containers"].pop(name, None)
        self.save()

    def peers(self, name: str, role: str) -> List[Dict[str, Any]]:
        """List the containers of one role in the same cluster as a container.

        Inputs:
            name: a container.
            role: the role to list.
        Returns:
            Their records, with the name added.
        Calls:
            None.
        """
        mine = self.state["containers"][name]["labels"].get("io.jdub.cluster")
        return [dict(box, name=n) for n, box in sorted(self.state["containers"].items())
                if box["labels"].get("io.jdub.cluster") == mine and box["labels"].get("io.jdub.role") == role]

    def kube(self, name: str, argv: Sequence[str]) -> Result:
        """Answer a kubectl command the way a cluster of k3s containers would.

        Inputs:
            name: the container the command runs in.
            argv: the words after kubectl.
        Returns:
            The Result.
        Calls:
            Result
            self.peers - List the containers of one role in the same cluster as a container.
            self.save - Write the state file, when there is one.
        """
        if self.kubectl_says:
            return Result(1, "", self.kubectl_says)
        servers = [s for s in self.peers(name, "server") if s["state"] != "created"]        # a server that was made and never started has not joined etcd and is not a node yet
        alive = sum(1 for s in servers if s["state"] == "running")
        if alive < (len(servers) // 2 + 1):
            return Result(1, "", "The connection to the server 127.0.0.1:6443 was refused - did you specify the right host or port?")
        cluster = self.state["containers"][name]["labels"].get("io.jdub.cluster", "")
        words = list(argv)
        if words[:2] == ["get", "nodes"] and set(words[2:]) <= {"--no-headers"}:
            self.state["polls"][cluster] = self.state["polls"].get(cluster, 0) + 1
            self.save()
            ready = not self.never_ready and self.state["polls"][cluster] > self.ready_after
            rows = [f"{n['name']}   {'Ready' if n['state'] == 'running' and ready else 'NotReady'}   control-plane,etcd,master   1m   v1.37.2+k3s1"
                    for n in servers + self.peers(name, "agent")]
            head = [] if "--no-headers" in words else ["NAME   STATUS   ROLES   AGE   VERSION"]
            return Result(0, "\n".join(head + rows) + "\n", "")
        if words[:2] == ["get", "--raw"] and words[-1] == "/readyz":
            return Result(0, "ok", "")
        if "coredns" in words:
            ready = not self.never_ready and self.state["polls"].get(cluster, 0) > self.ready_after
            return Result(0, "1" if ready else "", "")
        volume = self.state["volumes"].get(f"{name}-data")
        if volume is not None and words[:2] == ["create", "configmap"] and len(words) >= 3:
            volume.setdefault("configmaps", []).append(words[2])
            self.save()
            return Result(0, f"configmap/{words[2]} created\n", "")
        if volume is not None and words[:2] == ["get", "configmap"] and len(words) >= 3:
            found = words[2] in volume.get("configmaps", [])
            return Result(0, f"configmap/{words[2]}\n", "") if found else Result(1, "", f'Error from server (NotFound): configmaps "{words[2]}" not found')
        return Result(1, "", f"fake kubectl: not understood: {' '.join(words)}")

    def ip(self, box: Dict[str, Any], words: Sequence[str], applet: bool) -> Result:
        """Answer the `ip route` commands JDUB uses, the way iproute2 and busybox's applet do.

        Inputs:
            box: the container's record.
            words: what follows ip.
            applet: True when it was called as `busybox ip`.
        Returns:
            The Result. Adding the default route to a k3s node that waits for one lets it go on (to the cgroup check, which comes after it); adding it
            twice says File exists. Which of the two programs exists is the `ip` setting: "ip" has both, "busybox" only the applet, "none" neither.
        Calls:
            Result
            self.refuse_on_cgroup_v1 - Stop a k3s node on cgroup v1 whose kubelet has no permission, as Kubernetes 1.35 and later do.
            self.save - Write the state file, when there is one.
        """
        if applet and self.ip_tool == "none":
            return Result(1, "", "ip: applet not found")
        if not applet and self.ip_tool != "ip":
            return Result(127, "", NO_IP)
        prefix = "ip: " if applet else ""
        text = " ".join(words)
        if text == "route add default dev eth0":
            if box.get("route"):
                return Result(1 if applet else 2, "", prefix + "RTNETLINK answers: File exists")
            box["route"] = True
            if box.pop("waiting", False):
                self.refuse_on_cgroup_v1(box)
            self.save()
            return Result(0, "", "")
        if text in ("route", "route show"):
            return Result(0, "".join(f"{line}\n" for line in (["default dev eth0 scope link"] if box.get("route") else [])
                                    + [f"172.28.0.0/16 dev eth0 proto kernel scope link src {box['ip']}"]), "")
        return Result(1, "", prefix + f'Object "{words[0] if words else ""}" is unknown, try "ip help".')

    def lookup(self, box: Dict[str, Any], words: Sequence[str]) -> Result:
        """Answer busybox's wget and nslookup the way the three kinds of container would.

        Inputs:
            box: the container's record.
            words: the command, starting with wget or nslookup.
        Returns:
            The Result: wget fails on an isolated network, a registry answers {} and a DNS container answers with the address in its Corefile.
        Calls:
            Result
            base64.b64decode
            re.search - finds a pattern in text
        """
        role = box["labels"].get("io.jdub.role", "")
        if words[0] == "wget":
            if role == "registry" and any(w.endswith(":5000/v2/") for w in words):
                return Result(0, "{}", "")
            return Result(1, "", "wget: download timed out") if self.state["networks"][box["network"]]["internal"] else Result(0, "", "")
        servers = [d for d in self.state["containers"].values() if d["ip"] == (words[-1] if len(words) > 2 else "") and d["state"] == "running"]
        text = base64.b64decode(servers[0]["files"].get("/Corefile", "")).decode("utf-8") if servers else ""
        found = re.search(r'IN A ([0-9.]+)"', text)
        if not servers or not found:
            return Result(1, "", ";; connection timed out; no servers could be reached")
        return Result(0, f"Server:\t\t{words[-1]}\nAddress:\t{words[-1]}:53\n\nName:\t{words[1]}\nAddress: {found.group(1)}\n", "")

    def exec(self, name: str, argv: Sequence[str], timeout: Optional[float] = 60, stdin: Optional[str] = None) -> Result:
        """Run a command in a container: echo, cat, and the k3s commands JDUB uses.

        Inputs:
            name: the container.
            argv: the command.
            timeout: ignored.
            stdin: ignored.
        Returns:
            The Result; 127 for a command it does not know.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.expire - End a k3s node that has been waiting for a default route nobody gave it, at the first look at it.
            Result
            base64.b64decode
            self.ip - Answer the `ip route` commands JDUB uses, the way iproute2 and busybox's applet do.
            self.kube - Answer a kubectl command the way a cluster of k3s containers would.
            self.lookup - Answer busybox's wget and nslookup the way the three kinds of container would.
        """
        self.step("exec", name)
        words = list(argv)
        if words[:1] != ["ip"] and words[:2] != ["busybox", "ip"]:
            self.expire(name)
        box = self.state["containers"].get(name)
        if box is None or box["state"] != "running":
            return Result(1, "", f"Error response from daemon: container {name} is not running")
        if words[:1] == ["echo"]:
            return Result(0, " ".join(words[1:]) + "\n", "")
        if words[:1] == ["cat"] and len(words) == 2:
            if words[1] in box["files"]:
                return Result(0, base64.b64decode(box["files"][words[1]]).decode("utf-8", "replace"), "")
            if words[1] == "/etc/rancher/k3s/k3s.yaml":
                return Result(0, KUBECONFIG, "")
            return Result(1, "", f"cat: {words[1]}: No such file or directory")
        if words[:1] == ["ip"]:
            return self.ip(box, words[1:], False)
        if words[:2] == ["busybox", "ip"]:
            return self.ip(box, words[2:], True)
        if words[:1] == ["kubectl"]:
            return self.kube(name, words[1:])
        if words[:2] == ["k3s", "kubectl"]:
            return Result(1, "", REFUSES_K3S_KUBECTL)
        if words[:1] in (["wget"], ["nslookup"]):
            return self.lookup(box, words)
        return Result(127, "", f"{words[0] if words else ''}: not found")

    def copy_in(self, name: str, dest: str, data: bytes = b"", source: str = "", mode: int = 0o644) -> None:
        """Put a file into a container.

        Inputs:
            name: the container.
            dest: the path inside.
            data: the contents, when source is empty.
            source: a file to read instead.
            mode: ignored.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            open
            base64.b64encode
            self.save - Write the state file, when there is one.
        """
        self.step("copy", name)
        if name not in self.state["containers"]:
            raise JdubError(f"{self.name} cp failed: No such container: {name}")
        if source:
            with open(source, "rb") as handle:
                data = handle.read()
        self.state["containers"][name]["files"][dest] = base64.b64encode(data).decode("ascii")
        self.save()

    def inspect(self, name: str) -> Optional[Dict[str, Any]]:
        """Describe a container the way docker inspect does, for the fields JDUB reads.

        Inputs:
            name: the container.
        Returns:
            The record, or None.
        Calls:
            self.load - Read the state file, when there is one.
            self.expire - End a k3s node that has been waiting for a default route nobody gave it, at the first look at it.
        """
        self.load()
        self.expire(name)
        box = self.state["containers"].get(name)
        if box is None:
            return None
        ports = {f"{inside}/tcp": [{"HostIp": host, "HostPort": str(port)}] for host, port, inside in box["ports"]} if box["state"] == "running" else {}
        return {"Name": name, "Config": {"Labels": dict(box["labels"]), "Image": box["image"]},
                "State": {"Status": box["state"], "Running": box["state"] == "running"},
                "NetworkSettings": {"Networks": {box["network"]: {"IPAddress": box["ip"] if box["state"] == "running" else ""}}, "Ports": ports},
                "Mounts": [{"Type": "volume", "Name": v, "Destination": path} for v, path, _ in box["volumes"]]}

    def containers(self, labels: Mapping[str, str]) -> List[Dict[str, Any]]:
        """List the containers that carry labels.

        Inputs:
            labels: the labels to match; a label with an empty value matches any value.
        Returns:
            Their records, sorted by name.
        Calls:
            self.load - Read the state file, when there is one.
            carries - Say whether an object's labels include the ones asked for, as the real runtime's label filter does.
            self.inspect - Describe a container the way docker inspect does, for the fields JDUB reads.
        """
        self.load()
        names = [n for n, b in sorted(self.state["containers"].items()) if carries(b["labels"], labels)]
        return [self.inspect(n) for n in names]

    def image_exists(self, ref: str) -> bool:
        """Say whether an image is on the machine.

        Inputs:
            ref: the image.
        Returns:
            True when it is.
        Calls:
            self.load - Read the state file, when there is one.
        """
        self.load()
        return ref in self.state["images"]

    def image_digest(self, ref: str) -> str:
        """Give a made-up digest that depends only on the name.

        Inputs:
            ref: the image.
        Returns:
            sha256: and 64 hex digits.
        Calls:
            hashlib.sha256 - hashes bytes with SHA-256
        """
        return "sha256:" + hashlib.sha256(ref.encode("utf-8")).hexdigest()

    def image_pull(self, ref: str) -> None:
        """Pretend to pull an image.

        Inputs:
            ref: the image.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("pull", ref)
        self.state["images"] = sorted(set(self.state["images"]) | {ref.split("@", 1)[0]})
        self.save()

    def image_tag(self, ref: str, tag: str) -> None:
        """Pretend to give an image another name.

        Inputs:
            ref: the image.
            tag: the new name.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            self.save - Write the state file, when there is one.
        """
        self.step("tag", tag)
        self.state["images"] = sorted(set(self.state["images"]) | {tag})
        self.save()

    def image_save(self, refs: Sequence[str], path: str) -> None:
        """Write a small JSON file that stands for an image archive.

        Inputs:
            refs: the images.
            path: the file.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            open
            json.dump - writes JSON to a file
        """
        self.step("save", path)
        missing = [r for r in refs if r not in self.state["images"]]
        if missing:
            raise JdubError(f"{self.name} save failed: No such image: {missing[0]}")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"fake_images": list(refs)}, handle)

    def image_load(self, path: str) -> None:
        """Read the file image_save wrote and add its images.

        Inputs:
            path: the file.
        Returns:
            Nothing.
        Calls:
            self.step - Note a call and break it when a test asked for that.
            open
            json.load - parses JSON from a file
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
            self.save - Write the state file, when there is one.
        """
        self.step("load", path)
        try:
            with open(path, encoding="utf-8") as handle:
                refs = json.load(handle)["fake_images"]
        except (OSError, ValueError, KeyError):
            raise JdubError(f"{self.name} load failed: {path} is not an image archive") from None
        self.state["images"] = sorted(set(self.state["images"]) | set(refs))
        self.save()

    def stats(self, names: Sequence[str]) -> List[Dict[str, Any]]:
        """Give the made-up use of running containers: more for a server than for a registry.

        Inputs:
            names: the containers.
        Returns:
            One dict each: name, memory_bytes, cpu_percent.
        Calls:
            self.load - Read the state file, when there is one.
            USE.get
        """
        self.load()
        rows = []
        for name in names:
            box = self.state["containers"].get(name)
            if box is not None and box["state"] == "running":
                rows.append({"name": name, "memory_bytes": USE.get(box["labels"].get("io.jdub.role", ""), 50) * MIB, "cpu_percent": 1.5})
        return rows

    def logs(self, name: str, tail: int = 20) -> str:
        """Give the last lines a container wrote, or a line that says the container is fake.

        Inputs:
            name: the container.
            tail: how many lines.
        Returns:
            The text; empty for a container that has never started and was given no log.
        Calls:
            self.load - Read the state file, when there is one.
            self.expire - End a k3s node that has been waiting for a default route nobody gave it, at the first look at it.
        """
        self.load()
        self.expire(name)
        box = self.state["containers"].get(name) or {}
        written = box.get("log")
        if box.get("state") == "created" and not written:
            return ""                                  # a container that was made and never started has written nothing, as with a real runtime
        return "\n".join((written or [f"(fake log of {name})"])[-tail:])
