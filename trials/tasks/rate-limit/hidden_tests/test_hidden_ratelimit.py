import math
import unittest

from ratelimit import TokenBucketLimiter


class FractionalRefillTests(unittest.TestCase):
    def test_fractional_tokens_are_preserved(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1.5, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 1, now=0))
        self.assertAlmostEqual(limiter.remaining("k", now=0.2), 1.3)
        self.assertTrue(limiter.allow("k", 1.2, now=0.2))
        self.assertAlmostEqual(limiter.remaining("k", now=0.2), 0.1)
        self.assertTrue(limiter.allow("k", 0.25, now=0.3))

    def test_refill_is_capped_at_capacity(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=3, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 2, now=0))
        self.assertEqual(limiter.remaining("k", now=100), 2.0)
        self.assertFalse(limiter.allow("k", 2.01, now=100))
        self.assertTrue(limiter.allow("k", 2, now=100))


class RetryAfterTests(unittest.TestCase):
    def test_retry_after_reports_wait_without_consuming(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=2, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 2, now=0))
        self.assertAlmostEqual(limiter.retry_after("k", 1, now=0), 0.5)
        self.assertAlmostEqual(limiter.remaining("k", now=0), 0.0)
        self.assertAlmostEqual(limiter.retry_after("k", 2, now=0), 1.0)
        self.assertAlmostEqual(limiter.remaining("k", now=0), 0.0)
        self.assertEqual(limiter.retry_after("k", 0.5, now=0.25), 0.0)
        self.assertAlmostEqual(limiter.remaining("k", now=0.25), 0.5)

    def test_retry_after_cost_above_capacity_is_infinite(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertEqual(limiter.retry_after("k", 3, now=0), float("inf"))

    def test_retry_after_does_not_create_state_for_oversized_cost(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertEqual(limiter.retry_after("k", 5, now=10), float("inf"))
        self.assertEqual(limiter.remaining("k", now=0), 2.0)

    def test_retry_after_oversized_cost_does_not_refill_existing_bucket(self):
        limiter = TokenBucketLimiter(capacity=5, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 5, now=0))
        self.assertEqual(limiter.retry_after("k", 6, now=10), float("inf"))
        self.assertEqual(limiter.remaining("k", now=3), 3.0)


class OversizedCostTests(unittest.TestCase):
    def test_allow_cost_above_capacity_returns_false_without_state_change(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertFalse(limiter.allow("k", 3, now=10))
        self.assertEqual(limiter.remaining("k", now=0), 2.0)

    def test_allow_cost_above_capacity_does_not_refill_existing_bucket(self):
        limiter = TokenBucketLimiter(capacity=5, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 5, now=0))
        self.assertFalse(limiter.allow("k", 6, now=10))
        self.assertEqual(limiter.remaining("k", now=3), 3.0)
        self.assertEqual(limiter.remaining("k", now=4), 4.0)


class TimeDirectionTests(unittest.TestCase):
    def test_backwards_time_does_not_refill_or_rewind(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 1, now=10))
        self.assertEqual(limiter.remaining("k", now=5), 1.0)
        self.assertEqual(limiter.retry_after("k", 2, now=5), 1.0)
        self.assertEqual(limiter.remaining("k", now=11), 2.0)

    def test_equal_time_is_idempotent_for_refill(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 1, now=4))
        self.assertEqual(limiter.remaining("k", now=4), 1.0)
        self.assertEqual(limiter.remaining("k", now=4), 1.0)
        self.assertTrue(limiter.allow("k", 0.3, now=4.1))
        self.assertAlmostEqual(limiter.remaining("k", now=4.1), 0.8)

    def test_boundary_cost_equal_to_tokens_is_allowed(self):
        limiter = TokenBucketLimiter(capacity=1.5, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("k", 1.5, now=0))
        self.assertEqual(limiter.remaining("k", now=0), 0.0)


class ClockAndValidationTests(unittest.TestCase):
    def test_injected_clock_is_used_when_now_is_omitted(self):
        ticks = [100.0]
        limiter = TokenBucketLimiter(capacity=1, refill_per_second=2, clock=lambda: ticks[0])
        self.assertTrue(limiter.allow("k"))
        self.assertFalse(limiter.allow("k"))
        ticks[0] = 100.5
        self.assertTrue(limiter.allow("k"))

    def test_keys_keep_independent_timestamps(self):
        limiter = TokenBucketLimiter(capacity=1, refill_per_second=1, clock=lambda: 0)
        self.assertTrue(limiter.allow("a", 1, now=0))
        self.assertTrue(limiter.allow("b", 1, now=10))
        self.assertEqual(limiter.remaining("a", now=10), 1.0)
        self.assertEqual(limiter.remaining("b", now=10), 0.0)
        self.assertEqual(limiter.remaining("b", now=11), 1.0)

    def test_constructor_rejects_invalid_values(self):
        for capacity, rate in (
            (0, 1),
            (-1, 1),
            (True, 1),
            ("2", 1),
            (1, 0),
            (1, -1),
            (1, False),
            (1, None),
            (float("nan"), 1),
            (1, float("inf")),
        ):
            with self.subTest(capacity=capacity, rate=rate):
                with self.assertRaises(ValueError):
                    TokenBucketLimiter(capacity=capacity, refill_per_second=rate)
        with self.assertRaises(ValueError):
            TokenBucketLimiter(capacity=1, refill_per_second=1, clock=42)

    def test_cost_and_now_validation(self):
        limiter = TokenBucketLimiter(capacity=2, refill_per_second=1, clock=lambda: 0)
        for bad_cost in (0, -1, True, "1", float("nan"), float("inf")):
            with self.subTest(cost=bad_cost):
                with self.assertRaises(ValueError):
                    limiter.allow("k", bad_cost, now=0)
                with self.assertRaises(ValueError):
                    limiter.retry_after("k", bad_cost, now=0)
        for bad_now in (True, "0", float("nan"), float("inf")):
            with self.subTest(now=bad_now):
                with self.assertRaises(ValueError):
                    limiter.allow("k", 1, now=bad_now)
                with self.assertRaises(ValueError):
                    limiter.remaining("k", now=bad_now)
        self.assertTrue(math.isfinite(limiter.remaining("k", now=0)))


if __name__ == "__main__":
    unittest.main()
