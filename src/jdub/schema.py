"""A checker for the part of JSON Schema that JDUB's four schemas use (standard library only), so a configuration is checked before anything runs.

Supported keywords: type, enum, const, properties, required, additionalProperties, items, minItems, maxItems, uniqueItems, minimum, maximum,
minLength, maxLength, pattern, oneOf, anyOf, allOf, not and $ref to a #/definitions/NAME or #/$defs/NAME of the same file.
Other keywords (title, description, default, examples, $schema, $id) are read as notes.
"""
from __future__ import annotations

import difflib
import re
from typing import Any, Iterator, List, Mapping

TYPES = {
    "object": lambda x: isinstance(x, dict),
    "array": lambda x: isinstance(x, list),
    "string": lambda x: isinstance(x, str),
    "integer": lambda x: (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, float) and x.is_integer()),
    "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
    "boolean": lambda x: isinstance(x, bool),
    "null": lambda x: x is None,
}


KEYWORDS = {"type", "enum", "const", "properties", "required", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems", "minimum", "maximum",
            "minLength", "maxLength", "pattern", "oneOf", "anyOf", "allOf", "not", "$ref", "definitions", "$defs"}
NOTES = {"title", "description", "default", "examples", "$schema", "$id"}


def same(left: Any, right: Any) -> bool:
    """Say whether two values are equal, where True is not the same as 1.

    Inputs:
        left: a value.
        right: another value.
    Returns:
        True when they are equal and are both booleans or neither is.
    Calls:
        None.
    """
    return isinstance(left, bool) == isinstance(right, bool) and left == right


def unsupported(schema: Any, path: str = "$") -> List[str]:
    """List the keywords of a schema that this checker does not understand, which it would quietly ignore.

    Inputs:
        schema: a schema, or a part of one.
        path: where it is, for messages.
    Returns:
        One message for each such keyword, found at any depth.
    Calls:
        unsupported - List the keywords of a schema that this checker does not understand, which it would quietly ignore.
    """
    found: List[str] = []
    if not isinstance(schema, dict):
        return found
    found += [f"{path}: the keyword {key!r} is not one this checker understands, so it would be ignored" for key in schema if key not in KEYWORDS | NOTES]
    for key in ("properties", "definitions", "$defs"):
        for name, part in (schema.get(key) or {}).items():
            found += unsupported(part, f"{path}.{name}")
    for key in ("items", "additionalProperties", "not"):
        found += unsupported(schema.get(key), f"{path}.{key}")
    for key in ("allOf", "anyOf", "oneOf"):
        for number, part in enumerate(schema.get(key) or []):
            found += unsupported(part, f"{path}.{key}[{number}]")
    return found


def resolve(ref: str, root: Mapping[str, Any]) -> Mapping[str, Any]:
    """Follow a $ref that points into the same file.

    Inputs:
        ref: the reference, such as #/definitions/node.
        root: the whole schema.
    Returns:
        The part of the schema it names.
    Calls:
        ValueError
    """
    if not ref.startswith("#/"):
        raise ValueError(f"only references inside the same file are supported, and this is {ref!r}")
    here: Any = root
    for part in ref[2:].split("/"):
        if not isinstance(here, Mapping) or part not in here:
            raise ValueError(f"the reference {ref!r} points at nothing")
        here = here[part]
    return here


def show(value: Any) -> str:
    """Write a value for a message, cut to a readable length.

    Inputs:
        value: anything.
    Returns:
        Its repr, with at most 60 characters.
    Calls:
        None.
    """
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def kind_problems(value: Any, schema: Mapping[str, Any], path: str) -> Iterator[str]:
    """Check the type, enum and const of a value.

    Inputs:
        value: the value.
        schema: the part of the schema that applies.
        path: where the value is, for messages.
    Returns:
        One message for each problem.
    Calls:
        show - Write a value for a message, cut to a readable length.
        same - Say whether two values are equal, where True is not the same as 1.
        difflib.get_close_matches
    """
    wanted = schema.get("type")
    if wanted is not None:
        names = [wanted] if isinstance(wanted, str) else list(wanted)
        if not any(TYPES[name](value) for name in names):
            yield f"{path}: {show(value)} is not of type {' or '.join(names)}"
            return
    if "enum" in schema and not any(same(value, option) for option in schema["enum"]):
        near = difflib.get_close_matches(str(value), [str(x) for x in schema["enum"]], n=1)
        yield f"{path}: {show(value)} is not one of {schema['enum']}" + (f" (did you mean {near[0]!r}?)" if near else "")
    if "const" in schema and not same(value, schema["const"]):
        yield f"{path}: must be {show(schema['const'])}, and it is {show(value)}"


