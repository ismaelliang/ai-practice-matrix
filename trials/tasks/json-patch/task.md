# JSON Patch subset

The `jsonpatch` package applies JSON Patch operations to a JSON-compatible Python
document (dicts, lists, strings, numbers, booleans, `None`). The seed implementation only
handles `add`/`replace`/`remove` on dictionaries, and pointer unescaping has an ordering
bug. Extend it to the behaviour below in `jsonpatch/patch.py`. Do not modify files under
`tests/`.

## Public API

```python
class PatchError(ValueError): ...
def apply(document, operations) -> new_document
```

`apply` must never mutate `document` or `operations` (neither on success nor on error).
Operations are applied in order to a working copy; if any operation fails, raise
`PatchError`, leaving the caller's document untouched.

## JSON Pointer

- A path is a string. `""` refers to the whole document. Any non-empty path must start
  with `/`, otherwise raise `PatchError`.
- Split the path on `/` after the first character. In each token, `~1` decodes to `/`
  and `~0` decodes to `~`, decoded left to right in a single pass (`~01` decodes to
  `~1`, not `/`). Any `~` not followed by `0` or `1`, or a non-string path, raises
  `PatchError`.
- Array tokens are `"0"` or a non-negative integer without leading zeroes (digits only),
  except that `"-"` is accepted for `add` to append. Any other array token, negative
  index, or out-of-range index raises `PatchError`. Missing object members or traversing
  through a scalar raise `PatchError`.

## Operations

Every operation is a dict with a string `op` and a string `path`; unknown operations or
malformed operations raise `PatchError`.

- `add`: requires a `value` key (value may be `None`). `path == ""` replaces the whole
  document. On an object, creates or replaces the member (parent must exist). On an
  array, inserts before the index `0..len`; `"-"` appends. The inserted value is a deep
  copy.
- `remove`: requires the target to exist. Removing the root (`path == ""`) raises
  `PatchError`. On an array, removes and shifts elements left.
- `replace`: target must exist (`""` replaces the whole document). This is equivalent to
  remove + add at the same location, except the value is deep-copied.
- `move`: requires a string `from` whose target exists. Cannot move a location into one
  of its own descendants (proper path prefix), otherwise raise `PatchError`. Implemented
  as remove-from then add-to on the resulting document (so moving within an array shifts
  indices); moving a path to itself is a no-op. Moving the root is not supported and
  raises `PatchError`.
- `copy`: requires a string `from` whose target exists; adds a deep copy of that value at
  `path`.
- `test`: requires a `value` key; compares the value at `path` with it using JSON
  equality, raising `PatchError` on mismatch. JSON equality: booleans are equal only to
  booleans; numbers (int/float, not bool) compare numerically (`1 == 1.0`); strings,
  `None`, lists and dicts compare structurally with the same rules. So `{"op": "test",
  "path": "/n", "value": true}` fails when `/n` is `1`.

Existing tests run with `make check`.
