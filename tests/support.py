"""What the tests share: a copy of the repository to work in, settings for it, a clock that only moves when something sleeps, and a fake runtime."""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, List, Tuple
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from jdub import lifecycle, seed, settings  # noqa: E402  (the path above makes it importable)
from jdub.lock import Lock  # noqa: E402
from jdub.runtime_fake import FakeRuntime  # noqa: E402

PARTS = ("vars", "bundles", "schemas", "live", "examples", "pipelines")
ALL = PARTS + ("src", "scripts", "docs", "core", "lib", "modules", "platform", "overlays", "workspaces")


class Clock:
    """A clock that moves only when something sleeps, so that a wait of five minutes takes no time in a test."""

    def __init__(self) -> None:
        """Start at zero.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.now = 0.0

    def __call__(self) -> float:
        """Tell the time.

        Inputs:
            None.
        Returns:
            Seconds since the start.
        Calls:
            None.
        """
        return self.now

    def sleep(self, seconds: float) -> None:
        """Move the clock on instead of waiting.

        Inputs:
            seconds: how long to wait.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.now += seconds


class Stdin(io.StringIO):
    """Standard input for a test: some text, and an answer to whether it is a terminal."""

    def __init__(self, text: str = "", tty: bool = False) -> None:
        """Keep the text and the answer.

        Inputs:
            text: what a person would type.
            tty: whether to claim to be a terminal.
        Returns:
            Nothing.
        Calls:
            None.
        """
        super().__init__(text)
        self.tty = tty

    def isatty(self) -> bool:
        """Say whether this is a terminal.

        Inputs:
            None.
        Returns:
            The answer given at the start.
        Calls:
            None.
        """
        return self.tty


class Lab:
    """One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it."""

    def __init__(self, parts: Tuple[str, ...] = PARTS, **env: str) -> None:
        """Copy the parts and load the settings with test values.

        Inputs:
            parts: the folders of the repository to copy.
            env: settings to override (JDUB_UP_WAIT=60 ...).
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            Path - builds a filesystem path
            self.root.mkdir
            shutil.copytree - copies a folder tree
            shutil.ignore_patterns
            settings.load
        """
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.root = self.path / "repo"
        self.root.mkdir()
        for part in parts:
            if (REPO / part).is_dir():
                shutil.copytree(REPO / part, self.root / part, ignore=shutil.ignore_patterns("__pycache__"))
        values = {"JDUB_STATE_DIR": str(self.path / "state"), "JDUB_RUNTIME": "fake", "JDUB_UP_WAIT": "30", "JDUB_POLL_SECONDS": "1",
                  "JDUB_SETTLE_SECONDS": "0", "JDUB_ARCH": "amd64", "JDUB_FAKE_STATE": str(self.path / "fake.json")}
        values.update(env)
        self.env = values
        self.cfg = settings.load(self.root, env=values, home=self.path / "home")

    def close(self) -> None:
        """Remove the temporary folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.tmp.cleanup - Remove whatever the run made, quietly, so that a failure half way leaves nothing behind.
        """
        self.tmp.cleanup()

    def cli(self, *argv: str, rt: Any = None, clock: Any = None, stdin: str = "", tty: bool = False, **env: str) -> Tuple[int, str, str]:
        """Run one jdub command in this process, as the command line would, and give what came of it.

        Inputs:
            argv: the words after jdub.
            rt: a runtime to use in place of the one the settings name.
            clock: a Clock to wait with (default: a new one that does not wait).
            stdin: what a person types, if asked.
            tty: whether standard input claims to be a terminal.
            env: settings for this one run, on top of the lab's.
        Returns:
            (the exit code, what it printed, what it printed as an error). A command that argparse refuses gives its exit code 2.
        Calls:
            io.StringIO
            Clock - A clock that moves only when something sleeps, so that a wait of five minutes takes no time in a test.
            mock.patch.dict
            mock.patch
            Stdin - Standard input for a test: some text, and an answer to whether it is a terminal.
            contextlib.redirect_stdout
            contextlib.redirect_stderr
            cli.main
            cli.Hooks
        """
        from jdub import cli
        out, err, clock = io.StringIO(), io.StringIO(), clock or Clock()
        given = dict(self.env, JDUB_ROOT=str(self.root), **env)
        with mock.patch.dict(os.environ, given), mock.patch("sys.stdin", Stdin(stdin, tty)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(argv), cli.Hooks(rt=rt, sleep=clock.sleep, clock=clock))
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else 1
        return code, out.getvalue(), err.getvalue()

    def runtime(self, seeded: bool = True, **more: Any) -> FakeRuntime:
        """Make a fake runtime that holds the images and the k3s system images, as after a seed build.

        Inputs:
            seeded: False leaves the machine empty.
            more: arguments of FakeRuntime (fail, ready_after, never_ready, path).
        Returns:
            The runtime.
        Calls:
            Lock.read
            FakeRuntime
            seed.airgap_path
        """
        refs = list(Lock.read(self.cfg).refs().values()) if seeded else []
        rt = FakeRuntime(images=refs, **more)
        if seeded:
            there = seed.airgap_path(self.cfg)
            there.parent.mkdir(parents=True, exist_ok=True)
            there.write_bytes(b"fake")
        return rt

    def context(self, rt: Any, wanted: str = "A1", name: str = "") -> Tuple[lifecycle.Context, List[str], Clock]:
        """Bring a context together, with a clock that does not wait and a list that keeps the lines shown.

        Inputs:
            rt: the runtime.
            wanted: the variant.
            name: a cluster name other than the profile's.
        Returns:
            (the context, the lines it shows, the clock).
        Calls:
            Clock - A clock that moves only when something sleeps, so that a wait of five minutes takes no time in a test.
            lifecycle.build_context
        """
        lines: List[str] = []
        clock = Clock()
        return lifecycle.build_context(self.cfg, rt, wanted, name, lines.append, clock.sleep, clock), lines, clock
