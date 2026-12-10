"""Commands that are given no cluster name: the only cluster there is, the lists in the messages, and the commands that the hints name."""
import unittest

from tests import support  # noqa: F401  (puts src on the path)
from tests.test_lifecycle import Base
from jdub import JdubError, lifecycle, profile as profiles


class NameTests(Base):
    """A cluster that is not the profile's own, and what a command does when it is given no name."""

    def test_a_command_given_no_name_works_on_the_only_cluster_there_is(self):
        """A command with no name works on the only cluster there is, and says so.

        When the cluster the profile names is not here and exactly one other is, a command that reads or stops uses it.

        The other cluster keeps the shape it was made as, kubectl reaches it, and a name that is given is never replaced.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
            self.kube
        """
        self.make("local-dev", "test")
        lifecycle.up(self.ctx)
        self.again(follow=True)
        self.assertEqual((self.ctx.name, self.ctx.profile.variant), ("test", "local-dev"))
        self.assertEqual(self.lines, ["no cluster named jdub-local is here: using test, the only cluster on this computer ('--name NAME' picks another)"])
        self.assertEqual(self.kube("get", "nodes")[0], 0)
        self.again(follow=True, name="test")
        self.assertEqual((self.ctx.name, self.lines), ("test", []))

    def test_with_several_clusters_none_is_chosen_and_what_fails_lists_them(self):
        """With several clusters none is chosen, and what fails lists them.

        Two other clusters and none of the profile's own: nothing is guessed.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            self.assertEqual
            self.assertRaises
            lifecycle.kubectl
            lifecycle.down
        """
        self.make("standard", "test")
        lifecycle.up(self.ctx)
        self.again("standard", "dev")
        lifecycle.up(self.ctx)
        self.again(follow=True)
        self.assertEqual((self.ctx.name, self.lines), ("jdub-local", []))
        with self.assertRaises(JdubError) as caught:
            lifecycle.kubectl(self.ctx, ["get", "nodes"])
        self.assertEqual(str(caught.exception), "no server of jdub-local is running: start it with 'jdub up'; clusters here: dev, test (add --name NAME to pick one)")
        lifecycle.down(self.ctx)
        self.assertEqual(self.lines, ["there is no cluster jdub-local: nothing to stop; clusters here: dev, test (add --name NAME to pick one)"])

    def test_the_cluster_of_the_profile_is_kept_when_it_is_here_and_up_and_destroy_never_follow(self):
        """Following needs the profile's own cluster to be missing, and needs to be asked for.

        up and destroy never take another cluster's place.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            self.again - Make a new context on the same runtime, as the next run of jdub would.
            lifecycle.down
            self.assertEqual
            lifecycle.destroy
        """
        self.make("standard", "test")
        lifecycle.up(self.ctx)
        self.again("standard")
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        self.again(follow=True)
        self.assertEqual((self.ctx.name, self.lines), ("jdub-local", []))
        lifecycle.destroy(self.ctx, purge=True)
        self.again()
        self.assertEqual(self.ctx.name, "jdub-local")
        lifecycle.destroy(self.ctx)
        self.assertEqual(self.lines, ["there is no cluster jdub-local: nothing to remove; clusters here: test (add --name NAME to pick one)"])

    def test_the_commands_in_a_message_name_a_cluster_that_is_not_the_profile_s_own(self):
        """A cluster that is not the profile's own gets hints that name it.

        The hints of a cluster called test can be typed as they stand; the profile's own cluster keeps the short forms.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.make
            lifecycle.up
            lifecycle.down
            self.assertIn
            lifecycle.destroy
            self.assertRaises
            lifecycle.kubectl
            self.assertEqual
            profiles.typed
        """
        self.make("standard", "test")
        lifecycle.up(self.ctx)
        lifecycle.down(self.ctx)
        self.assertIn("'jdub up --name test' starts them again", self.lines[-1])
        lifecycle.up(self.ctx)
        lifecycle.destroy(self.ctx)
        self.assertIn("('jdub destroy --purge --name test' removes them)", self.lines[-1])
        with self.assertRaises(JdubError) as caught:
            lifecycle.kubectl(self.ctx, ["get", "nodes"])
        self.assertEqual(str(caught.exception), "no server of test is running: start it with 'jdub up --name test'")
        self.assertEqual((profiles.typed("", "up"), profiles.typed(profiles.HOME_NAME, "status")), ("jdub up", "jdub status"))

    def test_the_name_a_profile_makes_is_the_one_the_hints_leave_out(self):
        """HOME_NAME is written in code for the hints, and the profile file says the same name.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            profiles.load
        """
        self.assertEqual(profiles.load(self.lab.cfg).name, profiles.HOME_NAME)
        self.assertEqual(list(profiles.EARLIER_NAMES), [profiles.HOME_NAME])


if __name__ == "__main__":
    unittest.main()
