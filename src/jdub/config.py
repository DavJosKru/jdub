"""The configuration of a cluster: layers of YAML merged in a fixed order, so that everything a person may change sits in one folder.

The layers, lowest first (a later one wins):
    vars/jdub.env                          the settings JDUB has always had: the bottom of the stack, for the lines it holds
    iac/shipped/defaults/base.yaml         what every cluster gets (JDUB's: an update replaces it)
    iac/shipped/defaults/profiles/P.yaml   what the profile P adds (JDUB's)
    iac/config/all.yaml                    every cluster on this computer (yours)
    iac/config/profiles/P.yaml             every cluster of the profile P (yours)
    iac/config/clusters/N/cluster.yaml     the cluster N (yours)
    iac/config/clusters/N/apps/X.yaml      the program X in the cluster N (yours)
An environment variable named like a line of vars/jdub.env wins over all of them, and a flag of the command wins over that.
The Terragrunt units in iac/shipped/terragrunt read the same layers and merge them the same way; tests/test_iac.py compares the two.
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

from jdub import JdubError, kinds, schema, yamlish
from jdub.settings import Settings

MAPPED = {"cluster.apiPort": ("JDUB_API_PORT", "int"), "cluster.disable": ("JDUB_K3S_DISABLE", "words"), "cluster.extraArgs": ("JDUB_K3S_ARGS", "words"),
          "cluster.cgroupns": ("JDUB_NODE_CGROUPNS", "text"), "cluster.upWaitSeconds": ("JDUB_UP_WAIT", "int"),
          "network.isolated": ("JDUB_NETWORK_INTERNAL", "bool"), "network.subnet": ("JDUB_NETWORK_SUBNET", "text")}   # a line of a layer -> the line of vars/jdub.env it replaces
OPS = {"registry": "ops-registry", "garage": "ops-garage", "dns": "ops-dns"}   # the containers of the ops host -> their programs in the catalogue
BY_DEFAULT = "JDUB_PROFILE in vars/jdub.env"     # how a profile was chosen when nothing asked for one
DEPLOYED = frozenset(OPS.values())     # the programs that something installs today; the others are recorded for the milestones that will
CONFIG_FOLDER = "iac/config"       # where your files are when JDUB_CONFIG_DIR says nothing, from the JDUB folder
BEFORE = ("JDUB_PROFILE", "JDUB_CONFIG_DIR", "JDUB_RUNTIME", "JDUB_ARCH", "JDUB_STATE_DIR", "JDUB_SEED_DIR", "JDUB_FAKE_STATE", "JDUB_DEBUG")   # read before any cluster is known
BLOCKS = ("cluster", "network", "capabilities", "programs", "settings")      # the blocks of a file; one with no lines under it is an empty one


@dataclass(frozen=True)
class Layer:
    """One file of the stack that was read: what it is called in messages, where it is, and what it holds."""

    label: str
    path: Path
    data: Dict[str, Any]


@dataclass(frozen=True)
class Program:
    """One program as the layers leave it: on or off, its settings merged, and the settings of each layer (what Helm is given, in order)."""

    name: str
    enabled: bool
    settings: Dict[str, Any]
    layers: Tuple[Dict[str, Any], ...]


@dataclass(frozen=True)
class Config:
    """The merged configuration of one cluster, and where every value of it came from."""

    name: str
    profile: str
    why: str                                 # how the profile was chosen: the command line, a file, or the default
    cluster: Dict[str, Any]
    network: Dict[str, Any]
    capabilities: Dict[str, str]
    programs: Dict[str, Program]
    settings: Dict[str, str]
    where: Dict[str, str]
    looked: Tuple[Tuple[str, str, bool], ...]   # every file of the stack: its label, its path and whether it is there
    mapped: Mapping[str, str]                # the lines of vars/jdub.env that a layer changes, as text

    @property
    def defaulted(self) -> bool:
        """Say whether nothing asked for this profile, so that it is only the default.

        Inputs:
            None.
        Returns:
            True when the profile came from JDUB_PROFILE in vars/jdub.env.
        Calls:
            None.
        """
        return self.why == BY_DEFAULT

    def on(self, program: str) -> bool:
        """Say whether a program is switched on.

        Inputs:
            program: its name in the catalogue.
        Returns:
            True when it is on; a program no layer names is off.
        Calls:
            self.programs.get - Give one setting as text.
        """
        found = self.programs.get(program)
        return bool(found and found.enabled)


def near(word: str, options: Any) -> str:
    """Suggest the closest of some names, for a message about a mistyped one.

    Inputs:
        word: what was typed.
        options: the names that exist.
    Returns:
        "; did you mean 'x'?" or an empty text.
    Calls:
        difflib.get_close_matches
    """
    close = difflib.get_close_matches(word, list(options), n=1)
    return f"; did you mean {close[0]!r}?" if close else ""


def folders(cfg: Settings) -> Tuple[Path, Path]:
    """Find the two folders of the configuration.

    Inputs:
        cfg: the settings.
    Returns:
        (the shipped folder, which JDUB owns and an update replaces; the configuration folder, which is yours: JDUB_CONFIG_DIR, else iac/config).
    Calls:
        Path - builds a filesystem path
    """
    given = cfg.get("JDUB_CONFIG_DIR")
    mine = Path(given).expanduser() if given else Path(CONFIG_FOLDER)
    return cfg.root / "iac" / "shipped", mine if mine.is_absolute() else cfg.root / mine


def show_path(cfg: Settings, path: Path) -> str:
    """Write a path the way messages show it: from the JDUB folder when it is inside it.

    Inputs:
        cfg: the settings.
        path: a file or folder.
    Returns:
        The path with / between folders.
    Calls:
        None.
    """
    try:
        return path.relative_to(cfg.root).as_posix()
    except ValueError:
        return str(path)


def catalogue(cfg: Settings) -> Dict[str, Tuple[str, ...]]:
    """Read the names of the programs of the catalogue and what each one provides.

    Inputs:
        cfg: the settings.
    Returns:
        Each program's name and the capabilities it provides.
    Calls:
        yamlish.load_file - Read a YAML file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
    """
    path = cfg.root / "iac" / "shipped" / "catalogue" / "catalogue.yaml"
    try:
        found = (yamlish.load_file(str(path)) or {}).get("modules") or {}
    except (OSError, yamlish.YamlError, AttributeError) as bad:
        raise JdubError(f"{show_path(cfg, path)} cannot be read: {bad}") from None
    return {name: tuple((entry or {}).get("provides") or ()) for name, entry in found.items()}


def tidy(data: Dict[str, Any]) -> Dict[str, Any]:
    """Make a block with no lines under it an empty block.

    YAML reads 'network:' followed only by comments as null, and a person who comments out every line of a block did not make a mistake.

    Inputs:
        data: what a file holds.
    Returns:
        A copy in which each block, each program and each program's settings that is null is an empty mapping.
    Calls:
        None.
    """
    fixed = {key: ({} if value is None and key in BLOCKS else value) for key, value in data.items()}
    programs = fixed.get("programs")
    if isinstance(programs, dict):
        entries = {name: ({} if entry is None else entry) for name, entry in programs.items()}
        fixed["programs"] = {name: {k: ({} if v is None and k == "settings" else v) for k, v in entry.items()} if isinstance(entry, dict) else entry
                             for name, entry in entries.items()}
    return fixed


def read(cfg: Settings, label: str, path: Path, program: str = "") -> Optional[Layer]:
    """Read one file of the stack and check it against the schema.

    Inputs:
        cfg: the settings.
        label: what the file is called in messages.
        path: the file; a file that is not there is no layer.
        program: for a file of iac/config/clusters/N/apps, the program it is for: the file then holds that program's entry and nothing else.
    Returns:
        The Layer, or None when the file is not there. A file that is not YAML or breaks the schema is an error that names it and the line.
    Calls:
        show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
        yamlish.load_file - Read a YAML file.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Layer - One file of the stack that was read: what it is called in messages, where it is, and what it holds.
        tidy - Make a block with no lines under it an empty block.
        schema.validate - Check a value read from a file against a whole schema.
        kinds.read_schema - Read one of the schemas in schemas/.
    """
    if not path.is_file():
        return None
    where = show_path(cfg, path)
    try:
        data = yamlish.load_file(str(path))
    except (OSError, yamlish.YamlError) as bad:
        raise JdubError(f"{where}: {bad}") from None
    if data is None:
        return Layer(label, path, {})          # a file with nothing but comments changes nothing
    if not isinstance(data, dict):
        raise JdubError(f"{where}: must hold a mapping of lines, as 'cluster:' or 'programs:' do")
    if program:
        data = {"schemaVersion": 1, "kind": "config", "programs": {program: data}}
    data = tidy(data)
    bad = schema.validate(data, kinds.read_schema(cfg, "config"))
    if bad:
        raise JdubError(f"{where}: " + "; ".join(bad))
    return Layer(label, path, data)


def names_check(cfg: Settings, layer: Layer, known: Mapping[str, Tuple[str, ...]]) -> List[str]:
    """Check the names a layer uses: programs, capabilities and settings must exist.

    Inputs:
        cfg: the settings.
        layer: the layer.
        known: the catalogue.
    Returns:
        The problems, each naming the file; a mistyped name has a suggestion.
    Calls:
        show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
        near - Suggest the closest of some names, for a message about a mistyped one.
    """
    where, found = show_path(cfg, layer.path), []
    caps = sorted({cap for provides in known.values() for cap in provides})
    for name in layer.data.get("programs") or {}:
        if name not in known:
            found.append(f"{where}: programs.{name} is not a program of the catalogue{near(name, known)}")
    for cap, program in (layer.data.get("capabilities") or {}).items():
        giving = sorted(name for name, provides in known.items() if cap in provides)
        if not giving:
            found.append(f"{where}: capabilities.{cap}: no program gives {cap!r}{near(cap, caps)}")
        elif program not in giving:
            found.append(f"{where}: capabilities.{cap}: {program} does not give {cap!r}; these do: {', '.join(giving)}")
    for key in layer.data.get("settings") or {}:
        if key in BEFORE:
            found.append(f"{where}: settings.{key} is read before any file of the configuration, so a file cannot change it; set it in vars/jdub.env or as an environment variable"
                         + ("; 'cluster: profile:' picks the profile" if key == "JDUB_PROFILE" else ""))
        elif key not in cfg.values:
            found.append(f"{where}: settings.{key} is not a line of vars/jdub.env{near(key, cfg.values)}")
    return found


def profile_names(cfg: Settings) -> Tuple[List[str], List[str]]:
    """List the profiles that have a file.

    Inputs:
        cfg: the settings.
    Returns:
        (the shipped ones, yours), each sorted.
    Calls:
        folders - Find the two folders of the configuration.
    """
    shipped, mine = folders(cfg)
    return ([p.stem for p in sorted((shipped / "defaults" / "profiles").glob("*.yaml"))], [p.stem for p in sorted((mine / "profiles").glob("*.yaml"))])


def pick(cfg: Settings, cluster: str, asked: str, aliases: Mapping[str, str]) -> Tuple[str, str]:
    """Decide which profile a cluster is.

    The order: the command line, an environment variable JDUB_PROFILE, the cluster's file, all.yaml, then the line of vars/jdub.env.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
        asked: the profile the command line named (empty when none).
        aliases: earlier names of profiles and the names they became.
    Returns:
        (the profile, how it was chosen). A profile that has no file is an error that lists the ones that do.
    Calls:
        folders - Find the two folders of the configuration.
        read - Read one file of the stack and check it against the schema.
        profile_names - List the profiles that have a file.
        near - Suggest the closest of some names, for a message about a mistyped one.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    _, mine = folders(cfg)
    found, why = "", ""
    if asked:
        found, why = asked, "the command line"
    elif "JDUB_PROFILE" in cfg.explicit:
        found, why = cfg.get("JDUB_PROFILE"), "the environment variable JDUB_PROFILE"
    else:
        for label, path in ((f"clusters/{cluster}/cluster.yaml", mine / "clusters" / cluster / "cluster.yaml"), ("all.yaml", mine / "all.yaml")):
            layer = read(cfg, label, path)
            if layer and (layer.data.get("cluster") or {}).get("profile"):
                found, why = layer.data["cluster"]["profile"], label
                break
    if not found:
        found, why = cfg.get("JDUB_PROFILE"), BY_DEFAULT
    found = aliases.get(found, found)
    ours, yours = profile_names(cfg)
    if found not in ours and found not in yours:
        guess = near(found, ours + yours)[2:]
        raise JdubError(f"there is no profile {found!r}. The profiles here are {', '.join(ours + [y for y in yours if y not in ours]) or 'none'}. "
                        f"{guess[:1].upper() + guess[1:] + ' ' if guess else ''}Development, staging, production and dsop arrive with milestone M7")
    return found, why


