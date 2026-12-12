"""The job neuvector: the images that a release carries, scanned with NeuVector's scanner before the release is made.

The images are the ones bundles/lock.json pins (k3s, the registry, Garage and CoreDNS) and the system images in the k3s file it names. The scanner reads each image
from a registry that lives for the scan only, on a network of its own: the scanner stops itself after 20 minutes, and it never gets the Docker socket (an image handed
over through the socket has to be exported first, and that export used up 14 of the 20 minutes for an image of 8 GB). The job leaves ci-out/neuvector.json (what was
scanned, with which scanner, and what was found) and one report for each image in ci-out/neuvector/. It runs only when a run asks for images (--image).

A pipeline has a job for each image: neuvector-k3s, neuvector-registry, neuvector-garage, neuvector-coredns and neuvector-system (the system images of k3s). Each scans its
image alone, with a registry and a scanner of its own names, so that jobs which share a machine do not remove each other's containers, and leaves ci-out/neuvector-KEY.json
and the report of its image. The job neuvector, asked for by name, scans all of them in one run.

The same code scans images that the engine has already and that are named on the command line (jdub ci scan IMAGE...): SAM's pipeline calls it for the image it has
just built (its job neuvector-scan), through the same registry of the scan.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from jdub import JdubError, seed
from jdub.ci.jobs import Ctx
from jdub.ci.table import SYSTEM
from jdub.lock import Lock, arch

NAME = "neuvector-scan"                 # the container of the registry of the scan, and the network it shares with the scanner
SCANNER_NAME = "neuvector.scanner"      # the container of the scanner
RESULT = "scan_result.json"             # what the scanner writes in /var/neuvector: its report, or an error_message when the scan failed
SCANNER = "docker.io/neuvector/scanner:latest"
LOADED = re.compile(r"^Loaded image: (\S+)\s*$")
LOOPBACK = re.compile(r"127\.0\.0\.1:(\d+)")
LEVELS = ("critical", "high", "medium", "low")
UNKNOWN = "unknown"                     # a vulnerability whose severity the scanner does not give, or gives in other words
WIDTH = {"critical": 8, "high": 4, "medium": 6, "low": 3}
PUSH_TRIES = 5
NOTE = "NeuVector's findings are listed here, not judged: which of them stop a release is the policy of decision 13 (milestone M8)."
NOTE_NAMED = "NeuVector's findings are listed here, not judged: the gate of the pipeline that built the image says which findings stop a release."
SOURCE = "bundles/lock.json and the k3s file it names"
SOURCE_NAMED = "images of the engine, named on the command line"
SOURCE_SYSTEM = "the k3s file that bundles/lock.json names"


@dataclass
class Image:
    """One image to scan, where it came from, and what came of the scan."""

    ref: str
    key: str
    pinned: str = ""
    source: str = ""
    error: str = ""
    report: str = ""
    counts: Dict[str, int] = field(default_factory=dict)
    fixable: int = 0
    seconds: float = 0.0
    database: Dict[str, str] = field(default_factory=dict)

    def row(self) -> Dict[str, Any]:
        """Write the image the way ci-out/neuvector.json holds it.

        Inputs:
            None.
        Returns:
            Its name, where it came from, whether it was scanned, and the counts, the report and the error that apply.
        Calls:
            None.
        """
        found: Dict[str, Any] = {"image": self.ref, "from": self.key, "source": self.source, "scanned": not self.error}
        found.update({"pinned": self.pinned} if self.pinned else {})
        found.update({"error": self.error} if self.error else {"report": self.report, "vulnerabilities": self.counts, "fixable": self.fixable, "seconds": self.seconds})
        found.update({"database": self.database} if self.database else {})
        return found


def split(ref: str) -> Tuple[str, str]:
    """Split an image's name into the repository and the tag that the scanner asks for.

    The host of the registry is left out: the scanner reads the image from the registry of the scan, where the host is another.

    Inputs:
        ref: for example docker.io/rancher/k3s:v1.37.2-k3s1.
    Returns:
        (rancher/k3s, v1.37.2-k3s1). Without a tag the tag is latest.
    Calls:
        None.
    """
    last = ref.rsplit("/", 1)[-1]
    tag = last.split(":", 1)[1] if ":" in last else "latest"
    repo = ref[:-(len(tag) + 1)] if ":" in last else ref
    parts = repo.split("/")
    if len(parts) > 1 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        parts = parts[1:]
    return "/".join(parts), tag


def safe(ref: str) -> str:
    """Make a file name from an image's name.

    Inputs:
        ref: the name.
    Returns:
        The name with every character that is not a letter, a digit, a dot, a dash or an underscore replaced by an underscore.
    Calls:
        re.sub - replaces pattern matches
    """
    return re.sub(r"[^A-Za-z0-9._-]", "_", ref)


def find_value(doc: Any, name: str, depth: int = 4) -> Any:
    """Look for a key in a document, a few levels down.

    Inputs:
        doc: the parsed report.
        name: the key.
        depth: how many levels below the top are looked at.
    Returns:
        The first value that is not empty, or None.
    Calls:
        find_value - Look for a key in a document, a few levels down.
    """
    if isinstance(doc, dict):
        if doc.get(name) not in (None, "", [], {}):
            return doc[name]
        for value in doc.values() if depth else []:
            found = find_value(value, name, depth - 1)
            if found is not None:
                return found
    return None


def read_report(path: Path) -> Tuple[str, Dict[str, int], int, Dict[str, str]]:
    """Read what the scanner wrote for one image.

    The scanner ends with 0 after a scan that failed, and then writes an error_message in the same file, so the file is what says how the scan went.

    Inputs:
        path: the scan_result.json that was kept.
    Returns:
        (the error, or "" when the scan worked; the vulnerabilities by severity; how many of them have a fixed version; the version and date of the scanner's database
        when the report says them). A report with neither a report nor a list of vulnerabilities is an error, so that a scan that did not happen never passes for a clean one.
    Calls:
        json.loads - parses JSON text
        find_value - Look for a key in a document, a few levels down.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return f"the scanner wrote a {RESULT} that is not JSON", {}, 0, {}
    if not isinstance(data, dict):
        return f"the {RESULT} is not a JSON object", {}, 0, {}
    message = find_value(data, "error_message")
    if message:
        return f"the scan failed: {message}", {}, 0, {}
    listed = find_value(data, "vulnerabilities")
    if not isinstance(data.get("report"), dict) and "vulnerabilities" not in data and not isinstance(listed, list):
        return f"the {RESULT} holds neither a report nor a list of vulnerabilities", {}, 0, {}
    counts = {level: 0 for level in LEVELS}
    fixable = 0
    for one in listed if isinstance(listed, list) else []:
        one = one if isinstance(one, dict) else {}
        level = str(one.get("severity", "")).strip().lower()
        level = level if level in LEVELS else UNKNOWN
        counts[level] = counts.get(level, 0) + 1
        fixable += 1 if one.get("fixed_version") else 0
    database = {name: str(find_value(data, name)) for name in ("cvedb_version", "cvedb_create_time") if find_value(data, name) is not None}
    return "", counts, fixable, database


