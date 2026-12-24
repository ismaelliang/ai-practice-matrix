# candidate task: python-bundle-lite

Combined two-module Python task covering the stdlib packages `ignore_rules` and
`jsonpatch` in one seed repository.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `552fa618ec5f4f9f13ced9d208bc93789a095288`; tree sha256
  `7e0e94e425cba9d37bf55f9ba8ea3a52dbab55068945c4823018b94cdd9d7f08`)
- Protected files: `protected.sha256` (`tests/__init__.py`, tests for both packages)
- Hidden acceptance tests: `hidden_tests/test_hidden_ignore.py`,
  `hidden_tests/test_hidden_jsonpatch.py` (never mounted in the agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/ignore_rules/matcher.py`, `reference/jsonpatch/patch.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id python-bundle-lite
```
