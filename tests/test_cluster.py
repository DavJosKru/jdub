"""The k3s cluster module: how the machines are asked for, how long a start-up is waited for, what the kubeconfig says, and where the keys live."""
import os
import stat
import unittest

from tests import support
from jdub import JdubError, cluster, profile as profiles, seed, yamlish
from jdub.lock import Lock
from jdub.nodes.container import ContainerNodes
from jdub.nodes.contract import Access, Machine
from jdub.proc import Result

AIRGAP = "/var/lib/rancher/k3s/agent/images/k3s-airgap-images-amd64.tar.zst"
DROPIN = "/var/lib/rancher/k3s/agent/etc/kubelet.conf.d/10-jdub-cgroup-v1.conf"
# Lines copied from the log of a real run: k3s v1.36.6 in a container on a cgroup v1 host (WSL 2, Docker). First what every start writes (a retry, a
# warning, a klog error that means nothing), then the two lines that say why the node stopped, then what it wrote while it shut down.
RETRY = 'time="2026-11-15T05:23:50Z" level=error msg="Sending HTTP/1.1 503 response to 127.0.0.1:60240: runtime core not ready"'
EMPTY = 'E1115 05:23:50.388261      44 options.go:205] The manifest file is empty, ignoring.'
QUOTAS = 'time="2026-11-15T05:23:51Z" level=warning msg="Disabling CPU quotas due to missing cpu controller or cpu.cfs_period_us"'
ERROR = 'Error: failed to validate kubelet configuration, error: kubelet is configured to not run on a host using cgroup v1. cgroup v1 support is unsupported and will be removed in a future release, path: &TypeMeta{Kind:,APIVersion:,}'
SHUTDOWN = 'time="2026-11-15T05:23:54Z" level=error msg="Shutdown request received: \\"kubelet exited: failed to validate kubelet configuration, error: kubelet is configured to not run on a host using cgroup v1. cgroup v1 support is unsupported and will be removed in a future release, path: &TypeMeta{Kind:,APIVersion:,}\\""'
AFTER = 'time="2026-11-15T05:23:54Z" level=error msg="Failed to migrate node-password secrets: context canceled"'
WATCH = 'E1115 05:23:54.173581      44 reflector.go:227] "Failed to watch" err="failed to list *v1.Addon: the server could not find the requested resource (get addons.meta.k8s.io)" logger="UnhandledError" reflector="k8s.io/client-go@v1.36.6-k3s1/tools/cache/reflector.go:343" type="*v1.Addon"'
REAL = (RETRY, EMPTY, QUOTAS, ERROR, SHUTDOWN, AFTER, WATCH) + tuple(f'time="2026-11-15T05:23:54Z" level=info msg="Imported docker.io/rancher/mirrored-image-{n}"' for n in range(20))
# The whole log of a k3s node on a network with no way out, copied from the first real `jdub accept`: a warning, the wait for a default route that
# nothing gives it, 60 seconds, then the shutdown and the fatal line.
CGROUP2 = 'time="2026-11-15T06:56:45Z" level=warning msg="cgroup2 is not mounted. cgroup2 evacuation is discarded."'
WAITING = 'time="2026-11-15T06:56:45Z" level=info msg="Node address auto-detection requires default route but no default route is available, waiting up to 60 seconds for it to appear..."'
GIVEN_UP = 'time="2026-11-15T06:57:45Z" level=info msg="Shutdown request received"'
NO_ROUTE = 'time="2026-11-15T06:57:45Z" level=fatal msg="Error: context deadline exceeded\\nno default routes found in \\"/proc/net/route\\" or \\"/proc/net/ipv6_route\\""'
NO_ROUTE_LOG = (CGROUP2, WAITING, GIVEN_UP, NO_ROUTE)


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

    def specs(self, variant, cgroup=""):
        """Ask for the machines of a variant.

        Inputs:
            variant: standard or local-dev.
            cgroup: the cgroup version the runtime reports (empty: it did not say).
        Returns:
            The Specs.
        Calls:
            cluster.server_specs
            profiles.load
            seed.airgap_path
        """
        return cluster.server_specs(profiles.load(self.lab.cfg, variant), self.lab.cfg, self.lock, "tok", seed.airgap_path(self.lab.cfg), cgroup)

    def test_one_node(self):
        """standard is one k3s server that starts its own cluster, with the parts the platform replaces off.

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
        (one,) = self.specs("standard")
        self.assertEqual((one.name, one.role, one.image), ("jdub-local-node-1", "server", self.lock.image("k3s")))
        self.assertEqual(one.command[0], "server")
        for word in ("--write-kubeconfig-mode=644", "--tls-san=127.0.0.1", "--tls-san=localhost", "--tls-san=jdub-local-node-1", "--node-name=jdub-local-node-1",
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
        (one,) = self.specs("standard")
        self.assertEqual([(f.path, f.source, f.data) for f in one.files], [(AIRGAP, str(seed.airgap_path(self.lab.cfg)), b"")])
        self.assertEqual([(d.name, d.path) for d in one.disks], [("data", "/var/lib/rancher/k3s")])
        self.assertEqual(one.ports, (("127.0.0.1", 6443, 6443),))
        self.assertEqual(one.hints["privileged"], True)
        self.assertEqual(one.hints["tmpfs"], ["/run", "/var/run"])
        self.assertEqual(one.hints["ulimits"], ["nofile=65535:65535", "nproc=65535"])

    def test_a_cgroup_v1_runtime_gives_every_node_the_kubelet_permission(self):
        """On cgroup v1 each node carries a kubelet drop-in file; on v2 or when unknown it carries none.

        Kubernetes 1.35 and later refuse to start the kubelet on cgroup v1 unless failCgroupV1 is false, and k3s reads the settings in the folder.
        The file must end in .conf and sort after the one k3s writes itself (00-k3s-defaults.conf), so that it is read and wins.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the machines of a variant.
            self.assertEqual
            yamlish.loads
            self.assertTrue
            DROPIN.endswith
            self.assertGreater
            DROPIN.rsplit
        """
        for variant in ("standard", "local-dev"):
            for node in self.specs(variant, "1"):
                self.assertEqual([f.path for f in node.files], [AIRGAP, DROPIN])
        drop = self.specs("standard", "1")[0].files[1]
        self.assertEqual(yamlish.loads(drop.data.decode("utf-8")), {"apiVersion": "kubelet.config.k8s.io/v1beta1", "kind": "KubeletConfiguration", "failCgroupV1": False})
        self.assertEqual((drop.source, drop.mode), ("", 0o644))
        self.assertTrue(DROPIN.endswith(".conf"))
        self.assertGreater(DROPIN.rsplit("/", 1)[1], "00-k3s-defaults.conf")
        for known in ("2", ""):
            for node in self.specs("local-dev", known):
                self.assertEqual([f.path for f in node.files], [AIRGAP])

    def test_three_nodes_join_the_first(self):
        """local-dev is three servers: the first starts etcd and the others join it by name.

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
        first, second, third = self.specs("local-dev")
        self.assertEqual([s.name for s in (first, second, third)], ["jdub-local-node-1", "jdub-local-node-2", "jdub-local-node-3"])
        self.assertIn("--cluster-init", first.command)
        for other in (second, third):
            self.assertIn("--server=https://jdub-local-node-1:6443", other.command)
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
        (one,) = self.specs("standard")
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