class Scan:
    """One run of the job: the engine, a folder to work in, the registry of the scan, and the images with what came of each."""

    def __init__(self, ctx: Ctx, docker: str, leg: str = "") -> None:
        """Keep the context and the engine.

        Inputs:
            ctx: the context.
            docker: the program that starts containers.
            leg: the one image this run scans (the key of the lock, or system); empty when it scans all of them or the images that were named. The names of its registry, its network
                and its scanner end with it, so that two runs on one machine do not remove each other's containers, and its summary is ci-out/neuvector-LEG.json.
        Returns:
            Nothing.
        Calls:
            Path - builds a filesystem path
        """
        self.ctx, self.docker, self.leg = ctx, docker, leg
        self.name = f"{NAME}-{leg}" if leg else NAME
        self.scanner_name = f"{SCANNER_NAME}-{leg}" if leg else SCANNER_NAME
        self.summary = f"neuvector-{leg}.json" if leg else "neuvector.json"
        self.home = Path(ctx.env["CI_HOME"])
        self.work = self.home
        self.scanner, self.made = "", ""
        self.source, self.note = SOURCE, NOTE
        self.port = ""
        self.tags: List[str] = []
        self.images: List[Image] = []

    def engine(self, *args: str, to: Optional[Path] = None, quiet: bool = False, keep: Optional[List[str]] = None) -> int:
        """Start the engine with arguments and show what it says.

        Inputs:
            args: the words after docker.
            to: a file that gets what the engine prints instead of the screen.
            quiet: say nothing of what it printed.
            keep: a list that gets every line it printed.
        Returns:
            Its exit code, or 127 when it cannot be started.
        Calls:
            self.ctx.call - Start a program in the repository and show what it says.
        """
        return self.ctx.call([self.docker, *args], to=to, keep=keep, quiet=quiet)

    def ask(self, *args: str) -> Tuple[int, List[str]]:
        """Ask the engine something and keep its answer to itself.

        Inputs:
            args: the words after docker.
        Returns:
            (its exit code, the lines it printed).
        Calls:
            self.engine - Start the engine with arguments and show what it says.
        """
        lines: List[str] = []
        return self.engine(*args, quiet=True, keep=lines), lines

    def get_scanner(self) -> bool:
        """Put the scanner's image in the engine, from an archive or by a pull.

        The settings are NEUVECTOR_SCANNER_IMAGE and NEUVECTOR_SCANNER_ARCHIVE of vars/ci.env. Without an archive the image is pulled, so that its database is the newest.

        Inputs:
            None.
        Returns:
            True when the engine has the image. A pull that fails falls back to the copy the engine has, and says that its database is as old as that image.
        Calls:
            self.ctx.conf.get
            Path - builds a filesystem path
            self.engine - Start the engine with arguments and show what it says.
            self.ctx.emit
            self.ask - Ask the engine something and keep its answer to itself.
        """
        ref = self.ctx.conf.get("NEUVECTOR_SCANNER_IMAGE") or SCANNER
        archive = self.ctx.conf.get("NEUVECTOR_SCANNER_ARCHIVE", "")
        if archive:
            path = Path(archive) if Path(archive).is_absolute() else self.ctx.root / archive
            if not path.is_file() or self.engine("load", "-i", str(path)):
                self.ctx.emit(f"ci: the scanner could not be loaded from {archive} (NEUVECTOR_SCANNER_ARCHIVE): make it with: docker save -o FILE {ref}")
                return False
        elif self.engine("pull", ref):
            if self.ask("image", "inspect", "--format", "{{.Id}}", ref)[0]:
                self.ctx.emit(f"ci: the scanner {ref} could not be pulled and the engine has no copy: a computer with no network sets NEUVECTOR_SCANNER_ARCHIVE")
                return False
            self.ctx.emit("ci: the scanner could not be pulled, so the copy the engine has is used, and its database is as old as that image")
        code, lines = self.ask("image", "inspect", "--format", "{{.Id}} {{.Created}}", ref)
        if code or not lines:
            self.ctx.emit(f"ci: the engine has no image {ref}" + (f": {archive} holds another name" if archive else ""))
            return False
        self.scanner, self.made = ref, lines[-1].strip()
        self.ctx.emit(f"neuvector: the scanner is {ref}, image {self.made} (its database is as old as the image)")
        return True

    def lock_images(self, lock: Lock, only: str = "") -> None:
        """Make sure the engine has every image the lock pins, as it is pinned.

        Each is pulled by its digest; when the pull fails the copy the engine has is used, and the report says that its digest was not checked.

        Inputs:
            lock: bundles/lock.json.
            only: the key of the one image to take (empty: every image the lock pins).
        Returns:
            Nothing. An image the engine cannot get is kept with its error, and is not scanned.
        Calls:
            Image - One image to scan, where it came from, and what came of the scan.
            self.images.append
            self.engine - Start the engine with arguments and show what it says.
            self.ask - Ask the engine something and keep its answer to itself.
        """
        for key in [only] if only else lock.keys():
            ref, pull = lock.image(key), lock.pull_ref(key)
            image = Image(ref, key, str(lock.entry(key).get("digest", "")))
            self.images.append(image)
            if self.engine("pull", pull) == 0:
                image.source = "pulled by its digest" if image.pinned else "pulled by its tag: the lock pins no digest for it yet"
                if pull != ref and self.engine("tag", pull, ref):
                    image.error = f"could not give {pull} the name {ref}"
            elif self.ask("image", "inspect", "--format", "{{.Id}}", ref)[0] == 0:
                image.source = "the copy in the engine: the pull failed, so its digest was not checked"
            else:
                image.error = "could not be pulled, and the engine has no copy (a computer with no network runs jdub seed load FOLDER first)"

    def airgap_file(self, lock: Lock, name: str) -> Tuple[Optional[Path], str]:
        """Find the file of the k3s system images that the lock pins.

        It is the file of the seed on this computer, a copy an earlier run kept, or a download, and the hash of the file is checked against the lock.

        Inputs:
            lock: bundles/lock.json.
            name: the file's name.
        Returns:
            (the file, ""), or (None, why it could not be had). The hash of the file is checked against the lock before it is used.
        Calls:
            arch
            seed.airgap_path - Name the place where `jdub up` looks for the k3s system images.
            seed.sha256_file - Hash a file, reading it in pieces.
            seed.download - Download a file and hash it as it arrives (the builder's only use of the network).
        """
        entry = lock.file("k3s-airgap")
        want = (entry.get("sha256") or {}).get(arch(self.ctx.cfg), "")
        if not want:
            return None, f"bundles/lock.json pins no hash for {name}, so it cannot be checked (jdub seed build records it)"
        kept = self.home / "neuvector-airgap" / name
        for path in (seed.airgap_path(self.ctx.cfg), kept):
            if path.is_file() and seed.sha256_file(path) == want:
                return path, ""
        kept.parent.mkdir(parents=True, exist_ok=True)
        try:
            got = seed.download(str(entry["url"]).format(release=str(entry["release"]).replace("+", "%2B"), arch=arch(self.ctx.cfg)), kept, self.ctx.emit)
        except JdubError as bad:
            return None, str(bad)
        if got != want:
            kept.unlink(missing_ok=True)
            return None, f"{name} was downloaded and its hash is {got}, and bundles/lock.json pins {want}: it was removed"
        return kept, ""

    def system_images(self, lock: Lock) -> None:
        """Load the system images of k3s into the engine and add each to the images to scan.

        Inputs:
            lock: bundles/lock.json.
        Returns:
            Nothing. When the file cannot be had, cannot be unpacked (zstd) or cannot be loaded, one entry says why and the job ends as failed.
        Calls:
            seed.airgap_name - Name the archive of k3s's system images for this machine's processor.
            Image - One image to scan, where it came from, and what came of the scan.
            self.airgap_file - Find the file of the k3s system images that the lock pins.
            shutil.which - finds a program on PATH
            self.ctx.env.get
            self.ctx.call - Start a program in the repository and show what it says.
            self.engine - Start the engine with arguments and show what it says.
            self.images.append
        """
        name = seed.airgap_name(self.ctx.cfg)
        group = Image(f"the system images in {name}", "k3s-airgap")
        path, why = self.airgap_file(lock, name)
        zstd = shutil.which("zstd", path=self.ctx.env.get("PATH"))
        tar = self.work / "k3s-airgap.tar"
        lines: List[str] = []
        if path is None:
            group.error = why
        elif zstd is None:
            group.error = f"{name} is packed with zstd, and zstd is not installed"
        elif self.ctx.call([zstd, "-d", "-q", "-f", "-o", str(tar), str(path)], quiet=True) or self.engine("load", "-i", str(tar), keep=lines):
            group.error = f"{name} could not be unpacked and loaded into the engine"
        tar.unlink(missing_ok=True)
        refs = [found.group(1) for found in map(LOADED.match, lines) if found]
        if not group.error and not refs:
            group.error = f"the engine did not say which images it loaded from {name}"
        known = {image.ref for image in self.images}
        if group.error:
            self.images.append(group)
        self.images += [Image(ref, "k3s-airgap", source=f"the k3s system images ({name})") for ref in refs if ref not in known]

    def registry_up(self, lock: Lock) -> bool:
        """Start the registry of the scan, on a network of its own.

        It is the registry image of the seed, reachable from this computer on the loopback address only and from the scanner by its name.

        Inputs:
            lock: bundles/lock.json (its registry image is the one that runs).
        Returns:
            True when the registry runs and its port is known.
        Calls:
            self.ctx.emit
            self.down - Remove the scanner, the registry, its network and the names made for the scan.
            self.engine - Start the engine with arguments and show what it says.
            self.ask - Ask the engine something and keep its answer to itself.
        """
        image = lock.image("registry") if "registry" in lock.keys() else ""
        if not image:
            self.ctx.emit("ci: bundles/lock.json has no registry image, which the scan needs")
            return False
        self.down()
        if self.engine("network", "create", self.name, quiet=True) or self.engine("run", "-d", "--name", self.name, "--network", self.name, "-p", "127.0.0.1::5000", image, quiet=True):
            self.ctx.emit(f"ci: the registry of the scan ({image}) could not be started")
            return False
        found = [match.group(1) for match in map(LOOPBACK.search, self.ask("port", self.name, "5000/tcp")[1]) if match]
        self.port = found[0] if found else ""
        if not self.port:
            self.ctx.emit("ci: the engine did not say which port of 127.0.0.1 reaches the registry of the scan")
        return bool(self.port)

    def down(self) -> None:
        """Remove the scanner, the registry, its network and the names made for the scan.

        Whatever is not there is let be.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.engine - Start the engine with arguments and show what it says.
        """
        for words in (("rm", "-f", "-v", self.scanner_name), ("rm", "-f", "-v", self.name), ("network", "rm", self.name)):
            self.engine(*words, quiet=True)
        for at in self.tags:
            self.engine("rmi", at, quiet=True)
        self.tags = []

    def push(self, at: str) -> bool:
        """Push an image to the registry of the scan, trying again while the registry starts.

        Inputs:
            at: the name the image has there.
        Returns:
            True when it was pushed.
        Calls:
            self.engine - Start the engine with arguments and show what it says.
            time.sleep - waits
        """
        for _ in range(PUSH_TRIES):
            if self.engine("push", at, to=self.work / "push.log") == 0:
                return True
            time.sleep(2)
        return False

    def report_of(self, image: Image) -> Path:
        """Name the file that holds the scanner's report of an image.

        Inputs:
            image: the image.
        Returns:
            ci-out/neuvector/ and the name of the image made into a file name (safe), ending in .json.
        Calls:
            safe - Make a file name from an image's name.
        """
        return self.ctx.out / "neuvector" / (safe(image.ref) + ".json")

    def keep(self, image: Image) -> None:
        """Take the scanner's report for an image out of the working folder and read it.

        What the scanner said last is shown too.

        Inputs:
            image: the image that was scanned.
        Returns:
            Nothing. The report is ci-out/neuvector/NAME.json; the error, the counts and the database are set on the image.
        Calls:
            self.ctx.emit
            self.report_of - Name the file that holds the scanner's report of an image.
            shutil.copyfile - copies a file
            read_report - Read what the scanner wrote for one image.
        """
        log = self.work / "scanner.log"
        for line in (log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else [])[-10:]:
            self.ctx.emit("  " + line)
        result = self.work / RESULT
        if not result.is_file() or result.stat().st_size == 0:
            image.error = f"the scanner wrote no {RESULT}; its output is above"
            return
        target = self.report_of(image)
        shutil.copyfile(result, target)
        result.unlink(missing_ok=True)
        image.report = f"neuvector/{target.name}"
        image.error, image.counts, image.fixable, image.database = read_report(target)
        if "deadline exceeded" in image.error:
            image.error += " (the scanner stops after 20 minutes, whatever the image)"

    def scan_image(self, image: Image) -> None:
        """Scan one image through the registry of the scan, and keep its report.

        Inputs:
            image: the image.
        Returns:
            Nothing; the result is on the image.
        Calls:
            split - Split an image's name into the repository and the tag that the scanner asks for.
            self.engine - Start the engine with arguments and show what it says.
            self.tags.append
            self.push - Push an image to the registry of the scan, trying again while the registry starts.
            time.monotonic - reads a steady clock for timing
            self.keep - Take the scanner's report for an image out of the working folder and read it.
        """
        repo, tag = split(image.ref)
        at = f"127.0.0.1:{self.port}/{repo}:{tag}"
        if self.engine("tag", image.ref, at):
            image.error = "could not be named for the registry of the scan"
            return
        self.tags.append(at)
        if not self.push(at):
            image.error = "could not be pushed to the registry of the scan"
            return
        self.engine("rm", "-f", "-v", self.scanner_name, quiet=True)
        began = time.monotonic()
        self.engine("run", "--rm", "--name", self.scanner_name, "--network", self.name, "-e", "SCANNER_ON_DEMAND=true", "-e", "SCANNER_DEBUG_MODE=1",
                    "-e", f"SCANNER_REGISTRY=http://{self.name}:5000", "-e", f"SCANNER_REPOSITORY={repo}", "-e", f"SCANNER_TAG={tag}",
                    "-v", f"{self.work}:/var/neuvector", self.scanner, to=self.work / "scanner.log")
        image.seconds = round(time.monotonic() - began, 1)
        self.keep(image)

    def prepare(self) -> None:
        """Make the folder to work in, and clear the reports that an earlier scan left.

        Inputs:
            None.
        Returns:
            Nothing. The folder is made in CI_HOME. The summary of this run is removed and ci-out/neuvector/ is made empty, so that a scan which does not finish never
            leaves an old report that looks like its own. A run of one image leaves the reports of the others in place (it removes its own when it starts to scan).
        Calls:
            self.home.mkdir
            Path - builds a filesystem path
            tempfile.mkdtemp - makes a temporary folder
            shutil.rmtree - deletes a folder tree
        """
        self.home.mkdir(parents=True, exist_ok=True)
        self.work = Path(tempfile.mkdtemp(prefix="neuvector-", dir=self.home))
        (self.ctx.out / self.summary).unlink(missing_ok=True)
        if not self.leg:
            shutil.rmtree(self.ctx.out / "neuvector", ignore_errors=True)
        (self.ctx.out / "neuvector").mkdir(parents=True, exist_ok=True)

    def named(self, names: List[str]) -> None:
        """Add the images of the engine that were named on the command line.

        Inputs:
            names: their names, as the engine knows them.
        Returns:
            Nothing. An image that the engine does not have is kept with its error, and is not scanned.
        Calls:
            Image - One image to scan, where it came from, and what came of the scan.
            self.images.append
            self.ask - Ask the engine something and keep its answer to itself.
        """
        for name in names:
            image = Image(name, "named", source="the image of the engine that was named on the command line")
            self.images.append(image)
            if self.ask("image", "inspect", "--format", "{{.Id}}", name)[0]:
                image.error = "is not in the engine: build it, or load it with docker load, and give its name as the engine knows it"

    def registry_image(self, lock: Lock) -> bool:
        """Make sure the engine has the registry image of the lock, for a scan of other images.

        It is pulled by its digest; when the pull fails the copy the engine has is used.

        Inputs:
            lock: bundles/lock.json.
        Returns:
            True when the engine has it. False after saying that it has not (a computer with no network loads it first, as it loads the scanner).
        Calls:
            self.ctx.emit
            self.engine - Start the engine with arguments and show what it says.
            self.ask - Ask the engine something and keep its answer to itself.
        """
        if "registry" not in lock.keys():
            self.ctx.emit("ci: bundles/lock.json has no registry image, which the scan needs")
            return False
        ref, pull = lock.image("registry"), lock.pull_ref("registry")
        if self.engine("pull", pull) == 0:
            return pull == ref or self.engine("tag", pull, ref) == 0
        if self.ask("image", "inspect", "--format", "{{.Id}}", ref)[0] == 0:
            return True
        self.ctx.emit(f"ci: the registry image {ref} could not be pulled, and the engine has no copy (a computer with no network loads it first: docker load)")
        return False

    def registry_ready(self, lock: Lock) -> bool:
        """Make sure the engine has the registry image of the lock, or fail the images that are left.

        A scan that does not pull every image of the lock needs this: the registry of the scan is the image of the seed, pulled by its digest like the others.

        Inputs:
            lock: bundles/lock.json.
        Returns:
            True when the engine has the registry image. False when it has not: every image that had no error now says that it was not scanned, and the scan ends.
        Calls:
            self.registry_image - Make sure the engine has the registry image of the lock, for a scan of other images.
        """
        if self.registry_image(lock):
            return True
        for image in self.images:
            image.error = image.error or "was not scanned: the registry image of the scan is not in the engine"
        return False

    def run(self, lock: Lock) -> int:
        """Start the registry of the scan, scan every image that has no error yet, and write the report.

        Inputs:
            lock: bundles/lock.json (its registry image is the one that runs).
        Returns:
            What finish says: 0 when every image was scanned, otherwise 1.
        Calls:
            self.report_of - Name the file that holds the scanner's report of an image.
            self.registry_up - Start the registry of the scan, on a network of its own.
            self.ctx.emit
            self.scan_image - Scan one image through the registry of the scan, and keep its report.
            self.finish - Write the summary of the scan, show what was found, and say how the job went.
        """
        for image in self.images:
            self.report_of(image).unlink(missing_ok=True)
        todo = [image for image in self.images if not image.error]
        up = bool(todo) and self.registry_up(lock)
        for number, image in enumerate(todo, 1):
            if up:
                self.ctx.emit(f"neuvector: scanning {number} of {len(todo)}: {image.ref}")
                self.scan_image(image)
            else:
                image.error = "was not scanned: the registry of the scan did not start"
        return self.finish()

    def finish(self) -> int:
        """Write the summary of the scan, show what was found, and say how the job went.

        The summary is ci-out/neuvector.json, or ci-out/neuvector-KEY.json for the scan of one image.

        Inputs:
            None.
        Returns:
            0 when every image was scanned, whatever was found; 1 when one was not, or there was nothing to scan.
        Calls:
            self.made.partition
            datetime.now - reads the clock
            json.dumps - writes JSON text
            self.ctx.emit
        """
        done, failed = [i for i in self.images if not i.error], [i for i in self.images if i.error]
        totals = {level: sum(i.counts.get(level, 0) for i in done) for level in (*LEVELS, UNKNOWN)}
        identity, _, created = self.made.partition(" ")
        record = {"job": "neuvector", **({"leg": self.leg} if self.leg else {}), "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "scanner": {"image": self.scanner, "id": identity, "created": created}, "source": self.source,
                  "complete": bool(done) and not failed, "totals": totals, "note": self.note, "images": [i.row() for i in self.images]}
        (self.ctx.out / self.summary).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        width = max([len(i.ref) for i in self.images] + [5])
        self.ctx.emit(f"{'image'.ljust(width)}  critical  high  medium  low  fixable  seconds")
        for one in done:
            self.ctx.emit(f"{one.ref.ljust(width)}  " + "  ".join(str(one.counts.get(level, 0)).rjust(WIDTH[level]) for level in LEVELS) + f"  {str(one.fixable).rjust(7)}  {one.seconds}")
        for one in failed:
            self.ctx.emit(f"ci: {one.ref}: {one.error}")
        unknown = f", {totals[UNKNOWN]} of unknown severity" if totals[UNKNOWN] else ""
        self.ctx.emit(f"neuvector: {len(done)} of {len(self.images)} images scanned: {totals['critical']} critical, {totals['high']} high, {totals['medium']} medium, "
                      f"{totals['low']} low{unknown}. {self.note}")
        return 0 if done and not failed else 1


