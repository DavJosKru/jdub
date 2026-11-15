"""The adapters that make a cluster's machines. Only this package (and the modules that name a runtime) knows what a machine is made of."""
from __future__ import annotations

from typing import Any

from jdub import JdubError
from jdub.nodes.contract import Nodes
from jdub.settings import Settings

LATER = {"ssh": "machines you supply, reached over SSH", "aws": "machines on AWS EC2"}
WHERE = {"container": "in containers", "ssh": "on machines you supply", "aws": "on AWS machines"}


def adapter_for(name: str, runtime: Any, cfg: Settings) -> Nodes:
    """Pick the adapter that a profile names.

    Inputs:
        name: container (CaiN), or fake for tests; ssh and aws arrive with milestone M7.
        runtime: the container runtime (the container adapter needs one).
        cfg: the settings.
    Returns:
        The adapter.
    Calls:
        ContainerNodes - The container adapter: machines are containers on one private network.
        FakeNodes - Machines kept in memory, with the same behaviour a real adapter promises.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if name == "container":
        from jdub.nodes.container import ContainerNodes
        return ContainerNodes(runtime, cfg)
    if name == "fake":
        from jdub.nodes.fake import FakeNodes
        return FakeNodes()
    if name in LATER:
        raise JdubError(f"the {name} adapter ({LATER[name]}) arrives with milestone M7; for a laptop the profile uses the container adapter")
    raise JdubError(f"there is no adapter called {name!r}; the choices are container, ssh and aws")
