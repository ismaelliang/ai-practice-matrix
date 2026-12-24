"""Per-key token-bucket rate limiter."""

import time


class TokenBucketLimiter:
    """Token-bucket limiter with lazy per-key refill."""

    def __init__(self, capacity, refill_per_second, clock=None):
        if capacity <= 0:
            raise ValueError("capacity must be greater than zero")
        if refill_per_second <= 0:
            raise ValueError("refill_per_second must be greater than zero")
        self.capacity = float(capacity)
        self.refill_per_second = float(refill_per_second)
        self._clock = clock if clock is not None else time.monotonic
        self._buckets = {}

    def _resolve_now(self, now):
        if now is None:
            return self._clock()
        return float(now)

    def _refill(self, key, now):
        if key not in self._buckets:
            self._buckets[key] = [self.capacity, now]
            return self.capacity
        tokens, last_update = self._buckets[key]
        elapsed = now - last_update
        if elapsed > 0:
            tokens = min(self.capacity, tokens + int(elapsed * self.refill_per_second))
            self._buckets[key] = [tokens, now]
        return tokens

    def allow(self, key, cost=1, now=None):
        now = self._resolve_now(now)
        tokens = self._refill(key, now)
        if tokens >= cost:
            self._buckets[key][0] = tokens - cost
            return True
        return False

    def remaining(self, key, now=None):
        now = self._resolve_now(now)
        return self._refill(key, now)

    def retry_after(self, key, cost=1, now=None):
        raise NotImplementedError("retry_after is not implemented yet")
