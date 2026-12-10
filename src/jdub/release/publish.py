"""Putting a release folder on GitHub: as a draft first, checked file by file, and public only when every file has arrived whole."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping

from jdub import JdubError
from jdub.release import MANIFEST, check

Run = Callable[..., Any]
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,60}")
REPO = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")


def gh_call(gh: str, words: List[str], env: Mapping[str, str], run: Run) -> str:
    """Run one gh command and give what it printed.

    Inputs:
        gh: the gh program.
        words: its words.
        env: the environment, which holds the token (GH_TOKEN).
        run: how to run a program.
    Returns:
        What gh printed.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
    """
    done = run([gh, *words], capture_output=True, text=True, check=False, env=dict(env))
    if done.returncode != 0:
        said = ((done.stderr or "").strip() or (done.stdout or "").strip()).splitlines()
        raise JdubError(f"gh {' '.join(words[:2])} failed: {said[-1] if said else 'it said nothing'}")
    return done.stdout or ""


def lines_of(text: str) -> List[Dict[str, Any]]:
    """Read what gh printed when it was asked for one JSON object on each line.

    Inputs:
        text: the output.
    Returns:
        The objects.
    Calls:
        json.loads - parses JSON text
    """
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def found(gh: str, repo: str, tag: str, env: Mapping[str, str], run: Run) -> List[Dict[str, Any]]:
    """List the releases of the repository that carry a tag, drafts too.

    Inputs:
        gh: the gh program.
        repo: OWNER/NAME.
        tag: the tag, which is a plain word (it is written into the filter).
        env: the environment.
        run: how to run a program.
    Returns:
        For each: id, draft and url.
    Calls:
        lines_of - Read what gh printed when it was asked for one JSON object on each line.
        gh_call - Run one gh command and give what it printed.
    """
    keep = f'.[] | select(.tag_name == "{tag}") | {{id: .id, draft: .draft, url: .html_url}}'
    return lines_of(gh_call(gh, ["api", f"repos/{repo}/releases", "--paginate", "--jq", keep], env, run))


def arrived(gh: str, repo: str, number: Any, env: Mapping[str, str], run: Run) -> Dict[str, Dict[str, Any]]:
    """List the files the forge holds for a release.

    Inputs:
        gh: the gh program.
        repo: OWNER/NAME.
        number: the id of the release.
        env: the environment.
        run: how to run a program.
    Returns:
        Name to {name, size, state}.
    Calls:
        gh_call - Run one gh command and give what it printed.
        lines_of - Read what gh printed when it was asked for one JSON object on each line.
    """
    text = gh_call(gh, ["api", f"repos/{repo}/releases/{number}", "--jq", ".assets[] | {name: .name, size: .size, state: .state}"], env, run)
    return {item["name"]: item for item in lines_of(text)}


def differences(wanted: Mapping[str, int], got: Mapping[str, Dict[str, Any]]) -> List[str]:
    """Say how the files on the forge differ from the files of the folder.

    Inputs:
        wanted: name to size of each file of the folder.
        got: what the forge holds, as arrived gives it.
    Returns:
        One sentence for each file that is missing, extra, the wrong size or not fully uploaded; empty when they agree.
    Calls:
        None.
    """
    said = [f"{name} did not arrive" for name in sorted(set(wanted) - set(got))] + [f"{name} is not a file of the folder" for name in sorted(set(got) - set(wanted))]
    for name in sorted(set(wanted) & set(got)):
        if got[name].get("size") != wanted[name] or got[name].get("state") != "uploaded":
            said.append(f"{name} is {got[name].get('size')} bytes ({got[name].get('state')}) and should be {wanted[name]}")
    return said


def notes_text(made: Mapping[str, Any]) -> str:
    """Write the text on the page of the release.

    Inputs:
        made: what RELEASE.json says.
    Returns:
        The text: what the files are and how to set JDUB up from them. The fingerprint of the key is not in it: it is published apart.
    Calls:
        None.
    """
    unscanned = any(not (entry.get("assurance") or {}).get("scanned") for entry in made.get("seeds", []))
    return (f"JDUB {made['version']} (milestone {made['milestone']}): everything needed to set JDUB up on a computer that has no internet.\n\n"
            "Download every file of this release into one empty folder, then run\n\n    bash jdub-setup.sh --fingerprint THE-DIGITS\n\n"
            "THE-DIGITS is the fingerprint of the signing key as it is published apart from this page (docs/dev/RELEASE.md says where). "
            "`bash jdub-setup.sh --check` only looks and changes nothing. The installer checks every file against SHA256SUMS and the signature of that list, uses no network and no root.\n"
            + ("\nThe images of the seed are pinned by digest and nothing more: not scanned, not hardened (the release gate that does these is milestone M8).\n" if unscanned else ""))


def publish(folder: Path, tag: str, repo: str, env: Mapping[str, str], emit: Callable[[str], None], run: Run = subprocess.run) -> str:
    """Put a release folder on GitHub: a draft, then a check that every file arrived whole, then public.

    A folder that does not check out, that is not signed, or whose version the tag does not name is not put there. A release that is already public is never replaced,
    and a draft left by an earlier try is removed first. When a file did not arrive whole the release stays a draft and the way to try again is said.

    Inputs:
        folder: the release folder.
        tag: the tag of the commit; empty means v and the version of the folder.
        repo: OWNER/NAME; empty means GITHUB_REPOSITORY.
        env: the environment, which holds the token (GH_TOKEN) and the PATH to find gh in.
        emit: shows a line.
        run: how to run a program.
    Returns:
        The address of the public release.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        check.check - Read a release folder the way the installer does.
        json.loads - parses JSON text
        TAG.fullmatch
        REPO.fullmatch
        shutil.which - finds a program on PATH
        found - List the releases of the repository that carry a tag, drafts too.
        gh_call - Run one gh command and give what it printed.
        tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
        Path - builds a filesystem path
        notes_text - Write the text on the page of the release.
        differences - Say how the files on the forge differ from the files of the folder.
        arrived - List the files the forge holds for a release.
    """
    if not folder.is_dir():
        raise JdubError(f"{folder} is not a folder: name the release folder, or make one with 'jdub release build'")
    problems, _ = check.check(folder, "", True)
    if problems:
        raise JdubError("the folder does not check out, and a release that does not is not put on the forge: " + "; ".join(problems[:3]) + " ('jdub release check' says all of it)")
    made = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    tag, repo = tag or f"v{made['version']}", repo or env.get("GITHUB_REPOSITORY", "")
    if not TAG.fullmatch(tag) or tag.removeprefix("v") != made["version"]:
        raise JdubError(f"the tag {tag} does not name version {made['version']}, the version of this folder: tag the commit v{made['version']}")
    if not REPO.fullmatch(repo):
        raise JdubError("name the repository as OWNER/NAME: --repo, or GITHUB_REPOSITORY in the environment")
    gh = shutil.which("gh", path=env.get("PATH"))
    if not gh:
        raise JdubError("gh, the GitHub command line, is not installed here (the machines of GitHub have it): install it and give it a token (GH_TOKEN), or upload the files by hand")
    earlier = found(gh, repo, tag, env, run)
    if any(not item["draft"] for item in earlier):
        raise JdubError(f"a release for {tag} is already public: a public release is never replaced; fix what is wrong in a new version")
    for item in earlier:
        gh_call(gh, ["api", "-X", "DELETE", f"repos/{repo}/releases/{item['id']}"], env, run)
        emit(f"removed the unfinished draft of {tag} that an earlier try left")
    files = sorted(path for path in folder.iterdir() if path.is_file())
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "notes.md").write_text(notes_text(made), encoding="utf-8")
        words = ["release", "create", tag, "--repo", repo, "--draft", "--verify-tag", "--title", f"JDUB {made['version']}", "--notes-file", str(Path(tmp) / "notes.md")]
        gh_call(gh, words + (["--prerelease"] if made["version"].startswith("0.") else []) + [str(path) for path in files], env, run)
    drafts = [item for item in found(gh, repo, tag, env, run) if item["draft"]]
    if len(drafts) != 1:
        raise JdubError(f"the forge shows {len(drafts)} drafts of {tag} after the upload and there should be one: look at the releases page and delete the extra ones")
    wrong = differences({path.name: path.stat().st_size for path in files}, arrived(gh, repo, drafts[0]["id"], env, run))
    if wrong:
        raise JdubError(f"the draft of {tag} is not the folder, so it was left a draft ({drafts[0]['url']}): " + "; ".join(wrong[:5]) + ". Run this again: it removes the draft first")
    emit(f"{len(files)} files are on the draft of {tag} and each is whole")
    gh_call(gh, ["api", "-X", "PATCH", f"repos/{repo}/releases/{drafts[0]['id']}", "-F", "draft=false"], env, run)
    public = [item for item in found(gh, repo, tag, env, run) if not item["draft"]]
    return public[0]["url"] if public else f"the releases of {repo}"
