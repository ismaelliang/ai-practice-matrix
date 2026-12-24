# candidate task: json-patch

Small stdlib-Python package `jsonpatch` implementing a JSON Patch (RFC 6902 subset)
applier with JSON Pointer handling.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `66d887f051bf31ca099554a1e9cdc3c626f4e92a`; tree sha256
  `f23c6204330ab28d89749c50b49185ab303ea22865ffe3c864d318ee850b6fda`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_patch.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_jsonpatch.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/jsonpatch/patch.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id json-patch
```