def stack(cfg: Settings, cluster: str, profile: str) -> Tuple[List[Layer], List[Tuple[str, str, bool]]]:
    """Read every file of the stack that is there.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
        profile: its profile.
    Returns:
        (the layers, lowest first; every file looked for, with whether it was there).
    Calls:
        folders - Find the two folders of the configuration.
        read - Read one file of the stack and check it against the schema.
        show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
    """
    shipped, mine = folders(cfg)
    wanted = [("shipped base", shipped / "defaults" / "base.yaml", ""), (f"shipped profile {profile}", shipped / "defaults" / "profiles" / f"{profile}.yaml", ""),
              ("all.yaml", mine / "all.yaml", ""), (f"profiles/{profile}.yaml", mine / "profiles" / f"{profile}.yaml", ""),
              (f"clusters/{cluster}/cluster.yaml", mine / "clusters" / cluster / "cluster.yaml", "")]
    apps = mine / "clusters" / cluster / "apps"
    wanted += [(f"clusters/{cluster}/apps/{p.name}", p, p.stem) for p in sorted(apps.glob("*.yaml"))] if apps.is_dir() else []
    layers, looked = [], []
    for label, path, program in wanted:
        layer = read(cfg, label, path, program)
        looked.append((label, show_path(cfg, path), layer is not None))
        layers += [layer] if layer else []
    return layers, looked