def begin(ctx: Ctx, leg: str = "") -> Tuple[Optional[Scan], int]:
    """Find Docker and check that it answers, before anything is made.

    Inputs:
        ctx: the context.
        leg: the one image the scan is for (the key of the lock, or system), or nothing.
    Returns:
        (the scan, 0) when Docker is here and answers; (None, 127) after saying that the scan did not run.
    Calls:
        shutil.which - finds a program on PATH
        Scan - One run of the job: the engine, a folder to work in, the registry of the scan, and the images with what came of each.
    """
    docker = shutil.which("docker", path=ctx.env.get("PATH"))
    if docker is None:
        ctx.emit("ci: the scan of the images needs Docker, and there is no docker on this computer (Podman is not tried)")
        return None, 127
    scan = Scan(ctx, docker, leg)
    if scan.ask("info", "--format", "{{.ServerVersion}}")[0]:
        ctx.emit("ci: Docker is installed and does not answer: is its engine running, and may this user use it?")
        return None, 127
    return scan, 0


def skipped(ctx: Ctx) -> int:
    """Say that the system images of k3s are left out, and leave a summary that says so.

    Inputs:
        ctx: the context (NEUVECTOR_SYSTEM_IMAGES of vars/ci.env is false).
    Returns:
        0: leaving them out is what the settings say, so it is not a failure. The summary has no image and is not complete.
    Calls:
        Scan - One run of the job: the engine, a folder to work in, the registry of the scan, and the images with what came of each.
        shutil.rmtree - deletes a folder tree
    """
    scan = Scan(ctx, "", SYSTEM)
    scan.source, scan.note = SOURCE_SYSTEM, "the system images of k3s were not scanned: NEUVECTOR_SYSTEM_IMAGES is false in vars/ci.env."
    scan.prepare()
    ctx.emit("neuvector: the system images of k3s are not scanned: NEUVECTOR_SYSTEM_IMAGES is false in vars/ci.env")
    scan.finish()
    shutil.rmtree(scan.work, ignore_errors=True)
    return 0


