import unittest

from jsonpatch import PatchError, apply


class ObjectOperationTests(unittest.TestCase):
    def test_add_and_replace_members(self):
        document = {"user": {"name": "Ada", "active": True}}
        result = apply(
            document,
            [
                {"op": "add", "path": "/user/role", "value": "admin"},
                {"op": "replace", "path": "/user/name", "value": "Grace"},
            ],
        )
        self.assertEqual(
            result, {"user": {"name": "Grace", "active": True, "role": "admin"}}
        )
        self.assertEqual(document, {"user": {"name": "Ada", "active": True}})

    def test_remove_member(self):
        document = {"a": 1, "b": 2}
        result = apply(document, [{"op": "remove", "path": "/b"}])
        self.assertEqual(result, {"a": 1})
        self.assertEqual(document, {"a": 1, "b": 2})

    def test_pointer_escapes_basic(self):
        document = {"a/b": 1, "c~d": 2}
        result = apply(
            document,
            [
                {"op": "replace", "path": "/a~1b", "value": 10},
                {"op": "replace", "path": "/c~0d", "value": 20},
            ],
        )
        self.assertEqual(result, {"a/b": 10, "c~d": 20})

    def test_root_replace(self):
        self.assertEqual(
            apply({"a": 1}, [{"op": "replace", "path": "", "value": [1, 2]}]),
            [1, 2],
        )

    def test_missing_targets_raise(self):
        with self.assertRaises(PatchError):
            apply({}, [{"op": "replace", "path": "/missing", "value": 1}])
        with self.assertRaises(PatchError):
            apply({}, [{"op": "remove", "path": "/missing"}])
        with self.assertRaises(PatchError):
            apply({}, [{"op": "add", "path": "no-slash", "value": 1}])


if __name__ == "__main__":
    unittest.main()