def put(target: Dict[str, Any], source: Mapping[str, Any], label: str, path: str, where: Dict[str, str]) -> None:
    """Merge one layer's settings into the result as Helm merges values.

    Mappings merge, anything else replaces, and null removes.

    Inputs:
        target: the result so far; it is changed.
        source: the layer's settings.
        label: the layer's name.
        path: where in the result this part is, for the record of where values came from.
        where: the record; it is changed.
    Returns:
        Nothing.
    Calls:
        put - Merge one layer's settings into the result as Helm merges values.
    """
    for key, value in source.items():
        here = f"{path}.{key}"
        for gone in [k for k in where if k == here or (not isinstance(value, dict) and k.startswith(here + "."))]:
            where.pop(gone)
        if value is None:
            target.pop(key, None)
        elif isinstance(value, dict):
            if not isinstance(target.get(key), dict):
                target[key] = {}
            put(target[key], value, label, here, where)
        else:
            target[key] = list(value) if isinstance(value, list) else value
            where[here] = label


def text_of(kind: str, value: Any) -> str:
    """Write a value the way a line of vars/jdub.env holds it.

    Inputs:
        kind: int, words, bool or text.
        value: the value.
    Returns:
        The text: words are joined by spaces and a boolean is 1 or 0.
    Calls:
        None.
    """
    if kind == "words":
        return " ".join(str(v) for v in value)
    return ("1" if value else "0") if kind == "bool" else str(value)