def scan_set(ctx: Ctx, only: str = "") -> int:
    """Scan the images of a release with NeuVector's scanner: all of them, or the one that is named.

    Inputs:
        ctx: the context (NEUVECTOR_SCANNER_IMAGE, NEUVECTOR_SCANNER_ARCHIVE and NEUVECTOR_SYSTEM_IMAGES of vars/ci.env).
        only: the key of one image of bundles/lock.json, or system for the system images of k3s (empty: all of them).
    Returns:
        0 when every image was scanned (the findings are listed, not judged); 1 when an image could not be had or its scan did not finish; 127 when Docker is not here,
        does not answer, or the scanner's image cannot be had: the job did not run.
    Calls:
        Lock.read
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        skipped - Say that the system images of k3s are left out, and leave a summary that says so.
        begin - Find Docker and check that it answers, before anything is made.
        shutil.rmtree - deletes a folder tree
    """
    lock = Lock.read(ctx.cfg)
    if only and only != SYSTEM and only not in lock.keys():
        raise JdubError(f"bundles/lock.json pins no image {only}; its images are {', '.join(lock.keys())}, and {SYSTEM} stands for the system images of k3s "
                        "(the files of the forges are written from them: ./ci/run.sh export all)")
    system = ctx.conf.get("NEUVECTOR_SYSTEM_IMAGES", "true") != "false"
    if only == SYSTEM and not system:
        return skipped(ctx)
    scan, code = begin(ctx, only)
    if scan is None:
        return code
    scan.prepare()
    scan.source = SOURCE_SYSTEM if only == SYSTEM else f"bundles/lock.json: the image {only}" if only else SOURCE
    try:
        if not scan.get_scanner():
            return 127
        ctx.emit("neuvector: " + ("the system images of k3s" if only == SYSTEM else f"the image {only} of bundles/lock.json" if only else
                                  "the images of bundles/lock.json" + (", and the system images of k3s" if system else "")))
        if only != SYSTEM:
            scan.lock_images(lock, only)
        if only == SYSTEM or (system and not only):
            scan.system_images(lock)
        if only and only != "registry" and not scan.registry_ready(lock):
            return scan.finish()
        return scan.run(lock)
    finally:
        scan.down()
        shutil.rmtree(scan.work, ignore_errors=True)


