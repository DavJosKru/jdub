"""Writing a document: YAML in the part that JDUB's own reader takes back, and JSON, each the same every time."""
from __future__ import annotations

import json
import re
from typing import Any, List

PLAIN = re.compile(r"^[A-Za-z_/][A-Za-z0-9_./ @=+-]*$")
OLD_WORDS = frozenset(("y", "n", "yes", "no", "on", "off", "true", "false", "null"))
FLOW_LONGEST = 100


def word(value: str) -> str:
    """Write a string so that every reader takes it as the same string.

    It is written bare when that is safe, and in double quotes when it is not.

    Safe is a word that starts with a letter, a slash or an underscore, has nothing in it that YAML gives a meaning, and is not one of the words that older readers
    turn into a boolean. A number, an address and anything with a colon are quoted, because the readers of YAML disagree about them.

    Inputs:
        value: the string.
    Returns:
        The text to put after a colon or a dash.
    Calls:
        PLAIN.match
        json.dumps - writes JSON text
    """
    if PLAIN.match(value) and not value.endswith(" ") and value.lower() not in OLD_WORDS:
        return value
    return json.dumps(value)


def scalar(value: Any) -> str:
    """Write a value that is not a mapping or a list.

    Inputs:
        value: None, a bool, a number or a string.
    Returns:
        The text.
    Calls:
        word - Write a string so that every reader takes it as the same string.
        TypeError
    """
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return word(value)
    raise TypeError(f"cannot write {value!r} as YAML")


def inline(value: Any) -> str:
    """Write a value on one line when it can be.

    A scalar, an empty mapping or list, or a short list of scalars goes on one line.

    Inputs:
        value: what to write.
    Returns:
        The text, or an empty string when the value needs several lines.
    Calls:
        scalar - Write a value that is not a mapping or a list.
    """
    if isinstance(value, dict):
        return "{}" if not value else ""
    if isinstance(value, list):
        if not value:
            return "[]"
        if all(not isinstance(item, (dict, list)) for item in value):
            text = "[" + ", ".join(scalar(item) for item in value) + "]"
            return text if len(text) <= FLOW_LONGEST else ""
        return ""
    return scalar(value)


def block(value: Any, indent: int) -> List[str]:
    """Write a mapping or a list over several lines.

    Inputs:
        value: the mapping or the list.
        indent: how many spaces the lines start with.
    Returns:
        The lines.
    Calls:
        inline - Write a value on one line when it can be.
        word - Write a string so that every reader takes it as the same string.
        block - Write a mapping or a list over several lines.
        TypeError
    """
    pad, out = " " * indent, []
    if isinstance(value, dict):
        for key, item in value.items():
            short = inline(item)
            if short:
                out.append(f"{pad}{word(str(key))}: {short}")
            else:
                out.append(f"{pad}{word(str(key))}:")
                out += block(item, indent + 2)
        return out
    for item in value:
        short = inline(item)
        if short:
            out.append(f"{pad}- {short}")
        elif isinstance(item, dict):
            inner = block(item, indent + 2)
            out.append(f"{pad}- {inner[0].lstrip()}")
            out += inner[1:]
        else:
            raise TypeError("a list inside a list that does not fit on one line cannot be written")
    return out


def dump(value: Any, header: str = "") -> str:
    """Write a mapping or a list as YAML, with comment lines first.

    Inputs:
        value: the mapping or the list.
        header: the comment lines, without their hashes, one for each line of the text.
    Returns:
        The text, ending with a line end.
    Calls:
        block - Write a mapping or a list over several lines.
    """
    top = [f"# {line}" if line else "#" for line in header.splitlines()]
    return "\n".join(top + block(value, 0)) + "\n"


def dump_json(value: Any) -> str:
    """Write a value as JSON, indented two spaces, in the order it was built.

    Inputs:
        value: the value.
    Returns:
        The text, ending with a line end.
    Calls:
        json.dumps - writes JSON text
    """
    return json.dumps(value, indent=2) + "\n"
