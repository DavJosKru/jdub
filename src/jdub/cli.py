"""The `jdub` command line: it reads the words, picks the container runtime, and calls the module that does the work.

Every failure is one line on the error output, `jdub: COMMAND failed: WHY`, and exit code 1; a command that does not exist ends with 2.
SAM's JDUB button depends on exactly that, and on `up`, `down`, `destroy`, `docs --path`, `open pipeline --print` and `test run`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from jdub import NOT_YET, VERSION, JdubError, NotYet, accept, clusters, lifecycle, measure, seed, settings, status
from jdub.lock import Lock
from jdub.runtime import CliRuntime
from jdub.runtime_fake import FakeRuntime, fake_download
from jdub.settings import Settings

LATER = {"open": "the pipeline arrives with milestone M2 (Flux and Gitea); until then 'jdub kubectl' works on the cluster",
         "test": "testing an app on the cluster arrives with milestone M9 (SAM integration); until then 'jdub kubectl' works on the cluster"}


@dataclass
class Hooks:
    """What a test may replace: the runtime, the way to wait and tell the time, and the download."""

    rt: Any = None
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    fetch: Optional[Callable[..., str]] = None


def say(line: str) -> None:
    """Show one line of progress at once, so that a program reading the output sees it as it happens.

    Inputs:
        line: the text.
    Returns:
        Nothing.
    Calls:
        None.
    """
    print(line, flush=True)


def warn(line: str) -> None:
    """Show one line on the error output.

    What a program reads from the standard output (kubectl's answer, JSON) then stays clean.

    Inputs:
        line: the text.
    Returns:
        Nothing.
    Calls:
        None.
    """
    print(line, file=sys.stderr, flush=True)


def pick_runtime(cfg: Settings, hooks: Hooks) -> Any:
    """Choose the container runtime: the one given, the one JDUB_RUNTIME names, or the first installed.

    Docker is tried before Podman. A test may give a runtime of its own.

    Inputs:
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        A runtime.CliRuntime, or a runtime_fake.FakeRuntime for 'fake' (a stand-in that shows the flow on a machine with no container runtime).
    Calls:
        FakeRuntime - Docker in a dict: networks, volumes, containers and images, with the answers a real k3s node would give.
        CliRuntime - Docker or Podman, driven through their command line.
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        shutil.which - finds a program on PATH
    """
    if hooks.rt is not None:
        return hooks.rt
    choice = cfg.get("JDUB_RUNTIME")
    if choice == "fake":
        return FakeRuntime(cfg.get("JDUB_FAKE_STATE") or str(cfg.state_dir() / "fake-runtime.json"))
    if choice in ("docker", "podman"):
        return CliRuntime(choice)
    if choice != "auto":
        raise JdubError(f"JDUB_RUNTIME must be auto, docker or podman, and it is {choice!r}")
    for name in ("docker", "podman"):
        if shutil.which(name):
            return CliRuntime(name)
    raise JdubError("neither docker nor podman is installed: install Docker Desktop (or Podman), start it, and try again")


def make_context(args: argparse.Namespace, cfg: Settings, hooks: Hooks, follow: bool = False, emit: Callable[[str], None] = say) -> lifecycle.Context:
    """Bring the runtime, the profile and the adapter together for one command.

    Inputs:
        args: the parsed words.
        cfg: the settings.
        hooks: what a test replaced.
        follow: True for a command that only reads or stops: with no --name it works on the only cluster there is, when the profile's own is not there.
        emit: where the notes of this step go (the error output for a command whose output a program reads).
    Returns:
        The lifecycle.Context.
    Calls:
        lifecycle.build_context
        pick_runtime - Choose the container runtime: the one given, the one JDUB_RUNTIME names, or the first installed.
    """
    return lifecycle.build_context(cfg, pick_runtime(cfg, hooks), getattr(args, "profile", "") or "", getattr(args, "name", "") or "", emit,
                                   hooks.sleep, hooks.clock, follow)


def cmd_up(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Make the cluster, or start it again.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0.
    Calls:
        lifecycle.up
        make_context - Bring the runtime, the profile and the adapter together for one command.
    """
    if args.isolated:
        cfg.pin("JDUB_NETWORK_INTERNAL", "true")
    lifecycle.up(make_context(args, cfg, hooks))
    return 0


def cmd_down(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Stop the cluster and keep its data.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0.
    Calls:
        lifecycle.down
        make_context - Bring the runtime, the profile and the adapter together for one command.
    """
    lifecycle.down(make_context(args, cfg, hooks, True))
    return 0


def cmd_destroy(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Remove the cluster; with --purge remove its data too, after asking.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0.
    Calls:
        make_context - Bring the runtime, the profile and the adapter together for one command.
        sys.stdin.isatty
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        input
        lifecycle.destroy
    """
    ctx = make_context(args, cfg, hooks)
    if args.purge and not args.yes:
        if not sys.stdin.isatty():
            raise JdubError("--purge removes all the cluster's data: run it again with --yes to say you mean it")
        if input(f"This removes the cluster {ctx.name} and all its data. Type yes to go on: ").strip().lower() != "yes":
            raise JdubError("cancelled; nothing was removed")
    lifecycle.destroy(ctx, args.purge)
    return 0


def cmd_status(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Say how the cluster is. The exit code is 0 when it is running and 1 when it is not.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0 or 1.
    Calls:
        status.collect
        make_context - Bring the runtime, the profile and the adapter together for one command.
        status.to_json
        status.render
    """
    try:
        data = status.collect(make_context(args, cfg, hooks, True, warn if args.json else say))
    except JdubError as bad:
        if not args.json:
            raise
        data = {"state": "unknown", "problem": str(bad), "version": VERSION}
    print(status.to_json(data) if args.json else status.render(data))
    return 0 if data["state"] == "running" else 1


def cmd_clusters(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """List the clusters on this computer.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0.
    Calls:
        clusters.collect
        make_context - Bring the runtime, the profile and the adapter together for one command.
        json.dumps - writes JSON text
        clusters.render
    """
    rows = clusters.collect(make_context(args, cfg, hooks))
    print(json.dumps({"clusters": rows}, indent=2) if args.json else clusters.render(rows))
    return 0


def cmd_kubectl(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Run kubectl inside the cluster, so that no kubectl or kubeconfig is needed on this computer.

    Inputs:
        args: the parsed words.
        words: what follows kubectl.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        kubectl's exit code.
    Calls:
        lifecycle.kubectl
        make_context - Bring the runtime, the profile and the adapter together for one command.
    """
    return lifecycle.kubectl(make_context(args, cfg, hooks, True, warn), words or ["get", "nodes"])


def cmd_measure(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Show the memory table of the running cluster.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0, or 1 when the cluster is over its budget.
    Calls:
        measure.collect
        make_context - Bring the runtime, the profile and the adapter together for one command.
        json.dumps - writes JSON text
        measure.render
    """
    data = measure.collect(make_context(args, cfg, hooks, True, warn if args.json else say), args.settle)
    print(json.dumps(data, indent=2) if args.json else measure.render(data))
    return 0 if data["within"] else 1


def cmd_seed(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Build the seed (with internet), load one made elsewhere (without), or say what of it is here.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0, or 1 for 'seed status' when the seed is not complete.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        pick_runtime - Choose the container runtime: the one given, the one JDUB_RUNTIME names, or the first installed.
        Lock.read
        seed.build
        seed.load
        Path - builds a filesystem path
        seed.status
        say - Show one line of progress at once, so that a program reading the output sees it as it happens.
        seed.airgap_path
    """
    if args.action == "load" and not args.folder:
        raise JdubError("'jdub seed load' needs the folder that 'jdub seed build' made: jdub seed load FOLDER")
    rt, lock = pick_runtime(cfg, hooks), Lock.read(cfg)
    if args.action == "build":
        seed.build(cfg, rt, lock, say, hooks.fetch or (fake_download if rt.name == "fake" else seed.download))
    elif args.action == "load":
        seed.load(cfg, rt, lock, Path(args.folder).expanduser(), say)
    else:
        have = seed.status(cfg, rt, lock)
        for key, ref in lock.refs().items():
            say(f"{key:<10}{ref}  {'loaded' if have['images'][key] else 'not on this machine'}")
        say(f"{'k3s system images':<28}{'present' if have['airgap'] else 'missing'} ({seed.airgap_path(cfg)})")
        say(seed.SAYING)
        return 0 if have["ready"] else 1
    return 0


def cmd_accept(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Run the acceptance of the milestone on this computer and write the report.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0 when no check failed, else 1.
    Calls:
        accept.run
        pick_runtime - Choose the container runtime: the one given, the one JDUB_RUNTIME names, or the first installed.
        accept.save
        say - Show one line of progress at once, so that a program reading the output sees it as it happens.
    """
    report = accept.run(cfg, pick_runtime(cfg, hooks), say, args.keep, hooks.sleep, hooks.clock)
    paths = accept.save(cfg, report)
    say("")
    say(report.text())
    say("")
    say("the report is in " + " and ".join(str(p) for p in paths))
    return 0 if report.ok else 1


def cmd_lint(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Run the checks on JDUB's own files: names, links, schemas, provider words and internet use.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0 when every check passes, else 1.
    Calls:
        lint.run
    """
    from jdub import lint
    return lint.run(cfg, args.names, say)


def cmd_ci(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Run JDUB's own pipeline on this computer: its jobs, its tools, the gate and the forge files.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: unused.
    Returns:
        0 when it went well, 1 when a gate job failed, 2 when only a report job found problems, 127 when the tools could not be put here.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        cli.execute
    """
    try:
        from jdub.ci import cli
    except ImportError:
        raise JdubError("this copy of JDUB does not carry the pipeline: it is for the people who build JDUB (the program of a release leaves it out)") from None
    return cli.execute(cfg, args.action, args.names, args.all, args.check, say, images=args.image)


def cmd_tools(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """List the tools that scan, check and sign, put them here, or say which folder they are in.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: unused.
    Returns:
        0 when it went well. A failure is an error that says why.
    Calls:
        toolbox.command
    """
    from jdub import toolbox
    return toolbox.command(cfg, args.action, args.names, args.source, args.json, os.environ, say)


def cmd_release(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Make the release folder, read one the way the installer does, or name the public key of releases.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: unused.
    Returns:
        0 when it went well, 1 when a release that was read has a problem.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        cli.execute
    """
    try:
        from jdub.release import cli
    except ImportError:
        raise JdubError("this copy of JDUB does not carry the release build: it is for the people who build JDUB (a release leaves it out). "
                        "To install a release, run the jdub-setup.sh that comes with it") from None
    return cli.execute(cfg, args, say)


def cmd_docs(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Print the folder of JDUB's guides on the first line, and with no --path the guides in it.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        say - Show one line of progress at once, so that a program reading the output sees it as it happens.
    """
    folder = cfg.root / "docs"
    if not folder.is_dir():
        raise JdubError(f"the folder of guides, {folder}, does not exist")
    say(str(folder))
    if not args.path:
        for guide in sorted(folder.glob("*.md")):
            title = next((line[2:].strip() for line in guide.read_text(encoding="utf-8").splitlines() if line.startswith("# ")), guide.stem)
            say(f"  {guide.name:<30}{title}")
    return 0


def cmd_fleet(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Check fleet.yaml and segments.yaml, or write what the clusters are given from them.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0 when no error was found (and, for render --check, the folder is up to date), else 1.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        command.run
        render.run
    """
    from jdub.fleet import command
    from jdub.fleet.render import command as render
    if args.action == "check":
        if args.out or args.check:
            raise JdubError("--out and --check belong to 'jdub fleet render'")
        return command.run(cfg, args.folder, say)
    return render.run(cfg, args.folder, args.out, args.check, say)


def cmd_config(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Show a cluster's configuration, make a file to change it, check the files, or say where they are.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        0, or 1 for 'check' when a file has a problem.
    Calls:
        configcmd.run
    """
    from jdub import configcmd
    return configcmd.run(cfg, args.action, args.cluster or args.name, args.profile, args.json, say)


def cmd_later(args: argparse.Namespace, words: List[str], cfg: Settings, hooks: Hooks) -> int:
    """Say that a command belongs to a later milestone, in the form SAM shows to the person.

    Inputs:
        args: the parsed words.
        words: unused.
        cfg: the settings.
        hooks: what a test replaced.
    Returns:
        Nothing: it always raises.
    Calls:
        NotYet
    """
    raise NotYet(LATER[args.command])


HANDLERS: Dict[str, Callable[..., int]] = {"up": cmd_up, "down": cmd_down, "destroy": cmd_destroy, "status": cmd_status, "clusters": cmd_clusters,
                                           "kubectl": cmd_kubectl, "measure": cmd_measure, "seed": cmd_seed, "accept": cmd_accept, "lint": cmd_lint, "docs": cmd_docs, "ci": cmd_ci, "tools": cmd_tools, "release": cmd_release,
                                           "fleet": cmd_fleet, "config": cmd_config, "open": cmd_later, "test": cmd_later}


def make_parser() -> argparse.ArgumentParser:
    """Describe every command and option.

    Inputs:
        None.
    Returns:
        The parser.
    Calls:
        argparse.ArgumentParser - builds a command-line parser
    """
    top = argparse.ArgumentParser(prog="jdub", description="JDUB makes a Kubernetes cluster on this computer that needs no internet to run.")
    top.add_argument("--version", action="version", version=f"jdub {VERSION}")
    top.add_argument("--runtime", choices=["auto", "docker", "podman", "fake"], help="the container runtime (default: JDUB_RUNTIME in vars/jdub.env)")
    sub = top.add_subparsers(dest="command", metavar="COMMAND", required=True)

    def named(word: str, help_text: str, cluster: bool = True) -> argparse.ArgumentParser:
        """Add one command, with the options that pick a cluster.

        Inputs:
            word: the command.
            help_text: one line about it.
            cluster: False leaves out --profile and --name.
        Returns:
            Its parser.
        Calls:
            None.
        """
        one = sub.add_parser(word, help=help_text, description=help_text)
        if cluster:
            one.add_argument("--profile", default="", help="standard (one node), local-dev (three nodes) or a profile of yours; default: what the cluster's files or JDUB_PROFILE say, or what it was made as")
            one.add_argument("--name", default="", help="a cluster name other than the profile's, to run a second cluster beside the first; "
                             "without it, status, kubectl, down and measure work on the only cluster there is")
        return one

    named("up", "make the cluster, or start it again").add_argument("--isolated", action="store_true", help="put the cluster on a network with no way out")
    named("down", "stop the cluster and keep its data")
    kill = named("destroy", "remove the cluster (its data is kept unless --purge)")
    kill.add_argument("--purge", action="store_true", help="remove the data too")
    kill.add_argument("--yes", action="store_true", help="do not ask before --purge")
    named("status", "say how the cluster is").add_argument("--json", action="store_true", help="print JSON")
    named("clusters", "list the clusters on this computer", cluster=False).add_argument("--json", action="store_true", help="print JSON")
    named("kubectl", "run kubectl inside the cluster (words after it are kubectl's)")
    mem = named("measure", "show how much memory the cluster uses")
    mem.add_argument("--settle", action="store_true", help="wait first, so that the figures are idle use")
    mem.add_argument("--json", action="store_true", help="print JSON")
    seeds = named("seed", "build the seed with internet, load one without, or say what is here", cluster=False)
    seeds.add_argument("action", choices=["build", "load", "status"])
    seeds.add_argument("folder", nargs="?", default="", help="for load: the folder 'seed build' made")
    named("accept", "run the acceptance of this milestone on this computer", cluster=False).add_argument("--keep", action="store_true", help="leave the last cluster running")
    named("lint", "check JDUB's own files", cluster=False).add_argument("names", nargs="*", help="which checks (default: all)")
    pipe = named("ci", "run JDUB's own pipeline (the checks that run on a forge) on this computer", cluster=False)
    pipe.add_argument("action", choices=["list", "tools", "pin", "job", "pipeline", "gate", "status", "export", "check", "scan"],
                      help="list: the jobs; tools: put the tools here; pin: look up the newest release of each tool and write the lock files (with internet); job NAME: one job; "
                      "pipeline: all of them; gate: judge the results; status: the last run; export: write the forge files; check: is the definition sound; "
                      "scan IMAGE...: scan images that Docker has with NeuVector's scanner (SAM's pipeline does this for the image it builds)")
    pipe.add_argument("names", nargs="*", help="job: the job; pipeline: only these jobs; tools and pin: only these tools; export: github, gitea, gitlab or all; scan: the images")
    pipe.add_argument("--all", action="store_true", help="for list: also the jobs JDUB does not run, and why")
    pipe.add_argument("--check", action="store_true", help="for export: write nothing, and say whether the files are up to date")
    pipe.add_argument("--image", action="store_true", help="for job, pipeline, list and status: also the jobs that scan the images of a release (they need Docker and a network)")
    tool = named("tools", "list the tools that scan, check and sign, put them on this computer, or say where they are", cluster=False)
    tool.add_argument("action", choices=["list", "install", "path"], help="list: the tools and whether they are here; install: put them here; path: the folder to put in front of your PATH")
    tool.add_argument("names", nargs="*", help="install: only these tools (default: all of them)")
    tool.add_argument("--from", dest="source", default="", help="for install: the folder of a release (or its tools file), which a computer with no internet takes the tools from")
    tool.add_argument("--json", action="store_true", help="for list: print JSON")
    rel = named("release", "make the release folder (what a person downloads and installs from), or read one the way the installer does", cluster=False)
    rel.add_argument("action", choices=["build", "check", "fingerprint", "sign", "publish", "keygen", "tools"], help="tools: gather the programs and wheels of the scanners (with internet); "
                     "build: make the folder from a seed; sign: sign its list of hashes; check: read a release folder; "
                     "publish: put a checked folder on GitHub; keygen: make the signing key pair; fingerprint: name the public key")
    rel.add_argument("folder", nargs="?", default="", help="check, sign and publish: the release folder; tools: the folder to gather into; fingerprint: the key file; keygen: the folder for the key pair "
                     "(default: RELEASE_OUT, RELEASE_TOOLS_OUT and RELEASE_PUBLIC_KEY in vars/release.env, and .jdub-release-keys in your home)")
    rel.add_argument("--seed", action="append", default=[], help="for build: a folder 'seed build' made; give it once for each processor family")
    rel.add_argument("--out", default="", help="for build: the folder to make (default: RELEASE_OUT in vars/release.env)")
    rel.add_argument("--tools", default="", help="for build: the folder 'release tools' made; it goes into the release as the tools file (default: a release with no tools file)")
    rel.add_argument("--expect-version", default="", help="for build: stop unless this copy of JDUB is this version (the workflow gives the tag)")
    rel.add_argument("--commit", default="", help="for build: the commit the release is made from (default: ask Git)")
    rel.add_argument("--fingerprint", default="", help="for check: the fingerprint of the public key as it was published apart from the release")
    rel.add_argument("--require-signature", action="store_true", help="for check: a release that is not signed is a problem")
    rel.add_argument("--tag", default="", help="for publish: the tag of the commit (default: v and the version of the folder)")
    rel.add_argument("--repo", default="", help="for publish: the GitHub repository as OWNER/NAME (default: GITHUB_REPOSITORY)")
    named("docs", "print the folder of guides", cluster=False).add_argument("--path", action="store_true", help="print only the folder")
    fleet = named("fleet", "check fleet.yaml and segments.yaml, the two files that say what the clusters are and who may talk to whom, or write what the clusters are given", cluster=False)
    fleet.add_argument("action", choices=["check", "render"])
    fleet.add_argument("folder", nargs="?", default="", help="the folder that holds the two files (default: JDUB_FLEET_DIR in vars/jdub.env)")
    fleet.add_argument("--out", default="", help="for render: the folder to write (default: JDUB_FLEET_OUT in vars/jdub.env)")
    fleet.add_argument("--check", action="store_true", help="for render: write nothing, and say whether the folder is up to date")
    conf = named("config", "show the configuration of a cluster and where each value comes from, make a file to change it, or check the files")
    conf.add_argument("action", choices=["show", "init", "check", "path"], help="show: every value and its file; init: write the cluster's own file; check: check every file; path: the folder of your files")
    conf.add_argument("cluster", nargs="?", default="", help="the cluster (the same as --name)")
    conf.add_argument("--json", action="store_true", help="for show: print JSON")
    opened = named("open", "open a part of the platform in a browser", cluster=False)
    opened.add_argument("what", choices=["pipeline"])
    opened.add_argument("--print", action="store_true", dest="show")
    run = named("test", "test an app on the cluster", cluster=False)
    run.add_argument("action", choices=["run"])
    run.add_argument("--project", default="")
    run.add_argument("--json", action="store_true")
    return top


def split_kubectl(argv: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Cut the words after `kubectl` off, so that kubectl's own options are never read as JDUB's.

    Inputs:
        argv: the words after the program name.
    Returns:
        (the words JDUB reads, the words kubectl gets). Only --name may follow kubectl as a JDUB option.
    Calls:
        None.
    """
    words = list(argv)
    start = 0
    while start < len(words) and words[start].startswith("-"):
        start += 2 if words[start] == "--runtime" else 1
    if start >= len(words) or words[start] != "kubectl":
        return words, []
    head, rest = words[:start + 1], words[start + 1:]
    if rest[:1] == ["--name"] and len(rest) >= 2:
        head, rest = head + rest[:2], rest[2:]
    return head, rest


def main(argv: Sequence[str], hooks: Optional[Hooks] = None) -> int:
    """Run one command.

    Inputs:
        argv: the words after the program name.
        hooks: what a test replaces (default: the real ones).
    Returns:
        The exit code: 0 for success, 1 for a failure said in one line on the error output, 69 for a command of a later milestone (said in the same line), 2 for a command that does not exist.
    Calls:
        split_kubectl - Cut the words after `kubectl` off, so that kubectl's own options are never read as JDUB's.
        make_parser - Describe every command and option.
        Hooks - What a test may replace: the runtime, the way to wait and tell the time, and the download.
        settings.load
        sys.stderr.write
    """
    head, words = split_kubectl(argv)
    args = make_parser().parse_args(head)
    hooks = hooks or Hooks()
    debug = False
    try:
        cfg = settings.load()
        debug = cfg.as_bool("JDUB_DEBUG")
        if args.runtime:
            cfg.pin("JDUB_RUNTIME", args.runtime)
        return HANDLERS[args.command](args, words, cfg, hooks)
    except NotYet as bad:
        sys.stderr.write(f"jdub: {args.command} failed: {bad}\n")
        return NOT_YET
    except JdubError as bad:
        sys.stderr.write(f"jdub: {args.command} failed: {bad}\n")
        return 1
    except KeyboardInterrupt:
        sys.stderr.write(f"jdub: {args.command} was interrupted\n")
        return 130
    except Exception as bad:        # a bug must still end as one line, unless JDUB_DEBUG asks for the traceback
        if debug:
            raise
        sys.stderr.write(f"jdub: {args.command} failed: unexpected {type(bad).__name__}: {bad} (set JDUB_DEBUG=1 for the details)\n")
        return 1