def neuvector(ctx: Ctx) -> int:
    """Scan all the images of a release with NeuVector's scanner, in one run.

    Inputs:
        ctx: the context (NEUVECTOR_SCANNER_IMAGE, NEUVECTOR_SCANNER_ARCHIVE and NEUVECTOR_SYSTEM_IMAGES of vars/ci.env).
    Returns:
        What scan_set returns.
    Calls:
        scan_set - Scan the images of a release with NeuVector's scanner: all of them, or the one that is named.
    """
    return scan_set(ctx)


def leg(ctx: Ctx, key: str) -> int:
    """Scan one image of a release with NeuVector's scanner: the job of that image in a pipeline.

    Inputs:
        ctx: the context.
        key: the key of the image in bundles/lock.json (k3s, registry, garage, coredns), or system for the system images of k3s.
    Returns:
        What scan_set returns.
    Calls:
        scan_set - Scan the images of a release with NeuVector's scanner: all of them, or the one that is named.
    """
    return scan_set(ctx, key)


def scan_images(ctx: Ctx, names: List[str]) -> int:
    """Scan images that the engine has already, for example the one a pipeline has just built.

    Each is pushed to the registry of the scan and read there by the scanner, as the images of a release are, and the scanner never gets the Docker socket. The findings are
    listed and kept, not judged: the gate of the pipeline that built the image says which of them stop a release.

    Inputs:
        ctx: the context (the settings of the job neuvector in vars/ci.env; CI_OUT says where the reports go, and a pipeline of another project sets it).
        names: the images, as the engine names them (for example sam).
    Returns:
        0 when every image was scanned; 1 when one is not in the engine or its scan did not finish; 127 when the scan did not run (no Docker, or no scanner).
    Calls:
        dict.fromkeys
        JdubError
        begin - Find Docker and check that it answers, before anything is made.
        Lock.read
        shutil.rmtree - deletes a folder tree
    """
    names = list(dict.fromkeys(names))
    if not names:
        raise JdubError("name the images to scan: jdub ci scan IMAGE... (images that the engine has: docker images)")
    scan, code = begin(ctx)
    if scan is None:
        return code
    lock = Lock.read(ctx.cfg)
    scan.source, scan.note = SOURCE_NAMED, NOTE_NAMED
    scan.prepare()
    try:
        if not scan.get_scanner():
            return 127
        ctx.emit(f"neuvector: the images named on the command line: {', '.join(names)}")
        scan.named(names)
        if not scan.registry_ready(lock):
            return scan.finish()
        return scan.run(lock)
    finally:
        scan.down()
        shutil.rmtree(scan.work, ignore_errors=True)


JOBS: Dict[str, Callable[[Ctx], int]] = {"neuvector": neuvector}
GROUPS: Dict[str, Callable[[Ctx, str], int]] = {"neuvector": leg}     # the jobs that have a job for each image: the code that scans one of them
