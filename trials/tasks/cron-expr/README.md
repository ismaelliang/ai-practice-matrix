# candidate task: cron-expr

Small stdlib-Python package `cron_expr` implementing a five-field cron expression
parser/matcher: lists, ranges, steps, month/day names, Sunday 0/7, day-field OR
semantics and `next_after`.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `fb26f303d4158b4bc807aabe3df8b34434a45468`; tree sha256
  `b49620cdfbee7d77ca761235fd27044244cbf878625a1ad4c3f5b147616d03a8`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_expression.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_cron.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/cron_expr/expression.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id cron-expr
```
