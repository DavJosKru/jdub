"""jdub config: show the configuration of a cluster and the file each value comes from, make a file to change it, and check the files."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from jdub import JdubError, config
from jdub.profile import ALIASES, HOME_NAME
from jdub.settings import Settings


def leaves(value: Dict[str, Any], prefix: str) -> List[Tuple[str, Any]]:
    """List the lines of a nested mapping, one for each value that is not itself a mapping.

    Inputs:
        value: the mapping.
        prefix: what the first part of each path begins with.
    Returns:
        (path, value) in the order of the keys, such as ("programs.istio.settings.mesh", "ambient").
    Calls:
        leaves - List the lines of a nested mapping, one for each value that is not itself a mapping.
    """
    found: List[Tuple[str, Any]] = []
    for key in sorted(value):
        found += leaves(value[key], f"{prefix}.{key}") if isinstance(value[key], dict) and value[key] else [(f"{prefix}.{key}", value[key])]
    return found


def plain(value: Any) -> str:
    """Write a value the way a person writes it in a YAML file, on one line.

    Inputs:
        value: a string, number, boolean, list or empty mapping.
    Returns:
        The text: true or false, [a, b] for a list, "" for an empty text.
    Calls:
        plain - Write a value the way a person writes it in a YAML file, on one line.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(plain(v) for v in value) + "]"
    return '""' if value == "" else ("{}" if value == {} else str(value))


def rows(conf: config.Config) -> List[Tuple[str, str, str]]:
    """List every value of a configuration with the file it comes from.

    Inputs:
        conf: the configuration.
    Returns:
        (path, value, file label): the cluster, the network, the capabilities, the settings, then each program's switch and settings.
    Calls:
        leaves - List the lines of a nested mapping, one for each value that is not itself a mapping.
        plain - Write a value the way a person writes it in a YAML file, on one line.
    """
    found: List[Tuple[str, Any]] = []
    for block, values in (("cluster", conf.cluster), ("network", conf.network), ("capabilities", conf.capabilities), ("settings", conf.settings)):
        found += [(f"{block}.{key}", value) for key, value in sorted(values.items())]
    for name, program in conf.programs.items():
        found += [(f"programs.{name}.enabled", program.enabled)] + leaves(program.settings, f"programs.{name}.settings")
    return [(path, plain(value), conf.where.get(path, "")) for path, value in found]


def render(cfg: Settings, conf: config.Config, known: Dict[str, Tuple[str, ...]]) -> str:
    """Write a configuration as text for a person.

    Inputs:
        cfg: the settings.
        conf: the configuration.
        known: the programs of the catalogue.
    Returns:
        The text, without a final newline: the profile and how it was chosen, every file of the stack and whether it is there, every value with its
        file, and the programs of the catalogue that no file mentions.
    Calls:
        config.folders - Find the two folders of the configuration.
        config.show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
        rows - List every value of a configuration with the file it comes from.
    """
    _, mine = config.folders(cfg)
    lines = [f"the configuration of the cluster {conf.name}: profile {conf.profile} (chosen by {conf.why})", f"your files are in {config.show_path(cfg, mine)}", "",
             "files, lowest first (a later one wins; an environment variable and a flag win over them all):"]
    lines += [f"  {'found' if there else 'not there':<10}{path}" for _, path, there in conf.looked]
    table = rows(conf)
    wide = [max(len(row[i]) for row in table) for i in (0, 1)] if table else [0, 0]
    lines += ["", "values:"] + [f"  {path:<{wide[0]}}  {value:<{wide[1]}}  {label}".rstrip() for path, value, label in table]
    later = [name for name in conf.programs if conf.on(name) and name not in config.DEPLOYED]
    if later:
        lines += ["", "switched on, but nothing installs these yet (the apps arrive with milestones M2 to M5): " + ", ".join(later)]
    other = [name for name in known if name not in conf.programs]
    return "\n".join(lines + ["", "programs no file mentions (a line 'programs: NAME: {enabled: true}' switches one on): " + ", ".join(other)])


