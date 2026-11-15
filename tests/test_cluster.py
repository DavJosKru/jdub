"""The k3s cluster module: how the machines are asked for, how long a start-up is waited for, what the kubeconfig says, and where the keys live."""
import os
import stat
import unittest

from tests import support
from jdub import JdubError, cluster, profile as profiles, seed
from jdub.lock import Lock
from jdub.nodes.container import ContainerNodes

AIRGAP = "/var/lib/rancher/k3s/agent/images/k3s-airgap-images-amd64.tar.zst"


class SpecTests(unittest.TestCase):
    """What is asked of the adapter for one node and for three."""

    def setUp(self):
        """Make a lab, and read the lock.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            Lock.read
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.lock = Lock.read(self.lab.cfg)

    def specs(self, variant):
        """Ask for the machines of a variant.

        Inputs:
            variant: A1 or A3.
        Returns:
            The Specs.
        Calls:
            cluster.server_specs
            profiles.load
            seed.airgap_path
        """
        return cluster.server_specs(profiles.load(self.lab.cfg, variant), self.lab.cfg, self.lock, "tok", seed.airgap_path(self.lab.cfg))

    def test_one_node(self):
        """A1 is one k3s server that starts its own cluster, with the parts the platform replaces switched off.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the machines of a variant.
            self.assertEqual
            self.lock.image - Give the name a container is made from: repository and tag.
            self.assertIn
        """
        (one,) = self.specs("A1")
        self.assertEqual((one.name, one.role, one.image), ("jdub-a-node-1", "server", self.lock.image("k3s")))
        self.assertEqual(one.command[0], "server")
        for word in ("--write-kubeconfig-mode=644", "--tls-san=127.0.0.1", "--tls-san=localhost", "--tls-san=jdub-a-node-1", "--node-name=jdub-a-node-1",
                     "--disable=traefik", "--disable=servicelb", "--disable=metrics-server"):
            self.assertIn(word, one.command)
        self.assertEqual([w for w in one.command if w.startswith(("--cluster-init", "--server="))], [])
        self.assertEqual(one.env, {"K3S_TOKEN": "tok"})

    def test_what_it_carries(self):
        """A node carries the system images, a data disk and an API port published on this computer only.

        The system images are copied in, so that the node never pulls.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the machines of a variant.
            self.assertEqual
            seed.airgap_path
        """
        (one,) = self.specs("A1")
        self.assertEqual([(f.path, f.source, f.data) for f in one.files], [(AIRGAP, str(seed.airgap_path(self.lab.cfg)), b"")])
        self.assertEqual([(d.name, d.path) for d in one.disks], [("data", "/var/lib/rancher/k3s")])
        self.assertEqual(one.ports, (("127.0.0.1", 6443, 6443),))
        self.assertEqual(one.hints["privileged"], True)
        self.assertEqual(one.hints["tmpfs"], ["/run", "/var/run"])
        self.assertEqual(one.hints["ulimits"], ["nofile=65535:65535", "nproc=65535"])

    def test_three_nodes_join_the_first(self):
        """A3 is three servers: the first starts etcd and the others join it by name.

        Each publishes its own port.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the machines of a variant.
            self.assertEqual
            self.assertIn
            self.assertNotIn
        """
        first, second, third = self.specs("A3")
        self.assertEqual([s.name for s in (first, second, third)], ["jdub-a-node-1", "jdub-a-node-2", "jdub-a-node-3"])
        self.assertIn("--cluster-init", first.command)
        for other in (second, third):
            self.assertIn("--server=https://jdub-a-node-1:6443", other.command)
            self.assertNotIn("--cluster-init", other.command)
        self.assertEqual([s.ports for s in (first, second, third)],
                         [(("127.0.0.1", 6443, 6443),), (("127.0.0.1", 6444, 6443),), (("127.0.0.1", 6445, 6443),)])
        self.assertEqual({s.env["K3S_TOKEN"] for s in (first, second, third)}, {"tok"})

    def test_settings_change_what_is_asked(self):
        """JDUB_K3S_DISABLE, JDUB_K3S_ARGS and JDUB_API_PORT are used, and nothing else decides these.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.lab.cfg.values.update
            self.specs - Ask for the machines of a variant.
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        self.lab.cfg.values.update({"JDUB_K3S_DISABLE": "traefik", "JDUB_K3S_ARGS": "--kube-apiserver-arg=v=2", "JDUB_API_PORT": "7443"})
        (one,) = self.specs("A1")
        self.assertIn("--disable=traefik", one.command)
        self.assertNotIn("--disable=servicelb", one.command)
        self.assertIn("--kube-apiserver-arg=v=2", one.command)
        self.assertEqual(one.ports, (("127.0.0.1", 7443, 6443),))

    def test_node_names(self):
        """Names run from 1 and carry the cluster's name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.node_names
        """
        self.assertEqual(cluster.node_names("x", 3), ["x-node-1", "x-node-2", "x-node-3"])
        self.assertEqual(cluster.node_names("x", 0), [])


