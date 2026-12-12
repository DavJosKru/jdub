"""What the checks of an image report: a finding with its severity, the lines of the log and the SARIF file."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Mapping, Optional

RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}                 # how bad a finding is
LEVEL = {"critical": "error", "high": "error", "medium": "warning", "low": "note", "info": "note"}    # the word SARIF has for each
OFF = ("", "off", "no", "none", "false", "0")           # the words that switch a rule off
SHOWN = 40                                              # findings the log lists (all of them are in the report)


@dataclass(frozen=True)
class Finding:
    """One thing that breaks a rule: the rule, how bad it is, where it is and what is wrong. The text never holds a value of the image."""

    rule: str
    severity: str
    where: str
    message: str


def severity_of(settings: Mapping[str, str], name: str) -> Optional[str]:
    """Read how severe a rule is.

    Inputs:
        settings: the settings of vars/ci.env.
        name: the setting of the rule.
    Returns:
        The severity (info, low, medium, high or critical), or None when the rule is off or the setting is missing.
    Calls:
        ValueError
    """
    value = settings.get(name, "").strip().lower()
    if value in OFF:
        return None
    if value not in RANK:
        raise ValueError(f"{name} must be one of {', '.join(RANK)} or off (it says '{value}')")
    return value


def failing(found: List[Finding], settings: Mapping[str, str]) -> List[Finding]:
    """Pick the findings that fail a job.

    Inputs:
        found: the findings.
        settings: the settings of vars/ci.env (IMAGE_RULES_FAIL: the mildest severity that fails; high when it is missing).
    Returns:
        The findings at that severity or above.
    Calls:
        severity_of - Read how severe a rule is.
    """
    least = severity_of(settings, "IMAGE_RULES_FAIL") or "high"
    return [one for one in found if RANK[one.severity] >= RANK[least]]


def lines(tool: str, found: List[Finding], failed: int) -> List[str]:
    """Write what a check found, for the log.

    Inputs:
        tool: the job's name.
        found: all the findings.
        failed: how many of them fail the job.
    Returns:
        A line for each of the first findings (severity, rule, place, what: never a value) and a line with the counts.
    Calls:
        None.
    """
    rows = sorted(found, key=lambda one: (-RANK[one.severity], one.rule, one.where))
    out = [f"  {one.severity:<8} {one.rule}  {one.where}  {one.message}" for one in rows[:SHOWN]]
    if len(rows) > SHOWN:
        out.append(f"  ... and {len(rows) - SHOWN} more (all of them are in the report)")
    out.append(f"{tool}: {len(found)} found, {failed} of them fail the job")
    return out


def sarif(tool: str, found: List[Finding]) -> str:
    """Write the findings as a SARIF file.

    Inputs:
        tool: the job's name.
        found: the findings.
    Returns:
        The text of the file: each finding with its rule, its level, its place and its message.
    Calls:
        json.dumps - writes JSON text
    """
    rules = [{"id": rule, "name": rule} for rule in sorted({one.rule for one in found})]
    results = [{"ruleId": one.rule, "level": LEVEL[one.severity], "message": {"text": one.message}, "properties": {"severity": one.severity},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": one.where}}}]}
               for one in sorted(found, key=lambda one: (one.rule, one.where))]
    document = {"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0", "runs": [{"tool": {"driver": {"name": tool, "rules": rules}}, "results": results}]}
    return json.dumps(document, indent=2) + "\n"
