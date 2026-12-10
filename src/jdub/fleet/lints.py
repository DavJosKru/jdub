"""The checks that need no schema: words that older YAML readers misread, cloud services named where none may be, the wrong file, and the size of a file."""
from __future__ import annotations

import ipaddress
import re
from typing import Any, Dict, Iterator, List, Sequence, Tuple

from jdub.fleet.data import STATES, Rules

OLD_BOOLEANS = {"y", "n", "yes", "no", "on", "off"}     # YAML 1.1 reads each of these, in any case, as true or false
FREE_TEXT = {"why", "reason"}                          # sentences for people: nothing in them is a setting
HOST = re.compile(r"^(?=.{4,253}$)([A-Za-z0-9-]+\.)+[A-Za-z]{2,}$")
SECRET_KEY = re.compile(r"(password|passwd|token|secret|apikey|api_key|privatekey)", re.I)
WHY_WRONG = {"fleet.yaml": "who may talk to whom is segments.yaml's, which needs a signed approval (decision 2)",
             "segments.yaml": "what runs, where and under which names is fleet.yaml's; this file holds only the walls"}


def walk_all(value: Any, path: str = "") -> Iterator[Tuple[str, str, str]]:
    """Visit every string of a document, keys and values.

    Inputs:
        value: the document, or a part of it.
        path: where the part is.
    Returns:
        (the path, 'key' or 'value', the text) for each string.
    Calls:
        walk_all - Visit every string of a document, keys and values.
    """
    if isinstance(value, dict):
        for key, item in value.items():
            here = f"{path}.{key}" if path else str(key)
            if isinstance(key, str):
                yield here, "key", key
            yield from walk_all(item, here)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk_all(item, f"{path}[{index}]")
    elif isinstance(value, str):
        yield path, "value", value


def walk(value: Any, path: str = "") -> Iterator[Tuple[str, Any]]:
    """Visit every value of a document that is not a mapping or a list.

    Inputs:
        value: the document, or a part of it.
        path: where the part is.
    Returns:
        (the path, the value) for each.
    Calls:
        walk - Visit every value of a document that is not a mapping or a list.
    """
    if isinstance(value, dict):
        for key, item in value.items():
            yield from walk(item, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk(item, f"{path}[{index}]")
    else:
        yield path, value


def old_yaml(name: str, doc: Any) -> List[str]:
    """Find the words that older YAML readers turn into a yes or no.

    Inputs:
        name: the file.
        doc: what it holds.
    Returns:
        One message for each such word, as a key or as a value.
    Calls:
        walk_all - Visit every string of a document, keys and values.
    """
    return [f"{name}: {path} (a {kind}) is {text!r}, which older YAML readers turn into a boolean: a yes or no is written true or false, and these files use no other "
            f"such word (the states are {', '.join(STATES)})" for path, kind, text in walk_all(doc) if text.strip().lower() in OLD_BOOLEANS]


def cloud(name: str, doc: Any, rules: Rules) -> List[str]:
    """Find the cloud services that a file names.

    The provider supplies machines and one network and nothing else may rely on it, so nothing above the machines names a service. `substrate` is the one word
    that says where machines come from, and the sentences people write for people (why, reason) are not settings.

    Inputs:
        name: the file.
        doc: what it holds.
        rules: the rules and the catalogue.
    Returns:
        One message for each key or value that names one.
    Calls:
        walk_all - Visit every string of a document, keys and values.
        re.fullmatch - matches a pattern against the whole text
        re.split - splits text on a pattern
    """
    found = []
    for path, kind, text in walk_all(doc):
        last = path.split(".")[-1].split("[")[0]
        if kind == "value" and (last in FREE_TEXT or re.fullmatch(r"clusters\.[a-z0-9-]+\.substrate", path)):
            continue
        hit = sorted((set(re.split(r"[^a-z0-9]+", text.lower())) & rules.cloud_words) | {m.lower() for m in rules.cloud_phrase.findall(text)})
        if hit:
            hint = "; use dns, metallb or byo" if path.startswith("edge.") else ""
            found.append(f"{name}: {path} (a {kind}) is {text!r} and names a cloud service ({', '.join(hit)}): the provider supplies machines and one network, "
                         f"and nothing else may rely on it{hint}")
    return found


def sections(name: str, doc: Any, own: Sequence[str], other_name: str, other: Sequence[str]) -> List[str]:
    """Find the sections that are in the wrong file or that no file has.

    Inputs:
        name: the file.
        doc: what it holds.
        own: the sections of this file.
        other_name: the other file.
        other: the sections of the other file.
    Returns:
        One message for each section that is not this file's.
    Calls:
        None.
    """
    if not isinstance(doc, dict):
        return [f"{name}: the file must be a mapping of sections"]
    found = []
    for key in doc:
        if key in own:
            continue
        if key in other:
            found.append(f"{name}: section {key!r} is in the wrong file: it belongs in {other_name} ({WHY_WRONG[name]})")
        else:
            found.append(f"{name}: unknown section {key!r} (the sections of this file are {', '.join(own)})")
    return found


def size(lines: Dict[str, int], rules: Rules) -> List[str]:
    """Find the files that have outgrown the limit.

    Inputs:
        lines: the number of lines of each file.
        rules: the rules and the catalogue.
    Returns:
        One message for each file over the limit.
    Calls:
        None.
    """
    limit = rules.limits["file-lines"]
    return [f"{name} has {count} lines: a file stays under {limit}, so split what outgrows it by who must approve it, and not by size" for name, count in lines.items() if count > limit]


def looks_like_address(value: Any) -> bool:
    """Say whether a value is an IP address or a host name.

    Inputs:
        value: anything.
    Returns:
        True for text that is either.
    Calls:
        ipaddress.ip_address
        HOST.match
    """
    if not isinstance(value, str):
        return False
    try:
        ipaddress.ip_address(value.strip())
        return True
    except ValueError:
        return bool(HOST.match(value.strip()))
