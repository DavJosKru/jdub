"""The fake runtime: it has to answer the way the real one is documented to, because every other test stands on it."""
import os
import tempfile
import unittest

from tests import support  # noqa: F401  (puts src on the path)
from jdub import JdubError
from jdub.runtime import ContainerSpec
from jdub.runtime_fake import K3S_NO_ROUTE, K3S_REFUSES, NO_IP, REFUSES_K3S_KUBECTL, FakeRuntime

LABELS = {"io.jdub.cluster": "k", "io.jdub.managed": "true"}


def make(rt, name, role="server", volumes=(), ports=(), network="n", files=None):
    """Create a container of a role on a network, and put files into it.

    Inputs:
        rt: the fake runtime.
        name: the container.
        role: its io.jdub.role label.
        volumes: (volume, path, read only) triples.
        ports: (host address, host port, container port) triples.
        network: the network (made when missing).
        files: path to bytes, put in after creation.
    Returns:
        Nothing.
    Calls:
        ContainerSpec
    """
    if not rt.network_exists(network):
        rt.network_create(network, LABELS)
    rt.create(ContainerSpec(name=name, image="img", network=network, labels=dict(LABELS, **{"io.jdub.role": role}), volumes=tuple(volumes), ports=tuple(ports)))
    for path, data in (files or {}).items():
        rt.copy_in(name, path, data)


