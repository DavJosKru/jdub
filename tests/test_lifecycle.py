"""The life of a cluster: up, down, destroy and kubectl, as written against the nodes contract, on the fake runtime."""
import base64
import contextlib
import io
import json
import unittest

from tests import support
from jdub import JdubError, cluster, lifecycle, seed
from jdub.runtime_fake import FakeRuntime

GIB = 1024 ** 3
OPS = ["jdub-local-registry", "jdub-local-garage", "jdub-local-dns"]
AIRGAP = "/var/lib/rancher/k3s/agent/images/k3s-airgap-images-amd64.tar.zst"
DROPIN = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"


class Dying(FakeRuntime):
    """A runtime on which the DNS container starts and then stops, as one with a bad configuration would."""

    def start(self, name):
        """Start the container, and stop the DNS one again at once.

        Inputs:
            name: the container.
        Returns:
            Nothing.
        Calls:
            self.move - Change the state of a container.
        """
        super().start(name)
        if name.endswith("-dns"):
            self.move(name, "exited")


class Joining(FakeRuntime):
    """A runtime on which the first node stops by itself as soon as the second one starts, as the first real three-node start did."""

    def start(self, name):
        """Start the container; when the second node starts, stop the first with the lines a real one wrote.

        Inputs:
            name: the container.
        Returns:
            Nothing.
        Calls:
            self.move - Change the state of a container.
        """
        super().start(name)
        if name.endswith("-node-2"):
            self.move("jdub-local-node-1", "exited")
            self.state["containers"]["jdub-local-node-1"]["log"] = list(support.STALL_LOG)


