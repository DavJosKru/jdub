"""jdub accept: the acceptance run of a milestone, one command that proves on a real computer what tests with fakes cannot.

Everything in the tests answers the way Docker and k3s are documented to answer. This run asks the real ones. It makes its own cluster (named by
JDUB_ACCEPT_CLUSTER, so it never touches a cluster you use), puts it on a network with no way out to show that nothing needs the internet, checks
each thing the milestone promises, and writes a report to ci-out/ that says PASS, FAIL or SKIP for each check and why. SKIP means a tool was
missing from an image and the check could not be made: it is not a pass.
"""
from __future__ import annotations

import datetime
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from jdub import MILESTONE, VERSION, JdubError, cluster, lifecycle, measure, profile as profiles, seed
from jdub import status as status_report
from jdub.lifecycle import Context
from jdub.lock import Lock
from jdub.proc import Result, missing_tool
from jdub.settings import Settings

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"
Outcome = Tuple[str, str]
MARKER = "jdub-accept-marker"


@dataclass
class Report:
    """What the run found: one line for each check, and the memory table."""

    started: str
    runtime: str = ""
    steps: List[Dict[str, Any]] = field(default_factory=list)
    memory: Dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        """Say whether no check failed.

        Inputs:
            None.
        Returns:
            True when there is no FAIL (SKIPs are listed but do not fail the run).
        Calls:
            None.
        """
        return not any(step["status"] == FAIL for step in self.steps)

    def counts(self) -> Dict[str, int]:
        """Count the checks by result.

        Inputs:
            None.
        Returns:
            PASS, FAIL and SKIP to how many there are.
        Calls:
            None.
        """
        return {word: sum(1 for step in self.steps if step["status"] == word) for word in (PASS, FAIL, SKIP)}

    def text(self) -> str:
        """Write the report for a person (and to paste back when something failed).

        Inputs:
            None.
        Returns:
            The text.
        Calls:
            self.counts - Count the checks by result.
            measure.render
        """
        n = self.counts()
        lines = [f"jdub {VERSION}, milestone {MILESTONE}, acceptance run {self.started}", f"container runtime: {self.runtime or 'not reached'}", ""]
        lines += [f"[{step['status']}] {step['name']} ({step['seconds']:.0f} s)\n       " + step["detail"].replace("\n", "\n       ") for step in self.steps]
        if self.memory:
            lines += ["", measure.render(self.memory)]
        verdict = "PASSED" if self.ok and not n[SKIP] else "PASSED, but some checks were skipped" if self.ok else "FAILED"
        lines += ["", f"{n[PASS]} passed, {n[FAIL]} failed, {n[SKIP]} skipped: milestone {MILESTONE} acceptance {verdict}"]
        return "\n".join(lines)

    def data(self) -> Dict[str, Any]:
        """Write the report for a program.

        Inputs:
            None.
        Returns:
            A dict that json.dumps can write.
        Calls:
            self.counts - Count the checks by result.
        """
        return {"jdub": VERSION, "milestone": MILESTONE, "started": self.started, "runtime": self.runtime, "ok": self.ok, "counts": self.counts(),
                "steps": self.steps, "memory": self.memory}


