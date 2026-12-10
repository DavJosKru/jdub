"""The ops host: the registry, the object store and the DNS, and the look that checks they stayed up."""
import dataclasses
import unittest

from tests import support
from jdub import ops, profile as profiles
from jdub.lock import Lock
from jdub.nodes.fake import FakeNodes

KEYS = {"token": "t", "garage_rpc_secret": "ab" * 32, "garage_admin_token": "cd" * 24}


class FileTests(unittest.TestCase):
    """The two configuration files that are written out."""

    def test_corefile_answers_the_domain_and_forwards_nothing(self):
        """Every name under the domain answers with one address, and AAAA says there is none.

        There is no upstream, because there is no internet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ops.corefile
            self.assertIn
            self.assertNotIn
            self.assertEqual
        """
        text = ops.corefile("jdub.localhost", "10.1.2.3")
        self.assertIn("template IN A jdub.localhost {", text)
        self.assertIn('answer "{{ .Name }} 60 IN A 10.1.2.3"', text)
        self.assertIn("template IN AAAA jdub.localhost {\n        rcode NOERROR", text)
        self.assertNotIn("forward", text)
        self.assertEqual(text.count("{"), text.count("}"))

    def test_garage_toml_has_the_keys_and_one_copy(self):
        """One node keeps one copy; the secrets are the cluster's own.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            ops.garage_toml
            self.assertIn
        """
        text = ops.garage_toml(KEYS)
        self.assertIn(f'rpc_secret = "{"ab" * 32}"', text)
        self.assertIn(f'admin_token = "{"cd" * 24}"', text)
        self.assertIn("replication_factor = 1", text)
        self.assertIn('data_dir = "/var/lib/garage/data"', text)
        self.assertIn('[s3_api]', text)


class SpecTests(unittest.TestCase):
    """What is asked of the adapter for the three services."""

    def setUp(self):
        """Make a lab, the profile of standard and the lock.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            profiles.load
            Lock.read
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.profile = profiles.load(self.lab.cfg, "standard")
        self.lock = Lock.read(self.lab.cfg)

    def specs(self, chosen=None):
        """Ask for the services.

        Inputs:
            chosen: a profile, default the test's.
        Returns:
            The Specs.
        Calls:
            ops.service_specs
        """
        return ops.service_specs(chosen or self.profile, self.lab.cfg, self.lock, KEYS)

    def test_the_three_in_order(self):
        """Registry, object store and DNS, each from its own image, named after the cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the services.
            self.assertEqual
            self.lock.image - Give the name a container is made from: repository and tag.
        """
        registry, garage, dns = self.specs()
        self.assertEqual([(s.name, s.role) for s in (registry, garage, dns)],
                         [("jdub-local-registry", "registry"), ("jdub-local-garage", "object-store"), ("jdub-local-dns", "dns")])
        self.assertEqual([s.image for s in (registry, garage, dns)], [self.lock.image(k) for k in ("registry", "garage", "coredns")])

    def test_registry(self):
        """It keeps its images on a disk and answers on 127.0.0.1 only.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the services.
            self.assertEqual
        """
        registry = self.specs()[0]
        self.assertEqual([(d.name, d.path) for d in registry.disks], [("data", "/var/lib/registry")])
        self.assertEqual(registry.ports, (("127.0.0.1", 5001, 5000),))
        self.assertEqual(registry.memory_mb, 256)

    def test_garage(self):
        """Its configuration is a private file inside it, and metadata and data have a disk each.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the services.
            self.assertEqual
            ops.garage_toml
        """
        garage = self.specs()[1]
        self.assertEqual(garage.command, ("/garage", "-c", "/garage.toml", "server"))
        (config,) = garage.files
        self.assertEqual((config.path, config.mode), ("/garage.toml", 0o600))
        self.assertEqual(config.data.decode("utf-8"), ops.garage_toml(KEYS))
        self.assertEqual([d.name for d in garage.disks], ["meta", "data"])

    def test_dns_follows_the_setting(self):
        """The address JDUB_DNS_ANSWER names is the one in the Corefile.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.specs - Ask for the services.
            self.assertEqual
            self.assertIn
        """
        self.lab.cfg.values["JDUB_DNS_ANSWER"] = "10.9.8.7"
        dns = self.specs()[2]
        self.assertEqual(dns.command, ("-conf", "/Corefile"))
        self.assertIn("10.9.8.7", dns.files[0].data.decode("utf-8"))
        self.assertIn("jdub.localhost", dns.files[0].data.decode("utf-8"))

    def test_only_what_the_profile_asks_for(self):
        """A profile that lists one service gets one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            dataclasses.replace
            self.assertEqual
            self.specs - Ask for the services.
        """
        only = dataclasses.replace(self.profile, services=("dns",))
        self.assertEqual([s.role for s in self.specs(only)], ["dns"])
        self.assertEqual(self.specs(dataclasses.replace(self.profile, services=())), [])

    def test_memory_setting(self):
        """JDUB_OPS_MEMORY_MB=0 leaves the limit off.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.specs - Ask for the services.
        """
        self.lab.cfg.values["JDUB_OPS_MEMORY_MB"] = "0"
        self.assertEqual({s.memory_mb for s in self.specs()}, {0})


class WatchTests(unittest.TestCase):
    """The look a moment after the services start."""

    def setUp(self):
        """Make three services on the fake adapter, and a place for the lines and the pauses.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            FakeNodes
            ops.service_specs
            profiles.load
            Lock.read
            self.nodes.create
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.nodes = FakeNodes()
        self.specs = ops.service_specs(profiles.load(self.lab.cfg, "standard"), self.lab.cfg, Lock.read(self.lab.cfg), KEYS)
        self.nodes.create("jdub-local", self.specs)
        self.names = [s.name for s in self.specs]
        self.lines, self.pauses = [], []

    def watch(self, names=None):
        """Watch the services.

        Inputs:
            names: which, default all three.
        Returns:
            The names that were not running.
        Calls:
            ops.watch
        """
        return ops.watch(self.nodes, "jdub-local", names or self.names, self.lines.append, self.pauses.append)

    def test_all_running_says_nothing(self):
        """After a pause of two seconds, silence.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.watch - Watch the services.
        """
        self.assertEqual(self.watch(), [])
        self.assertEqual((self.lines, self.pauses), ([], [2]))

    def test_a_stopped_service_is_reported_not_fatal(self):
        """It is named with its last log line, and the message says the cluster does not need it yet.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.nodes.stop
            self.assertEqual
            self.watch - Watch the services.
            self.assertIn
        """
        self.nodes.stop("jdub-local", ["jdub-local-garage"])
        self.assertEqual(self.watch(), ["jdub-local-garage"])
        (line,) = self.lines
        self.assertIn("warning: jdub-local-garage stopped right after it started ((fake log of jdub-local-garage))", line)
        self.assertIn("does not need it yet", line)

    def test_a_service_that_was_never_made(self):
        """No machine at all is reported as stopped, with 'no log'.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            self.watch - Watch the services.
            self.assertIn
        """
        self.assertEqual(self.watch(["jdub-local-nothing"]), ["jdub-local-nothing"])
        self.assertIn("(no log)", self.lines[0])


if __name__ == "__main__":
    unittest.main()
