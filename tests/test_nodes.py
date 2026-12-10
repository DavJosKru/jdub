"""The nodes contract: every adapter must pass the same test, and a broken adapter must fail it."""
import unittest

from tests import support
from jdub import JdubError
from jdub.lock import Lock
from jdub.proc import Result
from jdub.nodes import adapter_for
from jdub.nodes.contract import Disk, File, Spec, check_contract
from jdub.nodes.container import ContainerNodes
from jdub.nodes.fake import FakeNodes


class ContractTests(unittest.TestCase):
    """check_contract on each adapter."""

    def setUp(self):
        """Make a lab and two machine requests that any adapter can make.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Lock.read
            Spec
            Disk
            File
        """
        self.lab = support.Lab(("vars", "bundles", "schemas", "iac"))
        self.addCleanup(self.lab.close)
        self.image = Lock.read(self.lab.cfg).image("registry")
        self.specs = [Spec("t-a", "server", self.image, disks=(Disk("data", "/data"),), files=(File("/etc/a", b"a"),)), Spec("t-b", "agent", self.image)]

    def test_fake_adapter(self):
        """The in-memory adapter keeps the contract, which is what makes it a fair stand-in.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            check_contract
            FakeNodes
        """
        self.assertEqual(check_contract(FakeNodes(), "ct", self.specs), [])

    def test_container_adapter(self):
        """The container adapter keeps it too, on the fake runtime.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            check_contract
            ContainerNodes
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
        """
        self.assertEqual(check_contract(ContainerNodes(self.lab.runtime(), self.lab.cfg), "ct", self.specs), [])

    def test_broken_adapters_are_caught(self):
        """An adapter that loses disks, forgets the order or lets a stopped machine run is reported.

        Each has its own message.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.boxes.values
            self.assertTrue
            check_contract
        """
        class Loses(FakeNodes):
            """Forgets that disks outlive machines."""

            def destroy(self, cluster, purge=False):
                """Remove the disks whatever purge says."""
                return super().destroy(cluster, True)

        class Reverses(FakeNodes):
            """Gives the machines back in the wrong order."""

            def create(self, cluster, specs, start=True):
                """Make them and answer reversed."""
                return list(reversed(super().create(cluster, specs, start)))

        class Runs(FakeNodes):
            """Runs commands even on stopped machines."""

            def run(self, machine, argv, timeout=60, stdin=None):
                """Answer as if the machine were up."""
                for boxes in self.boxes.values():
                    if machine.name in boxes:
                        boxes[machine.name]["state"] = "running"
                        try:
                            return super().run(machine, argv, timeout, stdin)
                        finally:
                            boxes[machine.name]["state"] = "stopped"
                return super().run(machine, argv, timeout, stdin)

        class Silent(FakeNodes):
            """Lists no cluster at all."""

            def clusters(self):
                """Answer with nothing."""
                return []

        class Remembers(FakeNodes):
            """Keeps listing a cluster after its machines are gone."""

            def clusters(self):
                """Answer with every cluster ever made."""
                self.seen = getattr(self, "seen", set()) | set(super().clusters())
                return sorted(self.seen)

        self.assertTrue(any("clusters must list" in p for p in check_contract(Silent(), "ct", self.specs)))
        self.assertTrue(any("must not be listed" in p for p in check_contract(Remembers(), "ct", self.specs)))
        self.assertTrue(any("keep the disks" in p for p in check_contract(Loses(), "ct", self.specs)))
        self.assertTrue(any("order" in p for p in check_contract(Reverses(), "ct", self.specs)))
        self.assertTrue(any("stopped machine must not run" in p for p in check_contract(Runs(), "ct", self.specs)))

    def test_usage_is_part_of_the_contract(self):
        """An adapter that reports memory for a stopped machine is caught.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.boxes.get - Give one setting as text.
            self.assertTrue
            check_contract
        """
        class Reports(FakeNodes):
            """Reports every machine."""

            def usage(self, cluster):
                """Give a number for every machine, running or not."""
                return {name: 1 for name in self.boxes.get(cluster, {})}

        self.assertTrue(any("usage" in p for p in check_contract(Reports(), "ct", self.specs)))