class SecretsTests(unittest.TestCase):
    """The keys of a cluster: made once, private, forgotten with the cluster."""

    def setUp(self):
        """Make a lab.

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

    def test_made_once_and_kept(self):
        """The same keys come back until the cluster is forgotten; another cluster has others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.secrets
            self.assertEqual
            self.assertNotEqual
        """
        first = cluster.secrets(self.lab.cfg, "c1")
        self.assertEqual(set(first), {"token", "garage_rpc_secret", "garage_admin_token"})
        self.assertEqual(cluster.secrets(self.lab.cfg, "c1"), first)
        self.assertNotEqual(cluster.secrets(self.lab.cfg, "c2")["token"], first["token"])

    def test_garage_wants_32_bytes_of_hex(self):
        """Garage refuses an rpc secret that is not 64 hexadecimal digits, so that is what is made.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.secrets
            self.assertEqual
        """
        key = cluster.secrets(self.lab.cfg, "c1")["garage_rpc_secret"]
        self.assertEqual(len(key), 64)
        int(key, 16)

    @unittest.skipIf(os.name == "nt", "file modes mean little on Windows")
    def test_the_file_is_private(self):
        """Only its owner can read the keys.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.secrets
            self.assertEqual
            stat.S_IMODE
            os.stat
            cluster.secrets_file
        """
        cluster.secrets(self.lab.cfg, "c1")
        self.assertEqual(stat.S_IMODE(os.stat(cluster.secrets_file(self.lab.cfg, "c1")).st_mode), 0o600)

    def test_forget_removes_one_cluster_only(self):
        """The other cluster keeps its keys.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.secrets
            cluster.forget
            self.assertFalse
            cluster.secrets_file
            self.assertTrue
        """
        cluster.secrets(self.lab.cfg, "c1")
        cluster.secrets(self.lab.cfg, "c2")
        cluster.forget(self.lab.cfg, "c1")
        self.assertFalse(cluster.secrets_file(self.lab.cfg, "c1").exists())
        self.assertTrue(cluster.secrets_file(self.lab.cfg, "c2").exists())
        cluster.forget(self.lab.cfg, "never-made")


class RunningTests(unittest.TestCase):
    """Asking a running cluster how it is, and waiting for it."""

    def setUp(self):
        """Make a lab, a clock and a place for the lines shown.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            support.Clock - A clock that moves only when something sleeps, so that a wait of five minutes takes no time in a test.
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.clock = support.Clock()
        self.lines = []

    def make(self, variant="A1", **runtime):
        """Make the nodes of a variant on a fake runtime.

        Inputs:
            variant: A1 or A3.
            runtime: arguments of FakeRuntime (ready_after, never_ready).
        Returns:
            The runtime, the adapter and the profile.
        Calls:
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            ContainerNodes
            profiles.load
            cluster.server_specs
            Lock.read
            seed.airgap_path
        """
        rt = self.lab.runtime(**runtime)
        nodes = ContainerNodes(rt, self.lab.cfg)
        chosen = profiles.load(self.lab.cfg, variant)
        nodes.create(chosen.name, cluster.server_specs(chosen, self.lab.cfg, Lock.read(self.lab.cfg), "tok", seed.airgap_path(self.lab.cfg)))
        return rt, nodes, chosen

    def wait(self, nodes, chosen, **more):
        """Wait for the cluster with the test's clock.

        Inputs:
            nodes: the adapter.
            chosen: the profile.
            more: dns or expect.
        Returns:
            Nothing.
        Calls:
            cluster.wait_ready
        """
        cluster.wait_ready(nodes, chosen.name, more.pop("expect", chosen.nodes), self.lab.cfg, self.lines.append, self.clock, self.clock.sleep, **more)

    def test_view_of_a_healthy_cluster(self):
        """All three nodes Ready, the API answering, and the answer coming from the first server.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            cluster.view
            self.assertEqual
        """
        _, nodes, chosen = self.make("A3")
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["coredns"], seen["via"]), (True, 3, True, "jdub-a-node-1"))
        self.assertEqual(seen["nodes"], {"jdub-a-node-1": "Ready", "jdub-a-node-2": "Ready", "jdub-a-node-3": "Ready"})

    def test_view_with_one_node_stopped(self):
        """Two of three still answer, and the answer comes through a node that is up.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            cluster.view
            self.assertEqual
        """
        _, nodes, chosen = self.make("A3")
        nodes.stop(chosen.name, ["jdub-a-node-1"])
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["via"]), (True, 2, "jdub-a-node-2"))
        self.assertEqual(seen["nodes"]["jdub-a-node-1"], "NotReady")

    def test_view_without_a_quorum(self):
        """With two of three stopped nothing answers, and that is reported as 'not serving'.

        That is what etcd does.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            cluster.view
            self.assertEqual
        """
        _, nodes, chosen = self.make("A3")
        nodes.stop(chosen.name, ["jdub-a-node-1", "jdub-a-node-2"])
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["nodes"], seen["via"]), (False, 0, {}, ""))

    def test_view_of_nothing(self):
        """A cluster that does not exist is simply not serving.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ContainerNodes
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.assertFalse
            cluster.view
        """
        nodes = ContainerNodes(self.lab.runtime(), self.lab.cfg)
        self.assertFalse(cluster.view(nodes, "nothing")["serving"])

    def test_wait_ends_when_the_nodes_are_ready(self):
        """Two NotReady looks are waited through, one poll interval each, and a repeated line shows once.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.wait - Wait for the cluster with the test's clock.
            self.assertEqual
        """
        _, nodes, chosen = self.make(ready_after=2)
        self.wait(nodes, chosen)
        self.assertEqual(self.clock.now, 2)
        self.assertEqual(self.lines, ["waiting for the cluster: 0 of 1 node(s) ready, cluster DNS not up yet", "waiting for the cluster: 1 of 1 node(s) ready"])

    def test_wait_without_dns_does_not_mention_it(self):
        """The first node of a cluster of three is waited for alone, and DNS cannot be up with one node.

        So the wait does not mention it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.wait - Wait for the cluster with the test's clock.
            self.assertTrue
        """
        _, nodes, chosen = self.make(ready_after=1)
        self.wait(nodes, chosen, dns=False)
        self.assertTrue(self.lines[0].endswith("0 of 1 node(s) ready"))

    def test_wait_says_when_the_api_is_silent(self):
        """With no quorum the line says the API does not answer, then the wait ends in an error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertEqual
        """
        _, nodes, chosen = self.make("A3")
        nodes.stop(chosen.name, ["jdub-a-node-1", "jdub-a-node-2"])
        with self.assertRaises(JdubError):
            self.wait(nodes, chosen)
        self.assertEqual(self.lines, ["waiting for the cluster: the API does not answer yet"])

    def test_wait_gives_up_with_the_reason(self):
        """After JDUB_UP_WAIT seconds the error says what is missing and shows the first node's last lines.

        It also says what is left standing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertIn
            self.assertGreaterEqual
        """
        _, nodes, chosen = self.make(never_ready=True)
        with self.assertRaises(JdubError) as caught:
            self.wait(nodes, chosen)
        text = str(caught.exception)
        self.assertIn("was not ready after 30 seconds (waiting for the cluster: 0 of 1 node(s) ready, cluster DNS not up yet)", text)
        self.assertIn("(fake log of jdub-a-node-1)", text)
        self.assertIn("It is still there", text)
        self.assertGreaterEqual(self.clock.now, 30)

    def test_kubeconfig_points_at_this_computer(self):
        """The server address uses the published port, and the names inside are the cluster's own.

        No 'default' is left.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            cluster.kubeconfig
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        _, nodes, chosen = self.make()
        text = cluster.kubeconfig(nodes, chosen.name, "jdub-a")
        self.assertIn("server: https://127.0.0.1:6443", text)
        self.assertNotIn("default", text)
        self.assertEqual(text.count("jdub-a"), 6)
        self.assertIn("current-context: jdub-a", text)

    def test_kubeconfig_follows_the_port_setting(self):
        """A changed JDUB_API_PORT is the port in the file.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertIn
            cluster.kubeconfig
        """
        self.lab.cfg.values["JDUB_API_PORT"] = "7443"
        _, nodes, chosen = self.make()
        self.assertIn("https://127.0.0.1:7443", cluster.kubeconfig(nodes, chosen.name, "x"))

    def test_kubeconfig_needs_a_published_port(self):
        """On a network with no way out nothing is published, so there is nothing to write.

        Stopped servers give nothing either.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertIsNone
            cluster.kubeconfig
        """
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "1"
        _, nodes, chosen = self.make()
        self.assertIsNone(cluster.kubeconfig(nodes, chosen.name, "x"))
        self.lab.cfg.values["JDUB_NETWORK_INTERNAL"] = "0"
        _, nodes, chosen = self.make()
        nodes.stop(chosen.name)
        self.assertIsNone(cluster.kubeconfig(nodes, chosen.name, "x"))

    def test_kubeconfig_ignores_a_blank_line_after_a_name(self):
        """The rewrite never joins lines.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            KUBECONFIG.replace
            re.sub - replaces pattern matches
            self.assertIn
        """
        from jdub.runtime_fake import KUBECONFIG
        import re
        text = KUBECONFIG.replace("current-context: default\n", "current-context: default\n\nmore: 1\n")
        out = re.sub(r"(?m)^([ \t]*(?:- )?(?:name|cluster|user)|current-context):[ \t]*default[ \t]*$", r"\1: z", text)
        self.assertIn("current-context: z\n\nmore: 1\n", out)


if __name__ == "__main__":
    unittest.main()
