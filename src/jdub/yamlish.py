"""A reader for the YAML that JDUB's own files use, so JDUB needs nothing installed beyond Python (standard library only).

Supported: comments, nested mappings and lists (a list may sit at the same indent as its key), quoted and plain scalars (null, booleans,
whole numbers, decimals and text), one-line {flow} mappings and [flow] lists, and | and > block scalars.
Not supported, and refused by name instead of guessed at: anchors and aliases, tags, more than one document in a file, scalars that continue
over several lines, and complex keys. A file that uses them is still valid YAML for other tools; JDUB just does not read it.
"""
from __future__ import annotations

import re
from typing import Any, List, Optional, Tuple

INT = re.compile(r"^[-+]?(0|[1-9][0-9]*)$")
FLOAT = re.compile(r"^[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+(?=[eE]))(?:[eE][-+]?[0-9]+)?$")
BLOCK_HEAD = re.compile(r"^[|>][-+]?$")
ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "/": "/", " ": " ", "a": "\a", "b": "\b", "e": "\x1b"}
RESERVED = "&*!%@`"


class YamlError(ValueError):
    """The text is not valid YAML, or uses something JDUB's reader does not take."""

    def __init__(self, line: int, message: str) -> None:
        """Remember the line the trouble is on.

        Inputs:
            line: the line number, counting from 1.
            message: what is wrong.
        Returns:
            Nothing.
        Calls:
            None.
        """
        super().__init__(f"line {line}: {message}")
        self.line = line


def strip_comment(text: str) -> str:
    """Cut a # comment off the end of a line, leaving # inside quotes alone.

    Inputs:
        text: one line.
    Returns:
        The line without its comment and without trailing spaces.
    Calls:
        None.
    """
    quote, index = "", 0
    while index < len(text):
        char = text[index]
        if quote:
            if quote == '"' and char == "\\":
                index += 1
            elif char == quote:
                quote = ""
        elif char in "\"'" and (index == 0 or text[index - 1] in " \t[{,"):
            quote = char
        elif char == "#" and (index == 0 or text[index - 1] in " \t"):
            return text[:index].rstrip()
        index += 1
    return text.rstrip()


def quoted(text: str, line: int) -> Tuple[str, str]:
    """Read a quoted string at the start of a text.

    Inputs:
        text: text that starts with a quote.
        line: the line number, for messages.
    Returns:
        (the string, the text after the closing quote).
    Calls:
        re.fullmatch - matches a pattern against the whole text
        YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
    """
    mark, out, index = text[0], [], 1
    while index < len(text):
        char = text[index]
        if mark == "'" and char == "'":
            if text[index + 1:index + 2] == "'":
                out.append("'")
                index += 2
                continue
            return "".join(out), text[index + 1:]
        if mark == '"' and char == '"':
            return "".join(out), text[index + 1:]
        if mark == '"' and char == "\\":
            code = text[index + 1:index + 2]
            width = {"x": 2, "u": 4, "U": 8}.get(code, 0)
            if width:
                digits = text[index + 2:index + 2 + width]
                if len(digits) != width or not re.fullmatch(r"[0-9a-fA-F]+", digits):
                    raise YamlError(line, f"a bad \\{code} escape in a quoted string")
                out.append(chr(int(digits, 16)))
                index += 2 + width
                continue
            if code not in ESCAPES:
                raise YamlError(line, f"an unknown escape \\{code} in a quoted string")
            out.append(ESCAPES[code])
            index += 2
            continue
        out.append(char)
        index += 1
    raise YamlError(line, "a quoted string is not closed (strings that continue over several lines are not supported)")


def scalar(text: str) -> Any:
    """Turn an unquoted word into null, a boolean, a number or text.

    Inputs:
        text: the plain text of a value.
    Returns:
        None, a bool, an int, a float or the text itself. A number with a leading zero (0755) stays text.
    Calls:
        INT.match
        FLOAT.match
    """
    word = text.strip()
    if word in ("", "~", "null", "Null", "NULL"):
        return None
    if word in ("true", "True", "TRUE"):
        return True
    if word in ("false", "False", "FALSE"):
        return False
    if INT.match(word):
        return int(word)
    if FLOAT.match(word):
        return float(word)
    return word