def value_of(kind: str, text: str) -> Any:
    """Read a line of vars/jdub.env as the value a layer would hold.

    Inputs:
        kind: int, words, bool or text.
        text: the line's text.
    Returns:
        The value; a number that is not one is an error.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if kind == "words":
        return text.split()
    if kind == "bool":
        return text.strip().lower() in ("1", "true", "yes", "on")
    if kind == "int":
        try:
            return int(text)
        except ValueError:
            raise JdubError(f"a whole number was expected, and the line holds {text!r}") from None
    return text


def build(cfg: Settings, cluster: str, profile: str, why: str, layers: List[Layer], looked: List[Tuple[str, str, bool]], known: Mapping[str, Tuple[str, ...]]) -> Config:
    """Merge the layers into one configuration.

    A layer's capabilities act just below that layer's own programs: 'object-store: garage' turns garage on and the other programs that
    give an object store off, and the same layer may still switch any of them with a line of its own.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
        profile: its profile.
        why: how the profile was chosen.
        layers: the layers, lowest first.
        looked: every file looked for.
        known: the catalogue.
    Returns:
        The Config, with the line of vars/jdub.env as the bottom of every line it holds and an environment variable above every layer.
    Calls:
        put - Merge one layer's settings into the result as Helm merges values.
        MAPPED.items
        value_of - Read a line of vars/jdub.env as the value a layer would hold.
        text_of - Write a value the way a line of vars/jdub.env holds it.
        Program - One program as the layers leave it: on or off, its settings merged, and the settings of each layer (what Helm is given, in order).
        Config - The merged configuration of one cluster, and where every value of it came from.
    """
    blocks: Dict[str, Dict[str, Any]] = {"cluster": {}, "network": {}, "settings": {}}
    caps: Dict[str, str] = {}
    state: Dict[str, bool] = {}
    own: Dict[str, Dict[str, Any]] = {}
    each: Dict[str, List[Dict[str, Any]]] = {}
    where: Dict[str, str] = {}
    named: set = set()
    for layer in layers:
        data = layer.data
        for block, target in blocks.items():
            for key, value in (data.get(block) or {}).items():
                target[key] = value
                where[f"{block}.{key}"] = layer.label
        for cap, chosen in sorted((data.get("capabilities") or {}).items()):
            caps[cap] = chosen
            where[f"capabilities.{cap}"] = layer.label
            for name, provides in known.items():
                if cap in provides:
                    state[name] = name == chosen
                    where[f"programs.{name}.enabled"] = f"{layer.label} (capabilities.{cap})"
        for name, entry in (data.get("programs") or {}).items():
            named.add(name)
            if "enabled" in entry:
                state[name] = bool(entry["enabled"])
                where[f"programs.{name}.enabled"] = layer.label
            if entry.get("settings"):
                put(own.setdefault(name, {}), entry["settings"], layer.label, f"programs.{name}.settings", where)
                each.setdefault(name, []).append(entry["settings"])
    mapped: Dict[str, str] = {}
    for key, (env, kind) in MAPPED.items():
        block, field = key.split(".")
        if env in cfg.explicit:
            blocks[block][field], where[key] = value_of(kind, cfg.get(env)), f"the environment variable {env}"
        elif field in blocks[block]:
            mapped[env] = text_of(kind, blocks[block][field])
        else:
            blocks[block][field], where[key] = value_of(kind, cfg.get(env)), f"vars/jdub.env ({env})"
    for key in blocks["settings"]:
        if key in cfg.explicit:
            blocks["settings"][key], where[f"settings.{key}"] = cfg.get(key), f"the environment variable {key}"
    settings = {key: text_of("bool" if isinstance(value, bool) else "text", value) for key, value in blocks["settings"].items()}
    blocks["cluster"]["profile"], where["cluster.profile"] = profile, why
    programs = {name: Program(name, state.get(name, False), own.get(name, {}), tuple(each.get(name, []))) for name in sorted(set(state) | named)}
    return Config(cluster, profile, why, blocks["cluster"], blocks["network"], caps, programs, settings, where, tuple(looked), {**mapped, **settings})


def resolve(cfg: Settings, cluster: str, asked: str = "", aliases: Optional[Mapping[str, str]] = None) -> Config:
    """Read the configuration of a cluster: the profile, the files of the stack, and the merge of them.

    Inputs:
        cfg: the settings.
        cluster: the cluster's name.
        asked: the profile the command line named (empty when none).
        aliases: earlier names of profiles and the names they became.
    Returns:
        The Config. A file that does not hold together, or a name that the catalogue and vars/jdub.env do not know, is an error that names the file.
    Calls:
        catalogue - Read the names of the programs of the catalogue and what each one provides.
        pick - Decide which profile a cluster is.
        stack - Read every file of the stack that is there.
        names_check - Check the names a layer uses: programs, capabilities and settings must exist.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        build - Merge the layers into one configuration.
    """
    known = catalogue(cfg)
    profile, why = pick(cfg, cluster, asked, aliases or {})
    layers, looked = stack(cfg, cluster, profile)
    found = [line for layer in layers for line in names_check(cfg, layer, known)]
    if found:
        raise JdubError("; ".join(found))
    return build(cfg, cluster, profile, why, layers, looked, known)


def check_all(cfg: Settings) -> List[str]:
    """Check every file of the configuration folder, whichever cluster or profile it is for.

    Inputs:
        cfg: the settings.
    Returns:
        The problems, each naming the file: a file that breaks the schema, or names a program, a capability or a setting that does not exist.
    Calls:
        folders - Find the two folders of the configuration.
        catalogue - Read the names of the programs of the catalogue and what each one provides.
        read - Read one file of the stack and check it against the schema.
        names_check - Check the names a layer uses: programs, capabilities and settings must exist.
    """
    _, mine = folders(cfg)
    known = catalogue(cfg)
    files = [("all.yaml", mine / "all.yaml", "")] + [(f"profiles/{p.name}", p, "") for p in sorted((mine / "profiles").glob("*.yaml"))]
    for folder in sorted((mine / "clusters").glob("*")) if (mine / "clusters").is_dir() else []:
        files.append((f"clusters/{folder.name}/cluster.yaml", folder / "cluster.yaml", ""))
        files += [(f"clusters/{folder.name}/apps/{p.name}", p, p.stem) for p in sorted((folder / "apps").glob("*.yaml"))]
    found: List[str] = []
    for label, path, program in files:
        try:
            layer = read(cfg, label, path, program)
        except JdubError as bad:
            found.append(str(bad))
            continue
        found += names_check(cfg, layer, known) if layer else []
    return found
