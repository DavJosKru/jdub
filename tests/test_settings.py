"""The settings: reading, overriding, typing, and that the file and the code agree on every name."""
import re
import unittest

from tests import support
from jdub import settings
from jdub.settings import SettingError


class ReadTests(unittest.TestCase):
    """Reading and overriding."""

    def setUp(self):
        """Make a lab with a copy of vars.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            support.Lab - One test's world: a temporary folder holding a copy of the repository files the test needs, and settings that point inside it.
            self.addCleanup
        """
        self.lab = support.Lab(("vars",))
        self.addCleanup(self.lab.close)

    def test_file_values_and_comments(self):
        """A value ends at the comment, and an empty value is empty.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.load
            self.assertEqual
        """
        cfg = settings.load(self.lab.root, env={}, home=self.lab.path)
        self.assertEqual(cfg.get("JDUB_PROFILE"), "standard")
        self.assertEqual(cfg.get("JDUB_ARCH"), "")
        self.assertEqual(cfg.words("JDUB_K3S_DISABLE"), ["traefik", "servicelb", "metrics-server"])

    def test_environment_overrides_only_known_names(self):
        """A variable with the name of a line wins; a mistyped name changes nothing.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.load
            self.assertEqual
            self.assertRaises
        """
        cfg = settings.load(self.lab.root, env={"JDUB_UP_WAIT": "7", "JDUB_UP_WAT": "9"}, home=self.lab.path)
        self.assertEqual(cfg.as_int("JDUB_UP_WAIT"), 7)
        with self.assertRaises(SettingError):
            cfg.get("JDUB_UP_WAT")

    def test_typed_getters(self):
        """Numbers inside limits, yes and no, lists.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.load
            self.assertRaises
            self.assertEqual
        """
        cfg = settings.load(self.lab.root, env={"JDUB_UP_WAIT": "abc"}, home=self.lab.path)
        with self.assertRaises(SettingError):
            cfg.as_int("JDUB_UP_WAIT")
        cfg.values["JDUB_UP_WAIT"] = "5"
        with self.assertRaises(SettingError):
            cfg.as_int("JDUB_UP_WAIT", 10, 20)
        for text, want in (("1", True), ("true", True), ("0", False), ("", False), ("no", False)):
            cfg.values["JDUB_DEBUG"] = text
            self.assertEqual(cfg.as_bool("JDUB_DEBUG"), want)
        cfg.values["JDUB_DEBUG"] = "maybe"
        with self.assertRaises(SettingError):
            cfg.as_bool("JDUB_DEBUG")

    def test_state_dir(self):
        """JDUB_STATE_DIR wins; with none it is .jdub in the home folder.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.load
            self.assertEqual
        """
        cfg = settings.load(self.lab.root, env={}, home=self.lab.path)
        self.assertEqual(cfg.state_dir(), self.lab.path / ".jdub")
        cfg.values["JDUB_STATE_DIR"] = str(self.lab.path / "elsewhere")
        self.assertEqual(cfg.state_dir(), self.lab.path / "elsewhere")

    def test_missing_file(self):
        """A folder with no settings file is an error that says so.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            settings.load
        """
        with self.assertRaises(SettingError):
            settings.load(self.lab.path / "nowhere", env={}, home=self.lab.path)


class AgreementTests(unittest.TestCase):
    """The names in the code and the names in the file."""

    def names_in_code(self):
        """Collect every JDUB_ name the code mentions.

        Inputs:
            None.
        Returns:
            The set of names, without JDUB_ROOT (it is read before the file and cannot be a line in it).
        Calls:
            re.findall - lists every pattern match
        """
        found = set()
        for path in (support.REPO / "src").rglob("*.py"):
            found |= set(re.findall(r"\bJDUB_[A-Z0-9_]+\b", path.read_text(encoding="utf-8")))
        return found - {"JDUB_ROOT"}

    def test_every_name_in_the_code_is_in_the_file(self):
        """Nothing is hard-coded: a setting the code reads has a line, with its comment, in vars/jdub.env.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.read_env
            self.assertEqual
            self.names_in_code - Collect every JDUB_ name the code mentions.
        """
        in_file = set(settings.read_env(support.REPO / "vars" / "jdub.env"))
        self.assertEqual(sorted(self.names_in_code() - in_file), [])

    def test_every_line_of_the_file_is_read(self):
        """No dead settings: every line of vars/jdub.env is used by the code.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            settings.read_env
            self.assertEqual
            self.names_in_code - Collect every JDUB_ name the code mentions.
        """
        in_file = set(settings.read_env(support.REPO / "vars" / "jdub.env"))
        self.assertEqual(sorted(in_file - self.names_in_code()), [])

    def test_every_line_has_a_comment(self):
        """Each setting says what it is for.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            re.match - matches a pattern at the start of text
            self.assertIn
        """
        for line in (support.REPO / "vars" / "jdub.env").read_text(encoding="utf-8").splitlines():
            if re.match(r"^JDUB_[A-Z0-9_]+=", line):
                self.assertIn("#", line, line)


if __name__ == "__main__":
    unittest.main()
