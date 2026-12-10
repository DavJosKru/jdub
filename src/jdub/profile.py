"""Profiles: a profile is a file of values (iac/shipped/defaults/profiles/NAME.yaml, or yours in iac/config/profiles), not different code.

This turns the merged configuration of a cluster (config.py) into the Profile that `jdub up` and the other commands work from.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from jdub import config
from jdub.nodes import WHERE
from jdub.settings import Settings

ALIASES = {"A": "standard", "A1": "standard", "A3": "local-dev"}       # the first names of the two profiles on one computer: an older SAM's helm button asks for A
HOME_NAME = "jdub-local"                                               # the cluster a profile makes when no name is given
EARLIER_NAMES = {HOME_NAME: "jdub-a"}                                  # a cluster made before the rename keeps the name it was made with
PLANNED = "development, staging, production and dsop (RKE2 on real machines or in a cloud account)"


@dataclass(frozen=True)
class Profile:
    """One profile, read for one cluster: the shape of the cluster that `jdub up` makes, and the whole configuration it came from."""

    variant: str                # the profile: standard, local-dev or the name of one of yours
    name: str                   # the cluster's name: it prefixes every container, network and volume
    label: str                  # one node (logical) ...
    nodes: int
    domain: str
    distribution: str
    substrate: str
    services: Tuple[str, ...]   # the ops host containers
    node_memory_mb: int
    config: config.Config       # every value of the cluster and the file it came from

    @property
    def ha(self) -> bool:
        """Say whether the cluster has three control-plane nodes, so that it survives the loss of one.

        Inputs:
            None.
        Returns:
            True for three or more nodes.
        Calls:
            None.
        """
        return self.nodes >= 3


def load(cfg: Settings, wanted: str = "", name: str = "") -> Profile:
    """Read the configuration of a cluster and make its Profile.

    Inputs:
        cfg: the settings.
        wanted: a profile (A, A1 and A3 still work); empty means the cluster's file, all.yaml or JDUB_PROFILE, in that order.
        name: a cluster name to use in place of the one a profile makes when no name is given (to run a second cluster beside the first).
    Returns:
        The Profile. The services are the ops host programs that the configuration switches on.
    Calls:
        config.resolve - Read the configuration of a cluster: the profile, the files of the stack, and the merge of them.
        Profile - One profile, read for one cluster: the shape of the cluster that `jdub up` makes, and the whole configuration it came from.
        config.OPS.items
    """
    cluster = name or HOME_NAME
    conf = config.resolve(cfg, cluster, wanted, ALIASES)
    shape = conf.cluster
    nodes = int(shape["nodes"])
    return Profile(variant=conf.profile, name=cluster, label=str(shape.get("label") or f"{nodes} node(s)"), nodes=nodes, domain=str(shape["domain"]),
                   distribution=str(shape["distribution"]), substrate=str(shape["substrate"]),
                   services=tuple(role for role, program in config.OPS.items() if conf.on(program)), node_memory_mb=int(shape.get("nodeMemoryMb") or 0), config=conf)


def later(profile: Profile) -> Tuple[str, ...]:
    """List the programs that the configuration switches on and that nothing installs yet.

    Inputs:
        profile: the profile.
    Returns:
        Their names, sorted: the apps arrive with milestones M2 to M5, and until then a line that switches one on is only recorded.
    Calls:
        None.
    """
    return tuple(sorted(name for name, program in profile.config.programs.items() if program.enabled and name not in config.DEPLOYED))


def describe(profile: Profile) -> str:
    """Say in one line what a profile makes.

    Inputs:
        profile: the profile.
    Returns:
        For example "standard: one node (logical), k3s in containers".
    Calls:
        WHERE.get
    """
    return f"{profile.variant}: {profile.label}, {profile.distribution} {WHERE.get(profile.substrate, profile.substrate)}"


def typed(cluster: str, words: str) -> str:
    """Write a jdub command the way a person types it for one cluster.

    Inputs:
        cluster: the cluster's name (empty: the one a profile makes when no name is given).
        words: the command and its options, for example destroy --purge.
    Returns:
        jdub and the words, with --name and the cluster's name added when the cluster is not the one a profile makes when no name is given.
    Calls:
        None.
    """
    return f"jdub {words}" + ("" if cluster in ("", HOME_NAME) else f" --name {cluster}")


def other_shape(found: int, profile: Profile) -> Optional[str]:
    """Say, when a cluster that exists has another shape than the profile asks for, what to do.

    Inputs:
        found: how many nodes the existing cluster has.
        profile: the profile asked for.
    Returns:
        A sentence, or None when the shapes agree.
    Calls:
        typed - Write a jdub command the way a person types it for one cluster.
    """
    if found == profile.nodes:
        return None
    again = typed(profile.name, f"up --profile {profile.variant}")
    return (f"the cluster {profile.name} already has {found} node(s) and {profile.variant} asks for {profile.nodes}: "
            f"'{typed(profile.name, 'destroy --purge')}' removes it with its data, then '{again}' makes the new one")
