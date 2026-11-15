"""The ops host: the small services every node pulls from or asks, which on a laptop run as containers beside the nodes.

The registry is the one mirror nodes pull images from, the object store (Garage) takes backups, and the DNS answers the cluster's names.
A time source is not started in a container cluster, because containers share the host's clock; machine adapters start one on the ops host.
In this milestone the three are started and watched. Wiring the nodes to pull through the registry arrives with milestone M2 (Flux and Gitea),
Garage's layout and buckets with M4 (backups), and the zone's real answers with M3 (the Gateway).
"""
from __future__ import annotations

from typing import Callable, Dict, List, Sequence

from jdub.lock import Lock
from jdub.nodes.contract import Disk, File, Machine, Nodes, Spec
from jdub.profile import Profile
from jdub.settings import Settings


def corefile(domain: str, answer: str) -> str:
    """Write the CoreDNS configuration: every name under the domain answers with one address.

    Nothing is forwarded, because JDUB works with no internet.

    Inputs:
        domain: the cluster's domain, for example jdub.localhost.
        answer: the address every name answers with.
    Returns:
        The file's text. There is no upstream server, because JDUB works with no internet.
    Calls:
        None.
    """
    return (".:53 {\n    errors\n"
            f"    template IN A {domain} {{\n        answer \"{{{{ .Name }}}} 60 IN A {answer}\"\n    }}\n"
            f"    template IN AAAA {domain} {{\n        rcode NOERROR\n    }}\n}}\n")


def garage_toml(keys: Dict[str, str]) -> str:
    """Write Garage's configuration for one node that keeps one copy of everything.

    Inputs:
        keys: the cluster's keys (garage_rpc_secret, garage_admin_token).
    Returns:
        The file's text.
    Calls:
        None.
    """
    return ('metadata_dir = "/var/lib/garage/meta"\ndata_dir = "/var/lib/garage/data"\ndb_engine = "lmdb"\nreplication_factor = 1\n'
            'rpc_bind_addr = "0.0.0.0:3901"\nrpc_public_addr = "127.0.0.1:3901"\n'
            f'rpc_secret = "{keys["garage_rpc_secret"]}"\n\n'
            '[s3_api]\ns3_region = "garage"\napi_bind_addr = "0.0.0.0:3900"\nroot_domain = ".s3.garage.localhost"\n\n'
            f'[admin]\napi_bind_addr = "0.0.0.0:3903"\nadmin_token = "{keys["garage_admin_token"]}"\n')


def service_specs(profile: Profile, cfg: Settings, lock: Lock, keys: Dict[str, str]) -> List[Spec]:
    """Describe the ops host containers the profile asks for.

    Inputs:
        profile: the profile (its services).
        cfg: the settings (ports, memory, the address the DNS answers with).
        lock: the versions.
        keys: the cluster's keys.
    Returns:
        One Spec for each service, in the order registry, garage, dns.
    Calls:
        Spec - A request for one machine. Neutral words only; an adapter reads `hints` when it knows them and ignores them when it does not.
        Disk - A place where a machine keeps data that outlives it: a volume for a container, a block disk for a virtual machine.
        File - A file to put into a machine before it starts: its contents, or a file on this computer to copy (for the large ones).
        garage_toml - Write Garage's configuration for one node that keeps one copy of everything.
        corefile - Write the CoreDNS configuration: every name under the domain answers with one address.
    """
    memory = cfg.as_int("JDUB_OPS_MEMORY_MB", 0)
    found = []
    if "registry" in profile.services:
        found.append(Spec(f"{profile.name}-registry", "registry", lock.image("registry"), disks=(Disk("data", "/var/lib/registry"),), memory_mb=memory,
                          ports=(("127.0.0.1", cfg.as_int("JDUB_REGISTRY_PORT", 1, 65535), 5000),)))
    if "garage" in profile.services:
        found.append(Spec(f"{profile.name}-garage", "object-store", lock.image("garage"), command=("/garage", "-c", "/garage.toml", "server"),
                          files=(File("/garage.toml", garage_toml(keys).encode("utf-8"), mode=0o600),), memory_mb=memory,
                          disks=(Disk("meta", "/var/lib/garage/meta"), Disk("data", "/var/lib/garage/data"))))
    if "dns" in profile.services:
        text = corefile(profile.domain, cfg.get("JDUB_DNS_ANSWER"))
        found.append(Spec(f"{profile.name}-dns", "dns", lock.image("coredns"), command=("-conf", "/Corefile"),
                          files=(File("/Corefile", text.encode("utf-8")),), memory_mb=memory))
    return found


def watch(nodes: Nodes, cluster: str, names: Sequence[str], emit: Callable[[str], None], sleep: Callable[[float], None]) -> List[str]:
    """Check, a moment after they start, that the ops containers are still running.

    Inputs:
        nodes: the adapter.
        cluster: the cluster's name.
        names: the services to look at.
        emit: shows a line.
        sleep: waits (tests replace it).
    Returns:
        The names of services that stopped. A service that stops does not stop the cluster: it is reported with its last log line and left for
        'jdub status', because none of the three is needed for the cluster to be ready in this milestone.
    Calls:
        None.
    """
    sleep(2)
    stopped = []
    by_name: Dict[str, Machine] = {m.name: m for m in nodes.machines(cluster)}
    for name in names:
        machine = by_name.get(name)
        if machine is None or machine.state != "running":
            last = nodes.logs(machine, 3).splitlines()[-1] if machine is not None and nodes.logs(machine, 3) else "no log"
            emit(f"warning: {name} stopped right after it started ({last}); the cluster does not need it yet, and 'jdub status' shows it")
            stopped.append(name)
    return stopped
