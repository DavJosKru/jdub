"""`jdub fleet check`: read the two files of a folder, check them, and say what was found."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Tuple

from jdub import JdubError, yamlish
from jdub.fleet import data, report
from jdub.fleet.check import check
from jdub.settings import Settings

FILES = ("fleet.yaml", "segments.yaml")


def read_file(path: Path) -> Tuple[Any, int]:
    """Read one of the two files and count its lines.

    Inputs:
        path: the file.
    Returns:
        (what it holds, the number of lines). A file that is missing or is not YAML this reader takes is an error that names it.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        yamlish.loads - Read YAML text.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise JdubError(f"{path.name} is not in {path.parent}: the folder holds fleet.yaml and segments.yaml, or name another folder") from None
    try:
        return yamlish.loads(text), len(text.splitlines())
    except yamlish.YamlError as bad:
        raise JdubError(f"{path.name} is not YAML that JDUB reads: {bad}") from None


def run(cfg: Settings, folder: str, say: Callable[[str], None]) -> int:
    """Check the two files of a folder and say what was found.

    Nothing is written and no cluster is touched.

    Inputs:
        cfg: the settings.
        folder: the folder that holds fleet.yaml and segments.yaml (empty: the one JDUB_FLEET_DIR names, from the JDUB folder).
        say: shows a line.
    Returns:
        0 when no error was found, else 1; notes do not change it.
    Calls:
        Path - builds a filesystem path
        read_file - Read one of the two files and count its lines.
        data.load - Read the rules, the catalogue and the two schemas, check them against themselves and bring them together.
        check - Check fleet.yaml and segments.yaml, each alone and then against each other.
        report.render - Write the whole answer of `jdub fleet check`.
    """
    where = Path(folder).expanduser() if folder else cfg.root / cfg.get("JDUB_FLEET_DIR")
    docs, lines = {}, {}
    for name in FILES:
        docs[name], lines[name] = read_file(where / name)
    rules = data.load(cfg)
    result = check(rules, docs["fleet.yaml"], docs["segments.yaml"], lines)
    for line in report.render(rules, docs["fleet.yaml"], docs["segments.yaml"], result, lines):
        say(line)
    return 1 if result.errors else 0
