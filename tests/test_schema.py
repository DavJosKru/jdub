"""The schema checker: what it accepts, what it refuses, and that this repository's own schemas use only what it understands."""
import json
import unittest

from tests import support
from jdub import schema


class ValidateTests(unittest.TestCase):
    """Checking values."""

    def test_types(self):
        """A boolean is not an integer, and 3.0 is.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            schema.validate
            self.assertTrue
        """
        self.assertEqual(schema.validate(3, {"type": "integer"}), [])
        self.assertEqual(schema.validate(3.0, {"type": "integer"}), [])
        self.assertTrue(schema.validate(True, {"type": "integer"}))
        self.assertTrue(schema.validate(1.5, {"type": "integer"}))
        self.assertTrue(schema.validate("3", {"type": "integer"}))

    def test_const_and_enum_do_not_confuse_true_with_one(self):
        """True does not pass for the number 1.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertTrue
            schema.validate
            self.assertEqual
        """
        self.assertTrue(schema.validate(True, {"const": 1}))
        self.assertEqual(schema.validate(1, {"const": 1}), [])
        self.assertTrue(schema.validate(True, {"enum": [1, 3]}))

    def test_did_you_mean(self):
        """A key or value that is nearly right is named in the message.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertIn
            schema.validate
        """
        self.assertIn("did you mean 'aa'", schema.validate({"a": 1}, {"type": "object", "additionalProperties": False, "properties": {"aa": {"type": "integer"}}})[0])
        self.assertIn("did you mean 'xa'", schema.validate("x", {"enum": ["xa", "b"]})[0])

    def test_required_pattern_and_limits(self):
        """Missing keys, a text that fits no pattern and a number below the minimum give one message each.

        Each message has the path.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            schema.validate
            self.assertIn
        """
        self.assertEqual(schema.validate({}, {"type": "object", "required": ["k"]}), ["$: the key 'k' is missing"])
        self.assertIn("does not match", schema.validate("abc", {"type": "string", "pattern": "^[0-9]+$"})[0])
        self.assertIn("minimum", schema.validate({"x": {"n": 0}}, {"type": "object", "properties": {"x": {"$ref": "#/definitions/d"}},
                                                                 "definitions": {"d": {"type": "object", "properties": {"n": {"minimum": 1}}}}})[0])

    def test_arrays(self):
        """Items are checked one by one, and the path names the index.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            schema.validate
            self.assertEqual
            self.assertIn
            self.assertTrue
        """
        got = schema.validate({"a": [1, "x"]}, {"type": "object", "properties": {"a": {"type": "array", "items": {"type": "integer"}}}})
        self.assertEqual(len(got), 1)
        self.assertIn("$.a[1]", got[0])
        self.assertTrue(schema.validate([1, 1], {"type": "array", "uniqueItems": True}))

    def test_combinators(self):
        """anyOf, allOf, oneOf and not behave as JSON Schema says.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            self.assertEqual
            schema.validate
            self.assertTrue
        """
        self.assertEqual(schema.validate(1, {"anyOf": [{"type": "string"}, {"type": "integer"}]}), [])
        self.assertTrue(schema.validate(1.5, {"anyOf": [{"type": "string"}, {"type": "integer"}]}))
        self.assertTrue(schema.validate(5, {"oneOf": [{"minimum": 1}, {"minimum": 2}]}))
        self.assertTrue(schema.validate("a", {"not": {"type": "string"}}))
        self.assertEqual(schema.validate(5, {"allOf": [{"minimum": 1}, {"maximum": 9}]}), [])


class RepositorySchemaTests(unittest.TestCase):
    """The four schemas of this repository."""

    def test_only_understood_keywords(self):
        """A schema that uses a keyword the checker does not know would be checked less than it looks.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            json.loads - parses JSON text
            self.assertEqual
            schema.unsupported
        """
        for kind in ("jdub", "profile", "app", "workspace"):
            data = json.loads((support.REPO / "schemas" / f"{kind}.schema.json").read_text(encoding="utf-8"))
            self.assertEqual(schema.unsupported(data), [], kind)

    def test_unknown_keyword_is_found(self):
        """The check itself works: a keyword it does not know is reported at any depth.

        Inputs:
            None.
        Returns:
            Nothing.
        Calls:
            schema.unsupported
            self.assertEqual
            self.assertIn
        """
        found = schema.unsupported({"type": "object", "properties": {"a": {"minProperties": 1}}})
        self.assertEqual(len(found), 1)
        self.assertIn("minProperties", found[0])


if __name__ == "__main__":
    unittest.main()