class Base(unittest.TestCase):
    """A lab, a runtime and a context for each test."""

    def setUp(self):
        """Make the lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)

    def make(self, wanted="standard", name="", **runtime):
        """Make a runtime and a context.

        Inputs:
            wanted: the variant.
            name: another cluster name.
            runtime: FakeRuntime arguments.
        Returns:
            Nothing: self.rt, self.ctx, self.lines and self.clock are set.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
        """
        self.rt = self.lab.runtime(**runtime)
        self.ctx, self.lines, self.clock = self.lab.context(self.rt, wanted, name)

    def again(self, wanted="", name="", follow=False):
        """Make a new context on the same runtime, as the next run of jdub would.

        Inputs:
            wanted: the variant, empty for the recorded one.
            name: another cluster name.
            follow: True for a command that works on the only cluster there is when it is given no name.
        Returns:
            Nothing.
        Calls:
            lifecycle.build_context
        """
        self.lines = []
        self.ctx = lifecycle.build_context(self.lab.cfg, self.rt, wanted, name, self.lines.append, self.clock.sleep, self.clock, follow)

    def kube(self, *words):
        """Run kubectl through the context and give what it printed.

        Inputs:
            words: what follows kubectl.
        Returns:
            (exit code, standard output, standard error).
        Calls:
            io.StringIO
            contextlib.redirect_stdout
            contextlib.redirect_stderr
            lifecycle.kubectl
        """
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lifecycle.kubectl(self.ctx, words)
        return code, out.getvalue(), err.getvalue()

    def names(self):
        """List the containers of the runtime in the order they were made.

        Inputs:
            None.
        Returns:
            Their names.
        Calls:
            None.
        """
        return list(self.rt.state["containers"])


class UpTests(Base):
    """Making a cluster."""

    def test_one_node_from_nothing(self):
        """The ops host starts first, then the node; the kubeconfig and the record are written.

        The lines say what is happening.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
            self.assertIn
            json.loads - parses JSON text
            lifecycle.record_path
            self.assertTrue
            cluster.secrets_file
            self.rt.containers
        """
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), OPS + ["jdub-local-node-1"])
        self.assertEqual(self.lines[:5], ["profile: standard: one node (logical), k3s in containers",
                                          "container runtime: fake 0.0, cgroup v2, 8.0 GB for containers, 4 processors",
                                          "note: the images are pinned by digest only, not scanned or hardened yet (milestone M8)",
                                          "starting the ops host: registry, object-store, dns", "starting jdub-local-node-1"])
        self.assertEqual(self.lines[-3:], ["waiting for the cluster: 1 of 1 node(s) ready", f"kubeconfig: {self.ctx.kubeconfig_path()}", "cluster ready"])
        self.assertIn("server: https://127.0.0.1:6443", self.ctx.kubeconfig_path().read_text(encoding="utf-8"))
        self.assertEqual(json.loads(lifecycle.record_path(self.lab.cfg, "jdub-local").read_text(encoding="utf-8")), {"profile": "standard", "nodes": 1})
        self.assertTrue(cluster.secrets_file(self.lab.cfg, "jdub-local").is_file())
        self.assertEqual([c["State"]["Running"] for c in self.rt.containers({"io.jdub.cluster": "jdub-local"})], [True] * 4)

    def test_three_nodes_start_one_after_the_other(self):
        """Every node is made first, then started in turn, each Ready before the next starts.

        The first real three-node start failed when the second and third node were started together: etcd takes one new member at a time.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), OPS + ["jdub-local-node-1", "jdub-local-node-2", "jdub-local-node-3"])
        wanted = ["making jdub-local-node-1, jdub-local-node-2, jdub-local-node-3",
                  "starting jdub-local-node-1", "waiting for the cluster: 1 of 1 node(s) ready",
                  "starting jdub-local-node-2", "waiting for the cluster: 2 of 2 node(s) ready",
                  "starting jdub-local-node-3", "waiting for the cluster: 3 of 3 node(s) ready"]
        self.assertEqual([l for l in self.lines if l.startswith(("making", "starting jdub", "waiting"))], wanted)
        self.assertEqual(self.lines[0], "profile: local-dev: three nodes (logical), k3s in containers")
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_the_nodes_are_made_before_any_of_them_runs_and_started_in_turn(self):
        """No file is copied into a node while another runs, and each start waits for the one before.

        Copying the k3s system images into a container is heavy, and the first node's etcd has to keep up with its heartbeats while it goes on: so
        everything is copied first. After the first start, each node is asked how the cluster is before the next one starts.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.assertLess
            self.assertTrue
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        calls = self.rt.calls
        starts = [calls.index(f"start jdub-local-node-{n}") for n in (1, 2, 3)]
        heavy = [i for i, call in enumerate(calls) if call.startswith(("create jdub-local-node", "copy jdub-local-node"))]
        self.assertEqual(len(heavy), 6)                                      # three containers made, three sets of files copied in
        self.assertLess(max(heavy), starts[0])
        self.assertLess(starts[0], starts[1])
        self.assertLess(starts[1], starts[2])
        self.assertTrue([c for c in calls[starts[0]:starts[1]] if c == "exec jdub-local-node-1"])
        self.assertTrue([c for c in calls[starts[1]:starts[2]] if c.startswith("exec jdub-local-node-")])

    def test_a_node_that_stops_while_the_next_joins_ends_the_start_and_the_third_is_never_started(self):
        """The error names the node that stopped and what the others said; the third is never started.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertNotIn
            self.assertLess
        """
        self.rt = self.lab.runtime()
        self.rt.__class__ = Joining
        self.ctx, self.lines, self.clock = self.lab.context(self.rt, "local-dev")
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        text = str(caught.exception)
        for word in ("jdub-local-node-1 stopped by itself", "waiting for ReadIndex response took too long", "etcd answered too slowly",
                     "The last lines of jdub-local-node-2 (running):", "'jdub destroy --purge' removes it so that 'jdub up' starts from nothing"):
            self.assertIn(word, text)
        self.assertNotIn("node-3 (", text)                               # the third was never started, so it has nothing to say
        self.assertNotIn("start jdub-local-node-3", self.rt.calls)
        self.assertLess(self.clock.now, 10)

    def test_one_node_is_started_once_and_waited_for_once(self):
        """One server is started once and waited for once.

        With one server there is nothing to stage: one line for the start and one wait, and no empty second start.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
        """
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual([l for l in self.lines if l.startswith(("starting", "waiting"))],
                         ["starting the ops host: registry, object-store, dns", "starting jdub-local-node-1", "waiting for the cluster: 1 of 1 node(s) ready"])

    def test_a_stopped_three_node_cluster_is_started_all_at_once(self):
        """A stopped three-node cluster is started all at once.

        Its servers know each other and three of them need two running before any answers, so the first is not waited for alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.names - List the containers of the runtime in the order they were made.
            lifecycle.down
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        made = self.names()
        lifecycle.down(self.ctx)
        self.again("local-dev")
        lifecycle.up(self.ctx)
        wanted = ["starting jdub-local-node-1, jdub-local-node-2, jdub-local-node-3", "waiting for the cluster: 3 of 3 node(s) ready"]
        self.assertEqual([l for l in self.lines if l.startswith(("starting jdub", "waiting"))], wanted)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.names(), made)

    def test_a_three_node_cluster_that_is_running_is_left_as_it_is(self):
        """Up on a running three-node cluster starts nothing new.

        Up on a running cluster starts nothing new: the same containers, and the wait finds all three nodes at once.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.names - List the containers of the runtime in the order they were made.
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        made = self.names()
        self.again("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), made)
        self.assertEqual([l for l in self.lines if l.startswith("waiting")], ["waiting for the cluster: 3 of 3 node(s) ready"])
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_up_twice_changes_nothing(self):
        """The second run finds everything there: the same containers and the same keys.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            cluster.secrets
            self.names - List the containers of the runtime in the order they were made.
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
        """
        self.make()
        lifecycle.up(self.ctx)
        keys, made = cluster.secrets(self.lab.cfg, "jdub-local"), self.names()
        self.again("standard")
        lifecycle.up(self.ctx)
        self.assertEqual((self.names(), cluster.secrets(self.lab.cfg, "jdub-local")), (made, keys))
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_a_run_that_stopped_before_the_files_went_in_is_repaired(self):
        """A run that stopped before a file went into a container is repaired by the next run.

        The container's configuration file goes in then, and nothing has to be destroyed first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
            self.rt.fail.clear
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.names - List the containers of the runtime in the order they were made.
        """
        self.make(fail=["copy:jdub-local-garage"])
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        self.assertIn("injected failure for jdub-local-garage", str(caught.exception))
        self.assertEqual(self.rt.state["containers"]["jdub-local-garage"]["files"], {})
        self.rt.fail.clear()
        self.again()
        lifecycle.up(self.ctx)
        files = {name: sorted(box["files"]) for name, box in self.rt.state["containers"].items()}
        self.assertEqual((files["jdub-local-garage"], files["jdub-local-dns"]), (["/garage.toml"], ["/Corefile"]))
        self.assertEqual(self.names(), OPS + ["jdub-local-node-1"])
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_up_starts_what_down_stopped(self):
        """After down, up starts the same containers again; no new ones are made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.names - List the containers of the runtime in the order they were made.
            lifecycle.down
            self.assertEqual
            self.rt.containers
            self.again - Make a new context on the same runtime, as the next run of jdub would.
        """
        self.make()
        lifecycle.up(self.ctx)
        made = self.names()
        lifecycle.down(self.ctx)
        self.assertEqual([c["State"]["Running"] for c in self.rt.containers({"io.jdub.cluster": "jdub-local"})], [False] * 4)
        self.again()
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), made)
        self.assertEqual([c["State"]["Running"] for c in self.rt.containers({"io.jdub.cluster": "jdub-local"})], [True] * 4)

    def test_data_survives_down_and_up(self):
        """What was written in the cluster is there after a stop and a start.

        The node's data is on a volume.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.kube
            lifecycle.down
            self.again - Make a new context on the same runtime, as the next run of jdub would.
        """
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(self.kube("create", "configmap", "mine")[0], 0)
        lifecycle.down(self.ctx)
        self.again()
        lifecycle.up(self.ctx)
        self.assertEqual(self.kube("get", "configmap", "mine", "-o", "name"), (0, "configmap/mine\n", ""))

    def test_a_second_cluster_by_name(self):
        """--name gives a cluster of its own: other names, its own record and keys, the first one untouched.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            self.assertTrue
            lifecycle.record_path
            self.assertFalse
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
        """
        self.make(name="other")
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), ["other-registry", "other-garage", "other-dns", "other-node-1"])
        self.assertTrue(lifecycle.record_path(self.lab.cfg, "other").is_file())
        self.assertFalse(lifecycle.record_path(self.lab.cfg, "jdub-local").exists())
        self.assertEqual(self.ctx.kubeconfig_path().parent.name, "other")


class RefusalTests(Base):
    """Things `up` will not do."""

    def test_nothing_is_made_without_the_seed(self):
        """A machine with no images gets the error that names the next command, and nothing is made.

        Nothing is created, recorded or kept.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            lifecycle.recorded
            self.assertFalse
            cluster.secrets_file
        """
        self.make(seeded=False)
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        self.assertIn("jdub seed build", str(caught.exception))
        self.assertEqual((self.names(), self.rt.state["networks"], self.rt.state["volumes"]), ([], {}, {}))
        self.assertEqual(lifecycle.recorded(self.lab.cfg, "jdub-local"), "")
        self.assertFalse(cluster.secrets_file(self.lab.cfg, "jdub-local").exists())

    def test_another_shape_is_refused_while_the_cluster_exists(self):
        """A cluster of one is not turned into a cluster of three by accident, running or stopped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.down
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertRaises
            self.assertIn
        """
        self.make()
        lifecycle.up(self.ctx)
        for step in (lambda: None, lambda: lifecycle.down(self.ctx)):
            step()
            self.again("local-dev")
            with self.assertRaises(JdubError) as caught:
                lifecycle.up(self.ctx)
            self.assertIn("jdub destroy --purge", str(caught.exception))

    def test_another_shape_is_refused_while_the_data_exists(self):
        """Another shape is still refused after destroy, because destroy keeps the data.

        The cluster is gone but its data is not, so the same refusal holds.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.destroy
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertRaises
            self.assertIn
        """
        self.make()
        lifecycle.up(self.ctx)
        lifecycle.destroy(self.ctx)
        self.again("local-dev")
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        self.assertIn("the cluster jdub-local was made as standard and keeps its data: run 'jdub destroy --purge' first to make it local-dev", str(caught.exception))

    def test_another_shape_after_purge(self):
        """purge removes the data and the record, and then the new shape is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.destroy
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
            lifecycle.recorded
            self.names - List the containers of the runtime in the order they were made.
        """
        self.make()
        lifecycle.up(self.ctx)
        lifecycle.destroy(self.ctx, purge=True)
        self.again("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual(lifecycle.recorded(self.lab.cfg, "jdub-local"), "local-dev")
        self.assertEqual(len([n for n in self.names() if "node" in n]), 3)

    def test_the_recorded_variant_is_used_when_none_is_named(self):
        """down, status, kubectl and the rest need no --profile, because the cluster remembers its variant.

        A named variant wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.again()
        self.assertEqual(self.ctx.profile.variant, "local-dev")
        self.again("standard")
        self.assertEqual(self.ctx.profile.variant, "standard")
        self.lab.cfg.values["JDUB_PROFILE"] = "standard"
        self.again(name="no-record")
        self.assertEqual(self.ctx.profile.variant, "standard")

    def test_a_cluster_that_never_gets_ready(self):
        """After JDUB_UP_WAIT seconds the error says so and shows the node's last lines.

        The cluster is left standing for 'jdub status'.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
            self.rt.containers
            self.assertFalse
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
        """
        self.make(never_ready=True)
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        self.assertIn("was not ready after 30 seconds", str(caught.exception))
        self.assertIn("(fake log of jdub-local-node-1)", str(caught.exception))
        self.assertEqual([c["State"]["Running"] for c in self.rt.containers({"io.jdub.cluster": "jdub-local"})], [True] * 4)
        self.assertFalse(self.ctx.kubeconfig_path().exists())

    def test_a_failure_in_the_middle_can_be_repeated(self):
        """When the node cannot be made the ops host stays, and a second up finishes what is left.

        Once the fault is gone, up does not repeat the rest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            self.rt.fail.clear
            self.again - Make a new context on the same runtime, as the next run of jdub would.
        """
        self.make(fail=["create:jdub-local-node-1"])
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        self.assertIn("injected failure for jdub-local-node-1", str(caught.exception))
        self.assertEqual(self.names(), OPS)
        self.rt.fail.clear()
        self.again()
        lifecycle.up(self.ctx)
        self.assertEqual(self.names(), OPS + ["jdub-local-node-1"])
        self.assertEqual(self.lines[-1], "cluster ready")


