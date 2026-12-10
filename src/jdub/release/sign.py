"""Signing the list of hashes of a release with cosign, and making the key pair that does it: the one job of cosign in JDUB."""
from __future__ import annotations

import getpass
import shutil
import subprocess
from pathlib import Path
from typing import Callable, List, Mapping

from jdub import JdubError, toolbox
from jdub.release import KEY, SIGNATURE, SUMS, check
from jdub.settings import Settings

# cosign 3 still makes this signature with flags it has marked deprecated; older versions know only the second form. Neither writes to a transparency log:
# a computer with no network must be able to check the signature, and OpenSSL does (docs/dev/RELEASE.md).
FLAGS = (["--use-signing-config=false", "--new-bundle-format=false", "--tlog-upload=false"], ["--tlog-upload=false"])
KEY_FOLDER = ".jdub-release-keys"
PRIVATE = "cosign.key"
Run = Callable[..., "subprocess.CompletedProcess[str]"]


def find(cfg: Settings, env: Mapping[str, str]) -> str:
    """Find cosign: on the path, else where `jdub ci tools cosign` puts it.

    Inputs:
        cfg: the settings.
        env: the environment.
    Returns:
        The program's path.
    Calls:
        shutil.which - finds a program on PATH
        toolbox.home - Name the folder where the tools are kept between runs.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    found = shutil.which("cosign", path=env.get("PATH")) or ""
    kept = toolbox.home(cfg, env) / "bin" / "cosign"
    if not found and kept.is_file():
        found = str(kept)
    if not found:
        raise JdubError("cosign is not here: put it on this computer with './jdub ci tools cosign' (the pipeline's own copy, checked against a hash)")
    return found


def sign(cfg: Settings, folder: Path, env: Mapping[str, str], emit: Callable[[str], None], run: Run = subprocess.run) -> None:
    """Sign SHA256SUMS of a release and check the signature the way a computer with no network will.

    Inputs:
        cfg: the settings.
        folder: the release folder: SHA256SUMS and the public key cosign.pub are in it.
        env: the environment; COSIGN_PRIVATE_KEY holds the key (its text, not a file) and COSIGN_PASSWORD its password.
        emit: shows a line.
        run: starts a program (tests replace it).
    Returns:
        Nothing. SHA256SUMS.sig is written. A signature that OpenSSL does not accept against cosign.pub is taken away again and is an error.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        find - Find cosign: on the path, else where `jdub ci tools cosign` puts it.
        check.signature_problem - Check the signature of the list of hashes with the public key of the release.
        check.fingerprint - Name a public key by the SHA-256 of its file.
    """
    for name in (SUMS, KEY):
        if not (folder / name).is_file():
            raise JdubError(f"{folder / name} is not there: sign a folder that 'jdub release build' made, with release/cosign.pub made by 'jdub release keygen'")
    if not env.get("COSIGN_PRIVATE_KEY"):
        raise JdubError("COSIGN_PRIVATE_KEY is not set: it holds the text of the private key (the secret of the repository, on a forge); COSIGN_PASSWORD holds its password")
    cosign, last = find(cfg, env), ""
    for flags in FLAGS:
        done = run([cosign, "sign-blob", "--yes", "--key", "env://COSIGN_PRIVATE_KEY", *flags, "--output-signature", str(folder / SIGNATURE), str(folder / SUMS)],
                   capture_output=True, text=True, check=False, env=dict(env))
        if done.returncode == 0:
            break
        lines = (done.stderr or done.stdout or "").strip().splitlines()
        last = lines[-1] if lines else "no message"
    else:
        raise JdubError(f"cosign could not sign: {last}")
    bad = check.signature_problem(folder)
    if bad:
        (folder / SIGNATURE).unlink(missing_ok=True)
        raise JdubError(f"{bad}. Is {KEY} the public half of COSIGN_PRIVATE_KEY? The signature was taken away again")
    emit(f"signed {folder / SUMS}: the signature is {folder / SIGNATURE}, made with the key {check.fingerprint(folder / KEY)[:16]}")


def keygen(cfg: Settings, where: Path, public: Path, env: Mapping[str, str], emit: Callable[[str], None], ask: Callable[[str], str] = getpass.getpass,
           run: Run = subprocess.run) -> List[str]:
    """Make the key pair that signs releases.

    The private half stays in a folder of its own, and the public half is copied where releases look for it.

    Inputs:
        cfg: the settings.
        where: the folder for the key pair; only its owner can open it.
        public: where the public key is copied (RELEASE_PUBLIC_KEY, from the repository folder).
        env: the environment; COSIGN_PASSWORD, when set, is the password (else it is asked for).
        emit: shows a line.
        ask: asks for a password without showing it (tests replace it).
        run: starts a program (tests replace it).
    Returns:
        The lines of what to do next, which are also emitted.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        find - Find cosign: on the path, else where `jdub ci tools cosign` puts it.
        shutil.copyfile - copies a file
        check.fingerprint - Name a public key by the SHA-256 of its file.
    """
    if (where / PRIVATE).exists():
        raise JdubError(f"{where / PRIVATE} already exists: keep using it, or move it away to make a new pair")
    password = env.get("COSIGN_PASSWORD") or ask("Choose a password for the new signing key (it becomes the secret COSIGN_PASSWORD): ")
    if not password:
        raise JdubError("the password must not be empty")
    cosign = find(cfg, env)
    where.mkdir(parents=True, exist_ok=True)
    where.chmod(0o700)
    done = run([cosign, "generate-key-pair"], cwd=str(where), capture_output=True, text=True, check=False, env={**env, "COSIGN_PASSWORD": password})
    if done.returncode != 0 or not (where / KEY).is_file():
        raise JdubError("cosign could not make the key pair: " + ((done.stderr or done.stdout or "").strip().splitlines() or ["no message"])[-1])
    public.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(where / KEY, public)
    prints = check.fingerprint(public)[:16]
    lines = [f"The key pair is in {where}; the public half is copied to {public}.",
             f"  1. Commit {public}, before the first release is built.",
             f"  2. Secret COSIGN_PRIVATE_KEY of the repository = the whole content of {where / PRIVATE}",
             "  3. Secret COSIGN_PASSWORD of the repository = the password you chose",
             f"  4. Keep a backup of {where / PRIVATE} somewhere safe and private, then remove it from this computer. Whoever holds it can publish releases that people accept;",
             "     if it is lost you make a new pair and publish its fingerprint again.",
             f"  5. Publish the fingerprint where people can read it, apart from the release: {prints}"]
    for line in lines:
        emit(line)
    return lines
