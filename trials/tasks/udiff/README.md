# candidate task: udiff

Small stdlib-Python package `diffkit` implementing deterministic LCS unified diffs with
exact hunk grouping, header range formatting and no-newline markers.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `b3d5d940c75f503480ee8d6c4b69eacf206c9020`; tree sha256
  `931acbabb727b7e85f560bf81552e8c21288f7481ee6cb0712049ed5503874e2`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_unified.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_udiff.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/diffkit/unified.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id udiff
```