def to_json(conf: config.Config) -> str:
    """Write a configuration as JSON for a program.

    Inputs:
        conf: the configuration.
    Returns:
        The text, indented.
    Calls:
        json.dumps - writes JSON text
    """
    return json.dumps({
        "name": conf.name, "profile": conf.profile, "chosenBy": conf.why, "cluster": conf.cluster, "network": conf.network, "capabilities": conf.capabilities,
        "programs": {n: {"enabled": p.enabled, "settings": p.settings, "layers": list(p.layers)} for n, p in conf.programs.items()}, "settings": conf.settings,
        "files": [{"label": label, "path": path, "found": there} for label, path, there in conf.looked], "where": conf.where}, indent=2)


def template(name: str, profile: str) -> str:
    """Write the file of a cluster's own configuration, with every line a person may want commented out.

    Inputs:
        name: the cluster's name.
        profile: the profile to write down (empty leaves the line commented out).
    Returns:
        The text.
    Calls:
        None.
    """
    asked = f"  profile: {profile}" if profile else "  # profile: local-dev                # standard or local-dev, or the name of a file in profiles/"
    return f"""# The configuration of the cluster {name}. Every line is optional: a line here changes that one thing for this cluster and nothing else.
# 'jdub config show {name}' lists every value and the file it comes from; docs/CONFIG.md says what each line does.
schemaVersion: 1
kind: config
cluster:
{asked}
  # nodes: 3                            # 1, 3 or 5
  # domain: jdub.localhost
  # apiPort: 6443                       # the port of the first node's API on this computer
  # disable: [traefik, servicelb, metrics-server]    # the parts of k3s that stay off
network:
  # isolated: true                      # a network with no way out
programs:                               # turn a program on or off, and give it settings
  # ops-garage: {{enabled: false}}
  # istio: {{enabled: true, settings: {{mesh: ambient}}}}
capabilities:                           # which program does a job
  # object-store: garage
settings:                               # a line of vars/jdub.env for this cluster only
  # JDUB_UP_WAIT: 600
"""


def init(cfg: Settings, name: str, profile: str) -> Path:
    """Write the file of a cluster's own configuration if there is none.

    Inputs:
        cfg: the settings.
        name: the cluster's name.
        profile: the profile to write down (empty leaves the line commented out).
    Returns:
        The file's path. A file that is already there is an error: it is yours, and nothing here writes over it.
    Calls:
        config.folders - Find the two folders of the configuration.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        config.show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
        template - Write the file of a cluster's own configuration, with every line a person may want commented out.
    """
    _, mine = config.folders(cfg)
    path = mine / "clusters" / name / "cluster.yaml"
    if path.exists():
        raise JdubError(f"{config.show_path(cfg, path)} is already there: change it with an editor ('jdub config show {name}' says what it changes)")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(template(name, profile), encoding="utf-8", newline="\n")
    return path


def run(cfg: Settings, action: str, name: str, profile: str, as_json: bool, say: Callable[[str], None]) -> int:
    """Do one of the four things: show, init, check or path.

    Inputs:
        cfg: the settings.
        action: show, init, check or path.
        name: the cluster's name (empty: the one a profile makes when no name is given).
        profile: the profile the command line named (empty when none).
        as_json: True writes show as JSON.
        say: shows a line.
    Returns:
        0, or 1 for 'check' when a file has a problem.
    Calls:
        config.folders - Find the two folders of the configuration.
        init - Write the file of a cluster's own configuration if there is none.
        ALIASES.get
        config.show_path - Write a path the way messages show it: from the JDUB folder when it is inside it.
        config.check_all - Check every file of the configuration folder, whichever cluster or profile it is for.
        config.resolve - Read the configuration of a cluster: the profile, the files of the stack, and the merge of them.
        to_json - Write a configuration as JSON for a program.
        render - Write a configuration as text for a person.
        config.catalogue - Read the names of the programs of the catalogue and what each one provides.
    """
    cluster = name or HOME_NAME
    if action == "path":
        say(str(config.folders(cfg)[1]))
    elif action == "init":
        path = init(cfg, cluster, ALIASES.get(profile, profile))
        say(f"wrote {config.show_path(cfg, path)}: every line in it is a comment, so nothing changes until you remove a # ('jdub config show {cluster}' lists the values)")
    elif action == "check":
        found = config.check_all(cfg)
        say("\n".join(found) if found else "every file of the configuration holds together")
        return 1 if found else 0
    else:
        conf = config.resolve(cfg, cluster, profile, ALIASES)
        say(to_json(conf) if as_json else render(cfg, conf, config.catalogue(cfg)))
    return 0
