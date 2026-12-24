# candidate task: slots

Small stdlib-Python package `slots` implementing single-day busy-interval merging, free
slot calculation and booking.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `40732ed02a91eb46ca244dbf50eb7d6e2b09e80c`; tree sha256
  `bb34bba9acc77d30579d62c8aa067b9e9eb39cb7809f8dd930098a30c04f71c2`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_schedule.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_slots.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/slots/schedule.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id slots
```