class WarningTests(Base):
    """Things `up` says but does not stop for."""

    def test_a_small_runtime_gets_a_warning_with_the_way_to_change_it(self):
        """Under JDUB_MIN_MEMORY_MB the line names Docker Desktop's setting and the Windows file.

        Up goes on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.rt.info
            lifecycle.up
            self.assertEqual
            self.assertIn
        """
        self.make()
        info = self.rt.info()
        self.rt.info = lambda: dict(info, memory_bytes=2 * GIB)
        lifecycle.up(self.ctx)
        warning = [l for l in self.lines if l.startswith("warning")]
        self.assertEqual(len(warning), 1)
        self.assertIn("offers 2.0 GB and a cluster is happier with at least 4.0 GB", warning[0])
        self.assertIn(".wslconfig", warning[0])
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_an_unknown_memory_size_is_not_a_warning(self):
        """A runtime that does not say how much it has is given the benefit of the doubt.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.rt.info
            lifecycle.up
            self.assertFalse
        """
        self.make()
        info = self.rt.info()
        self.rt.info = lambda: dict(info, memory_bytes=0)
        lifecycle.up(self.ctx)
        self.assertFalse([l for l in self.lines if l.startswith("warning")])

    def test_an_ops_service_that_stops_is_a_warning_not_a_failure(self):
        """The cluster does not need the DNS container yet, so up finishes, and says which one stopped.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            lifecycle.up
            self.assertTrue
            self.assertEqual
        """
        self.rt = self.lab.runtime()
        self.rt.__class__ = Dying
        self.ctx, self.lines, self.clock = self.lab.context(self.rt)
        lifecycle.up(self.ctx)
        self.assertTrue([l for l in self.lines if l.startswith("warning: jdub-local-dns stopped right after it started")])
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_a_network_with_no_way_out_writes_no_kubeconfig(self):
        """No port is published on this computer, so there is no kubeconfig, and the line says so.

        jdub kubectl still works.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertTrue
            self.assertFalse
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
            self.assertEqual
            self.kube
            self.rt.inspect
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.make()
        lifecycle.up(self.ctx)
        self.assertTrue([l for l in self.lines if l.startswith("no kubeconfig was written")])
        self.assertFalse(self.ctx.kubeconfig_path().exists())
        self.assertEqual(self.kube("get", "nodes")[0], 0)
        self.assertEqual(self.rt.inspect("jdub-local-node-1")["NetworkSettings"]["Ports"], {})


class NoWayOutTests(Base):
    """A network with no way out gives a node no default route, and k3s ends after waiting 60 seconds for one: JDUB adds the route as it starts the node."""

    ROUTE = "default dev eth0 scope link"

    def routed(self, count):
        """Say how the routes of the cluster's nodes and their states are.

        Inputs:
            count: how many nodes the cluster has.
        Returns:
            A list of (state, first line of `ip route`) for the nodes in order.
        Calls:
            self.rt.inspect
            self.rt.exec
        """
        names = [f"jdub-local-node-{number}" for number in range(1, count + 1)]
        return [(self.rt.inspect(name)["State"]["Status"], self.rt.exec(name, ["ip", "route"]).out.splitlines()[0]) for name in names]

    def test_one_node_comes_up_with_its_route(self):
        """`up` on such a network reaches cluster ready, and the node has the route that kept it alive.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.routed - Say how the routes of the cluster's nodes and their states are.
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.routed(1), [("running", self.ROUTE)])

    def test_three_nodes_come_up_with_their_routes(self):
        """The three nodes, started one after the other, all get the route.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.routed - Say how the routes of the cluster's nodes and their states are.
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.routed(3), [("running", self.ROUTE)] * 3)

    def test_down_and_up_give_the_routes_again(self):
        """The next up adds the route to every node again.

        The route lives as long as the container's network does, so the next `up` has to add it again to every node.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.down
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
            self.routed - Say how the routes of the cluster's nodes and their states are.
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.make("local-dev")
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        self.again("local-dev")
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.routed(3), [("running", self.ROUTE)] * 3)

    def test_without_ip_in_the_image_up_stops_with_the_way_out_of_it(self):
        """With no ip in the image, up stops at once with an error that names the cause.

        No `ip` and no applet: `up` ends at once with an error that names the cause, and does not wait for a cluster that cannot come.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.make(ip="none")
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        for word in ("jdub-local-node-1 is on a network with no way out", "'ip route add default dev eth0'", "Leave out --isolated"):
            self.assertIn(word, str(caught.exception))
        self.assertEqual([line for line in self.lines if line.startswith("waiting")], [])

    def test_a_network_with_a_way_out_needs_none_of_this(self):
        """On an ordinary network the node has its route from the start and the cluster comes up as before.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.routed - Say how the routes of the cluster's nodes and their states are.
            self.rt.exec
        """
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.routed(1), [("running", self.ROUTE)])
        self.assertEqual(self.rt.exec("jdub-local-node-1", ["ip", "route", "add", "default", "dev", "eth0"]).code, 2)


class CgroupTests(Base):
    """A runtime on cgroup v1: Kubernetes 1.35 and later refuse it unless the kubelet is told it may."""

    def test_the_node_is_given_the_permission_and_the_cluster_starts(self):
        """On cgroup v1 the node gets the kubelet's permission, one warning says so, and the cluster comes up.

        Without the permission the node stops at once, as it did on the first real run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
            self.assertIn
            base64.b64decode
        """
        self.make(cgroup="1")
        lifecycle.up(self.ctx)
        warnings = [line for line in self.lines if line.startswith("warning")]
        self.assertEqual(len(warnings), 1)
        for word in ("the runtime uses cgroup v1", "1.35", "JDUB_CGROUP_V1=allow", "docs/TROUBLESHOOTING.md"):
            self.assertIn(word, warnings[0])
        self.assertEqual(self.lines[-1], "cluster ready")
        node = self.rt.state["containers"]["jdub-local-node-1"]
        self.assertEqual(node["state"], "running")
        self.assertIn("failCgroupV1: false", base64.b64decode(node["files"][DROPIN]).decode("utf-8"))

    def test_cgroup_v2_gets_no_drop_in_and_no_warning(self):
        """On cgroup v2 the node carries the system images only, and nothing is said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
        """
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(sorted(self.rt.state["containers"]["jdub-local-node-1"]["files"]), [AIRGAP])
        self.assertEqual([line for line in self.lines if line.startswith("warning")], [])

    def test_a_three_node_cluster_gives_every_node_the_permission(self):
        """Each of the three nodes gets the file, because each has a kubelet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.assertEqual
        """
        self.make("local-dev", cgroup="1")
        lifecycle.up(self.ctx)
        self.assertEqual([DROPIN in self.rt.state["containers"][f"jdub-local-node-{n}"]["files"] for n in (1, 2, 3)], [True] * 3)
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_refuse_stops_before_anything_is_made(self):
        """With JDUB_CGROUP_V1=refuse a cgroup v1 runtime is an error that says how to move to v2.

        On cgroup v2 the setting changes nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
        """
        self.make(cgroup="1")
        self.lab.cfg.values["JDUB_CGROUP_V1"] = "refuse"
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        for word in ("the runtime uses cgroup v1", "JDUB_CGROUP_V1 is refuse", "no cluster is made", "docs/TROUBLESHOOTING.md", "JDUB_CGROUP_V1=allow"):
            self.assertIn(word, str(caught.exception))
        self.assertEqual((self.names(), self.rt.state["networks"], self.rt.state["volumes"]), ([], {}, {}))
        self.make()
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")

    def test_the_setting_must_be_allow_or_refuse(self):
        """Any other word is an error, on either kind of runtime, and nothing is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.up
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
        """
        for host in ("1", "2"):
            self.make(cgroup=host)
            self.lab.cfg.values["JDUB_CGROUP_V1"] = "maybe"
            with self.assertRaises(JdubError) as caught:
                lifecycle.up(self.ctx)
            self.assertEqual(str(caught.exception), "JDUB_CGROUP_V1 is 'maybe': it must be allow or refuse")
            self.assertEqual(self.names(), [])

    def test_a_node_an_earlier_run_made_without_the_permission_is_mended_by_destroy_and_up(self):
        """A node made without the permission is mended by 'destroy' and 'up', and 'up' says so.

        'up' does not put the file into a node that has already run, so that nothing a person changed in it is overwritten.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.ctx.nodes.create
            cluster.server_specs
            seed.airgap_path
            self.assertEqual
            self.assertRaises
            lifecycle.up
            self.assertIn
            self.assertLess
            lifecycle.destroy
        """
        self.make(cgroup="1")
        self.ctx.nodes.create("jdub-local", cluster.server_specs(self.ctx.profile, self.lab.cfg, self.ctx.lock, "tok", seed.airgap_path(self.lab.cfg)))
        self.assertEqual(self.rt.state["containers"]["jdub-local-node-1"]["state"], "exited")
        with self.assertRaises(JdubError) as caught:
            lifecycle.up(self.ctx)
        text = str(caught.exception)
        for word in ("jdub-local-node-1 stopped by itself", "kubelet is configured to not run on a host using cgroup v1", "'jdub destroy' and then 'jdub up'"):
            self.assertIn(word, text)
        self.assertLess(self.clock.now, 10)
        lifecycle.destroy(self.ctx)
        self.assertIn("jdub-local-node-1-data", self.rt.state["volumes"])
        lifecycle.up(self.ctx)
        self.assertEqual(self.lines[-1], "cluster ready")
        self.assertEqual(self.rt.state["containers"]["jdub-local-node-1"]["state"], "running")


class DownAndDestroyTests(Base):
    """Stopping and removing."""

    def test_down_keeps_everything(self):
        """It stops the machines and says how many, and that the data is kept.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.lines.clear
            lifecycle.down
            self.assertEqual
            self.assertTrue
        """
        self.make()
        lifecycle.up(self.ctx)
        self.lines.clear()
        lifecycle.down(self.ctx)
        self.assertEqual(self.lines, ["stopped 4 of 4 machine(s) of jdub-local; their data is kept and 'jdub up' starts them again"])
        self.assertEqual(len(self.rt.state["volumes"]), 4)
        self.lines.clear()
        lifecycle.down(self.ctx)
        self.assertTrue(self.lines[0].startswith("stopped 0 of 4"))

    def test_down_with_no_cluster(self):
        """Not an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.down
            self.assertEqual
        """
        self.make()
        lifecycle.down(self.ctx)
        self.assertEqual(self.lines, ["there is no cluster jdub-local: nothing to stop"])

    def test_destroy_keeps_the_data_and_the_keys(self):
        """The machines, the network and the kubeconfig go; the volumes and the keys stay.

        So that up brings the same cluster back.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            cluster.secrets
            self.kube
            self.lines.clear
            lifecycle.destroy
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            self.assertFalse
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
            self.again - Make a new context on the same runtime, as the next run of jdub would.
        """
        self.make()
        lifecycle.up(self.ctx)
        keys = cluster.secrets(self.lab.cfg, "jdub-local")
        self.kube("create", "configmap", "mine")
        self.lines.clear()
        lifecycle.destroy(self.ctx)
        self.assertEqual(self.lines, ["removed 4 thing(s) of jdub-local; its data volumes are kept ('jdub destroy --purge' removes them)"])
        self.assertEqual((self.names(), self.rt.state["networks"]), ([], {}))
        self.assertEqual(len(self.rt.state["volumes"]), 4)
        self.assertFalse(self.ctx.kubeconfig_path().exists())
        self.assertEqual(cluster.secrets(self.lab.cfg, "jdub-local"), keys)
        self.again()
        lifecycle.up(self.ctx)
        self.assertEqual(self.kube("get", "configmap", "mine", "-o", "name")[0], 0)

    def test_purge_removes_everything_it_made(self):
        """A purge removes containers, volumes (eight things), keys, record and kubeconfig.

        Nothing is left on this computer, and the next cluster starts empty.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.kube
            self.lines.clear
            lifecycle.destroy
            self.assertEqual
            self.names - List the containers of the runtime in the order they were made.
            self.assertFalse
            self.lab.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
            self.again - Make a new context on the same runtime, as the next run of jdub would.
        """
        self.make()
        lifecycle.up(self.ctx)
        self.kube("create", "configmap", "mine")
        self.lines.clear()
        lifecycle.destroy(self.ctx, purge=True)
        self.assertEqual(self.lines, ["removed 8 thing(s) of jdub-local; all its data is gone"])
        self.assertEqual((self.names(), self.rt.state["networks"], self.rt.state["volumes"]), ([], {}, {}))
        self.assertFalse((self.lab.cfg.state_dir() / "jdub-local").exists())
        self.again("standard")
        lifecycle.up(self.ctx)
        self.assertEqual(self.kube("get", "configmap", "mine", "-o", "name")[0], 1)

    def test_destroy_with_no_cluster(self):
        """Not an error, and it says there is nothing to remove.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.destroy
            self.assertEqual
        """
        self.make()
        lifecycle.destroy(self.ctx, purge=True)
        self.assertEqual(self.lines, ["there is no cluster jdub-local: nothing to remove"])


class KubectlTests(Base):
    """kubectl inside the first running server."""

    def test_output_and_exit_code_pass_through(self):
        """What kubectl prints and its exit code come back as they are.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.kube
            self.assertEqual
            self.assertTrue
            self.assertIn
        """
        self.make()
        lifecycle.up(self.ctx)
        code, out, _ = self.kube("get", "nodes")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("NAME   STATUS"))
        self.assertIn("jdub-local-node-1   Ready", out)
        code, out, err = self.kube("get", "nothing")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "fake kubectl: not understood: get nothing\n")

    def test_no_running_server(self):
        """Before up and after down the error says what to run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertRaises
            lifecycle.kubectl
            self.assertEqual
            lifecycle.up
            lifecycle.down
        """
        self.make()
        with self.assertRaises(JdubError) as caught:
            lifecycle.kubectl(self.ctx, ["get", "nodes"])
        self.assertEqual(str(caught.exception), "no server of jdub-local is running: start it with 'jdub up'")
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        with self.assertRaises(JdubError):
            lifecycle.kubectl(self.ctx, ["get", "nodes"])

    def test_it_goes_through_a_server_that_is_up(self):
        """With the first node stopped, the second answers.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.ctx.nodes.stop
            self.assertEqual
            self.kube
        """
        self.make("local-dev")
        lifecycle.up(self.ctx)
        self.ctx.nodes.stop("jdub-local", ["jdub-local-node-1"])
        self.assertEqual(self.kube("get", "nodes")[0], 0)


class ContextTests(Base):
    """Small things the context knows."""

    def test_needed_images_follow_the_profile(self):
        """k3s, and one image for each ops service the profile lists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertEqual
            lifecycle.needed_images
        """
        self.make()
        self.assertEqual(lifecycle.needed_images(self.ctx.profile), ["k3s", "registry", "garage", "coredns"])

    def test_paths_are_in_the_state_folder(self):
        """The kubeconfig and the record sit under the cluster's own folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            self.assertEqual
            self.ctx.kubeconfig_path - Name the file the cluster's kubeconfig is written to.
            self.lab.cfg.state_dir - Give the folder where JDUB keeps what a cluster needs between runs.
            lifecycle.record_path
            lifecycle.recorded
        """
        self.make()
        self.assertEqual(self.ctx.kubeconfig_path(), self.lab.cfg.state_dir() / "jdub-local" / "kubeconfig")
        self.assertEqual(lifecycle.record_path(self.lab.cfg, "jdub-local"), self.lab.cfg.state_dir() / "jdub-local" / "cluster.json")
        self.assertEqual(lifecycle.recorded(self.lab.cfg, "jdub-local"), "")

    def test_a_damaged_record_is_no_record(self):
        """A record that is not JSON is read as none, so a cluster is never lost to a bad file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.record_path
            self.assertEqual
            lifecycle.recorded
        """
        self.make()
        lifecycle.record_path(self.lab.cfg, "jdub-local").parent.mkdir(parents=True)
        lifecycle.record_path(self.lab.cfg, "jdub-local").write_text("{ not json", encoding="utf-8")
        self.assertEqual(lifecycle.recorded(self.lab.cfg, "jdub-local"), "")

    def test_a_cluster_made_under_the_earlier_name_is_found_when_no_name_is_given(self):
        """A cluster made before the rename is still jdub-a, and destroy finds it without being told.

        Once it is gone the next up makes jdub-local.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
            self.assertIn
            lifecycle.destroy
            self.names - List the containers of the runtime in the order they were made.
        """
        self.make("local-dev", "jdub-a")
        lifecycle.up(self.ctx)
        self.again()
        self.assertEqual((self.ctx.name, self.ctx.profile.variant), ("jdub-a", "local-dev"))
        self.assertIn("the cluster here is jdub-a, made before the profiles were renamed", self.lines[0])
        lifecycle.destroy(self.ctx, purge=True)
        self.assertEqual(self.names(), [])
        self.again("standard")
        self.assertEqual(self.ctx.name, "jdub-local")
        self.assertEqual([line for line in self.lines if "renamed" in line], [])

    def test_the_new_name_wins_when_both_clusters_exist_and_a_name_given_is_kept(self):
        """When jdub-local exists, no command is turned to jdub-a, and a name that is given is used as it is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
        """
        self.make("standard", "jdub-a")
        lifecycle.up(self.ctx)
        self.again("standard", "jdub-local")
        lifecycle.up(self.ctx)
        self.again()
        self.assertEqual(self.ctx.name, "jdub-local")
        self.again("", "jdub-a")
        self.assertEqual(self.ctx.name, "jdub-a")
        self.assertEqual([line for line in self.lines if "renamed" in line], [])


if __name__ == "__main__":
    unittest.main()
