"""Profiles: a profile is a values file (live/A/profile.yaml), not different code. This reads one, checks it against its schema and picks a variant."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from jdub import JdubError, schema, yamlish
from jdub.nodes import WHERE
from jdub.settings import Settings


@dataclass(frozen=True)
class Profile:
    """One profile with its variant chosen: the shape of the cluster that `jdub up` makes."""

    id: str                     # A
    variant: str                # A1 or A3
    name: str                   # the cluster's name: it prefixes every container, network and volume
    label: str                  # one node (logical) ...
    nodes: int
    domain: str
    distribution: str
    substrate: str
    services: Tuple[str, ...]   # the ops host containers
    node_memory_mb: int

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


def read_schema(cfg: Settings, kind: str) -> Dict[str, Any]:
    """Read one of the schemas in schemas/.

    Inputs:
        cfg: the settings.
        kind: jdub, profile, app or workspace.
    Returns:
        The schema. A schema that is missing or is not JSON is an error that names it.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        open
        json.load - parses JSON from a file
    """
    path = cfg.root / "schemas" / f"{kind}.schema.json"
    if not path.is_file():
        raise JdubError(f"the schema {path.name} is missing from the schemas folder")
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as bad:
        raise JdubError(f"the schema {path.name} cannot be read: {bad}") from None


def check_file(cfg: Settings, path: Path) -> Tuple[str, list]:
    """Check a YAML file against the schema its `kind` names.

    Inputs:
        cfg: the settings.
        path: the file.
    Returns:
        (the kind, the problems); the kind is "" when the file does not name one.
    Calls:
        yamlish.load_file - Read a YAML file.
        schema.validate - Check a value read from a file against a whole schema.
        read_schema - Read one of the schemas in schemas/.
    """
    try:
        data = yamlish.load_file(str(path))
    except (yamlish.YamlError, OSError) as bad:
        return "", [str(bad)]
    kind = data.get("kind", "") if isinstance(data, dict) else ""
    if kind not in ("jdub", "profile", "app", "workspace"):
        return "", [f"{path.name}: needs a line 'kind:' with one of jdub, profile, app or workspace"]
    try:
        return kind, schema.validate(data, read_schema(cfg, kind))
    except JdubError as bad:
        return kind, [str(bad)]


def load(cfg: Settings, wanted: str = "", name: str = "") -> Profile:
    """Read a profile and choose its variant.

    Inputs:
        cfg: the settings.
        wanted: A, A1 or A3 (empty: JDUB_PROFILE).
        name: a cluster name to use in place of the profile's own (to run a second cluster beside the first).
    Returns:
        The Profile.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        check_file - Check a YAML file against the schema its `kind` names.
        yamlish.load_file - Read a YAML file.
        Profile - One profile with its variant chosen: the shape of the cluster that `jdub up` makes.
    """
    wanted = wanted or cfg.get("JDUB_PROFILE")
    letter = wanted.rstrip("0123456789") or wanted
    path = cfg.root / "live" / letter / "profile.yaml"
    if not path.is_file():
        built = sorted(p.parent.name for p in (cfg.root / "live").glob("*/profile.yaml"))
        raise JdubError(f"there is no profile {wanted!r}: live/{letter}/profile.yaml does not exist (profiles built so far: {', '.join(built) or 'none'}). "
                        "Profiles B, C and D, and the DSOP cluster, arrive with milestone M7")
    kind, bad = check_file(cfg, path)
    if bad or kind != "profile":
        raise JdubError(f"live/{letter}/profile.yaml is not a valid profile: " + "; ".join(bad or [f"its kind is {kind!r}"]))
    data = yamlish.load_file(str(path))
    variant = wanted if wanted != letter else data["default"]
    if variant not in data["variants"]:
        raise JdubError(f"the profile {letter} has no variant {variant!r}; its variants are {', '.join(data['variants'])}")
    pick = data["variants"][variant]
    return Profile(id=letter, variant=variant, name=name or data["name"], label=str(pick.get("label", variant)), nodes=int(pick["nodes"]),
                   domain=str(data["domain"]), distribution=str(data["distribution"]), substrate=str(data["substrate"]),
                   services=tuple((data.get("ops") or {}).get("services") or ()), node_memory_mb=int(data.get("nodeMemoryMb") or 0))


def describe(profile: Profile) -> str:
    """Say in one line what a profile makes.

    Inputs:
        profile: the profile.
    Returns:
        For example "A1: one node (logical), k3s in containers".
    Calls:
        WHERE.get
    """
    return f"{profile.variant}: {profile.label}, {profile.distribution} {WHERE.get(profile.substrate, profile.substrate)}"


def other_shape(found: int, profile: Profile) -> Optional[str]:
    """Say, when a cluster that exists has another shape than the profile asks for, what to do.

    Inputs:
        found: how many nodes the existing cluster has.
        profile: the profile asked for.
    Returns:
        A sentence, or None when the shapes agree.
    Calls:
        None.
    """
    if found == profile.nodes:
        return None
    return (f"the cluster {profile.name} already has {found} node(s) and {profile.variant} asks for {profile.nodes}: "
            f"'jdub destroy --purge' removes it with its data, then 'jdub up --profile {profile.variant}' makes the new one")
