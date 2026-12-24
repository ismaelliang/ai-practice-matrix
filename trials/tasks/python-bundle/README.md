# candidate task: python-bundle

Combined multi-module Python task covering the six small stdlib packages `ratelimit`,
`jsonpatch`, `slots`, `ignore_rules`, `cron_expr` and `diffkit` in one seed repository.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `466f32bc2675c9fa50bf847629d7a74d8be55c31`; tree sha256
  `f1ffa9c28f0b7a73db45b94244256906fbf5e17fbbf3273887a8ba41bcc1dc44`)
- Protected files: `protected.sha256` (`tests/__init__.py` and the six seed test files)
- Hidden acceptance tests: `hidden_tests/test_hidden_*.py` (never mounted in the agent
  sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/{ratelimit,jsonpatch,slots,ignore_rules,cron_expr,diffkit}/`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id python-bundle
```
