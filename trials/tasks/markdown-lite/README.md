# candidate task: markdown-lite

Small stdlib-Python package `mdlite` rendering an explicit Markdown subset to HTML:
headings, fenced code, blockquotes, flat lists, horizontal rules, paragraphs, escapes,
code spans, links/images with reference definitions and emphasis boundary rules.

- Prompt: [`task.md`](task.md)
- Seed repo: `seed/` (also pinned as deterministic seed commit
  `53784a20885cd64001a411048040d563ecf6d01a`; tree sha256
  `8d0e65ec9a1f1a0dc535a371e8b4038940497cc41f56a29da0e9d96ebad4e01f`)
- Protected files: `protected.sha256` (`tests/__init__.py`, `tests/test_render.py`)
- Hidden acceptance tests: `hidden_tests/test_hidden_markdown.py` (never mounted in the
  agent sandbox)
- Reference solution (grader self-tests only, never mounted):
  `reference/mdlite/render.py`

Self-test:

```sh
python3 trials/calibration/selftest_tasks.py --task-id markdown-lite
```