def scalar_problems(value: Any, schema: Mapping[str, Any], path: str) -> Iterator[str]:
    """Check the limits of a string or a number.

    Inputs:
        value: the value.
        schema: the part of the schema that applies.
        path: where the value is, for messages.
    Returns:
        One message for each problem.
    Calls:
        show - Write a value for a message, cut to a readable length.
        re.search - finds a pattern in text
    """
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            yield f"{path}: {show(value)} is shorter than {schema['minLength']} characters"
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            yield f"{path}: {show(value)} is longer than {schema['maxLength']} characters"
        if "pattern" in schema and not re.search(schema["pattern"], value):
            yield f"{path}: {show(value)} does not match {schema['pattern']}"
    elif TYPES["number"](value):
        if "minimum" in schema and value < schema["minimum"]:
            yield f"{path}: {value} is below the minimum {schema['minimum']}"
        if "maximum" in schema and value > schema["maximum"]:
            yield f"{path}: {value} is above the maximum {schema['maximum']}"


def object_problems(value: Mapping[str, Any], schema: Mapping[str, Any], root: Mapping[str, Any], path: str) -> Iterator[str]:
    """Check the keys of a mapping.

    Inputs:
        value: the mapping.
        schema: the part of the schema that applies.
        root: the whole schema.
        path: where the mapping is, for messages.
    Returns:
        One message for each problem.
    Calls:
        problems - Check a value against a schema.
        difflib.get_close_matches
    """
    known = schema.get("properties", {})
    for name in schema.get("required", []):
        if name not in value:
            yield f"{path}: the key {name!r} is missing"
    for key, item in value.items():
        if key in known:
            yield from problems(item, known[key], root, f"{path}.{key}")
        elif schema.get("additionalProperties") is False:
            near = difflib.get_close_matches(str(key), list(known), n=1)
            yield f"{path}: the key {key!r} is not known" + (f" (did you mean {near[0]!r}?)" if near else "")
        elif isinstance(schema.get("additionalProperties"), Mapping):
            yield from problems(item, schema["additionalProperties"], root, f"{path}.{key}")


def array_problems(value: List[Any], schema: Mapping[str, Any], root: Mapping[str, Any], path: str) -> Iterator[str]:
    """Check the items of a list.

    Inputs:
        value: the list.
        schema: the part of the schema that applies.
        root: the whole schema.
        path: where the list is, for messages.
    Returns:
        One message for each problem.
    Calls:
        problems - Check a value against a schema.
    """
    if "minItems" in schema and len(value) < schema["minItems"]:
        yield f"{path}: needs at least {schema['minItems']} items, and has {len(value)}"
    if "maxItems" in schema and len(value) > schema["maxItems"]:
        yield f"{path}: allows at most {schema['maxItems']} items, and has {len(value)}"
    if schema.get("uniqueItems") and len({repr(x) for x in value}) != len(value):
        yield f"{path}: the items must all be different"
    if isinstance(schema.get("items"), Mapping):
        for index, item in enumerate(value):
            yield from problems(item, schema["items"], root, f"{path}[{index}]")


def problems(value: Any, schema: Mapping[str, Any], root: Mapping[str, Any], path: str = "$") -> Iterator[str]:
    """Check a value against a schema.

    Inputs:
        value: the value read from a file.
        schema: the part of the schema that applies.
        root: the whole schema, for references.
        path: where the value is, for messages.
    Returns:
        One message for each problem, none when the value fits.
    Calls:
        problems - Check a value against a schema.
        resolve - Follow a $ref that points into the same file.
        kind_problems - Check the type, enum and const of a value.
        scalar_problems - Check the limits of a string or a number.
        object_problems - Check the keys of a mapping.
        array_problems - Check the items of a list.
        show - Write a value for a message, cut to a readable length.
    """
    if "$ref" in schema:
        yield from problems(value, resolve(schema["$ref"], root), root, path)
    found = list(kind_problems(value, schema, path))
    yield from found
    if found:
        return
    yield from scalar_problems(value, schema, path)
    if isinstance(value, dict):
        yield from object_problems(value, schema, root, path)
    elif isinstance(value, list):
        yield from array_problems(value, schema, root, path)
    for part in schema.get("allOf", []):
        yield from problems(value, part, root, path)
    if "anyOf" in schema and not any(not list(problems(value, part, root, path)) for part in schema["anyOf"]):
        yield f"{path}: {show(value)} fits none of the allowed forms"
    if "oneOf" in schema:
        fits = sum(1 for part in schema["oneOf"] if not list(problems(value, part, root, path)))
        if fits != 1:
            yield f"{path}: {show(value)} must fit exactly one of the allowed forms, and fits {fits}"
    if "not" in schema and not list(problems(value, schema["not"], root, path)):
        yield f"{path}: {show(value)} is not allowed here"


def validate(value: Any, schema: Mapping[str, Any]) -> List[str]:
    """Check a value read from a file against a whole schema.

    Inputs:
        value: the value.
        schema: the schema (a dict read from a .schema.json file).
    Returns:
        The messages, in the order found; an empty list means the value fits.
    Calls:
        problems - Check a value against a schema.
    """
    return list(problems(value, schema, schema))
