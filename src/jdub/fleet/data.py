"""The rules and the catalogue: what `jdub fleet check` knows besides the two files it checks.

iac/shipped/catalogue/rules.yaml holds the kinds of cluster, the limits, the substrates and the words; iac/shipped/catalogue/catalogue.yaml holds the programs, one line each.
Both are read once, checked against themselves, and kept as plain values. A mistake in them is a mistake in JDUB, so it stops the run.
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Pattern, Tuple

from jdub import JdubError, lint, yamlish
from jdub.kinds import read_schema
from jdub.settings import Settings

STATES = ("enabled", "paused", "disabled")
MODULE_KEYS = {"scope", "default", "provides", "requires", "uses", "provides-when", "settings", "derived", "offline"}
RULE_TYPES = {"kinds": list, "manager": str, "environments": list, "limits": dict, "substrates": dict, "encryption": dict, "remote": dict, "distributions": dict,
              "reserved-names": list, "walls": list, "cloud-words": list, "cloud-phrases": list, "quantum": dict}
LIMITS = ("file-lines", "node-days", "key-days", "name-servers")
FOLDER = "iac/shipped/catalogue"      # where the two data files are, from the JDUB folder


@dataclass(frozen=True)
class Module:
    """One program of the catalogue: where it is made to run, what it provides and needs, and the settings a fleet may give it."""

    name: str
    scope: FrozenSet[str]
    default: str
    provides: FrozenSet[str]
    requires: Tuple[str, ...]
    uses: Tuple[str, ...]
    when: Dict[str, Tuple[str, Tuple[str, ...]]]    # capability -> (setting, the values of it that make the capability exist)
    schema: Dict[str, Any]                          # the schema of its settings
    derived: bool
    offline: Any                                    # True, or "untried"


@dataclass(frozen=True)
class Rules:
    """Everything the checks know that is not in the two files they check: the programs, the kinds of cluster, the limits, the words and the schemas."""

    modules: Dict[str, Module]
    shapes: Dict[str, Any]
    kinds: Tuple[str, ...]
    manager: str
    environments: Tuple[str, ...]
    limits: Dict[str, int]
    substrates: Dict[str, bool]
    encryption: Dict[str, str]
    remote: Dict[str, str]
    distributions: Dict[str, Dict[str, Any]]
    reserved: FrozenSet[str]
    quantum: Dict[str, Dict[str, str]]
    walls: FrozenSet[str]
    cloud_words: FrozenSet[str]
    cloud_phrase: Pattern[str]
    schemas: Dict[str, Any]


def read_data(cfg: Settings, name: str) -> Dict[str, Any]:
    """Read one of the two data files of the catalogue folder.

    Inputs:
        cfg: the settings.
        name: rules or catalogue.
    Returns:
        The mapping the file holds. A file that is missing, is not YAML or is not a mapping with schemaVersion 1 is an error that names it.
    Calls:
        yamlish.load_file
        JdubError
    """
    try:
        data = yamlish.load_file(str(cfg.root / FOLDER / f"{name}.yaml"))
    except (OSError, yamlish.YamlError) as bad:
        raise JdubError(f"{FOLDER}/{name}.yaml cannot be read: {bad}") from None
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        raise JdubError(f"{FOLDER}/{name}.yaml must be a mapping with the line 'schemaVersion: 1'")
    return data


def words(value: Any, where: str) -> Tuple[str, ...]:
    """Check that a value is a list of words and give it as a tuple.

    Inputs:
        value: what the file holds.
        where: the place, for the message.
    Returns:
        The words.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise JdubError(f"{where} must be a list of words")
    return tuple(value)