class Acceptance:
    """One run: the checks, in order, each recorded in the report. A failed check stops the checks that need it."""

    def __init__(self, cfg: Settings, rt: Any, emit: Callable[[str], None], sleep: Callable[[float], None], clock: Callable[[], float],
                 now: Callable[[], datetime.datetime]) -> None:
        """Keep what the checks share.

        Inputs:
            cfg: the settings.
            rt: the container runtime.
            emit: shows a line.
            sleep: waits (tests replace it).
            clock: a steady clock (tests replace it).
            now: the time of day (tests replace it).
        Returns:
            Nothing.
        Calls:
            Report - What the run found: one line for each check, and the memory table.
        """
        self.cfg, self.rt, self.emit, self.sleep, self.clock = cfg, rt, emit, sleep, clock
        self.report = Report(now().strftime("%Y-%m-%d %H:%M:%SZ"))
        self.blocked = False
        self.ctx: Optional[Context] = None
        self.name = cfg.get("JDUB_ACCEPT_CLUSTER")

    def quiet(self, line: str) -> None:
        """Show a line from the commands the checks run, indented under the check.

        Inputs:
            line: the line.
        Returns:
            Nothing.
        Calls:
            self.emit
        """
        self.emit("      " + line)

    def check(self, title: str, work: Callable[[], Outcome], needs: bool = True) -> bool:
        """Run one check and record it; a failure blocks the checks that need a cluster.

        Inputs:
            title: what is checked.
            work: does it and returns (PASS, FAIL or SKIP, what was found).
            needs: False runs the check even after a failure.
        Returns:
            True unless the check failed or was not run.
        Calls:
            self.report.steps.append
            self.emit
            self.clock
        """
        if self.blocked and needs:
            self.report.steps.append({"name": title, "status": SKIP, "detail": "an earlier check failed", "seconds": 0.0})
            self.emit(f"[SKIP] {title}: an earlier check failed")
            return False
        began = self.clock()
        try:
            word, detail = work()
        except JdubError as bad:
            word, detail = FAIL, str(bad)
        except Exception as bad:        # a surprise must be a line in the report and not a traceback that hides the rest
            word, detail = FAIL, f"unexpected {type(bad).__name__}: {bad}"
        took = self.clock() - began
        self.report.steps.append({"name": title, "status": word, "detail": detail, "seconds": round(took, 1)})
        self.emit(f"[{word}] {title}: {detail.splitlines()[0] if detail else ''} ({took:.0f} s)")
        self.blocked = self.blocked or word == FAIL
        return word != FAIL

    def running(self) -> Context:
        """Give the context of the cluster that start made.

        Inputs:
            None.
        Returns:
            The context.
        Calls:
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        if self.ctx is None:
            raise JdubError("the cluster of the acceptance run has not been started")
        return self.ctx

    def server(self) -> Any:
        """Find a running server of the cluster that is being checked.

        Inputs:
            None.
        Returns:
            The machine.
        Calls:
            self.running - Give the context of the cluster that start made.
            self.ctx.nodes.machines
            JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        """
        self.running()
        for machine in self.ctx.nodes.machines(self.name):
            if machine.role == "server" and machine.state == "running":
                return machine
        raise JdubError("no server of the cluster is running")

    def kube(self, *words: str) -> Result:
        """Run kubectl inside a running server.

        Inputs:
            words: what follows kubectl.
        Returns:
            The Result.
        Calls:
            self.running - Give the context of the cluster that start made.
            self.ctx.nodes.run
            self.server - Find a running server of the cluster that is being checked.
        """
        self.running()
        return self.ctx.nodes.run(self.server(), cluster.KUBECTL + list(words), 30)

    def start(self, variant: str) -> Outcome:
        """Make the cluster of a variant on a network with no way out, and wait until it is ready.

        Inputs:
            variant: standard or local-dev.
        Returns:
            (PASS, how long it took).
        Calls:
            lifecycle.build_context
            self.clock
            lifecycle.up
        """
        self.ctx = lifecycle.build_context(self.cfg, self.rt, variant, self.name, self.quiet, self.sleep, self.clock)
        began = self.clock()
        lifecycle.up(self.ctx)
        return PASS, f"{self.ctx.profile.nodes} node(s) ready after {self.clock() - began:.0f} s, with no way to the internet"

    def isolated(self) -> Outcome:
        """Check that the cluster's network has no way out and that a node cannot reach the internet.

        Inputs:
            None.
        Returns:
            (PASS, FAIL or SKIP, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            self.rt.network_internal - Say whether a network has no way out.
            self.ctx.nodes.run
            self.server - Find a running server of the cluster that is being checked.
            self.cfg.get - Give one setting as text.
            missing_tool - Say whether a command failed because the program is not in the image.
        """
        self.running()
        if not self.rt.network_internal(f"{self.name}-net"):
            return FAIL, f"the network {self.name}-net was not made with no way out"
        done = self.ctx.nodes.run(self.server(), ["wget", "-q", "-T", "3", "-O-", self.cfg.get("JDUB_PROBE_URL")], 30)
        if missing_tool(done):
            return SKIP, "the network has no way out; the node image has no wget, so a connection was not attempted"
        if done.code == 0:
            return FAIL, f"a node reached {self.cfg.get('JDUB_PROBE_URL')} from a network that was made with no way out"
        return PASS, "the network has no way out, and a connection from a node to an address on the internet failed"

    def state(self) -> Outcome:
        """Check what `jdub status` says of the running cluster.

        Inputs:
            None.
        Returns:
            (PASS or FAIL, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            status_report.collect
        """
        self.running()
        data = status_report.collect(self.ctx)
        shown = f"state {data['state']}, {data['ready']} of {self.ctx.profile.nodes} node(s) ready, API {'answering' if data['serving'] else 'silent'}, ops host {data['services']}"
        return (PASS if data["state"] == "running" else FAIL), shown

    def ops(self) -> Outcome:
        """Check that the registry answers, the DNS answers and the object store runs.

        Inputs:
            None.
        Returns:
            (PASS, FAIL or SKIP, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            self.ctx.nodes.machines
            self.ctx.nodes.run
            missing_tool - Say whether a command failed because the program is not in the image.
            self.server - Find a running server of the cluster that is being checked.
            self.cfg.get - Give one setting as text.
        """
        self.running()
        by_role = {m.role: m for m in self.ctx.nodes.machines(self.name)}
        lacking = [role for role in ("registry", "dns", "object-store") if role not in by_role]
        if lacking:
            return FAIL, "the cluster has no container for: " + ", ".join(lacking)
        found, skipped = [], []
        reg = self.ctx.nodes.run(by_role["registry"], ["wget", "-q", "-O-", "http://127.0.0.1:5000/v2/"], 30)
        if missing_tool(reg):
            skipped.append("registry (no wget in its image)")
        elif reg.code != 0 or "{}" not in reg.out:
            return FAIL, f"the registry did not answer /v2/: code {reg.code} {reg.err.strip()}"
        else:
            found.append("the registry answers")
        asked = f"check.{self.ctx.profile.domain}"
        dns = self.ctx.nodes.run(self.server(), ["nslookup", asked, by_role["dns"].address], 30)
        answer = self.cfg.get("JDUB_DNS_ANSWER")
        if missing_tool(dns):
            skipped.append("DNS (no nslookup in the node image)")
        elif dns.code != 0 or answer not in dns.out.split("Name:", 1)[-1]:
            return FAIL, f"the DNS did not answer {asked} with {answer}: code {dns.code} {(dns.out + dns.err).strip()}"
        else:
            found.append(f"the DNS answers {asked} with {answer}")
        if by_role["object-store"].state != "running":
            return FAIL, "the object store is not running"
        found.append("the object store runs")
        return (SKIP if skipped else PASS), "; ".join(found + ([f"not checked: {', '.join(skipped)}"] if skipped else []))

    def keeps_data(self) -> Outcome:
        """Check that what is written to the cluster is still there after `down` and `up`.

        Inputs:
            None.
        Returns:
            (PASS or FAIL, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            self.kube - Run kubectl inside a running server.
            lifecycle.down
            status_report.collect
            lifecycle.up
        """
        self.running()
        made = self.kube("create", "configmap", MARKER, "--from-literal=written=before-down")
        if made.code != 0:
            return FAIL, f"kubectl could not write a config map: {made.err.strip() or made.out.strip()}"
        lifecycle.down(self.ctx)
        if status_report.collect(self.ctx)["state"] != "stopped":
            return FAIL, "after 'down' the cluster is not stopped"
        lifecycle.up(self.ctx)
        back = self.kube("get", "configmap", MARKER, "-o", "name")
        if back.code != 0 or MARKER not in back.out:
            return FAIL, f"the config map written before 'down' is gone after 'up': {back.err.strip() or back.out.strip()}"
        return PASS, "'down' stopped everything, 'up' started it again, and the config map written before was still there"

    def idle(self) -> Outcome:
        """Measure the memory the cluster uses once it has settled, and keep the table.

        Inputs:
            None.
        Returns:
            (PASS or FAIL, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            measure.collect
        """
        self.running()
        data = measure.collect(self.ctx, settle=True)
        self.report.memory = data
        return (PASS if data["within"] else FAIL), f"{data['total_mib']:.0f} MiB of the {data['budget_mib']} MiB budget for the whole platform; {data['left_mib']:.0f} MiB are left"

    def remove(self) -> Outcome:
        """Destroy the cluster with its data and check that nothing of it is left.

        Inputs:
            None.
        Returns:
            (PASS or FAIL, the finding).
        Calls:
            lifecycle.destroy
            self.ctx.nodes.machines
            self.ctx.nodes.disks
            self.rt.network_exists - Say whether a network exists.
        """
        if self.ctx is None:
            return SKIP, "no cluster was made"
        lifecycle.destroy(self.ctx, purge=True)
        left = [m.name for m in self.ctx.nodes.machines(self.name)] + self.ctx.nodes.disks(self.name) + ([f"{self.name}-net"] if self.rt.network_exists(f"{self.name}-net") else [])
        return (FAIL, "left behind: " + ", ".join(left)) if left else (PASS, "no container, volume or network of the cluster is left")

    def failover(self) -> Outcome:
        """Stop the first node of the cluster of three and check the cluster still answers.

        Inputs:
            None.
        Returns:
            (PASS or FAIL, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            cluster.node_names
            self.clock
            self.ctx.nodes.stop
            self.cfg.as_int - Give one setting as a whole number inside optional limits.
            cluster.view
            self.sleep - Move the clock on instead of waiting.
        """
        self.running()
        first = cluster.node_names(self.name, self.ctx.profile.nodes)[0]
        began = self.clock()
        self.ctx.nodes.stop(self.name, [first])
        limit = self.cfg.as_int("JDUB_FAILOVER_WAIT", 5, 3600)
        while True:
            seen = cluster.view(self.ctx.nodes, self.name)
            if seen["serving"] and seen["via"] != first:
                return PASS, f"{first} stopped, and the API answered through {seen['via']} after {self.clock() - began:.0f} s"
            if self.clock() - began > limit:
                return FAIL, f"{limit} seconds after {first} stopped the API still does not answer through another node"
            self.sleep(self.cfg.as_int("JDUB_POLL_SECONDS", 1, 60))

    def rejoin(self) -> Outcome:
        """Start the stopped node again and wait until all three are ready.

        Inputs:
            None.
        Returns:
            (PASS, the finding).
        Calls:
            self.running - Give the context of the cluster that start made.
            self.ctx.nodes.start
            cluster.wait_ready
        """
        self.running()
        self.ctx.nodes.start(self.name)
        cluster.wait_ready(self.ctx.nodes, self.name, self.ctx.profile.nodes, self.cfg, self.quiet, self.clock, self.sleep)
        return PASS, "the node that was stopped started again and all three nodes are ready"

    def leftover(self) -> None:
        """Remove what an interrupted acceptance run left behind, so that this run starts from nothing.

        Inputs:
            None.
        Returns:
            Nothing. Nothing is said when there is nothing to remove, and a runtime that does not answer is left for the first check to report.
        Calls:
            lifecycle.build_context
            self.emit
            lifecycle.destroy
        """
        try:
            ctx = lifecycle.build_context(self.cfg, self.rt, "standard", self.name, self.quiet, self.sleep, self.clock)
            if ctx.nodes.machines(self.name) or ctx.nodes.disks(self.name):
                self.emit(f"removing what an earlier acceptance run left in {self.name}")
                lifecycle.destroy(ctx, purge=True)
        except JdubError:
            pass

    def cleanup(self) -> None:
        """Remove whatever the run made, quietly, so that a failure half way leaves nothing behind.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lifecycle.destroy
            self.emit
        """
        if self.ctx is not None:
            try:
                lifecycle.destroy(self.ctx, purge=True)
            except Exception as bad:        # the report already says what failed; a second failure here is only worth a line
                self.emit(f"cleanup of {self.name} did not finish: {bad}")


def run(cfg: Settings, rt: Any, emit: Callable[[str], None] = print, keep: bool = False, sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime.datetime] = lambda: datetime.datetime.now(datetime.timezone.utc)) -> Report:
    """Run the checks of the milestone and return the report.

    Inputs:
        cfg: the settings; the cluster's network is made with no way out for this run, and none of the files of your configuration is read.
        rt: the container runtime.
        emit: shows a line of progress.
        keep: True leaves the cluster of three nodes running at the end, to look at.
        sleep: waits (tests replace it).
        clock: a steady clock (tests replace it).
        now: the time of day (tests replace it).
    Returns:
        The Report. The cluster named JDUB_ACCEPT_CLUSTER is destroyed before and after, with its data; a name that is a cluster you use is refused.
    Calls:
        JdubError - Something JDUB was asked to do cannot be done; the message says why and what to do next, and is shown as it is.
        Acceptance - One run: the checks, in order, each recorded in the report. A failed check stops the checks that need it.
        runtime_step - Ask the container runtime about itself and keep the answer for the report.
        seed_step - Check that the seed is on this machine, since 'up' never downloads.
    """
    if cfg.get("JDUB_ACCEPT_CLUSTER") == profiles.HOME_NAME:
        raise JdubError(f"JDUB_ACCEPT_CLUSTER is {cfg.get('JDUB_ACCEPT_CLUSTER')}, the name of the cluster 'jdub up' makes, and this run removes its cluster with its data: "
                        "give it another name in vars/jdub.env")
    cfg.pin("JDUB_NETWORK_INTERNAL", "true")
    cfg.pin("JDUB_CONFIG_DIR", str(cfg.state_dir() / "accept-reads-none-of-your-files"))      # it proves what JDUB makes, not what your own files turn it into
    acc = Acceptance(cfg, rt, emit, sleep, clock, now)
    acc.leftover()
    base = acc.check("container runtime answers", lambda: runtime_step(acc), needs=False)
    base = acc.check("seed is on this machine", lambda: seed_step(acc)) and base
    acc.check("standard comes up (one node)", lambda: acc.start("standard"))
    for title, work in (("the network has no way out", acc.isolated), ("jdub status says running", acc.state), ("the ops host works", acc.ops),
                        ("data survives down and up", acc.keeps_data), ("idle memory is inside the budget", acc.idle)):
        acc.check(title, work)
    acc.check("destroy --purge leaves nothing", acc.remove, needs=False)
    acc.cleanup()
    acc.blocked = not base
    acc.check("local-dev comes up (three nodes)", lambda: acc.start("local-dev"))
    acc.check("the cluster survives losing its first node", acc.failover)
    acc.check("the lost node rejoins", acc.rejoin)
    if keep:
        acc.emit(f"--keep: the cluster {acc.name} is left running; 'jdub destroy --purge --name {acc.name}' removes it")
    else:
        acc.check("destroy --purge leaves nothing (local-dev)", acc.remove, needs=False)
        acc.cleanup()
    return acc.report


def runtime_step(acc: Acceptance) -> Outcome:
    """Ask the container runtime about itself and keep the answer for the report.

    Inputs:
        acc: the run.
    Returns:
        (PASS, what it said).
    Calls:
        None.
    """
    info = acc.rt.info()
    acc.report.runtime = f"{info['engine']} {info['version']}"
    gb = info["memory_bytes"] / 1024 ** 3
    low = " (a cluster is happier with more)" if info["memory_bytes"] and gb * 1024 < acc.cfg.as_int("JDUB_MIN_MEMORY_MB", 0) else ""
    return PASS, f"{acc.report.runtime}, cgroup v{info['cgroup'] or '?'}, {gb:.1f} GB for containers, {info['cpus']} processors, {info['arch']}{low}"


def seed_step(acc: Acceptance) -> Outcome:
    """Check that the seed is on this machine, since 'up' never downloads.

    Inputs:
        acc: the run.
    Returns:
        (PASS or FAIL, the finding).
    Calls:
        seed.status
        Lock.read
        seed.describe
    """
    have = seed.status(acc.cfg, acc.rt, Lock.read(acc.cfg))
    if have["ready"]:
        return PASS, "every image and the k3s system images are on this machine"
    return FAIL, (seed.describe(acc.cfg, have) or "") + ". Run 'jdub seed build' on a machine with internet, or 'jdub seed load FOLDER'"


def save(cfg: Settings, report: Report) -> List[Path]:
    """Write the report to ci-out/ as text and as JSON.

    Inputs:
        cfg: the settings (the repository folder).
        report: the report.
    Returns:
        The two paths.
    Calls:
        json.dumps - writes JSON text
    """
    folder = cfg.root / "ci-out"
    folder.mkdir(parents=True, exist_ok=True)
    stem = f"accept-{MILESTONE}-{report.started.replace(' ', 'T').replace(':', '').replace('-', '')}"
    paths = [folder / f"{stem}.txt", folder / f"{stem}.json"]
    paths[0].write_text(report.text() + "\n", encoding="utf-8")
    paths[1].write_text(json.dumps(report.data(), indent=2) + "\n", encoding="utf-8")
    return paths
