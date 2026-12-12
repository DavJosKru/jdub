"""Patterns written like the lines of a .gitignore file: a name anywhere, a path from the top, a folder with a / at its end."""
from __future__ import annotations

import re
from typing import Iterable, List, Optional, Pattern, Tuple


def regex_of(glob: str) -> Pattern[str]:
    """Turn one glob into a regular expression that has to fit a whole name or path.

    Inputs:
        glob: the text of the pattern without a / at its start or end. * stands for any characters but /, ? for one such character, ** for any
            characters, and **/ for any number of folders (none too).
    Returns:
        The compiled expression.
    Calls:
        re.escape
        re.compile - compiles a regular expression
    """
    out, at = "", 0
    while at < len(glob):
        if glob.startswith("**/", at):
            out, at = out + "(?:.*/)?", at + 3
        elif glob.startswith("**", at):
            out, at = out + ".*", at + 2
        elif glob[at] == "*":
            out, at = out + "[^/]*", at + 1
        elif glob[at] == "?":
            out, at = out + "[^/]", at + 1
        else:
            out, at = out + re.escape(glob[at]), at + 1
    return re.compile(out)


class Matcher:
    """A list of patterns, compiled once, that says which of them a path matches.

    A name without a / (*.pem) matches a file or folder of that name anywhere; a path with a / in it (docs/dev/*.md, **/.docker/config.json) starts at
    the top; a / at the end (dist/) means a folder. A match of a folder is a match of everything inside it.
    """

    def __init__(self, patterns: Iterable[str]) -> None:
        """Compile the patterns.

        Inputs:
            patterns: the lines.
        Returns:
            Nothing.
        Calls:
            self.rules.append
            regex_of - Turn one glob into a regular expression that has to fit a whole name or path.
        """
        self.rules: List[Tuple[str, Pattern[str], bool, bool]] = []
        for word in patterns:
            text = word.rstrip("/")
            anchored = "/" in text
            if text.strip("/"):
                self.rules.append((word, regex_of(text.lstrip("/")), anchored, word.endswith("/")))

    def first(self, path: str, is_folder: bool = False) -> Optional[str]:
        """Find the first pattern that a path matches.

        Inputs:
            path: with / between the parts and no / at its start.
            is_folder: whether the path is a folder (a pattern that ends in / matches a folder, and what is inside one).
        Returns:
            The pattern as it was written, or None when no pattern matches.
        Calls:
            None.
        """
        parts = path.split("/")
        for word, regex, anchored, folder_only in self.rules:
            for at in range(1, len(parts) + 1):
                last = at == len(parts)
                text = "/".join(parts[:at]) if anchored else parts[at - 1]
                if regex.fullmatch(text) and not (folder_only and last and not is_folder):
                    return word
        return None
