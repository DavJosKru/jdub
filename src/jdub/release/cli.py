"""The command `jdub release`: gather the tools, make the release folder from a seed, sign it, read one the way the installer does, put it on GitHub, make the signing key, name the public key."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

from jdub import JdubError
from jdub.release import build, check, publish, sign, tools_part
from jdub.settings import Settings

ACTIONS = ("build", "check", "fingerprint", "sign", "publish", "keygen", "tools")


def place(cfg: Settings, given: str, name: str, env: Mapping[str, str]) -> Path:
    """Find a folder or file the person named, or the one vars/release.env names for it.

    Inputs:
        cfg: the settings.
        given: what the person typed; a name that is not absolute is from the folder they are in.
        name: the line of vars/release.env to use when they typed nothing (RELEASE_OUT or RELEASE_PUBLIC_KEY); it is from the repository folder.
        env: the environment, whose RELEASE_* names replace lines.
    Returns:
        The path.
    Calls:
        Path - builds a filesystem path
        build.conf - Read the settings of the release build from vars/release.env.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    if given:
        return Path(given).expanduser()
    line = build.conf(cfg, env).get(name)
    if not line:
        raise JdubError(f"vars/release.env does not give {name}, and none was named")
    return cfg.root / line


def execute(cfg: Settings, args: Any, emit: Callable[[str], None], env: Optional[Mapping[str, str]] = None) -> int:
    """Run one action of `jdub release`.

    Inputs:
        cfg: the settings.
        args: the parsed words: action, folder, seed (a list), out, tools, expect_version, commit, fingerprint, require_signature, tag, repo.
        emit: shows a line.
        env: the environment; None takes the real one.
    Returns:
        0 when it went well; 1 when a release that was read has a problem. An action that cannot be done raises JdubError.
    Calls:
        build.build - Make the release folder and check it the way the installer will.
        Path - builds a filesystem path
        place - Find a folder or file the person named, or the one vars/release.env names for it.
        tools_part.gather
        tools_part.versions
        build.conf
        sign.sign - Sign SHA256SUMS of a release and check the signature the way a computer with no network will.
        publish.publish - Put a release folder on GitHub: a draft, then a check that every file arrived whole, then public.
        sign.keygen - Make the key pair that signs releases, keep the private half in a folder of its own, copy the public half where releases look for it.
        Path.home
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        check.fingerprint - Name a public key by the SHA-256 of its file: what a person compares with the fingerprint that is published apart from the release.
        check.check - Read a release folder the way the installer does.
    """
    env = os.environ if env is None else env
    if args.action == "build":
        build.build(cfg, [Path(item).expanduser() for item in args.seed], place(cfg, args.out, "RELEASE_OUT", env), emit, args.expect_version, args.commit, env,
                    tools=Path(args.tools).expanduser() if args.tools else None)
        return 0
    if args.action == "tools":
        folder = place(cfg, args.folder, "RELEASE_TOOLS_OUT", env)
        info = tools_part.gather(cfg, folder, tools_part.versions(build.conf(cfg, env)), emit)
        emit(f"the tools are in {folder}: {len(info['programs'])} programs and {len(info['wheels'])} wheels for Python {' '.join(info['python']) or 'none'}. "
             f"'jdub release build --tools {folder}' puts them into a release")
        return 0
    if args.action == "sign":
        sign.sign(cfg, place(cfg, args.folder, "RELEASE_OUT", env), env, emit)
        return 0
    if args.action == "publish":
        emit(f"published: {publish.publish(place(cfg, args.folder, 'RELEASE_OUT', env), args.tag, args.repo, env, emit)}")
        return 0
    if args.action == "keygen":
        sign.keygen(cfg, Path(args.folder).expanduser() if args.folder else Path.home() / sign.KEY_FOLDER, place(cfg, "", "RELEASE_PUBLIC_KEY", env), env, emit)
        return 0
    if args.action == "fingerprint":
        key = place(cfg, args.folder, "RELEASE_PUBLIC_KEY", env)
        if not key.is_file():
            raise JdubError(f"{key} is not there: make the pair with 'jdub release keygen' and keep the private half secret (docs/dev/RELEASE.md)")
        prints = check.fingerprint(key)
        emit(f"fingerprint of {key}: {prints[:16]}")
        emit(f"in full: {prints}")
        emit("publish it apart from the release (the website, the release notes of another place): people compare it with what the installer prints")
        return 0
    folder = place(cfg, args.folder, "RELEASE_OUT", env)
    if not folder.is_dir():
        raise JdubError(f"{folder} is not a folder: name the release folder, or make one with 'jdub release build'")
    problems, notes = check.check(folder, args.fingerprint, args.require_signature)
    for line in problems:
        emit(f"problem: {line}")
    for line in notes:
        emit(f"note: {line}")
    emit(f"{folder}: " + ("this release checks out" if not problems else f"{len(problems)} problem(s): do not install it"))
    return 1 if problems else 0
