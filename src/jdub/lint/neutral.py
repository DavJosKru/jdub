"""The provider-neutral check: nothing above the adapters names a cloud provider."""
from __future__ import annotations

import re
from typing import List

from jdub import lint
from jdub.settings import Settings

NAME = "neutral"


def check(cfg: Settings) -> List[str]:
    """Look for provider words in the files above the adapters.

    Inputs:
        cfg: the settings.
    Returns:
        One problem for each line that names a provider. The adapters (the machines of one provider) are where those words belong.
    Calls:
        lint.config - Read the settings of the checks.
        re.compile - compiles a regular expression
        re.escape
        lint.files - List the text files of the repository that match patterns, skipping the folders no check enters.
        lint.relative - Write a path as the check messages show it.
    """
    conf = lint.config(cfg)
    words = re.compile(r"\b(" + "|".join(re.escape(w) for w in conf["LINT_PROVIDER_WORDS"].split()) + r")\b", re.IGNORECASE)
    problems = []
    for path in lint.files(cfg, conf["LINT_NEUTRAL_PATHS"].split()):
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            found = words.search(line)
            if found:
                problems.append(f"{lint.relative(cfg, path)}:{number}: names a provider ({found.group(1)}); only an adapter may")
    return problems
