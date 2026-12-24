import unittest

from ratelimit import TokenBucketLimiter


class BasicBehaviourTests(unittest.TestCase):
    def test_consumes_full_capacity(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("a"))
        self.assertTrue(limiter.allow("a"))
        self.assertFalse(limiter.allow("a"))

    def test_integer_refill_after_wait(self):
        now = [0]
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: now[0])
        self.assertTrue(limiter.allow("a"))
        self.assertTrue(limiter.allow("a"))
        now[0] = 2
        self.assertTrue(limiter.allow("a"))
        self.assertTrue(limiter.allow("a"))
        self.assertFalse(limiter.allow("a"))

    def test_keys_are_independent(self):
        limiter = TokenBucketLimiter(capacity=1, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("a"))
        self.assertFalse(limiter.allow("a"))
        self.assertTrue(limiter.allow("b"))

    def test_remaining_starts_full_and_does_not_consume(self):
        limiter = TokenBucketLimiter(capacity=3, refill_per_second=1, clock=lambda: 0)
        self.assertEqual(limiter.remaining("a"), 3.0)
        self.assertEqual(limiter.remaining("a"), 3.0)
        self.assertTrue(limiter.allow("a"))
        self.assertEqual(limiter.remaining("a"), 2.0)

    def test_rejects_non_positive_configuration(self):
        with self.assertRaises(ValueError):
            TokenBucketLimiter(capacity=0, refill_per_second=1)
        with self.assertRaises(ValueError):
            TokenBucketLimiter(capacity=1, refill_per_second=0)
        with self.assertRaises(ValueError):
            TokenBucketLimiter(capacity=-1, refill_per_second=1)
        with self.assertRaises(ValueError):
            TokenBucketLimiter(capacity=1, refill_per_second=-2)


if __name__ == "__main__":
    unittest.main()
