import copy
import unittest

from jsonpatch import PatchError, apply


class PointerTests(unittest.TestCase):
    def test_escape_decoding_order(self):
        document = {"a~1b": 1, "a/b": 2, "~": 3, "/": 4}
        result = apply(
            document,
            [
                {"op": "replace", "path": "/a~01b", "value": 10},
                {"op": "replace", "path": "/a~1b", "value": 20},
                {"op": "replace", "path": "/~0", "value": 30},
                {"op": "replace", "path": "/~1", "value": 40},
            ],
        )
        self.assertEqual(result, {"a~1b": 10, "a/b": 20, "~": 30, "/": 40})

    def test_invalid_escapes_and_root_prefix(self):
        for path in ("/~2", "/bad~", "/a~x"):
            with self.subTest(path=path):
                with self.assertRaises(PatchError):
                    apply({}, [{"op": "add", "path": path, "value": 1}])
        with self.assertRaises(PatchError):
            apply({}, [{"op": "add", "path": "a/b", "value": 1}])
        with self.assertRaises(PatchError):
            apply({}, [{"op": "add", "path": 3, "value": 1}])


class ArrayTests(unittest.TestCase):
    def test_add_insert_append_replace_and_remove(self):
        document = {"items": ["a", "b", "c"]}
        result = apply(
            document,
            [
                {"op": "add", "path": "/items/1", "value": "x"},
                {"op": "add", "path": "/items/-", "value": "z"},
                {"op": "replace", "path": "/items/2", "value": "B"},
                {"op": "remove", "path": "/items/0"},
            ],
        )
        self.assertEqual(result, {"items": ["x", "B", "c", "z"]})
        self.assertEqual(document, {"items": ["a", "b", "c"]})

    def test_array_bounds_and_index_syntax(self):
        document = {"items": [1, 2]}
        bad_ops = [
            {"op": "add", "path": "/items/3", "value": 3},
            {"op": "add", "path": "/items/01", "value": 3},
            {"op": "add", "path": "/items/-1", "value": 3},
            {"op": "replace", "path": "/items/2", "value": 3},
            {"op": "remove", "path": "/items/2"},
            {"op": "remove", "path": "/items/-"},
            {"op": "remove", "path": "/items/01"},
        ]
        for operation in bad_ops:
            with self.subTest(operation=operation):
                with self.assertRaises(PatchError):
                    apply(document, [operation])
        self.assertEqual(
            apply(document, [{"op": "add", "path": "/items/2", "value": 3}]),
            {"items": [1, 2, 3]},
        )
        self.assertEqual(document, {"items": [1, 2]})

    def test_add_into_scalar_parent_fails(self):
        with self.assertRaises(PatchError):
            apply({"a": 1}, [{"op": "add", "path": "/a/b", "value": 2}])


class MoveCopyTestTests(unittest.TestCase):
    def test_move_object_and_array(self):
        document = {"a": 1, "b": {"c": 2}, "items": ["x", "y", "z"]}
        result = apply(
            document,
            [
                {"op": "move", "from": "/a", "path": "/b/a"},
                {"op": "move", "from": "/items/0", "path": "/items/2"},
            ],
        )
        self.assertEqual(result, {"b": {"c": 2, "a": 1}, "items": ["y", "z", "x"]})
        self.assertEqual(document["a"], 1)
        self.assertTrue(
            apply(document, [{"op": "move", "from": "/a", "path": "/a"}]) == document
        )

    def test_move_rejects_missing_source_and_descendant(self):
        for operation in (
            {"op": "move", "from": "/missing", "path": "/x"},
            {"op": "move", "from": "/a", "path": "/a/b"},
            {"op": "move", "from": "", "path": "/x"},
        ):
            with self.subTest(operation=operation):
                with self.assertRaises(PatchError):
                    apply({"a": {"b": 1}}, [operation])

    def test_copy_is_deep_and_requires_source(self):
        source = {"nested": [1, 2]}
        document = {"a": source}
        result = apply(
            document, [{"op": "copy", "from": "/a", "path": "/b"}, {"op": "add", "path": "/b/nested/-", "value": 3}]
        )
        self.assertEqual(result, {"a": {"nested": [1, 2]}, "b": {"nested": [1, 2, 3]}})
        self.assertEqual(source, {"nested": [1, 2]})
        with self.assertRaises(PatchError):
            apply({}, [{"op": "copy", "from": "/nope", "path": "/x"}])

    def test_test_operation_uses_json_equality(self):
        document = {"n": 1, "flag": True, "obj": {"a": [1, 2]}}
        self.assertEqual(
            apply(
                document,
                [
                    {"op": "test", "path": "/n", "value": 1.0},
                    {"op": "test", "path": "/obj", "value": {"a": [1, 2]}},
                ],
            ),
            document,
        )
        failing_values = [True, "1", None]
        for value in failing_values:
            with self.subTest(value=value):
                with self.assertRaises(PatchError):
                    apply(document, [{"op": "test", "path": "/n", "value": value}])
        with self.assertRaises(PatchError):
            apply(document, [{"op": "test", "path": "/flag", "value": 1}])
        with self.assertRaises(PatchError):
            apply(document, [{"op": "test", "path": "/n", "value": 2}])