def split_key(content: str) -> Optional[Tuple[str, str]]:
    """Split "key: value" at the first colon that is followed by a space or the end of the line.

    Inputs:
        content: one line without its indent or comment.
    Returns:
        (key, the rest of the line), or None when the line is not a mapping entry.
    Calls:
        quoted - Read a quoted string at the start of a text.
        re.finditer
    """
    if not content or content[0] in "[{":
        return None
    if content[0] in "\"'":
        try:
            key, rest = quoted(content, 0)
        except YamlError:
            return None
        rest = rest.lstrip()
        return (key, rest[1:].strip()) if rest[:1] == ":" and (len(rest) == 1 or rest[1] == " ") else None
    for found in re.finditer(r":(?=\s|$)", content):
        key = content[:found.start()].strip()
        return (key, content[found.end():].strip()) if key else None
    return None


def is_dash(content: str) -> bool:
    """Say whether a line starts a list item.

    Inputs:
        content: one line without its indent or comment.
    Returns:
        True for "- item" and a lone "-".
    Calls:
        None.
    """
    return content == "-" or content.startswith("- ")


class Reader:
    """Walks the lines of one document and builds its mappings, lists and scalars."""

    def __init__(self, text: str) -> None:
        """Split the text into lines.

        Inputs:
            text: the whole file.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.raw = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        self.pos = 0
        self.seen = False

    def peek(self) -> Optional[Tuple[int, int, str]]:
        """Look at the next line that says something, without using it up.

        Inputs:
            None.
        Returns:
            (line number, indent, the content without comment), or None at the end.
        Calls:
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            strip_comment - Cut a # comment off the end of a line, leaving # inside quotes alone.
        """
        while self.pos < len(self.raw):
            line = self.raw[self.pos]
            body = line.lstrip(" ")
            if not body.strip():
                self.pos += 1
                continue
            if body.startswith("\t"):
                raise YamlError(self.pos + 1, "a tab is used for indentation; use spaces")
            if body.startswith("#"):
                self.pos += 1
                continue
            content = strip_comment(body)
            if content in ("---", "...") and self.seen:
                raise YamlError(self.pos + 1, "more than one document in a file is not supported")
            return self.pos + 1, len(line) - len(body), content
        return None

    def document(self) -> Any:
        """Read the one document of the file.

        Inputs:
            None.
        Returns:
            The value (a dict, a list or a scalar); None for an empty file.
        Calls:
            self.peek - Look at the next line that says something, without using it up.
            self.block - Read the block that starts at the next line: a list, a mapping or a single value.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
        """
        first = self.peek()
        if first is not None and first[2] == "---":
            self.pos += 1
            first = self.peek()
        if first is None:
            return None
        self.seen = True
        value = self.block(first[1])
        rest = self.peek()
        if rest is not None:
            raise YamlError(rest[0], "this line does not fit the structure above it (check the indentation)")
        return value

    def block(self, indent: int) -> Any:
        """Read the block that starts at the next line: a list, a mapping or a single value.

        Inputs:
            indent: the indent of the block's lines.
        Returns:
            The value.
        Calls:
            self.peek - Look at the next line that says something, without using it up.
            is_dash - Say whether a line starts a list item.
            self.sequence - Read a list whose items start with a dash at one indent.
            split_key - Split "key: value" at the first colon that is followed by a space or the end of the line.
            self.mapping - Read a mapping whose keys sit at one indent.
            self.inline - Read a value written on one line: a quoted string, a {flow} or [flow] collection, or a plain scalar.
        """
        line, _, content = self.peek()
        if is_dash(content):
            return self.sequence(indent)
        if split_key(content) is not None:
            return self.mapping(indent)
        self.pos += 1
        return self.inline(content, line)

    def mapping(self, indent: int) -> dict:
        """Read a mapping whose keys sit at one indent.

        Inputs:
            indent: the indent of the keys.
        Returns:
            The dict, in file order. A key twice is an error.
        Calls:
            self.peek - Look at the next line that says something, without using it up.
            is_dash - Say whether a line starts a list item.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            split_key - Split "key: value" at the first colon that is followed by a space or the end of the line.
            self.value - Read what follows "key:" on its line and below it.
        """
        found: dict = {}
        while True:
            nxt = self.peek()
            if nxt is None or nxt[1] < indent or (nxt[1] == indent and is_dash(nxt[2])):
                return found
            line, here, content = nxt
            if here > indent:
                raise YamlError(line, "unexpected indentation (a value that continues over several lines is not supported; use | for text)")
            pair = split_key(content)
            if pair is None:
                raise YamlError(line, f"expected 'key: value', and found {content!r}")
            key, rest = pair
            if key in found:
                raise YamlError(line, f"the key {key!r} appears twice")
            self.pos += 1
            found[key] = self.value(rest, line, indent)

    def sequence(self, indent: int) -> list:
        """Read a list whose items start with a dash at one indent.

        Inputs:
            indent: the indent of the dashes.
        Returns:
            The list.
        Calls:
            self.peek - Look at the next line that says something, without using it up.
            is_dash - Say whether a line starts a list item.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            self.block - Read the block that starts at the next line: a list, a mapping or a single value.
            BLOCK_HEAD.match
            self.block_scalar - Read the lines of a | or > block under a key or a dash.
        """
        items: List[Any] = []
        while True:
            nxt = self.peek()
            if nxt is None or nxt[1] != indent or not is_dash(nxt[2]):
                if nxt is not None and nxt[1] > indent:
                    raise YamlError(nxt[0], "unexpected indentation in a list")
                return items
            line, here, content = nxt
            rest = content[1:].lstrip(" ")
            if rest == "":
                self.pos += 1
                child = self.peek()
                items.append(self.block(child[1]) if child is not None and child[1] > indent else None)
            elif BLOCK_HEAD.match(rest):
                self.pos += 1
                items.append(self.block_scalar(indent, rest, line))
            else:
                self.raw[self.pos] = " " * (here + len(content) - len(rest)) + rest
                items.append(self.block(here + len(content) - len(rest)))

    def value(self, rest: str, line: int, indent: int) -> Any:
        """Read what follows "key:" on its line and below it.

        Inputs:
            rest: the text after the colon (may be empty).
            line: the line number of the key.
            indent: the indent of the key.
        Returns:
            The value: a block below the key, a block scalar, or the text on the line.
        Calls:
            self.peek - Look at the next line that says something, without using it up.
            self.block - Read the block that starts at the next line: a list, a mapping or a single value.
            self.sequence - Read a list whose items start with a dash at one indent.
            is_dash - Say whether a line starts a list item.
            BLOCK_HEAD.match
            self.block_scalar - Read the lines of a | or > block under a key or a dash.
            self.inline - Read a value written on one line: a quoted string, a {flow} or [flow] collection, or a plain scalar.
        """
        if rest == "":
            child = self.peek()
            if child is None:
                return None
            if child[1] > indent:
                return self.block(child[1])
            return self.sequence(indent) if child[1] == indent and is_dash(child[2]) else None
        if BLOCK_HEAD.match(rest):
            return self.block_scalar(indent, rest, line)
        return self.inline(rest, line)

    def block_scalar(self, parent: int, head: str, line: int) -> str:
        """Read the lines of a | or > block under a key or a dash.

        Inputs:
            parent: the indent of the key or dash that holds the block.
            head: the header: | or >, with an optional - (no final newline) or + (keep every final newline).
            line: the line number, for messages.
        Returns:
            The text. | keeps the line ends; > joins lines with a space.
        Calls:
            None.
        """
        lines: List[str] = []
        depth: Optional[int] = None
        while self.pos < len(self.raw):
            text = self.raw[self.pos]
            if not text.strip():
                lines.append("")
                self.pos += 1
                continue
            here = len(text) - len(text.lstrip(" "))
            if depth is None:
                if here <= parent:
                    break
                depth = here
            if here < depth:
                break
            lines.append(text[depth:])
            self.pos += 1
        blanks = 0
        while lines and lines[-1] == "":
            lines.pop()
            blanks += 1
        if head[0] == "|":
            body = "\n".join(lines)
        else:
            body, breaks = "", 0
            for piece in lines:
                if piece == "":
                    breaks += 1
                    continue
                body += piece if not body and not breaks else ("\n" * breaks if breaks else " ") + piece
                breaks = 0
        if not lines:
            return ""
        return body + ("" if "-" in head else "\n" * (1 + blanks if "+" in head else 1))

    def inline(self, text: str, line: int) -> Any:
        """Read a value written on one line: a quoted string, a {flow} or [flow] collection, or a plain scalar.

        Inputs:
            text: the value.
            line: the line number, for messages.
        Returns:
            The value.
        Calls:
            self.flow - Read a [list] or {mapping} written on one line, starting at an index.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            quoted - Read a quoted string at the start of a text.
            scalar - Turn an unquoted word into null, a boolean, a number or text.
        """
        text = text.strip()
        if text[0] in "[{":
            value, end = self.flow(text, 0, line)
            if text[end:].strip():
                raise YamlError(line, "text follows the closing bracket")
            return value
        if text[0] in "\"'":
            value, rest = quoted(text, line)
            if rest.strip():
                raise YamlError(line, "text follows the closing quote")
            return value
        if text[0] in RESERVED:
            raise YamlError(line, f"{text[0]!r} starts an anchor, alias, tag or directive, which JDUB's reader does not take")
        return scalar(text)

    def flow(self, text: str, index: int, line: int) -> Tuple[Any, int]:
        """Read a [list] or {mapping} written on one line, starting at an index.

        Inputs:
            text: the line.
            index: where the opening bracket is.
            line: the line number, for messages.
        Returns:
            (the value, the index after the closing bracket).
        Calls:
            skip - Move over spaces.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            self.flow_item - Read one item of a flow list or one key or value of a flow mapping.
        """
        close, opened = ("]" if text[index] == "[" else "}"), text[index]
        found: Any = [] if opened == "[" else {}
        index = skip(text, index + 1)
        while True:
            if index >= len(text):
                raise YamlError(line, f"a {opened} is not closed on its line")
            if text[index] == close:
                return found, index + 1
            if opened == "[":
                item, index = self.flow_item(text, index, line, ",]")
                found.append(item)
            else:
                key, index = self.flow_item(text, index, line, ":,}")
                index = skip(text, index)
                if text[index:index + 1] != ":":
                    raise YamlError(line, "expected 'key: value' inside { }")
                index = skip(text, index + 1)
                item, index = (None, index) if text[index:index + 1] in (",", "}") else self.flow_item(text, index, line, ",}")
                found[str(key)] = item
            index = skip(text, index)
            if text[index:index + 1] == ",":
                index = skip(text, index + 1)
            elif text[index:index + 1] != close:
                raise YamlError(line, f"expected ',' or '{close}'")

    def flow_item(self, text: str, index: int, line: int, stops: str) -> Tuple[Any, int]:
        """Read one item of a flow list or one key or value of a flow mapping.

        Inputs:
            text: the line.
            index: where the item starts.
            line: the line number, for messages.
            stops: the characters that end a plain item.
        Returns:
            (the value, the index after it).
        Calls:
            self.flow - Read a [list] or {mapping} written on one line, starting at an index.
            quoted - Read a quoted string at the start of a text.
            YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
            scalar - Turn an unquoted word into null, a boolean, a number or text.
        """
        if text[index] in "[{":
            return self.flow(text, index, line)
        if text[index] in "\"'":
            value, rest = quoted(text[index:], line)
            return value, len(text) - len(rest)
        if text[index] in RESERVED:
            raise YamlError(line, f"{text[index]!r} starts an anchor, alias, tag or directive, which JDUB's reader does not take")
        end = index
        while end < len(text) and text[end] not in stops:
            end += 1
        return scalar(text[index:end]), end


def skip(text: str, index: int) -> int:
    """Move over spaces.

    Inputs:
        text: a line.
        index: where to start.
    Returns:
        The index of the next character that is not a space.
    Calls:
        None.
    """
    while index < len(text) and text[index] == " ":
        index += 1
    return index


def loads(text: str) -> Any:
    """Read YAML text.

    Inputs:
        text: the contents of a YAML file.
    Returns:
        The value: dicts, lists, strings, numbers, booleans and None.
    Calls:
        Reader - Walks the lines of one document and builds its mappings, lists and scalars.
    """
    return Reader(text).document()


def load_file(path: str) -> Any:
    """Read a YAML file.

    Inputs:
        path: the file.
    Returns:
        The value. A YamlError names the file and the line.
    Calls:
        open
        loads - Read YAML text.
        YamlError - The text is not valid YAML, or uses something JDUB's reader does not take.
    """
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    try:
        return loads(text)
    except YamlError as bad:
        raise YamlError(bad.line, f"{path}: {bad}") from None
