# Token-bucket rate limiter

The `ratelimit` package in this repository implements a small per-key token-bucket
limiter. Basic integer refill and single-key consumption are already implemented and
covered by `tests/test_limiter.py`. `retry_after` is not implemented, fractional refill
is currently truncated, and several validation and edge-case rules are missing.

Implement the full behaviour in `ratelimit/limiter.py`. Do not modify any file under
`tests/`. Run `make check` (or `python3 tests/run_tests.py` / `python3 -m unittest
discover -s tests -t . -v`) to run the existing tests.

## Public API

```python
class TokenBucketLimiter:
    def __init__(self, capacity, refill_per_second, clock=None): ...
    def allow(self, key, cost=1, now=None) -> bool: ...
    def remaining(self, key, now=None) -> float: ...
    def retry_after(self, key, cost=1, now=None) -> float: ...
```

## Rules

- `capacity` and `refill_per_second` must be finite numbers greater than 0. Reject
  booleans, non-numbers, NaN, infinity and values <= 0 with `ValueError`.
- `clock` defaults to `time.monotonic` and must be callable when provided, otherwise
  raise `ValueError`.
- Each `key` has independent bucket state. A key that is seen for the first time at
  time `now` starts with `capacity` tokens and `last_update = now`.
- `now`, when provided, must be a finite number (booleans rejected); otherwise raise
  `ValueError`. When `now` is `None`, use `clock()`. The value returned by `clock()`
  is used as-is.
- `cost` must be a finite number greater than 0; booleans, non-numbers, NaN, infinity
  and values <= 0 raise `ValueError`. This applies to both `allow` and `retry_after`.
- Refill rule: let `elapsed = now - last_update`.
  - If `elapsed > 0`: `tokens = min(capacity, tokens + elapsed * refill_per_second)`
    and `last_update = now`. Fractional tokens are preserved (do not truncate or
    round).
  - If `elapsed <= 0`: add no tokens and do not move `last_update` backwards; a later
    call with a time after the original `last_update` refills from the original
    `last_update`.
- `allow(key, cost=1, now=None)`:
  - If `cost > capacity`, return `False` without creating or changing any state for
    the key (no refill, no timestamp change, no token consumption).
  - Otherwise refill according to the rule above. If `tokens >= cost`, subtract `cost`
    and return `True`; otherwise leave the (refilled) tokens unchanged and return
    `False`.
- `remaining(key, now=None)` refills according to the rule above and returns the
  current token count without consuming any tokens.
- `retry_after(key, cost=1, now=None)`:
  - If `cost > capacity`, return `float("inf")` without creating or changing state.
  - Otherwise refill; if `tokens >= cost`, return `0.0`; else return
    `(cost - tokens) / refill_per_second` as a float (not rounded). It never consumes
    tokens.
- Times may be equal or go backwards across calls; state must remain deterministic.

## Example

```python
limiter = TokenBucketLimiter(capacity=2, refill_per_second=2)
limiter.allow("user", now=0)       # True, 1 token left
limiter.allow("user", now=0)       # True, 0 tokens left
limiter.retry_after("user", 1, now=0)  # 0.5
```