class RootAndAtomicityTests(unittest.TestCase):

    def test_move_to_root_replaces_document(self):
        document = {"a": {"b": [1, 2]}}
        result = apply(document, [{"op": "move", "from": "/a", "path": ""}])
        self.assertEqual(result, {"b": [1, 2]})
        self.assertEqual(document, {"a": {"b": [1, 2]}})
        with self.assertRaises(PatchError):
            apply({"a": 1}, [{"op": "move", "from": "", "path": "/x"}])

    def test_root_add_replace_and_remove(self):
        self.assertEqual(apply({"a": 1}, [{"op": "add", "path": "", "value": [1]}]), [1])
        self.assertEqual(apply([1], [{"op": "replace", "path": "", "value": {"a": 1}}]), {"a": 1})
        with self.assertRaises(PatchError):
            apply({"a": 1}, [{"op": "remove", "path": ""}])
        with self.assertRaises(PatchError):
            apply({"a": 1}, [{"op": "move", "from": "", "path": "/x"}])

    def test_sequential_operations_and_no_input_mutation(self):
        document = {"a": [1]}
        operations = [
            {"op": "add", "path": "/a/-", "value": {"deep": [2]}},
            {"op": "copy", "from": "/a/1", "path": "/b"},
            {"op": "test", "path": "/b/deep/0", "value": 2},
            {"op": "remove", "path": "/a/0"},
        ]
        snapshot = copy.deepcopy(document)
        result = apply(document, operations)
        self.assertEqual(result, {"a": [{"deep": [2]}], "b": {"deep": [2]}})
        self.assertEqual(document, snapshot)
        result["b"]["deep"].append(9)
        self.assertEqual(operations[0]["value"], {"deep": [2]})

    def test_failure_is_atomic_for_the_whole_patch(self):
        document = {"a": 1}
        with self.assertRaises(PatchError):
            apply(
                document,
                [
                    {"op": "replace", "path": "/a", "value": 2},
                    {"op": "test", "path": "/a", "value": 3},
                ],
            )
        self.assertEqual(document, {"a": 1})

    def test_malformed_operations_raise_patch_error(self):
        bad_patches = [
            "not a list",
            [42],
            [{"op": "add", "path": "/a"}],
            [{"op": "replace", "path": "/a"}],
            [{"op": "test", "path": "/a"}],
            [{"op": "move", "path": "/x"}],
            [{"op": "copy", "path": "/x"}],
            [{"op": "nope", "path": "/a"}],
            [{"path": "/a", "value": 1}],
        ]
        for patch in bad_patches:
            with self.subTest(patch=patch):
                with self.assertRaises(PatchError):
                    apply({"a": 1}, patch)
        self.assertEqual(apply({"a": 1}, []), {"a": 1})


if __name__ == "__main__":
    unittest.main()
