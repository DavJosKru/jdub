"""The hardening rules for the image: who it runs as, which files it holds, what it says about itself."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple

from jdub.ci.globs import Matcher
from jdub.ci.layers import Image
from jdub.ci.report import Finding, severity_of

TOOL = "image-hardening"
NOTHING = "every rule of image-hardening is off (the IMAGE_HARDENING_ settings of vars/ci.env)"
SETTING = {"root": "IMAGE_HARDENING_RUN_AS_ROOT", "setid": "IMAGE_HARDENING_SETID_FILES", "writable": "IMAGE_HARDENING_WORLD_WRITABLE", "secrets": "IMAGE_HARDENING_SECRETS",
           "base": "IMAGE_HARDENING_BASE_PINNED", "labels": "IMAGE_HARDENING_LABELS", "health": "IMAGE_HARDENING_HEALTHCHECK", "ports": "IMAGE_HARDENING_PRIVILEGED_PORTS"}
BASE_NAME, BASE_DIGEST = "org.opencontainers.image.base.name", "org.opencontainers.image.base.digest"
BASE_HASH = re.compile(r"sha256:[0-9a-f]{64}")
POINTER = {"FILE", "PATH", "DIR", "URL", "URI", "ID", "NAME"}       # a variable that ends in one of these points to a secret: it is not one
REFERENCE = ("$", "{{", "<", "/")                                   # a value that starts like this is a reference to a secret, not the secret
ASSIGN = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|'[^']*'|[^\s\"']+)")
URL_LOGIN = re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:(?!\$)[^/\s@]+@", re.IGNORECASE)


@dataclass(frozen=True)
class Rules:
    """The hardening rules: how severe each is (a rule that is off is missing) and the lists they use."""

    severity: Mapping[str, str] = field(default_factory=dict)
    setid_allow: Tuple[str, ...] = ()
    writable_allow: Tuple[str, ...] = ()
    skip: Tuple[str, ...] = ()
    secret_words: Tuple[str, ...] = ()
    secret_allow: Tuple[str, ...] = ()
    labels: Tuple[str, ...] = ()

    @property
    def on(self) -> bool:
        """Say whether any rule is on.

        Inputs:
            None.
        Returns:
            True when at least one rule has a severity.
        Calls:
            None.
        """
        return bool(self.severity)


def from_settings(settings: Mapping[str, str]) -> Rules:
    """Make the rules from the settings.

    Inputs:
        settings: the IMAGE_HARDENING_ settings of vars/ci.env.
    Returns:
        The rules. A severity that does not exist is an error (ValueError); off, or no line, switches a rule off.
    Calls:
        SETTING.items
        severity_of
        Rules - The hardening rules: how severe each is (a rule that is off is missing) and the lists they use.
    """
    severity: Dict[str, str] = {}
    for key, name in SETTING.items():
        value = severity_of(settings, name)
        if value is not None:
            severity[key] = value

    def listed(name: str) -> Tuple[str, ...]:
        """Read a setting that is a list of words."""
        return tuple(settings.get("IMAGE_HARDENING_" + name, "").split())

    return Rules(severity, listed("SETID_ALLOW"), listed("WORLD_WRITABLE_ALLOW"), listed("SKIP"), listed("SECRET_WORDS"), listed("SECRET_ALLOW"), listed("LABEL_NAMES"))


def tokens(text: str) -> List[str]:
    """Split a name into its words in upper case.

    Inputs:
        text: a name such as GITHUB_TOKEN or api-key.
    Returns:
        The words: GITHUB and TOKEN, or API and KEY.
    Calls:
        re.split - splits text on a pattern
    """
    return [part for part in re.split(r"[^A-Z0-9]+", text.upper()) if part]


def has_word(name: str, words: Iterable[str]) -> bool:
    """Say whether a name holds one of the words as whole words.

    Inputs:
        name: the name of a variable.
        words: the words, each of one or more parts joined by _ (API_KEY).
    Returns:
        True when the parts of a word stand next to each other in the name: TOKEN is in GITHUB_TOKEN and is not in TOKENIZERS_PARALLELISM.
    Calls:
        tokens - Split a name into its words in upper case.
    """
    have = tokens(name)
    for word in words:
        want = tokens(word)
        if want and any(have[at:at + len(want)] == want for at in range(len(have) - len(want) + 1)):
            return True
    return False


def is_secret(name: str, value: str, rules: Rules) -> bool:
    """Say whether a variable holds a secret.

    Inputs:
        name: the variable's name.
        value: what it is set to.
        rules: the rules (the words that make a name a secret's, and the names that are allowed).
    Returns:
        True when the name holds a secret word, is not a pointer to one (ending in FILE, PATH and so on), is not allowed, and the value is not empty and
        not a reference to something else ($NAME, {{ x }}, <x>, a path).
    Calls:
        tokens - Split a name into its words in upper case.
        has_word - Say whether a name holds one of the words as whole words.
    """
    parts, text = tokens(name), value.strip().strip("\"'").strip()
    return bool(parts) and bool(text) and name not in rules.secret_allow and parts[-1] not in POINTER and has_word(name, rules.secret_words) \
        and not text.startswith(REFERENCE)


def section(config: Mapping[str, Any]) -> Mapping[str, Any]:
    """Give the part of an image configuration that holds the user, the environment and the labels.

    Inputs:
        config: the configuration as the image's own JSON file holds it.
    Returns:
        Its config part; empty when the file has none.
    Calls:
        None.
    """
    inner = config.get("config")
    return inner if isinstance(inner, dict) else {}


def uid_of(passwd: str, name: str) -> Optional[int]:
    """Look a user up in the text of /etc/passwd.

    Inputs:
        passwd: the text of the file in the image.
        name: the user's name.
    Returns:
        The user's number, or None when the file has no such user.
    Calls:
        None.
    """
    for line in passwd.splitlines():
        fields = line.split(":")
        if len(fields) > 2 and fields[0] == name and fields[2].isdigit():
            return int(fields[2])
    return None


def find_user(image: Image, inner: Mapping[str, Any], severity: str) -> List[Finding]:
    """Find out whether the image runs as root.

    Inputs:
        image: the image (for /etc/passwd).
        inner: the config part of the image configuration.
        severity: how severe a finding is.
    Returns:
        One finding when USER is missing, is root or 0, or is a name that /etc/passwd gives the number 0; otherwise nothing.
    Calls:
        uid_of - Look a user up in the text of /etc/passwd.
        Finding
    """
    user = str(inner.get("User") or "").strip()
    who = user.partition(":")[0].strip()
    if not who:
        why = "has no USER, so it runs as root"
    elif who.isdigit():
        if int(who) != 0:
            return []
        why = f"runs as the user {user}, which is root"
    elif who == "root" or uid_of(image.passwd, who) == 0:
        why = f"runs as the user {user}, which is root"
    else:
        return []
    return [Finding("image-run-as-root", severity, "config/User", why)]


def find_files(image: Image, rules: Rules) -> List[Finding]:
    """Find the files with a setuid or setgid bit and the files everyone may write to.

    Inputs:
        image: the image.
        rules: the rules.
    Returns:
        A finding for each regular file with the setuid or setgid bit, and for each file or folder with the world-write bit (a folder with the sticky
        bit is left out), unless the rule is off or the path is allowed or skipped.
    Calls:
        Matcher - A list of patterns, compiled once, that says which of them a path matches.
        Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
    """
    setid, writable, skip, out = Matcher(rules.setid_allow), Matcher(rules.writable_allow), Matcher(rules.skip), []
    for path in sorted(image.items):
        item = image.items[path]
        if skip.first(path, item.kind == "dir"):
            continue
        if "setid" in rules.severity and item.kind == "file" and item.mode & 0o6000 and not setid.first(path):
            bits = " and ".join(name for bit, name in ((0o4000, "setuid"), (0o2000, "setgid")) if item.mode & bit)
            out.append(Finding("image-setid-file", rules.severity["setid"], path, f"has the {bits} bit (mode {item.mode:04o})"))
        if "writable" in rules.severity and item.kind in ("file", "dir") and item.mode & 0o002 and not (item.kind == "dir" and item.mode & 0o1000) and not writable.first(path):
            out.append(Finding("image-world-writable", rules.severity["writable"], path, f"can be written by everyone (mode {item.mode:04o})"))
    return out


def find_secrets(config: Mapping[str, Any], inner: Mapping[str, Any], rules: Rules) -> List[Finding]:
    """Find secrets in the environment of the image and in the commands that built it.

    Inputs:
        config: the whole configuration (its history lists the build steps).
        inner: its config part (the environment).
        rules: the rules.
    Returns:
        A finding for each variable that has a secret's name and a value, for each such assignment in a build step that the environment does not show
        (an ARG, say), and for each build step that holds a URL with a user name and a password. A value is never in a finding.
    Calls:
        is_secret - Say whether a variable holds a secret.
        Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
        ASSIGN.findall
        URL_LOGIN.search
    """
    severity = rules.severity["secrets"]
    out: List[Finding] = []
    seen: Set[str] = set()
    for entry in inner.get("Env") or []:
        name, sep, value = str(entry).partition("=")
        if sep and is_secret(name, value, rules):
            seen.add(name)
            out.append(Finding("image-secret-env", severity, f"env/{name}", f"the environment variable {name} looks like a secret and has a value"))
    for at, step in enumerate(config.get("history") or [], start=1):
        text = str(step.get("created_by") or "") if isinstance(step, dict) else ""
        for name in sorted({n for n, value in ASSIGN.findall(text) if n not in seen and is_secret(n, value, rules)}):
            out.append(Finding("image-secret-history", severity, f"history/{at}", f"build step {at} sets {name}, which looks like a secret, to a value"))
        if URL_LOGIN.search(text):
            out.append(Finding("image-secret-history", severity, f"history/{at}", f"build step {at} holds a URL with a user name and a password"))
    return out


def find_record(inner: Mapping[str, Any], rules: Rules) -> List[Finding]:
    """Find the labels the image lacks and whether it names the base it is built from.

    Inputs:
        inner: the config part of the image configuration.
        rules: the rules.
    Returns:
        A finding for each required label that is missing or empty, and one when the labels do not name the base image and its sha256 digest.
    Calls:
        Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
        BASE_HASH.fullmatch
    """
    labels, out = inner.get("Labels") or {}, []
    if "labels" in rules.severity:
        out += [Finding("image-label-missing", rules.severity["labels"], f"label/{name}", f"does not carry the label {name}")
                for name in rules.labels if not str(labels.get(name) or "").strip()]
    if "base" in rules.severity and not (str(labels.get(BASE_NAME) or "").strip() and BASE_HASH.fullmatch(str(labels.get(BASE_DIGEST) or ""))):
        out.append(Finding("image-base-not-pinned", rules.severity["base"], f"label/{BASE_DIGEST}",
                           f"does not say which base image it is built from: the labels {BASE_NAME} and {BASE_DIGEST} (a sha256 digest) are needed"))
    return out


def find_setup(inner: Mapping[str, Any], rules: Rules) -> List[Finding]:
    """Find a missing HEALTHCHECK and the exposed ports below 1024.

    Inputs:
        inner: the config part of the image configuration.
        rules: the rules.
    Returns:
        A finding when there is no HEALTHCHECK (or it says NONE), and one for each exposed port below 1024.
    Calls:
        Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
    """
    out = []
    test = (inner.get("Healthcheck") or {}).get("Test") or []
    if "health" in rules.severity and (not test or list(test)[:1] == ["NONE"]):
        out.append(Finding("image-no-healthcheck", rules.severity["health"], "config/Healthcheck", "has no HEALTHCHECK"))
    if "ports" in rules.severity:
        for spec in sorted(inner.get("ExposedPorts") or {}):
            number = str(spec).partition("/")[0]
            if number.isdigit() and 0 < int(number) < 1024:
                out.append(Finding("image-privileged-port", rules.severity["ports"], f"port/{number}", f"exposes the port {spec}, below 1024, where only root may listen"))
    return out


def check(image: Image, rules: Rules) -> List[Finding]:
    """Look at an image for everything the rules do not allow.

    Inputs:
        image: the image.
        rules: the rules.
    Returns:
        The findings, by rule and place.
    Calls:
        section - Give the part of an image configuration that holds the user, the environment and the labels.
        find_files - Find the files with a setuid or setgid bit and the files everyone may write to.
        find_user - Find out whether the image runs as root.
        find_secrets - Find secrets in the environment of the image and in the commands that built it.
        find_record - Find the labels the image lacks and whether it names the base it is built from.
        find_setup - Find a missing HEALTHCHECK and the exposed ports below 1024.
    """
    inner = section(image.config)
    found = find_files(image, rules)
    if "root" in rules.severity:
        found += find_user(image, inner, rules.severity["root"])
    if "secrets" in rules.severity:
        found += find_secrets(image.config, inner, rules)
    found += find_record(inner, rules) + find_setup(inner, rules)
    return sorted(found, key=lambda one: (one.rule, one.where))
