"""The standards check: the data behind the apps page and the FedRAMP page is sound, and the two pages are what the data makes."""
from __future__ import annotations

from typing import List

from jdub import JdubError
from jdub.settings import Settings
from jdub.standards import verify

NAME = "standards"


def check(cfg: Settings) -> List[str]:
    """Check the data files of docs/data and the two pages made from them.

    Inputs:
        cfg: the settings.
    Returns:
        The problems: a control that is not in NIST's catalog, a link that was not opened or is not used, a row that has nothing to refer to, a count
        that does not add up, or a page that differs from what the data makes. A repository without the data files has nothing to check.
    Calls:
        verify.everything - Check the data, and when it is sound, the two pages.
    """
    try:
        return verify.everything(cfg.root)
    except JdubError as bad:
        return [str(bad)]
