"""The YAML reader: what it reads, and the things it refuses on purpose."""
import unittest

from tests import support  # noqa: F401  (puts src on the path)
from jdub import yamlish


class ReadTests(unittest.TestCase):
    """Reading."""

    def test_scalars(self):
        """Numbers, booleans, null and strings come out as Python values; no and 007 stay text.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.loads
            self.assertEqual
        """
        got = yamlish.loads("a: 1\nb: 2.5\nc: true\nd: null\ne: hello\nf: 'x y'\ng: \"q\\n\"\nh: 007\ni: ~\nj: no\nk: '1'\n")
        self.assertEqual(got, {"a": 1, "b": 2.5, "c": True, "d": None, "e": "hello", "f": "x y", "g": "q\n", "h": "007", "i": None, "j": "no", "k": "1"})

    def test_nesting_and_lists(self):
        """Maps nest, lists may sit at the indent of their key, and list items may be maps.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
        """
        self.assertEqual(yamlish.loads("top:\n  inner:\n    - a\n    - b: 1\n      c: 2\n  other: x\n"), {"top": {"inner": ["a", {"b": 1, "c": 2}], "other": "x"}})
        self.assertEqual(yamlish.loads("list:\n- a\n- b\nnext: 1\n"), {"list": ["a", "b"], "next": 1})

    def test_flow_style(self):
        """[...] and {...} read as lists and maps, and may nest.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
        """
        self.assertEqual(yamlish.loads("a: [1, 2, {x: y}]\nb: {k: [a, b], z: 'q'}\nc: []\nd: {}\n"), {"a": [1, 2, {"x": "y"}], "b": {"k": ["a", "b"], "z": "q"}, "c": [], "d": {}})

    def test_block_scalars(self):
        """| keeps the lines, > folds them, and - and + choose the last newline.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.loads
            self.assertEqual
        """
        got = yamlish.loads("text: |\n  line1\n  line2\nfold: >-\n  one\n  two\nkeep: |+\n  x\n\nafter: 1\n")
        self.assertEqual(got, {"text": "line1\nline2\n", "fold": "one two", "keep": "x\n\n", "after": 1})

    def test_comments(self):
        """A # starts a comment only outside quotes.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
        """
        self.assertEqual(yamlish.loads("a: 1  # c\nb: 'x # not'\n# whole\nc: \"y # no\"\n"), {"a": 1, "b": "x # not", "c": "y # no"})

    def test_colons_in_values_and_empty_files(self):
        """A colon inside a value is text; an empty file or only comments is None.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
            self.assertIsNone
        """
        self.assertEqual(yamlish.loads("url: http://x.y:80/z\nt: 'a: b'\n"), {"url": "http://x.y:80/z", "t": "a: b"})
        self.assertIsNone(yamlish.loads(""))
        self.assertIsNone(yamlish.loads("# nothing\n"))

    def test_negative_numbers(self):
        """A leading minus is a sign for numbers and text otherwise.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            yamlish.loads
        """
        self.assertEqual(yamlish.loads("n: -5\nf: -1.5e3\ns: -x\n"), {"n": -5, "f": -1500.0, "s": "-x"})

    def test_real_files(self):
        """A shipped profile and the pipeline definition of this repository read.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            yamlish.load_file
            self.assertEqual
            self.assertGreater
        """
        got = yamlish.load_file(str(support.REPO / "iac" / "shipped" / "defaults" / "profiles" / "local-dev.yaml"))
        self.assertEqual(got["cluster"]["nodes"], 3)
        self.assertGreater(len(yamlish.load_file(str(support.REPO / "pipelines" / "definition.yaml"))["jobs"]), 30)


class RefusalTests(unittest.TestCase):
    """What it refuses, with the line number."""

    def refused(self, text, fragment):
        """Check that reading fails with a message that holds the fragment.

        Inputs:
            text: the YAML.
            fragment: a part of the message.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            yamlish.loads
            self.assertIn
        """
        with self.assertRaises(yamlish.YamlError) as caught:
            yamlish.loads(text)
        self.assertIn(fragment, str(caught.exception))

    def test_tabs(self):
        """Indentation with a tab is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused - Check that reading fails with a message that holds the fragment.
        """
        self.refused("a:\n\tb: 1\n", "tab")

    def test_duplicate_keys(self):
        """The same key twice is refused, since one of the two would be lost.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused - Check that reading fails with a message that holds the fragment.
        """
        self.refused("a: 1\na: 2\n", "twice")

    def test_anchors_aliases_and_tags(self):
        """Anchors, aliases and tags are refused: configuration should read the same everywhere.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused - Check that reading fails with a message that holds the fragment.
        """
        self.refused("a: &x 1\nb: *x\n", "anchor")
        self.refused("a: !!str 1\n", "tag")

    def test_several_documents(self):
        """A second document is refused.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused - Check that reading fails with a message that holds the fragment.
        """
        self.refused("a: 1\n---\nb: 2\n", "more than one document")

    def test_multi_line_plain_values_and_bad_indents(self):
        """A value that continues on the next line, and a line indented to nowhere, are refused with advice.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.refused - Check that reading fails with a message that holds the fragment.
        """
        self.refused("a: one\n  two\n", "use |")
        self.refused("a:\n  b: 1\n c: 2\n", "indentation")

    def test_line_numbers(self):
        """The error says which line.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertRaises
            yamlish.loads
            self.assertIn
        """
        with self.assertRaises(yamlish.YamlError) as caught:
            yamlish.loads("a: 1\nb: 2\nb: 3\n")
        self.assertIn("line 3", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
