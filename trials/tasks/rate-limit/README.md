# candidate task: rate-limit

Small stdlib-Python package `ratelimit` implementing a per-key token-bucket limiter.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `65927fde352f067010bfad4b285cc600521e9c1d`; tree sha256
  `14757a2473e6ca9bc2adeb029fa7c592cef33de66526727c5dc9f5f5bd32c3e3`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_limiter.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_ratelimit.py` (never mounted in the
  agent sandbox; run by the host grader against a staged copy of `ratelimit/`)
- Reference solution (grader self-tests only, never mounted):
  `reference/ratelimit/limiter.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id rate-limit
```