def piece(value: Any, shapes: Dict[str, Any], where: str) -> Any:
    """Turn the name of a shape into a reference to it, and leave any other piece of schema as it is.

    Inputs:
        value: a setting's piece of schema, or the name of a shape.
        shapes: the named pieces.
        where: the place, for the message.
    Returns:
        A piece of schema.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if isinstance(value, str):
        if value not in shapes:
            raise JdubError(f"{where}: {value!r} is not one of the shapes ({', '.join(shapes)})")
        return {"$ref": f"#/definitions/{value}"}
    if not isinstance(value, dict):
        raise JdubError(f"{where} must be a piece of schema or the name of a shape")
    return value


def make_when(entry: Dict[str, Any], settings: Dict[str, Any], where: str) -> Dict[str, Tuple[str, Tuple[str, ...]]]:
    """Read what a program provides only while a setting has certain values.

    Inputs:
        entry: the program's line of the catalogue.
        settings: the settings it has.
        where: the place, for the message.
    Returns:
        Capability to (the setting, the values that make it exist).
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        words - Check that a value is a list of words and give it as a tuple.
    """
    found = {}
    for cap, rule in (entry.get("provides-when") or {}).items():
        if not isinstance(rule, dict) or set(rule) != {"setting", "in"} or rule["setting"] not in settings:
            raise JdubError(f"{where}: provides-when.{cap} needs 'setting' (one of its settings) and 'in' (a list of values)")
        if cap not in entry.get("provides", []):
            raise JdubError(f"{where}: provides-when.{cap}: the program does not provide {cap}")
        found[cap] = (rule["setting"], words(rule["in"], f"{where}: provides-when.{cap}.in"))
    return found


def make_module(name: str, entry: Any, shapes: Dict[str, Any], kinds: Tuple[str, ...], environments: Tuple[str, ...]) -> Module:
    """Check one line of the catalogue and make the program of it.

    Inputs:
        name: the program.
        entry: its line.
        shapes: the named pieces of schema.
        kinds: the kinds of cluster there are.
        environments: the kinds that are environments.
    Returns:
        The Module.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        words - Check that a value is a list of words and give it as a tuple.
        piece - Turn the name of a shape into a reference to it, and leave any other piece of schema as it is.
        Module - One program of the catalogue: where it is made to run, what it provides and needs, and the settings a fleet may give it.
        make_when - Read what a program provides only while a setting has certain values.
    """
    where = f"iac/shipped/catalogue/catalogue.yaml: {name}"
    if not isinstance(entry, dict) or set(entry) - MODULE_KEYS:
        raise JdubError(f"{where}: a line of the catalogue is a mapping with only these keys: {', '.join(sorted(MODULE_KEYS))}")
    scope = entry.get("scope", list(kinds))
    scope = environments if scope == "environments" else words(scope, f"{where}: scope")
    if set(scope) - set(kinds):
        raise JdubError(f"{where}: scope names {', '.join(sorted(set(scope) - set(kinds)))}, which is no kind of cluster")
    if entry.get("default", "enabled") not in ("enabled", "disabled") or entry.get("offline", True) not in (True, "untried"):
        raise JdubError(f"{where}: default is enabled or disabled, and offline is untried or nothing")
    settings = {key: piece(value, shapes, f"{where}: settings.{key}") for key, value in (entry.get("settings") or {}).items()}
    schema = {"type": "object", "additionalProperties": False, "properties": settings, "definitions": shapes}
    return Module(name=name, scope=frozenset(scope), default=entry.get("default", "enabled"), provides=frozenset(words(entry.get("provides", []), where)),
                  requires=words(entry.get("requires", []), where), uses=words(entry.get("uses", []), where), when=make_when(entry, settings, where),
                  schema=schema, derived=bool(entry.get("derived", False)), offline=entry.get("offline", True))


def integrity(modules: Dict[str, Module], remote: Dict[str, str]) -> List[str]:
    """List the needs of the catalogue that no program meets.

    Inputs:
        modules: the programs.
        remote: the capabilities the manager cluster gives the others.
    Returns:
        One message for each capability that a program needs or uses, or that the manager gives, and that no program provides.
    Calls:
        None.
    """
    provided = {cap for module in modules.values() for cap in module.provides}
    found = [f"iac/shipped/catalogue/catalogue.yaml: {m.name} needs {cap!r}, which no program provides" for m in modules.values() for cap in m.requires + m.uses if cap not in provided]
    return found + [f"iac/shipped/catalogue/rules.yaml: remote.{cap}: no program provides it" for cap in remote if cap not in provided]


def is_range(value: Any) -> bool:
    """Say whether a value is text that names an address range.

    Inputs:
        value: what the file holds.
    Returns:
        True when it is.
    Calls:
        ipaddress.ip_network
    """
    try:
        ipaddress.ip_network(value)
    except (ValueError, TypeError):
        return False
    return True


def check_rules(rules: Dict[str, Any]) -> None:
    """Check the shape of iac/shipped/catalogue/rules.yaml.

    Inputs:
        rules: what the file holds.
    Returns:
        Nothing. A key that is missing or of the wrong kind is an error.
    Calls:
        RULE_TYPES.items
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        is_range - Say whether a value is text that names an address range.
    """
    for key, kind in RULE_TYPES.items():
        if not isinstance(rules.get(key), kind):
            raise JdubError(f"iac/shipped/catalogue/rules.yaml: {key} is missing or is not a {kind.__name__}")
    for key in LIMITS:
        if not isinstance(rules["limits"].get(key), int) or isinstance(rules["limits"][key], bool):
            raise JdubError(f"iac/shipped/catalogue/rules.yaml: limits.{key} must be a whole number")
    for name, entry in rules["substrates"].items():
        if not isinstance(entry, dict) or not isinstance(entry.get("announce"), bool):
            raise JdubError(f"iac/shipped/catalogue/rules.yaml: substrates.{name} needs 'announce: true' or 'announce: false'")
    for name, entry in rules["distributions"].items():
        if not isinstance(entry, dict) or set(entry) != {"pods", "services"} or not all(is_range(entry[key]) for key in entry):
            raise JdubError(f"iac/shipped/catalogue/rules.yaml: distributions.{name} needs 'pods' and 'services', each an address range")
    if rules["manager"] not in rules["kinds"] or set(rules["environments"]) - set(rules["kinds"]):
        raise JdubError("iac/shipped/catalogue/rules.yaml: manager and environments must be among the kinds")
    quantum = rules["quantum"]
    if set(quantum) != {"hybrid", "classical", "needs"} or set(quantum["hybrid"]) != set(quantum["classical"]) or not quantum["needs"]:
        raise JdubError("iac/shipped/catalogue/rules.yaml: quantum needs hybrid, classical and needs, and hybrid and classical must give the same words")
    if not all(isinstance(word, str) and word for part in quantum.values() if isinstance(part, dict) for word in part.values()) or not all(isinstance(part, dict) for part in quantum.values()):
        raise JdubError("iac/shipped/catalogue/rules.yaml: every word under quantum must be text")


def load(cfg: Settings) -> Rules:
    """Read the rules, the catalogue and the two schemas, and check them against themselves.

    A mistake in them is a mistake in JDUB, so it stops the run with a message that names the line.

    Inputs:
        cfg: the settings.
    Returns:
        The Rules.
    Calls:
        read_data - Read one of the two data files of the catalogue folder.
        check_rules - Check the shape of iac/shipped/catalogue/rules.yaml.
        words - Check that a value is a list of words and give it as a tuple.
        make_module - Check one line of the catalogue and make the program of it.
        integrity - List the needs of the catalogue that no program meets.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        lint.config - Read the settings of the checks.
        re.escape
        Rules - Everything the checks know that is not in the two files they check: the programs, the kinds of cluster, the limits, the words and the schemas.
        re.compile - compiles a regular expression
        read_schema
    """
    rules, catalogue = read_data(cfg, "rules"), read_data(cfg, "catalogue")
    check_rules(rules)
    kinds, environments = words(rules["kinds"], "iac/shipped/catalogue/rules.yaml: kinds"), words(rules["environments"], "iac/shipped/catalogue/rules.yaml: environments")
    shapes = catalogue.get("shapes") or {}
    modules = {name: make_module(name, entry, shapes, kinds, environments) for name, entry in (catalogue.get("modules") or {}).items()}
    found = integrity(modules, rules["remote"])
    if found:
        raise JdubError("the catalogue does not hold together: " + "; ".join(found))
    provider = set(lint.config(cfg)["LINT_PROVIDER_WORDS"].split())
    phrases = [re.escape(phrase).replace("\\ ", "[\\s_-]*") for phrase in words(rules["cloud-phrases"], "iac/shipped/catalogue/rules.yaml: cloud-phrases")]
    return Rules(modules=modules, shapes=shapes, kinds=kinds, manager=rules["manager"], environments=environments, limits=dict(rules["limits"]),
                 substrates={name: entry["announce"] for name, entry in rules["substrates"].items()}, encryption=dict(rules["encryption"]),
                 remote=dict(rules["remote"]), distributions=dict(rules["distributions"]), reserved=frozenset(words(rules["reserved-names"], "iac/shipped/catalogue/rules.yaml: reserved-names")) | {f"ns{n}" for n in range(1, rules["limits"]["name-servers"] + 1)},
                 quantum={name: dict(part) for name, part in rules["quantum"].items()}, walls=frozenset(words(rules["walls"], "iac/shipped/catalogue/rules.yaml: walls")),
                 cloud_words=frozenset(words(rules["cloud-words"], "iac/shipped/catalogue/rules.yaml: cloud-words")) | provider, cloud_phrase=re.compile("|".join(phrases), re.I),
                 schemas={kind: read_schema(cfg, kind) for kind in ("fleet", "segments")})
