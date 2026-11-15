"""The nodes contract: every adapter must pass the same test, and a broken adapter must fail it."""
import unittest

from tests import support
from jdub import JdubError
from jdub.lock import Lock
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
        self.lab = support.Lab(("vars", "bundles", "schemas", "live"))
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
            self.rt.fail.add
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
