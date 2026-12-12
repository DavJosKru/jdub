"""The rules for what the image must not hold: the keys and histories of a login, the credentials of a build, and files that are too big."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Mapping, Optional, Set, Tuple

from jdub.ci.globs import Matcher
from jdub.ci.layers import Image
from jdub.ci.report import Finding, severity_of

TOOL = "image-unauthorized"
NOTHING = "no rule of image-unauthorized is on (IMAGE_UNAUTHORIZED_SEVERITY, _PATHS and _MAX_FILE_MB of vars/ci.env)"
PATH_RULE, SIZE_RULE = "unauthorized-path", "unauthorized-size"


@dataclass(frozen=True)
class Rules:
    """The rules: how severe a finding is (None when the check is off), the path patterns that must not match, the paths not looked at and the largest file in MB."""

    severity: Optional[str] = None
    paths: Tuple[str, ...] = ()
    skip: Tuple[str, ...] = ()
    max_file_mb: float = 0.0

    @property
    def on(self) -> bool:
        """Say whether the rules ask for anything.

        Inputs:
            None.
        Returns:
            True when the severity is not off and there is a pattern or a size limit.
        Calls:
            None.
        """
        return self.severity is not None and bool(self.paths or self.max_file_mb)


def from_settings(settings: Mapping[str, str]) -> Rules:
    """Make the rules from the settings.

    Inputs:
        settings: the IMAGE_UNAUTHORIZED_ settings of vars/ci.env.
    Returns:
        The rules. A severity that does not exist, or a size that is not a number, is an error (ValueError).
    Calls:
        ValueError
        Rules - The rules: how severe a finding is (None when the check is off), the path patterns that must not match, the paths not looked at and the largest file in MB.
        severity_of - Read how severe a rule is.
    """
    text = settings.get("IMAGE_UNAUTHORIZED_MAX_FILE_MB", "").strip() or "0"
    try:
        size = float(text)
    except ValueError:
        raise ValueError(f"IMAGE_UNAUTHORIZED_MAX_FILE_MB must be a number of megabytes (it says '{text}')") from None
    return Rules(severity_of(settings, "IMAGE_UNAUTHORIZED_SEVERITY"), tuple(settings.get("IMAGE_UNAUTHORIZED_PATHS", "").split()),
                 tuple(settings.get("IMAGE_UNAUTHORIZED_SKIP", "").split()), size)


def check(image: Image, rules: Rules) -> List[Finding]:
    """Look at what an image holds for the paths and sizes the rules do not allow.

    Inputs:
        image: the image.
        rules: the rules.
    Returns:
        A finding for each file or folder that matches a pattern (a folder is one finding, not one for everything in it) and for each file over the
        size limit. Nothing but the path and the pattern is written down, never what is in a file.
    Calls:
        Matcher - A list of patterns, compiled once, that says which of them a path matches.
        Finding - One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong.
    """
    if not rules.on or rules.severity is None:
        return []
    matcher, skip, out = Matcher(rules.paths), Matcher(rules.skip), []
    covered: Set[str] = set()
    for path in sorted(image.items):
        item = image.items[path]
        folder = item.kind == "dir"
        if skip.first(path, folder) or any(part in covered for part in ("/".join(path.split("/")[:at]) for at in range(1, path.count("/") + 1))):
            continue
        entry = matcher.first(path, folder)
        if entry:
            covered.add(path)
            out.append(Finding(PATH_RULE, rules.severity, path, f"is not allowed in the image (the pattern {entry})"))
        if rules.max_file_mb and item.kind == "file" and item.size > rules.max_file_mb * 1024 * 1024:
            out.append(Finding(SIZE_RULE, rules.severity, path, f"is {item.size / 1048576:.1f} MB, over the limit of {rules.max_file_mb:g} MB"))
    return out