class CgroupTests(unittest.TestCase):
    """A host on cgroup v1 stops a k3s node whose kubelet was not given permission, as Kubernetes 1.35 and later do."""

    CONF = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"
    ALLOW = b"apiVersion: kubelet.config.k8s.io/v1beta1\nkind: KubeletConfiguration\nfailCgroupV1: false\n"

    def started(self, rt, files=None, role="server"):
        """Make a container of a role with files in it, start it, and say how it is.

        Inputs:
            rt: the fake runtime.
            files: path to bytes.
            role: its role.
        Returns:
            Its state: created, running or exited.
        Calls:
            make - Create a container of a role on a network, and put files into it.
        """
        make(rt, "n1", role=role, files=files)
        rt.start("n1")
        return rt.inspect("n1")["State"]["Status"]

    def test_a_server_without_the_permission_stops_at_once_and_its_log_says_why(self):
        """On cgroup v1 it exits as soon as it starts; the reason is in the log, not in its last lines.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.assertEqual
            self.started - Make a container of a role with files in it, start it, and say how it is.
            self.assertIn
            self.assertNotIn
        """
        rt = FakeRuntime(images=["img"], cgroup="1")
        self.assertEqual(rt.info()["cgroup"], "1")
        self.assertEqual(self.started(rt), "exited")
        self.assertIn("kubelet is configured to not run on a host using cgroup v1", rt.logs("n1", 100))
        tail = rt.logs("n1", 5)
        self.assertEqual(len(tail.splitlines()), 5)
        self.assertNotIn("cgroup v1", tail)

    def test_the_permission_keeps_it_running(self):
        """A .conf file in the kubelet's folder that sets failCgroupV1 to false lets the node run.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.assertEqual
            self.started - Make a container of a role with files in it, start it, and say how it is.
        """
        rt = FakeRuntime(images=["img"], cgroup="1")
        self.assertEqual(self.started(rt, {self.CONF: self.ALLOW}), "running")
        self.assertEqual(rt.logs("n1"), "(fake log of n1)")

    def test_only_the_right_file_counts(self):
        """The wrong folder, the wrong ending, the wrong value and a comment are not permission.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.ALLOW.replace
            self.assertEqual
            self.started - Make a container of a role with files in it, start it, and say how it is.
            FakeRuntime
        """
        folder = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/"
        for path, data in ((folder.replace("kubelet.conf.d", "other.d") + "10.conf", self.ALLOW), (folder + "10-jdub.yaml", self.ALLOW),
                           (folder + "10-jdub.conf", self.ALLOW.replace(b"false", b"true")), (folder + "10-jdub.conf", b"# failCgroupV1: false\n"),
                           (folder + "10-jdub.conf", b"failCgroupV1: false # not on a line of its own\n")):
            self.assertEqual(self.started(FakeRuntime(images=["img"], cgroup="1"), {path: data}), "exited", (path, data))

    def test_cgroup_v2_and_the_other_roles_are_not_affected(self):
        """A server on cgroup v2 runs with no file, and on v1 the other roles run too.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.started - Make a container of a role with files in it, start it, and say how it is.
            FakeRuntime
        """
        self.assertEqual(self.started(FakeRuntime(images=["img"])), "running")
        self.assertEqual(self.started(FakeRuntime(images=["img"], cgroup="2")), "running")
        for role in ("registry", "object-store", "dns"):
            self.assertEqual(self.started(FakeRuntime(images=["img"], cgroup="1"), role=role), "running")

    def test_logs_gives_the_last_lines_asked_for(self):
        """The last lines, no more than asked, from the log the fake was given.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "n1")
        rt.state["containers"]["n1"]["log"] = ["one", "two", "three", "four"]
        self.assertEqual((rt.logs("n1", 2), rt.logs("n1", 99), rt.logs("nobody")), ("three\nfour", "one\ntwo\nthree\nfour", "(fake log of nobody)"))


class RouteTests(unittest.TestCase):
    """k3s needs a default route in its node and a network with no way out gives it none: the node waits for one and then ends."""

    ADD = ["route", "add", "default", "dev", "eth0"]
    CONF = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"
    ALLOW = b"apiVersion: kubelet.config.k8s.io/v1beta1\nkind: KubeletConfiguration\nfailCgroupV1: false\n"

    def started(self, rt, role="server", internal=True, files=None):
        """Make a container of a role on a network that has a way out or has none, and start it.

        Inputs:
            rt: the fake runtime.
            role: its role.
            internal: True for a network with no way out.
            files: path to bytes.
        Returns:
            Nothing: the container is n1.
        Calls:
            make - Create a container of a role on a network, and put files into it.
        """
        rt.network_create("net", LABELS, internal=internal)
        make(rt, "n1", role=role, network="net", files=files)
        rt.start("n1")

    def test_a_node_nobody_gave_a_route_ends_with_what_real_k3s_wrote(self):
        """A node nobody gave a route is gone by the first look, with the log the real one wrote.

        On a network with no way out the node is gone by the first look, and its log is the one the first real acceptance run found.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
            self.assertIn
        """
        for role in ("server", "agent"):
            rt = FakeRuntime(images=["img"])
            self.started(rt, role=role)
            self.assertEqual(rt.inspect("n1")["State"], {"Status": "exited", "Running": False})
            said = rt.logs("n1", 100)
            self.assertEqual(said, "\n".join(K3S_NO_ROUTE))
            self.assertIn("requires default route but no default route is available, waiting up to 60 seconds for it to appear", said)
            self.assertIn('no default routes found in \\"/proc/net/route\\" or \\"/proc/net/ipv6_route\\"', said)

    def test_every_kind_of_look_finds_it_gone(self):
        """Every kind of look finds a node that was never given a route already ended.

        Whatever looks first (inspect, the log, a command, the list) finds a node that was never given a route already ended.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        looks = {"inspect": lambda rt: rt.inspect("n1")["State"]["Status"], "logs": lambda rt: rt.logs("n1").splitlines()[-1][-30:],
                 "exec": lambda rt: rt.exec("n1", ["echo", "hi"]).err, "containers": lambda rt: rt.containers(LABELS)[0]["State"]["Status"]}
        expected = {"inspect": "exited", "logs": K3S_NO_ROUTE[-1][-30:], "exec": "Error response from daemon: container n1 is not running",
                    "containers": "exited"}
        for look, ask in looks.items():
            rt = FakeRuntime(images=["img"])
            self.started(rt)
            self.assertEqual(ask(rt), expected[look], look)

    def test_a_route_added_after_the_start_keeps_it_running(self):
        """A route added right after the start keeps the node running.

        `ip route add default dev eth0` right after the start is what lets the node go on, and the log stays as it was.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt)
        added = rt.exec("n1", ["ip"] + self.ADD)
        self.assertEqual((added.code, added.out, added.err), (0, "", ""))
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        self.assertEqual(rt.logs("n1"), "(fake log of n1)")
        self.assertEqual(rt.exec("n1", ["echo", "still here"]).out, "still here\n")

    def test_adding_the_route_twice_says_file_exists_as_the_real_programs_do(self):
        """Adding the route twice says File exists, with the codes of the two real programs.

        iproute2 ends with code 2 and busybox's applet with code 1 and its name in front, both saying RTNETLINK answers: File exists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt)
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 0)
        again = rt.exec("n1", ["ip"] + self.ADD)
        self.assertEqual((again.code, again.out, again.err), (2, "", "RTNETLINK answers: File exists"))
        applet = rt.exec("n1", ["busybox", "ip"] + self.ADD)
        self.assertEqual((applet.code, applet.out, applet.err), (1, "", "ip: RTNETLINK answers: File exists"))

    def test_ip_route_lists_the_default_route_only_when_there_is_one(self):
        """ip route lists the default route only when there is one.

        The listing has the network's own route always and the default route once it was added, as the kernel's table would.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
            self.assertNotIn
            self.assertIn
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt)
        before = rt.exec("n1", ["ip", "route"])
        self.assertEqual(before.code, 0)
        self.assertNotIn("default", before.out)
        self.assertIn("dev eth0 proto kernel scope link src", before.out)
        rt.exec("n1", ["ip"] + self.ADD)
        for words in (["ip", "route"], ["ip", "route", "show"], ["busybox", "ip", "route"]):
            after = rt.exec("n1", words)
            self.assertEqual(after.out.splitlines()[0], "default dev eth0 scope link", words)
            self.assertEqual(len(after.out.splitlines()), 2, words)

    def test_a_network_with_a_way_out_gives_the_route_from_the_start(self):
        """On a network with a way out the route is there from the start.

        On an ordinary network the node needs nothing added; the other roles never wait for a route on any network.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt, internal=False)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        self.assertEqual(rt.exec("n1", ["ip", "route"]).out.splitlines()[0], "default dev eth0 scope link")
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 2)
        for role in ("registry", "object-store", "dns"):
            rt = FakeRuntime(images=["img"])
            self.started(rt, role=role)
            self.assertEqual(rt.inspect("n1")["State"]["Status"], "running", role)
            self.assertEqual(rt.logs("n1"), "(fake log of n1)")

    def test_a_restart_needs_the_route_again(self):
        """After a stop and a start the node waits for a route again.

        A route lives as long as the container's network does: after a stop and a start the node waits for one again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt)
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 0)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        rt.stop("n1")
        rt.start("n1")
        self.assertEqual(rt.exec("n1", ["ip", "route"]).out.count("default"), 0)
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 0)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        rt.stop("n1")
        rt.start("n1")
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "exited")

    def test_the_route_comes_before_the_cgroup_check(self):
        """The route comes before the cgroup check: with it a node goes on to the kubelet.

        On cgroup v1 a node that has its route goes on to the kubelet's refusal, and with the permission it runs.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
            self.assertIn
            self.assertNotIn
            self.assertNotEqual
        """
        rt = FakeRuntime(images=["img"], cgroup="1")
        self.started(rt)
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 0)
        said = rt.logs("n1", 100)
        self.assertIn("kubelet is configured to not run on a host using cgroup v1", said)
        self.assertNotIn("no default routes found", said)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "exited")
        rt = FakeRuntime(images=["img"], cgroup="1")
        self.started(rt, files={self.CONF: self.ALLOW})
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 0)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        rt = FakeRuntime(images=["img"], cgroup="1")
        self.started(rt, files={self.CONF: self.ALLOW})
        self.assertEqual(rt.logs("n1", 100).splitlines()[-1], K3S_NO_ROUTE[-1])
        self.assertNotEqual(K3S_NO_ROUTE[-1], K3S_REFUSES[-1])

    def test_the_images_may_have_the_program_or_only_busybox_or_nothing(self):
        """The image may have ip, only busybox's applet, or neither.

        `ip` says 127 and what Docker says when the program is not in the image; busybox's applet says its own words when it is missing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"], ip="busybox")
        self.started(rt)
        plain = rt.exec("n1", ["ip"] + self.ADD)
        self.assertEqual((plain.code, plain.out, plain.err), (127, "", NO_IP))
        self.assertEqual(rt.exec("n1", ["busybox", "ip"] + self.ADD).code, 0)
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "running")
        rt = FakeRuntime(images=["img"], ip="none")
        self.started(rt)
        self.assertEqual(rt.exec("n1", ["ip"] + self.ADD).code, 127)
        applet = rt.exec("n1", ["busybox", "ip"] + self.ADD)
        self.assertEqual((applet.code, applet.out, applet.err), (1, "", "ip: applet not found"))
        self.assertEqual(rt.inspect("n1")["State"]["Status"], "exited")

    def test_only_the_commands_jdub_uses_are_understood(self):
        """Another ip command is answered as ip answers an object it does not know.

        Another ip command is answered as ip answers an object it does not know, so that a new command in the code shows up as a failure here.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.started - Make a container of a role on a network that has a way out or has none, and start it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        self.started(rt)
        self.assertEqual(rt.exec("n1", ["ip", "link"]).code, 1)
        self.assertEqual(rt.exec("n1", ["ip", "link"]).err, 'Object "link" is unknown, try "ip help".')
        self.assertEqual(rt.exec("n1", ["busybox", "ip", "link"]).err, 'ip: Object "link" is unknown, try "ip help".')
        self.assertEqual(rt.exec("n1", ["ip", "route", "add", "default", "via", "10.0.0.1"]).code, 1)
        self.assertEqual(rt.exec("n1", ["ip"]).code, 1)


class BasicsTests(unittest.TestCase):
    """Creating, starting and removing."""

    def test_create_needs_the_image_and_the_network(self):
        """As with --pull=never: a missing image is an error, and so is a missing network.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.assertRaises
            ContainerSpec
            self.assertIn
        """
        rt = FakeRuntime(images=["img"])
        with self.assertRaises(JdubError) as caught:
            rt.create(ContainerSpec(name="a", image="img", network="nope"))
        self.assertIn("network nope not found", str(caught.exception))
        rt.network_create("n", LABELS)
        with self.assertRaises(JdubError) as caught:
            rt.create(ContainerSpec(name="a", image="other", network="n"))
        self.assertIn("Unable to find image 'other' locally", str(caught.exception))

    def test_states(self):
        """created, running, exited (as Docker says it), and gone.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertFalse
            self.assertTrue
            self.assertEqual
            self.assertIsNone
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "a")
        self.assertFalse(rt.inspect("a")["State"]["Running"])
        rt.start("a")
        self.assertTrue(rt.inspect("a")["State"]["Running"])
        rt.stop("a")
        self.assertEqual(rt.inspect("a")["State"]["Status"], "exited")
        rt.remove("a")
        self.assertIsNone(rt.inspect("a"))

    def test_duplicate_name(self):
        """A name can be used once.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertRaises
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "a")
        with self.assertRaises(JdubError):
            make(rt, "a")

    def test_exec_and_files(self):
        """echo and cat work in a running container, and cat reads what was put there.

        A stopped container runs nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertNotEqual
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "a", files={"/etc/x": b"hello"})
        self.assertNotEqual(rt.exec("a", ["echo", "hi"]).code, 0)
        rt.start("a")
        self.assertEqual(rt.exec("a", ["echo", "hi"]).out, "hi\n")
        self.assertEqual(rt.exec("a", ["cat", "/etc/x"]).out, "hello")
        self.assertEqual(rt.exec("a", ["cat", "/nope"]).code, 1)
        self.assertEqual(rt.exec("a", ["unknown"]).code, 127)

    def test_containers_by_label_and_ports(self):
        """Listing by label sorts by name, and ports show only while running.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "b", ports=[("127.0.0.1", 6443, 6443)])
        make(rt, "a")
        self.assertEqual([c["Name"] for c in rt.containers({"io.jdub.cluster": "k"})], ["a", "b"])
        self.assertEqual(rt.inspect("b")["NetworkSettings"]["Ports"], {})
        rt.start("b")
        self.assertEqual(rt.inspect("b")["NetworkSettings"]["Ports"]["6443/tcp"][0]["HostPort"], "6443")

    def test_a_label_with_no_value_matches_any_value(self):
        """A label with no value matches any value, as in the real filter.

        An empty value means that the label has to be there, whatever it holds; a value means exactly that value.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            ContainerSpec
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "b")
        rt.create(ContainerSpec(name="c", image="img", network="n", labels={"io.jdub.cluster": "other"}))
        rt.create(ContainerSpec(name="d", image="img", network="n", labels={}))
        self.assertEqual([c["Name"] for c in rt.containers({"io.jdub.cluster": ""})], ["b", "c"])
        self.assertEqual([c["Name"] for c in rt.containers({"io.jdub.cluster": "k"})], ["b"])
        self.assertEqual([c["Name"] for c in rt.containers({"io.jdub.cluster": "", "io.jdub.role": "server"})], ["b"])
        rt.volume_create("v1", {"io.jdub.cluster": "k"})
        rt.volume_create("v2", {})
        self.assertEqual((rt.volumes({"io.jdub.cluster": ""}), rt.volumes({"io.jdub.cluster": "x"})), (["v1"], []))

    def test_stats_only_for_running_containers(self):
        """A stopped container uses no memory.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "a", role="registry")
        make(rt, "b", role="server")
        rt.start("b")
        self.assertEqual([r["name"] for r in rt.stats(["a", "b"])], ["b"])

    def test_images_save_and_load(self):
        """A saved archive brings the same images to another machine.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            os.path.join - joins path parts
            FakeRuntime
            self.assertFalse
            self.assertTrue
        """
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "images.tar")
            FakeRuntime(images=["a:1", "b:2"]).image_save(["a:1", "b:2"], path)
            there = FakeRuntime()
            self.assertFalse(there.image_exists("a:1"))
            there.image_load(path)
            self.assertTrue(there.image_exists("a:1") and there.image_exists("b:2"))


class ClusterAnswerTests(unittest.TestCase):
    """What a cluster of k3s containers answers to kubectl."""

    def nodes(self, rt, count):
        """Make and start count servers of one cluster.

        Inputs:
            rt: the fake runtime.
            count: how many.
        Returns:
            Their names.
        Calls:
            make - Create a container of a role on a network, and put files into it.
        """
        names = [f"s{i}" for i in range(1, count + 1)]
        for name in names:
            make(rt, name, volumes=[(f"{name}-data", "/var/lib/rancher/k3s", False)])
            rt.start(name)
        return names

    def test_nodes_become_ready_after_some_looks(self):
        """With ready_after=2 the third look shows Ready.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.nodes - Make and start count servers of one cluster.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"], ready_after=2)
        self.nodes(rt, 1)
        looks = [rt.exec("s1", ["kubectl", "get", "nodes", "--no-headers"]).out.split()[1] for _ in range(4)]
        self.assertEqual(looks, ["NotReady", "NotReady", "Ready", "Ready"])

    def test_never_ready(self):
        """never_ready keeps them NotReady and the DNS down.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.nodes - Make and start count servers of one cluster.
            self.assertIn
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"], never_ready=True)
        self.nodes(rt, 1)
        self.assertIn("NotReady", rt.exec("s1", ["kubectl", "get", "nodes", "--no-headers"]).out)
        self.assertEqual(rt.exec("s1", ["kubectl", "-n", "kube-system", "get", "deploy", "coredns", "-o", "jsonpath={.status.readyReplicas}"]).out, "")

    def test_three_servers_need_two(self):
        """The API answers while two of three run, and not with one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.nodes - Make and start count servers of one cluster.
            self.assertEqual
            self.assertIn
        """
        rt = FakeRuntime(images=["img"])
        self.nodes(rt, 3)
        get = ["kubectl", "get", "--raw", "/readyz"]
        self.assertEqual(rt.exec("s2", get).out, "ok")
        rt.stop("s1")
        self.assertEqual(rt.exec("s2", get).out, "ok")
        rt.stop("s3")
        self.assertIn("refused", rt.exec("s2", get).err)

    def test_the_k3s_kubectl_form_is_refused_as_the_real_image_refuses_it(self):
        """The old `k3s kubectl` form fails with the real image's words; only `kubectl` answers.

        The first real run of JDUB used the old form and got "unknown command" for 300 seconds, while
        a stand-in that accepted it let every test pass. The stand-in has to fail as the image does.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.nodes - Make and start count servers of one cluster.
            self.assertEqual
            self.assertIn
        """
        rt = FakeRuntime(images=["img"], ready_after=0)
        self.nodes(rt, 1)
        old = rt.exec("s1", ["k3s", "kubectl", "get", "nodes", "--no-headers"])
        self.assertEqual((old.code, old.out, old.err), (1, "", REFUSES_K3S_KUBECTL))
        self.assertEqual(REFUSES_K3S_KUBECTL, 'error: unknown command "kubectl" for "kubectl"')
        new = rt.exec("s1", ["kubectl", "get", "nodes", "--no-headers"])
        self.assertEqual(new.code, 0)
        self.assertIn("s1", new.out)
        raw = rt.exec("s1", ["k3s", "kubectl", "get", "--raw", "/readyz"])
        self.assertEqual((raw.code, raw.err), (1, REFUSES_K3S_KUBECTL))

    def test_configmap_lives_in_the_volume(self):
        """What is written survives a stop and a start, and is gone when the volume is removed and made again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            self.nodes - Make and start count servers of one cluster.
            self.assertEqual
            make - Create a container of a role on a network, and put files into it.
        """
        rt = FakeRuntime(images=["img"])
        self.nodes(rt, 1)
        self.assertEqual(rt.exec("s1", ["kubectl", "create", "configmap", "m"]).code, 0)
        rt.stop("s1")
        rt.start("s1")
        self.assertEqual(rt.exec("s1", ["kubectl", "get", "configmap", "m", "-o", "name"]).out, "configmap/m\n")
        rt.remove("s1")
        rt.volume_remove("s1-data")
        make(rt, "s1", volumes=[("s1-data", "/var/lib/rancher/k3s", False)])
        rt.start("s1")
        self.assertEqual(rt.exec("s1", ["kubectl", "get", "configmap", "m", "-o", "name"]).code, 1)


class NetworkAnswerTests(unittest.TestCase):
    """wget and nslookup, as the acceptance run uses them."""

    def test_wget_fails_on_an_isolated_network_only(self):
        """The probe reaches out from an ordinary network and cannot from an internal one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        for name, internal in (("open", False), ("shut", True)):
            rt.network_create(f"{name}-net", LABELS, internal=internal)
            make(rt, name, network=f"{name}-net")
            rt.start(name)
        self.assertEqual(rt.exec("open", ["wget", "-q", "-O-", "http://x/"]).code, 0)
        self.assertEqual(rt.exec("shut", ["wget", "-q", "-O-", "http://x/"]).code, 1)

    def test_registry_answers_its_api(self):
        """A registry container answers /v2/ with {}.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "r", role="registry")
        rt.start("r")
        self.assertEqual(rt.exec("r", ["wget", "-q", "-O-", "http://127.0.0.1:5000/v2/"]).out, "{}")

    def test_dns_answers_with_the_address_in_its_corefile(self):
        """nslookup against the DNS container returns what its Corefile says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertEqual
            self.assertIn
        """
        rt = FakeRuntime(images=["img"])
        make(rt, "d", role="dns", files={"/Corefile": b'template IN A x {\n answer "{{ .Name }} 60 IN A 10.9.8.7"\n}'})
        make(rt, "s")
        rt.start("d")
        rt.start("s")
        address = rt.inspect("d")["NetworkSettings"]["Networks"]["n"]["IPAddress"]
        said = rt.exec("s", ["nslookup", "check.jdub.localhost", address])
        self.assertEqual(said.code, 0)
        self.assertIn("10.9.8.7", said.out.split("Name:")[1])
        self.assertEqual(rt.exec("s", ["nslookup", "check.jdub.localhost", "172.0.0.99"]).code, 1)


class InjectionTests(unittest.TestCase):
    """Breaking things on purpose, and keeping state between runs."""

    def test_failure_by_operation_and_name(self):
        """create:NAME breaks that container only; a bare operation breaks every one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            FakeRuntime
            make - Create a container of a role on a network, and put files into it.
            self.assertRaises
            self.assertIn
        """
        rt = FakeRuntime(images=["img"], fail=["create:bad"])
        rt.network_create("n", LABELS)
        make(rt, "good")
        with self.assertRaises(JdubError) as caught:
            make(rt, "bad")
        self.assertIn("injected failure for bad", str(caught.exception))
        with self.assertRaises(JdubError):
            FakeRuntime(images=["img"], fail=["start"]).start("x")

    def test_state_file_is_shared_between_runs(self):
        """Two instances on one file see the same containers, as two runs of jdub see the same Docker.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            tempfile.TemporaryDirectory - makes a self-cleaning temporary folder
            os.path.join - joins path parts
            make - Create a container of a role on a network, and put files into it.
            FakeRuntime
            self.assertEqual
        """
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "s.json")
            make(FakeRuntime(path, images=["img"]), "a")
            self.assertEqual(FakeRuntime(path).inspect("a")["Name"], "a")


if __name__ == "__main__":
    unittest.main()
