"""JDUB's settings: the lines of vars/jdub.env, each one overridable for a single run by an environment variable of the same name.

Nothing in JDUB's code holds a port, a name, a time or a limit that a person might want to change. It is a line in vars/jdub.env, and asking
for a key the file does not hold is an error, so a forgotten line is found by the first test that touches it.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional

from jdub import JdubError

FILE = "jdub.env"


class SettingError(JdubError):
    """A setting is missing or does not have the form it needs."""


def root_folder() -> Path:
    """Find the folder of the JDUB files: JDUB_ROOT when it is set, else the folder above src.

    Inputs:
        None.
    Returns:
        The folder.
    Calls:
        os.environ.get - reads an environment variable
        Path - builds a filesystem path
    """
    given = os.environ.get("JDUB_ROOT")
    return Path(given).resolve() if given else Path(__file__).resolve().parents[2]


def read_env(path: Path) -> Dict[str, str]:
    """Read KEY=VALUE lines, ignoring comments (a # and what follows it) and blank lines.

    Inputs:
        path: the file; a missing file gives an empty result.
    Returns:
        The settings found, in file order.
    Calls:
        None.
    """
    found: Dict[str, str] = {}
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = raw.split("#", 1)[0].partition("=")
            if sep and key.strip():
                found[key.strip()] = value.strip().strip('"')
    return found


class Settings:
    """The settings of one run, read through typed getters that fail loudly when a line is missing."""

    def __init__(self, values: Mapping[str, str], root: Path, home: Optional[Path] = None, explicit: Iterable[str] = ()) -> None:
        """Keep the values and the folders they are relative to.

        Inputs:
            values: the settings.
            root: the JDUB folder.
            home: the person's home folder (default: the real one).
            explicit: the names a person set for this run, with an environment variable or a flag: no file of the configuration changes them.
        Returns:
            Nothing.
        Calls:
            Path.home
        """
        self.values = dict(values)
        self.root = root
        self.home = home or Path.home()
        self.explicit: FrozenSet[str] = frozenset(explicit)

    def pin(self, key: str, value: str) -> None:
        """Set a setting for this run from a flag, so that no file of the configuration changes it.

        Inputs:
            key: the name.
            value: the text.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.values[key] = value
        self.explicit = self.explicit | {key}

    def overlay(self, lines: Mapping[str, str]) -> "Settings":
        """Make the settings of one cluster: lines of its configuration on top of these settings.

        A name that a person set for this run, with an environment variable or a flag, is left as it is.

        Inputs:
            lines: names of vars/jdub.env and the text each one is given.
        Returns:
            A new Settings, or this one when nothing changes; this one is never changed. A name that vars/jdub.env does not hold is an error.
        Calls:
            SettingError - A setting is missing or does not have the form it needs.
            Settings - The settings of one run, read through typed getters that fail loudly when a line is missing.
        """
        values = dict(self.values)
        for key, text in lines.items():
            if key not in values:
                raise SettingError(f"the setting {key} is not in vars/{FILE}; add the line (the file lists every setting JDUB reads)")
            if key not in self.explicit:
                values[key] = text
        return self if values == self.values else Settings(values, self.root, self.home, self.explicit)

    def get(self, key: str) -> str:
        """Give one setting as text.

        Inputs:
            key: the name, for example JDUB_RUNTIME.
        Returns:
            The text, which may be empty.
        Calls:
            SettingError - A setting is missing or does not have the form it needs.
        """
        if key not in self.values:
            raise SettingError(f"the setting {key} is not in vars/{FILE}; add the line (the file lists every setting JDUB reads)")
        return self.values[key]

    def as_int(self, key: str, low: Optional[int] = None, high: Optional[int] = None) -> int:
        """Give one setting as a whole number inside optional limits.

        Inputs:
            key: the name.
            low: the smallest allowed value.
            high: the largest allowed value.
        Returns:
            The number.
        Calls:
            self.get - Give one setting as text.
            SettingError - A setting is missing or does not have the form it needs.
        """
        text = self.get(key)
        try:
            number = int(text)
        except ValueError:
            raise SettingError(f"{key} must be a whole number, and it is {text!r}") from None
        if (low is not None and number < low) or (high is not None and number > high):
            raise SettingError(f"{key} must be between {low} and {high}, and it is {number}")
        return number

    def as_bool(self, key: str) -> bool:
        """Give one setting as yes or no: 1, true or yes mean yes; 0, false, no or nothing mean no.

        Inputs:
            key: the name.
        Returns:
            The truth value.
        Calls:
            self.get - Give one setting as text.
            SettingError - A setting is missing or does not have the form it needs.
        """
        text = self.get(key).strip().lower()
        if text in ("1", "true", "yes", "on"):
            return True
        if text in ("", "0", "false", "no", "off"):
            return False
        raise SettingError(f"{key} must be 1 or 0, and it is {text!r}")

    def words(self, key: str) -> List[str]:
        """Give one setting as a list of words separated by spaces.

        Inputs:
            key: the name.
        Returns:
            The words (an empty list for an empty setting).
        Calls:
            self.get - Give one setting as text.
        """
        return self.get(key).split()

    def items(self, key: str) -> List[str]:
        """Give one setting as a list of items separated by commas, each trimmed.

        Inputs:
            key: the name.
        Returns:
            The items (an empty list for an empty setting).
        Calls:
            self.get - Give one setting as text.
        """
        return [part.strip() for part in self.get(key).split(",") if part.strip()]

    def state_dir(self) -> Path:
        """Give the folder where JDUB keeps what a cluster needs between runs.

        That is its kubeconfig, its keys and the seed.

        Inputs:
            None.
        Returns:
            JDUB_STATE_DIR when it is set, else .jdub in the person's home folder.
        Calls:
            self.get - Give one setting as text.
            Path - builds a filesystem path
        """
        given = self.get("JDUB_STATE_DIR")
        return Path(given).expanduser() if given else self.home / ".jdub"


def load(root: Optional[Path] = None, env: Optional[Mapping[str, str]] = None, home: Optional[Path] = None) -> Settings:
    """Read vars/jdub.env and let the environment override its lines.

    Inputs:
        root: the JDUB folder (default: root_folder()).
        env: the environment to read overrides from (default: the real one).
        home: the person's home folder (default: the real one).
    Returns:
        The Settings. Only keys the file holds can be overridden, so a typo in a variable name does nothing, and the first test says so.
    Calls:
        root_folder - Find the folder of the JDUB files: JDUB_ROOT when it is set, else the folder above src.
        read_env - Read KEY=VALUE lines, ignoring comments (a # and what follows it) and blank lines.
        SettingError - A setting is missing or does not have the form it needs.
        Settings - The settings of one run, read through typed getters that fail loudly when a line is missing.
    """
    folder = root or root_folder()
    values = read_env(folder / "vars" / FILE)
    if not values:
        raise SettingError(f"vars/{FILE} was not found or is empty in {folder}")
    source = os.environ if env is None else env
    given = [key for key in values if key in source]
    for key in given:
        values[key] = str(source[key])
    return Settings(values, folder, home, given)
