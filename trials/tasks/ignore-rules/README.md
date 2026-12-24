# candidate task: ignore-rules

Small stdlib-Python package `ignore_rules` implementing a gitignore-style path matcher
with escapes, anchoring, directory-only rules, `**`, character classes, negation and
last-match-wins evaluation.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `b2d5fdc84b70c101b8e6547c873def35da0a054a`; tree sha256
  `2a8bcad1f38111d3a11b94cec6955047566c3dc1e9b9157bc64f1e7cb57311b2`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_matcher.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_ignore.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/ignore_rules/matcher.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id ignore-rules
```
