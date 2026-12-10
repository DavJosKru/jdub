"""jdub clusters: what is on this computer, the shape and state of each, and the mark on the one a command with no name works on."""
import unittest

from tests import support
from jdub import clusters, lifecycle


class Base(unittest.TestCase):
    """A lab with a seeded fake runtime, and a way to make clusters on it."""

    def setUp(self):
        """Make the lab, the runtime and a context for the profile's own cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
            self.lab.runtime - Make a fake runtime that holds the images and the k3s system images, as after a seed build.
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
        """
        self.lab = support.Lab()
        self.addCleanup(self.lab.close)
        self.rt = self.lab.runtime()
        self.ctx, _, _ = self.lab.context(self.rt)

    def up(self, wanted="standard", name=""):
        """Make a cluster and start it.

        Inputs:
            wanted: the variant.
            name: another cluster name.
        Returns:
            Its context.
        Calls:
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            lifecycle.up
        """
        ctx, _, _ = self.lab.context(self.rt, wanted, name)
        lifecycle.up(ctx)
        return ctx

    def rows(self):
        """List the clusters as the command would, by name.

        Inputs:
            None.
        Returns:
            Name to (variant, nodes running, nodes expected, state, whether a command with no name works on it).
        Calls:
            clusters.collect
        """
        return {r["name"]: (r["profile"], r["nodes"], r["expected"], r["state"], r["current"]) for r in clusters.collect(self.ctx)}


class ListTests(Base):
    """The list and its table."""

    def test_nothing_is_here(self):
        """No cluster: an empty list, and a sentence that names the command that makes one.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            clusters.collect
            clusters.render
        """
        self.assertEqual(clusters.collect(self.ctx), [])
        self.assertEqual(clusters.render([]), "no clusters on this computer: 'jdub up' makes one")

    def test_each_cluster_has_its_shape_and_its_state(self):
        """Each cluster has the profile it was made as, its nodes and its state.

        Running, partly running (a node stopped) and stopped, with the nodes it is meant to have.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.up - Make a cluster and start it.
            lifecycle.down
            self.lab.context - Bring a context together, with a clock that does not wait and a list that keeps the lines shown.
            self.assertEqual
            self.rows - List the clusters as the command would, by name.
            clusters.render
            clusters.collect
        """
        self.up("standard")
        dev = self.up("local-dev", "dev")
        self.up("standard", "old")
        lifecycle.down(self.lab.context(self.rt, "standard", "old")[0])
        dev.nodes.stop("dev", ["dev-node-3"])
        self.assertEqual(self.rows(), {"dev": ("local-dev", 2, 3, "partly running", False), "jdub-local": ("standard", 1, 1, "running", True),
                                       "old": ("standard", 0, 1, "stopped", False)})
        lines = clusters.render(clusters.collect(self.ctx)).splitlines()
        self.assertEqual([line.split() for line in lines[1:4]], [["dev", "local-dev", "2/3", "partly", "running"], ["*", "jdub-local", "standard", "1/1", "running"],
                                                                  ["old", "standard", "0/1", "stopped"]])

    def test_the_mark_is_on_the_cluster_a_command_with_no_name_works_on(self):
        """The mark is on the cluster a command with no name works on.

        That is the profile's own cluster when it is here, the only cluster when it is not, and none when there are several.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.up - Make a cluster and start it.
            self.assertEqual
            self.rows - List the clusters as the command would, by name.
            lifecycle.destroy
            self.assertIn
            clusters.render
            clusters.collect
        """
        self.up("standard", "test")
        self.assertEqual({name: row[4] for name, row in self.rows().items()}, {"test": True})
        self.up("standard")
        self.assertEqual({name: row[4] for name, row in self.rows().items()}, {"jdub-local": True, "test": False})
        lifecycle.destroy(self.ctx, purge=True)
        self.up("standard", "dev")
        self.assertEqual({name: row[4] for name, row in self.rows().items()}, {"dev": False, "test": False})
        self.assertIn("no cluster is marked: a command needs --name NAME to pick one", clusters.render(clusters.collect(self.ctx)))

    def test_a_cluster_with_only_its_data_left_is_listed_until_it_is_purged(self):
        """destroy keeps the data, and the list says so; purge takes the cluster off the list.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.up - Make a cluster and start it.
            lifecycle.destroy
            self.assertEqual
            self.rows - List the clusters as the command would, by name.
            self.assertIn
            clusters.render
            clusters.collect
        """
        test = self.up("standard", "test")
        lifecycle.destroy(test)
        self.assertEqual(self.rows(), {"test": ("standard", 0, 1, "removed, data kept", False)})
        self.assertIn("test  standard  -  removed, data kept".replace("  ", " "), " ".join(clusters.render(clusters.collect(self.ctx)).split()))
        lifecycle.destroy(test, purge=True)
        self.assertEqual(clusters.collect(self.ctx), [])

    def test_a_record_with_nothing_left_is_not_listed(self):
        """A record without machines or data (a start that failed before it made anything) is not a cluster.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            lifecycle.record_path
            self.assertEqual
            clusters.made
            clusters.collect
        """
        path = lifecycle.record_path(self.lab.cfg, "ghost")
        path.parent.mkdir(parents=True)
        path.write_text('{"variant": "standard"}\n', encoding="utf-8")
        self.assertEqual(clusters.made(self.lab.cfg), ["ghost"])
        self.assertEqual(clusters.collect(self.ctx), [])

    def test_a_profile_that_is_not_known_gives_the_nodes_the_cluster_has(self):
        """A record that names a profile this version lacks does not stop the list.

        It has no mark, because no command can work on it.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.up - Make a cluster and start it.
            lifecycle.record_path
            self.assertEqual
            self.rows - List the clusters as the command would, by name.
        """
        self.up("standard", "test")
        lifecycle.record_path(self.lab.cfg, "test").write_text('{"variant": "gone"}\n', encoding="utf-8")
        self.assertEqual(self.rows(), {"test": ("gone", 1, 1, "running", False)})


if __name__ == "__main__":
    unittest.main()