class Talks:
    """An adapter that only has a log to read, as the node of a test has."""

    def __init__(self, text):
        """Keep the log.

        Inputs:
            text: the log.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.text = text

    def logs(self, machine, tail=20):
        """Give the last lines, as an adapter does.

        Inputs:
            machine: ignored.
            tail: how many lines.
        Returns:
            The text.
        Calls:
            self.text.splitlines
        """
        return "\n".join(self.text.splitlines()[-tail:])


class Answers:
    """An adapter whose commands end the way the test says, and that keeps what it was asked."""

    def __init__(self, result):
        """Keep the result to give.

        Inputs:
            result: what every command gives back.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.result, self.asked = result, []

    def run(self, machine, argv, timeout=60, stdin=None):
        """Give the result, and note the command.

        Inputs:
            machine: ignored.
            argv: the command.
            timeout: the seconds it was given.
            stdin: ignored.
        Returns:
            The result.
        Calls:
            self.asked.append
        """
        self.asked.append((list(argv), timeout))
        return self.result


class ProbeTests(unittest.TestCase):
    """Asking kubectl inside a node, and keeping what it said when it failed."""

    NODE = Machine("jdub-local-node-1", "server", "running", "", Access("exec", "jdub-local-node-1"))

    def test_an_answer_comes_back_with_nothing_said(self):
        """A command that worked gives its output and no error words.

        The words go to kubectl with the time that was given.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Answers - An adapter whose commands end the way the test says, and that keeps what it was asked.
            Result
            self.assertEqual
            cluster.probe
            cluster.kubectl
        """
        said = Answers(Result(0, "jdub-local-node-1   Ready   control-plane   1m   v1.36.6+k3s1\n", "WARN something\n"))
        self.assertEqual(cluster.probe(said, self.NODE, ["get", "nodes"], 7), ("jdub-local-node-1   Ready   control-plane   1m   v1.36.6+k3s1\n", ""))
        self.assertEqual(said.asked, [(["kubectl", "get", "nodes"], 7)])
        self.assertEqual(cluster.kubectl(said, self.NODE, ["get", "nodes"]), "jdub-local-node-1   Ready   control-plane   1m   v1.36.6+k3s1\n")

    def test_a_failure_keeps_its_error_words_first_then_its_output_then_its_code(self):
        """The error text is kept; without it the output; without that the exit code.

        kubectl alone still gives only None.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Result
            self.assertEqual
            cluster.probe
            Answers - An adapter whose commands end the way the test says, and that keeps what it was asked.
            self.assertIsNone
            cluster.kubectl
        """
        for result, words in ((Result(1, "partial", "boom\n"), "boom"), (Result(1, "partial\n", ""), "partial"), (Result(5, "", ""), "it ended with code 5")):
            self.assertEqual(cluster.probe(Answers(result), self.NODE, ["get", "nodes"]), (None, words))
            self.assertIsNone(cluster.kubectl(Answers(result), self.NODE, ["get", "nodes"]))

    def test_a_command_that_did_not_finish_says_so(self):
        """A command that was stopped for taking too long reports the words the runtime gave for it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Result
            self.assertEqual
            cluster.probe
            Answers - An adapter whose commands end the way the test says, and that keeps what it was asked.
        """
        late = Result(124, "", "docker: did not finish in 20 seconds")
        self.assertEqual(cluster.probe(Answers(late), self.NODE, ["get", "nodes"]), (None, "docker: did not finish in 20 seconds"))


