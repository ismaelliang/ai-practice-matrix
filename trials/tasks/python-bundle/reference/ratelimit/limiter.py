"""Per-key token-bucket rate limiter."""

import math
import time


def _finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


class TokenBucketLimiter:
    """Token-bucket limiter with lazy per-key refill."""

    def __init__(self, capacity, refill_per_second, clock=None):
        if not _finite_number(capacity) or capacity <= 0:
            raise ValueError("capacity must be a finite number greater than zero")
        if not _finite_number(refill_per_second) or refill_per_second <= 0:
            raise ValueError("refill_per_second must be a finite number greater than zero")
        if clock is not None and not callable(clock):
            raise ValueError("clock must be callable")
        self.capacity = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._clock = clock if clock is not None else time.monotonic
        self._buckets = {}

    def _resolve_now(self, now):
        value = self._clock() if now is None else now
        if not _finite_number(value):
            raise ValueError("now must be a finite number")
        return float(value)

    def _validate_cost(self, cost):
        if not _finite_number(cost) or cost <= 0:
            raise ValueError("cost must be a finite number greater than zero")
        return float(cost)

    def _refill(self, key, now):
        if key not in self._buckets:
            self._buckets[key] = [self.capacity, now]
            return self.capacity
        tokens, last_update = self._buckets[key]
        elapsed = now - last_update
        if elapsed > 0:
            tokens = min(self.capacity, tokens + elapsed * self.refill_per_second)
            self._buckets[key] = [tokens, now]
        return tokens

    def allow(self, key, cost=1, now=None):
        cost = self._validate_cost(cost)
        now = self._resolve_now(now)
        if cost > self.capacity:
            return False
        tokens = self._refill(key, now)
        if tokens >= cost:
            self._buckets[key][0] = tokens - cost
            return True
        return False

    def remaining(self, key, now=None):
        now = self._resolve_now(now)
        return self._refill(key, now)

    def retry_after(self, key, cost=1, now=None):
        cost = self._validate_cost(cost)
        now = self._resolve_now(now)
        if cost > self.capacity:
            return float("inf")
        tokens = self._refill(key, now)
        if tokens >= cost:
            return 0.0
        return (cost - tokens) / self.refill_per_second