class ContainerAdapterTests(unittest.TestCase):
    """Things only the container adapter does."""

    def setUp(self):
        """Make a lab.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            ContainerNodes
            Lock.read
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.rt = self.lab.runtime()
        self.nodes = ContainerNodes(self.rt, self.lab.cfg)
        self.image = Lock.read(self.lab.cfg).image("registry")

    def test_labels_network_and_volumes(self):
        """Everything is named and labelled by cluster, so that JDUB finds exactly its own again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.nodes.create
            Spec
            Disk
            self.rt.inspect
            self.assertEqual
            self.assertTrue
            self.rt.network_exists - Say whether a network exists.
            self.nodes.disks
        """
        self.nodes.create("k", [Spec("k-a", "server", self.image, disks=(Disk("data", "/data"),))])
        record = self.rt.inspect("k-a")
        self.assertEqual(record["Config"]["Labels"], {"io.jdub.managed": "true", "io.jdub.cluster": "k", "io.jdub.role": "server"})
        self.assertTrue(self.rt.network_exists("k-net"))
        self.assertEqual(self.nodes.disks("k"), ["k-a-data"])

    def test_clusters_lists_every_cluster_that_has_a_container(self):
        """clusters lists the clusters that have a container, running or not.

        They are found by their label; a cluster with only its disks left is not listed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.nodes.clusters
            self.nodes.create
            Spec
            Disk
            self.nodes.destroy
            self.nodes.disks
        """
        self.assertEqual(self.nodes.clusters(), [])
        self.nodes.create("b", [Spec("b-a", "server", self.image)])
        self.nodes.create("a", [Spec("a-a", "server", self.image, disks=(Disk("data", "/data"),))], start=False)
        self.assertEqual(self.nodes.clusters(), ["a", "b"])
        self.nodes.destroy("a")
        self.assertEqual((self.nodes.clusters(), self.nodes.disks("a")), (["b"], ["a-a-data"]))

    def test_a_container_of_another_cluster_is_never_taken(self):
        """A name that exists and belongs to something else is an error, not an adoption.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.nodes.create
            Spec
            self.assertRaises
            self.assertIn
        """
        self.nodes.create("one", [Spec("same", "server", self.image)])
        with self.assertRaises(JdubError) as caught:
            self.nodes.create("two", [Spec("same", "server", self.image)])
        self.assertIn("does not belong to the cluster two", str(caught.exception))

    def test_a_container_left_without_its_files_gets_them_on_the_next_create(self):
        """A container left without its files gets them, and is started, on the next create.

        A run that stopped between making a container and filling it leaves one that is made and empty.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Spec
            File
            self.rt.fail.add - Add a file to the plan.
            self.assertRaises
            self.nodes.create
            self.assertEqual
            self.rt.fail.clear
            self.assertTrue
            self.rt.inspect
        """
        spec = Spec("k-a", "server", self.image, files=(File("/etc/a", b"a"), File("/etc/b", b"b")))
        self.rt.fail.add("copy:k-a")
        with self.assertRaises(JdubError):
            self.nodes.create("k", [spec])
        self.assertEqual(self.rt.state["containers"]["k-a"]["files"], {})
        self.rt.fail.clear()
        self.nodes.create("k", [spec])
        self.assertEqual(sorted(self.rt.state["containers"]["k-a"]["files"]), ["/etc/a", "/etc/b"])
        self.assertTrue(self.rt.inspect("k-a")["State"]["Running"])

    def test_a_container_that_has_been_started_is_never_filled_again(self):
        """A container that has been started is never filled again.

        Once a container has run, its files may have been changed by what ran, so a later create leaves them alone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Spec
            File
            self.nodes.create
            self.assertEqual
            self.rt.calls.count
            self.nodes.stop
        """
        spec = Spec("k-a", "server", self.image, files=(File("/etc/a", b"a"),))
        self.nodes.create("k", [spec])
        self.nodes.create("k", [spec], start=False)
        self.assertEqual(self.rt.calls.count("copy k-a"), 1)
        self.nodes.stop("k")
        self.nodes.create("k", [spec], start=False)
        self.assertEqual(self.rt.calls.count("copy k-a"), 1)

    def test_isolated_network_publishes_no_ports(self):
        """On a network with no way out the ports are dropped, since nothing can be published from one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Spec
            self.assertEqual
            self.nodes.container_spec - Turn a request for a machine into the words of the runtime.
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        spec = Spec("k-a", "server", self.image, ports=(("127.0.0.1", 6443, 6443),))
        self.assertEqual(self.nodes.container_spec("k", spec).ports, ())
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "0"
        self.assertEqual(self.nodes.container_spec("k", spec).ports, (("127.0.0.1", 6443, 6443),))

    def isolated(self, **runtime):
        """Make the settings ask for a network with no way out, on a runtime with the programs asked for.

        Make the settings ask for a network with no way out, and the adapter on a runtime that has the programs asked for.

        Inputs:
            runtime: FakeRuntime arguments, such as ip="busybox".
        Returns:
            Nothing: self.rt and self.nodes are the new ones.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            ContainerNodes
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.rt = self.lab.runtime(**runtime)
        self.nodes = ContainerNodes(self.rt, self.lab.cfg)

    def answering(self, code, said, asked):
        """Make a stand-in for the runtime's exec that answers every command the same way.

        It notes each command it is asked.

        Inputs:
            code: the exit code of every answer.
            said: the words on its standard error.
            asked: a list that gets (container, command) for each command.
        Returns:
            The function to put in place of the runtime's exec.
        Calls:
            Result
        """
        def answer(name, argv, timeout=60, stdin=None):
            """Answer a command the same way whatever it is.

            Inputs:
                name: the container.
                argv: the command.
                timeout: ignored.
                stdin: ignored.
            Returns:
                The Result: the code and the words that were asked for.
            Calls:
                asked.append
                Result
            """
            asked.append((name, list(argv)))
            return Result(code, "", said)

        return answer

    def pair(self):
        """Give a server, an agent and a registry for one cluster, k.

        Inputs:
            None.
        Returns:
            The three Specs.
        Calls:
            Spec
        """
        return [Spec("k-s", "server", self.image), Spec("k-a", "agent", self.image), Spec("k-r", "registry", self.image)]

    def test_a_node_on_a_network_with_no_way_out_is_given_a_route(self):
        """Kubernetes nodes, and only they, get the default route as they start on such a network.

        Kubernetes nodes, and only they, get `ip route add default dev eth0` as they start, so that k3s finds an address and goes on.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
            self.rt.calls.count
            self.rt.inspect
            self.rt.exec
            self.assertNotIn
            self.nodes.wants_route - Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.
        """
        self.isolated()
        made = self.nodes.create("k", self.pair())
        self.assertEqual([m.state for m in made], ["running", "running", "running"])
        for name in ("k-s", "k-a"):
            self.assertEqual(self.rt.calls.count(f"exec {name}"), 1, name)       # one command: the route
            self.assertEqual(self.rt.inspect(name)["State"]["Status"], "running", name)
            self.assertEqual(self.rt.exec(name, ["ip", "route"]).out.splitlines()[0], "default dev eth0 scope link", name)
        self.assertNotIn("exec k-r", self.rt.calls)
        self.assertEqual([self.nodes.wants_route("k", role) for role in ("server", "agent", "registry", "object-store", "dns")], [True, True, False, False, False])

    def test_nothing_is_added_on_a_network_with_a_way_out(self):
        """An ordinary network gives the node its route, so the adapter does not touch the node.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
            self.assertFalse
            self.nodes.wants_route - Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "0"
        made = self.nodes.create("k", self.pair())
        self.assertEqual([m.state for m in made], ["running", "running", "running"])
        self.assertEqual([call for call in self.rt.calls if call.startswith("exec ")], [])
        self.assertFalse(self.nodes.wants_route("k", "server"))

    def test_the_route_is_given_again_after_every_start(self):
        """A node started again needs its route again, whichever way it is started.

        A route lives as long as the container's network does, so a node started again needs it again, whichever way it is started.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.nodes.create
            self.assertEqual
            self.rt.calls.count
            self.nodes.start
            self.nodes.stop
            self.rt.inspect
        """
        self.isolated()
        specs = self.pair()
        self.nodes.create("k", specs)
        self.assertEqual(self.rt.calls.count("exec k-s"), 1)
        self.nodes.start("k")                       # everything runs: nothing to start, so nothing to add
        self.assertEqual(self.rt.calls.count("exec k-s"), 1)
        self.nodes.stop("k")
        self.nodes.start("k", ["k-s"])
        self.assertEqual((self.rt.calls.count("exec k-s"), self.rt.calls.count("exec k-a")), (2, 1))
        self.assertEqual((self.rt.inspect("k-s")["State"]["Status"], self.rt.inspect("k-a")["State"]["Status"]), ("running", "exited"))
        self.nodes.stop("k")
        self.nodes.create("k", specs)
        self.assertEqual((self.rt.calls.count("exec k-s"), self.rt.calls.count("exec k-a"), self.rt.calls.count("exec k-r")), (3, 2, 0))
        self.assertEqual([self.rt.inspect(name)["State"]["Status"] for name in ("k-s", "k-a", "k-r")], ["running", "running", "running"])

    def test_a_node_that_already_has_its_route_is_not_a_failure(self):
        """A node that already has its route is not a failure.

        Doing it twice (a run that stopped halfway and is run again) is answered with File exists, which is the route being there.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
            self.rt.calls.count
            self.rt.inspect
        """
        self.isolated()
        self.nodes.create("k", self.pair())
        self.nodes.create("k", self.pair())
        self.assertEqual(self.rt.calls.count("exec k-s"), 2)
        self.assertEqual(self.rt.inspect("k-s")["State"]["Status"], "running")

    def test_an_image_with_only_busybox_gets_the_route_through_its_applet(self):
        """When there is no `ip` program the applet is tried, after the program.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
            self.rt.calls.count
            self.rt.inspect
            self.rt.exec
        """
        self.isolated(ip="busybox")
        self.nodes.create("k", self.pair())
        self.assertEqual((self.rt.calls.count("exec k-s"), self.rt.calls.count("exec k-a")), (2, 2))
        self.assertEqual(self.rt.inspect("k-s")["State"]["Status"], "running")
        self.assertEqual(self.rt.exec("k-a", ["busybox", "ip", "route"]).out.splitlines()[0], "default dev eth0 scope link")

    def test_without_any_program_the_error_says_what_was_tried_and_what_to_do(self):
        """With no ip and no applet the error says what was tried and what to do.

        No `ip` and no applet: an error that names the node, the command, what came back and the way out of it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.assertRaises
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertIn
            self.assertEqual
            self.rt.calls.count
        """
        self.isolated(ip="none")
        with self.assertRaises(JdubError) as caught:
            self.nodes.create("k", self.pair())
        said = str(caught.exception)
        for words in ("k-s is on a network with no way out", "k3s needs a default route", "waits 60 seconds", "'ip route add default dev eth0' inside k-s",
                      "ip: applet not found", "Leave out --isolated", "docs/TROUBLESHOOTING.md"):
            self.assertIn(words, said)
        self.assertEqual(self.rt.calls.count("exec k-s"), 2)
        self.assertEqual(self.rt.calls.count("exec k-a"), 0)

    def test_another_failure_is_reported_at_once_and_not_tried_with_the_other_program(self):
        """A refused command is reported at once; the other program is not tried.

        A command that was found and refused is not a missing program: one attempt, and the error carries what the program said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.answering - Make a stand-in for the runtime's exec that answers every command the same way.
            self.assertRaises
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
            self.assertIn
        """
        self.isolated()
        asked = []
        self.rt.exec = self.answering(2, "RTNETLINK answers: Operation not permitted\n", asked)
        with self.assertRaises(JdubError) as caught:
            self.nodes.create("k", self.pair())
        self.assertEqual(asked, [("k-s", ["ip", "route", "add", "default", "dev", "eth0"])])
        self.assertIn("did not work: RTNETLINK answers: Operation not permitted.", str(caught.exception))

    def test_a_node_that_has_stopped_meanwhile_is_left_to_the_wait(self):
        """A node that ended before the command is left to the wait for the cluster.

        If the node ended between its start and the command, the wait for the cluster says why it ended: no error from here.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.answering - Make a stand-in for the runtime's exec that answers every command the same way.
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.assertEqual
        """
        for said in ("Error response from daemon: container 1a2b is not running", "Error response from daemon: No such container: k-s",
                     "OCI runtime exec failed: exec failed: cannot exec in a stopped container: unknown"):
            self.isolated()
            asked = []
            self.rt.exec = self.answering(1, said, asked)
            self.nodes.create("k", self.pair())
            self.assertEqual([name for name, _ in asked], ["k-s", "k-a"], said)

    def test_the_network_decides_not_the_settings(self):
        """The network decides whether a route is given, not the settings.

        A network keeps the way it was made, so a start later follows the network, whatever the settings say by then.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.isolated - Make the settings ask for a network with no way out, on a runtime with the programs asked for.
            self.nodes.create
            self.pair - Give a server, an agent and a registry for one cluster, k.
            self.nodes.stop
            self.nodes.start
            self.assertEqual
            self.rt.calls.count
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            ContainerNodes
            Spec
            self.assertFalse
            self.nodes.wants_route - Say whether a machine needs a default route given: a Kubernetes node on a network with no way out.
        """
        self.isolated()
        self.nodes.create("k", self.pair())
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "0"
        self.nodes.stop("k")
        self.nodes.start("k")
        self.assertEqual(self.rt.calls.count("exec k-s"), 2)
        self.rt = self.lab.runtime()
        self.nodes = ContainerNodes(self.rt, self.lab.cfg)
        self.nodes.create("other", [Spec("other-s", "server", self.image)])
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        self.nodes.stop("other")
        self.nodes.start("other")
        self.assertEqual(self.rt.calls.count("exec other-s"), 0)
        self.assertFalse(self.nodes.wants_route("other", "server"))

    def test_hints_are_read_only_here(self):
        """privileged, tmpfs and ulimits come from the neutral hints.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Spec
            self.nodes.container_spec - Turn a request for a machine into the words of the runtime.
            self.assertEqual
        """
        spec = Spec("k-a", "server", self.image, hints={"privileged": True, "tmpfs": ["/run"], "ulimits": ["nofile=1:1"]})
        made = self.nodes.container_spec("k", spec)
        self.assertEqual((made.privileged, made.tmpfs, made.ulimits), (True, ("/run",), ("nofile=1:1",)))

    def test_adapter_choice(self):
        """container and fake exist; ssh and aws say which milestone brings them.

        Anything else lists the choices.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            adapter_for
            self.assertRaises
            self.assertIn
        """
        self.assertEqual(adapter_for("container", self.rt, self.lab.cfg).name, "container")
        self.assertEqual(adapter_for("fake", self.rt, self.lab.cfg).name, "fake")
        with self.assertRaises(JdubError) as caught:
            adapter_for("aws", self.rt, self.lab.cfg)
        self.assertIn("M7", str(caught.exception))
        with self.assertRaises(JdubError) as caught:
            adapter_for("xyz", self.rt, self.lab.cfg)
        self.assertIn("container, ssh and aws", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