class Scripted:
    """An adapter with one running server whose commands are answered by a function of the test."""

    def __init__(self, answer):
        """Keep the function.

        Inputs:
            answer: takes the command's words and gives the Result.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.answer = answer

    def machines(self, cluster):
        """List the one server.

        Inputs:
            cluster: ignored.
        Returns:
            A list of one running server.
        Calls:
            Machine
            Access
        """
        return [Machine("jdub-local-node-1", "server", "running", "", Access("exec", "jdub-local-node-1"))]

    def run(self, machine, argv, timeout=60, stdin=None):
        """Answer a command.

        Inputs:
            machine: ignored.
            argv: the command.
            timeout: ignored.
            stdin: ignored.
        Returns:
            What the function gives for the words after kubectl.
        Calls:
            self.answer - Answer the three commands the view asks.
        """
        return self.answer(list(argv)[1:])


class ViewWordsTests(unittest.TestCase):
    """What view keeps of the words kubectl gave when the cluster did not answer."""

    ROWS = "jdub-local-node-1   Ready   control-plane,etcd   1m   v1.36.6+k3s1\n"

    def seen(self, ready):
        """Ask for the view of a server that lists its nodes and answers /readyz as given.

        Inputs:
            ready: the Result of 'get --raw /readyz'.
        Returns:
            The view.
        Calls:
            Result
            cluster.view
            Scripted - An adapter with one running server whose commands are answered by a function of the test.
        """
        def answer(words):
            """Answer the three commands the view asks.

            Inputs:
                words: what follows kubectl.
            Returns:
                The Result.
            Calls:
                Result
            """
            if words[:2] == ["get", "nodes"]:
                return Result(0, self.ROWS, "")
            if words[:2] == ["get", "--raw"]:
                return ready
            return Result(0, "1", "")
        return cluster.view(Scripted(answer), "jdub-local-cluster")

    def test_an_answer_that_is_ok_says_nothing(self):
        """With 'ok' from /readyz the cluster is serving and there is nothing said.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.seen - Ask for the view of a server that lists its nodes and answers /readyz as given.
            Result
            self.assertEqual
        """
        seen = self.seen(Result(0, "ok", ""))
        self.assertEqual((seen["serving"], seen["ready"], seen["said"]), (True, 1, ""))

    def test_a_readyz_that_is_not_ok_is_shown_as_it_came(self):
        """The text that /readyz gave in place of 'ok' is kept, cut short, with a word for what was wrong.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.seen - Ask for the view of a server that lists its nodes and answers /readyz as given.
            Result
            self.assertEqual
        """
        seen = self.seen(Result(0, "[-]etcd failed: reason withheld\n", ""))
        self.assertEqual((seen["serving"], seen["said"]), (False, "/readyz answered '[-]etcd failed: reason withheld', not 'ok'"))

    def test_a_readyz_that_failed_gives_its_error_words(self):
        """When the command itself failed, the words it failed with are kept.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.seen - Ask for the view of a server that lists its nodes and answers /readyz as given.
            Result
            self.assertEqual
        """
        seen = self.seen(Result(1, "", "Error from server (InternalError): an error on the server"))
        self.assertEqual((seen["serving"], seen["said"]), (False, "Error from server (InternalError): an error on the server"))


class ReasonTests(unittest.TestCase):
    """Reading what a node that failed has written."""

    def test_the_reason_is_picked_out_of_the_noise_of_a_real_log(self):
        """In the log of a real node that stopped, the two lines that end it are picked and no others.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.reasons
        """
        self.assertEqual(cluster.reasons("\n".join(REAL)), [ERROR, SHUTDOWN])
        self.assertEqual(cluster.reasons("\n".join(reversed(REAL))), [SHUTDOWN, ERROR])

    def test_the_reason_a_node_without_a_default_route_gives_is_picked_out_too(self):
        """A node that waited for a default route gives its shutdown and fatal lines as the reason.

        The log of a node that waited 60 seconds for a route gives the shutdown and the fatal line, and not the warning or the wait.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.reasons
        """
        self.assertEqual(cluster.reasons("\n".join(NO_ROUTE_LOG)), [GIVEN_UP, NO_ROUTE])
        self.assertEqual(cluster.reasons("\n".join([CGROUP2, WAITING])), [])

    def test_how_many_and_how_long(self):
        """At most the limit is given, lines are cut at 600 characters, and a quiet log gives nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.reasons
        """
        self.assertEqual(cluster.reasons("\n".join(["Error: one", "Error: two", "Error: three", "Error: four"])), ["Error: one", "Error: two", "Error: three"])
        self.assertEqual(cluster.reasons("\n".join(["Error: one", "Error: two"]), limit=1), ["Error: one"])
        (long,) = cluster.reasons("Error: " + "x" * 2000)
        self.assertEqual(len(long), 600)
        self.assertEqual(cluster.reasons("\n".join([RETRY, EMPTY, QUOTAS, AFTER, WATCH])), [])
        self.assertEqual(cluster.reasons(""), [])

    def test_the_other_ways_a_node_ends(self):
        """A fatal line of k3s or the kubelet and a panic count; a word inside a message does not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.reasons
        """
        fatal = 'time="2026-11-15T05:23:50Z" level=fatal msg="starting kubernetes: preparing server: init cluster datastore and https: listen tcp :6443: bind: address already in use"'
        klog = "F1115 05:23:50.170281      44 server.go:158] a fatal one"
        panic = "panic: runtime error: invalid memory address or nil pointer dereference"
        quiet = ['time="x" level=info msg="Error: this is only a message"', 'time="x" level=warning msg="not fatal at all"', "  Error: indented is not a start"]
        self.assertEqual(cluster.reasons("\n".join(quiet + [fatal, klog, panic])), [fatal, klog, panic])
        self.assertEqual(cluster.reasons("\n".join(quiet)), [])

    def test_the_advice_for_a_node_without_a_default_route_says_what_jdub_does_and_what_to_run(self):
        """A node that waited for a default route gets advice that names the cause and the commands.

        The log of a node that waited for a default route gets the cause, what JDUB adds, the command that starts it again and the one that looks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.advice
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        said = cluster.advice("\n".join(NO_ROUTE_LOG))
        for word in ("default route", "a network with no way out gives it none", "'ip route add default dev eth0'", "'jdub up'", "'docker exec NODE ip route'",
                     "docs/TROUBLESHOOTING.md"):
            self.assertIn(word, said)
        self.assertNotIn("cgroup", said)
        self.assertNotIn("destroy", said)
        self.assertEqual(cluster.advice(WAITING), said)

    def test_the_advice_names_the_cluster_when_it_is_not_the_profile_s_own(self):
        """A cluster that is not the profile's own gets commands that name it.

        A cluster called test is told to run 'jdub up --name test', not 'jdub up', which would make another cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            cluster.advice
        """
        self.assertIn("'jdub up --name test' starts it again", cluster.advice("\n".join(NO_ROUTE_LOG), "test"))
        self.assertIn("'jdub destroy --name test' and then 'jdub up --name test'", cluster.advice("\n".join(REAL), "test"))
        self.assertIn("'jdub destroy --purge --name test' and then 'jdub up --name test'", cluster.advice("\n".join(support.STALL_LOG), "test"))

    def test_the_advice_is_given_for_cgroup_v1_and_for_nothing_else(self):
        """The cgroup v1 refusal gets the way out; any other log gets no advice.

        The advice names the two commands, says the data is kept, and points to the guide.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            cluster.advice
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        said = cluster.advice("\n".join(REAL))
        for word in ("1.35", "JDUB_CGROUP_V1=allow", "'jdub destroy' and then 'jdub up'", "data is kept", "docs/TROUBLESHOOTING.md"):
            self.assertIn(word, said)
        self.assertNotIn("default route", said)
        self.assertEqual(cluster.advice("\n".join([RETRY, QUOTAS, AFTER, CGROUP2])), "")
        self.assertEqual(cluster.advice(""), "")

    def test_the_account_puts_the_reason_before_the_last_lines(self):
        """The reason comes above the last lines, which alone would hide it.

        The last lines are eight, and the reason is not among them.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Machine
            Access
            cluster.account
            Talks - An adapter that only has a log to read, as the node of a test has.
            self.assertLess
            self.assertEqual
            self.assertNotIn
        """
        node = Machine("jdub-local-node-1", "server", "stopped", "", Access("exec", "jdub-local-node-1"))
        text = cluster.account(Talks("\n".join(REAL)), node, "jdub-local-node-1 stopped by itself.")
        marks = ["jdub-local-node-1 stopped by itself.", "What it said:", ERROR, SHUTDOWN, "The last lines of jdub-local-node-1:", "'jdub destroy' and then 'jdub up'"]
        self.assertLess(*[text.index(marks[0]), text.index(marks[1])])
        positions = [text.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))
        tail = text.split("The last lines of jdub-local-node-1:\n", 1)[1].split("\nThat is Kubernetes", 1)[0]
        self.assertEqual(len(tail.splitlines()), 8)
        self.assertNotIn("Error: failed to validate", tail)
        self.assertEqual(text.count("Error: failed to validate kubelet configuration"), 1)         # the ERROR line, once: it is not repeated among the last lines
        self.assertEqual(text.count("failed to validate kubelet configuration"), 2)                # and the SHUTDOWN line repeats the words

    def test_the_account_shows_what_kubectl_said_before_the_log(self):
        """What kubectl said comes after the first sentence and before the log's reason.

        Each of its lines is shown on its own, with the empty lines left out.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Machine
            Access
            cluster.account
            Talks - An adapter that only has a log to read, as the node of a test has.
            self.assertEqual
            self.assertNotIn
        """
        node = Machine("jdub-local-node-1", "server", "running", "", Access("exec", "jdub-local-node-1"))
        text = cluster.account(Talks("\n".join(REAL)), node, "it was not ready.", "WARN[0000] first words\n\nError: second words\n")
        self.assertEqual(text.splitlines()[:5], ["it was not ready.", "What kubectl said inside jdub-local-node-1:", "  WARN[0000] first words", "  Error: second words", "What it said:"])
        self.assertNotIn("What kubectl said", cluster.account(Talks("\n".join(REAL)), node, "it was not ready."))

    def test_a_log_with_no_reason_and_no_known_cause_is_only_its_last_lines(self):
        """With nothing to pick and no known cause, there is only the sentence and the last lines.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Machine
            Access
            self.assertEqual
            cluster.account
            Talks - An adapter that only has a log to read, as the node of a test has.
        """
        node = Machine("jdub-local-node-1", "server", "running", "172.28.0.2", Access("exec", "jdub-local-node-1"))
        self.assertEqual(cluster.account(Talks("one\ntwo"), node, "It is slow."), "It is slow.\nThe last lines of jdub-local-node-1:\none\ntwo")

    def test_a_node_that_lost_its_lease_because_etcd_was_slow_is_explained(self):
        """The lines of the first real three-node start give the reason and the step that starts again.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            cluster.reasons
            cluster.advice
            self.assertIn
            self.assertNotIn
        """
        self.assertEqual(cluster.reasons("\n".join(support.STALL_LOG)), [support.STALL_LOG[-1]])
        said = cluster.advice("\n".join(support.STALL_LOG))
        for word in ("etcd answered too slowly", "'jdub destroy --purge'", "one at a time", "docs/TROUBLESHOOTING.md"):
            self.assertIn(word, said)
        self.assertEqual(cluster.advice("\n".join([RETRY, QUOTAS, AFTER, CGROUP2])), "")
        self.assertNotIn("etcd answered too slowly", cluster.advice("\n".join(REAL)))

    def test_the_account_of_a_slow_etcd_has_the_reason_the_last_lines_and_the_step(self):
        """The reason comes first, then the last lines, then what to do.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            Machine
            Access
            cluster.account
            Talks - An adapter that only has a log to read, as the node of a test has.
            self.assertEqual
        """
        node = Machine("jdub-local-node-1", "server", "stopped", "", Access("exec", "jdub-local-node-1"))
        text = cluster.account(Talks("\n".join(support.STALL_LOG)), node, "jdub-local-node-1 stopped by itself.")
        marks = ["jdub-local-node-1 stopped by itself.", "What it said:", "The last lines of jdub-local-node-1:", "etcd answered too slowly"]
        positions = [text.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(text.count("leaderelection lost/stopped"), 2)         # as the reason, and again among the last lines


class Several:
    """An adapter with a log for each machine, as a cluster of servers has."""

    def __init__(self, logs):
        """Keep the logs.

        Inputs:
            logs: the log of each machine, by name.
        Returns:
            Nothing.
        Calls:
            None.
        """
        self.by_name = logs

    def logs(self, machine, tail=20):
        """Give the last lines of one machine, as an adapter does.

        Inputs:
            machine: the machine.
            tail: how many lines.
        Returns:
            The text, empty for a machine that has written nothing.
        Calls:
            self.by_name.get - Give one setting as text.
        """
        return "\n".join(self.by_name.get(machine.name, "").splitlines()[-tail:])


class BesideTests(unittest.TestCase):
    """What the other servers said, when one has stopped."""

    def servers(self):
        """Make three servers: the first stopped, the second running, the third never started.

        Inputs:
            None.
        Returns:
            The three machines.
        Calls:
            Machine
            Access
        """
        return [Machine(f"jdub-local-node-{n}", "server", state, "", Access("exec", f"jdub-local-node-{n}")) for n, state in ((1, "stopped"), (2, "running"), (3, "stopped"))]

    def test_the_last_lines_of_the_servers_that_wrote_something_are_shown(self):
        """The second server's last six lines are shown, and those of the first and the third are not.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.servers - Make three servers: the first stopped, the second running, the third never started.
            cluster.beside
            Several - An adapter with a log for each machine, as a cluster of servers has.
            self.assertEqual
            self.assertNotIn
        """
        servers = self.servers()
        said = cluster.beside(Several({"jdub-local-node-1": "one", "jdub-local-node-2": "\n".join(f"line {n}" for n in range(1, 9))}), servers, servers[0])
        self.assertEqual(said, "\nThe last lines of jdub-local-node-2 (running):\n" + "\n".join(f"line {n}" for n in range(3, 9)))
        self.assertNotIn("node-3", said)
        self.assertNotIn("node-1", said)

    def test_nothing_is_added_when_no_other_server_wrote_anything(self):
        """A cluster of one, or servers that never started, add nothing to the error.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.servers - Make three servers: the first stopped, the second running, the third never started.
            self.assertEqual
            cluster.beside
            Several - An adapter with a log for each machine, as a cluster of servers has.
        """
        servers = self.servers()
        self.assertEqual(cluster.beside(Several({"jdub-local-node-1": "one"}), servers, servers[0]), "")
        self.assertEqual(cluster.beside(Several({}), servers[:1], servers[0]), "")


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

    def make(self, variant="standard", specs_for="", **runtime):
        """Make the nodes of a variant on a fake runtime.

        Inputs:
            variant: standard or local-dev.
            specs_for: the cgroup version the nodes are asked for as for ("1" gives them the kubelet's permission, as 'jdub up' does on cgroup v1).
            runtime: arguments of FakeRuntime (ready_after, never_ready, cgroup).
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
        nodes.create(chosen.name, cluster.server_specs(chosen, self.lab.cfg, Lock.read(self.lab.cfg), "tok", seed.airgap_path(self.lab.cfg), specs_for))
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
        _, nodes, chosen = self.make("local-dev")
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["coredns"], seen["via"]), (True, 3, True, "jdub-local-node-1"))
        self.assertEqual(seen["nodes"], {"jdub-local-node-1": "Ready", "jdub-local-node-2": "Ready", "jdub-local-node-3": "Ready"})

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
        _, nodes, chosen = self.make("local-dev")
        nodes.stop(chosen.name, ["jdub-local-node-1"])
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["via"]), (True, 2, "jdub-local-node-2"))
        self.assertEqual(seen["nodes"]["jdub-local-node-1"], "NotReady")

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
        _, nodes, chosen = self.make("local-dev")
        nodes.stop(chosen.name, ["jdub-local-node-1", "jdub-local-node-2"])
        seen = cluster.view(nodes, chosen.name)
        self.assertEqual((seen["serving"], seen["ready"], seen["nodes"], seen["via"]), (False, 0, {}, ""))

    def test_view_keeps_what_kubectl_said_when_the_api_did_not_answer(self):
        """A cluster that answers says nothing; one that does not says what the last server asked told it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertEqual
            cluster.view
            self.assertIn
        """
        _, nodes, chosen = self.make("local-dev")
        self.assertEqual(cluster.view(nodes, chosen.name)["said"], "")
        nodes.stop(chosen.name, ["jdub-local-node-1", "jdub-local-node-2"])
        self.assertIn("The connection to the server 127.0.0.1:6443 was refused", cluster.view(nodes, chosen.name)["said"])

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
        _, nodes, chosen = self.make("local-dev")
        nodes.stop(chosen.name, ["jdub-local-node-1", "jdub-local-node-2"])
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
        self.assertIn("(fake log of jdub-local-node-1)", text)
        self.assertIn("It is still there", text)
        self.assertGreaterEqual(self.clock.now, 30)

    def test_a_node_that_stopped_ends_the_wait_at_once_and_says_why(self):
        """The error comes on the first look, with the reason from the node's log, not after JDUB_UP_WAIT.

        This is what a runtime on cgroup v1 did in the first real run: the node stopped nine seconds in, JDUB waited five minutes, and then it showed
        the last lines of a log whose reason was further up.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertLess
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        _, nodes, chosen = self.make(cgroup="1")
        with self.assertRaises(JdubError) as caught:
            self.wait(nodes, chosen)
        text = str(caught.exception)
        self.assertLess(self.clock.now, 10)
        self.assertIn("jdub-local-node-1 stopped by itself, so the cluster cannot become ready (waiting for the cluster: the API does not answer yet).", text)
        self.assertIn("What it said:\n  Error: failed to validate kubelet configuration, error: kubelet is configured to not run on a host using cgroup v1.", text)
        self.assertIn("'jdub destroy' and then 'jdub up'", text)
        self.assertIn("It is left as it is: 'jdub status' shows how it is", text)
        self.assertNotIn("was not ready after", text)
        self.assertEqual(self.lines, ["waiting for the cluster: the API does not answer yet"])

    def test_the_permission_lets_a_node_on_cgroup_v1_start(self):
        """With the permission that 'jdub up' gives on cgroup v1, the nodes start and the wait ends well.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.wait - Wait for the cluster with the test's clock.
            self.assertEqual
        """
        _, nodes, chosen = self.make("local-dev", specs_for="1", cgroup="1")
        self.wait(nodes, chosen)
        self.assertEqual(self.lines, ["waiting for the cluster: 3 of 3 node(s) ready"])

    def test_one_of_three_stopped_ends_a_wait_for_three_at_once(self):
        """With three expected and one stopped, only two can ever be ready: the error names the stopped one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertIn
            self.assertLess
        """
        _, nodes, chosen = self.make("local-dev")
        nodes.stop(chosen.name, ["jdub-local-node-2"])
        with self.assertRaises(JdubError) as caught:
            self.wait(nodes, chosen)
        self.assertIn("jdub-local-node-2 stopped by itself", str(caught.exception))
        self.assertIn("(waiting for the cluster: 2 of 3 node(s) ready)", str(caught.exception))
        self.assertLess(self.clock.now, 10)

    def test_a_stopped_node_that_is_not_needed_does_not_end_the_wait(self):
        """With one of three stopped, a wait for two ends well: that is how the failover check waits.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.wait - Wait for the cluster with the test's clock.
            self.assertEqual
        """
        _, nodes, chosen = self.make("local-dev")
        nodes.stop(chosen.name, ["jdub-local-node-1"])
        self.wait(nodes, chosen, expect=2)
        self.assertEqual(self.lines, ["waiting for the cluster: 2 of 2 node(s) ready"])

    def test_a_stopped_node_that_is_not_needed_is_passed_by_while_the_others_are_slow(self):
        """The two that are needed are still starting and the third is stopped: the wait goes on and ends well.

        The check for a stopped node is made on every look that finds the cluster not ready, so this is the look that tests it: one running server
        fewer than there are is no reason to stop as long as the number that is needed can still be reached.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.wait - Wait for the cluster with the test's clock.
            self.assertEqual
        """
        _, nodes, chosen = self.make("local-dev", ready_after=1)
        nodes.stop(chosen.name, ["jdub-local-node-1"])
        self.wait(nodes, chosen, expect=2)
        self.assertEqual(self.clock.now, 1)
        self.assertEqual(self.lines, ["waiting for the cluster: 0 of 2 node(s) ready, cluster DNS not up yet", "waiting for the cluster: 2 of 2 node(s) ready"])

    def test_a_node_that_runs_but_never_answers_kubectl_is_waited_for_and_what_kubectl_said_is_shown(self):
        """The node runs, so the wait goes on for the whole time and the error says what kubectl said.

        This is what the first real run on cgroup v1 did after the kubelet had its permission: the node was up and JDUB's check got nowhere.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertGreaterEqual
            self.assertIn
            self.assertLess
            self.assertNotIn
            self.assertEqual
        """
        _, nodes, chosen = self.make(kubectl_says="Error: unable to read the kubeconfig\ndid you start the server with --write-kubeconfig-mode?")
        with self.assertRaises(JdubError) as caught:
            self.wait(nodes, chosen)
        text = str(caught.exception)
        self.assertGreaterEqual(self.clock.now, 30)
        self.assertIn("the cluster was not ready after 30 seconds (waiting for the cluster: the API does not answer yet).\n"
                      "What kubectl said inside jdub-local-node-1:\n  Error: unable to read the kubeconfig\n  did you start the server with --write-kubeconfig-mode?\n", text)
        self.assertLess(text.index("What kubectl said"), text.index("The last lines of jdub-local-node-1:"))
        self.assertNotIn("stopped by itself", text)
        self.assertEqual(self.lines, ["waiting for the cluster: the API does not answer yet"])

    def test_a_node_that_is_slow_is_waited_for_and_its_reason_is_shown(self):
        """A node that runs but is not ready is waited for; when time is up the reason lines come first.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make - Make the nodes of a variant on a fake runtime.
            self.assertRaises
            self.wait - Wait for the cluster with the test's clock.
            self.assertGreaterEqual
            self.assertIn
        """
        rt, nodes, chosen = self.make(never_ready=True)
        rt.state["containers"]["jdub-local-node-1"]["log"] = list(REAL)
        with self.assertRaises(JdubError) as caught:
            self.wait(nodes, chosen)
        text = str(caught.exception)
        self.assertGreaterEqual(self.clock.now, 30)
        self.assertIn("the cluster was not ready after 30 seconds (waiting for the cluster: 0 of 1 node(s) ready, cluster DNS not up yet).\nWhat it said:\n  " + ERROR, text)
        self.assertIn("It is still there", text)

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
        text = cluster.kubeconfig(nodes, chosen.name, "jdub-local")
        self.assertIn("server: https://127.0.0.1:6443", text)
        self.assertNotIn("default", text)
        self.assertEqual(text.count("jdub-local"), 6)
        self.assertIn("current-context: jdub-local", text)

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
