import datetime
import unittest

from cron_expr import CronError, CronExpression


class BasicCronTests(unittest.TestCase):
    def test_wildcard_matches_any_time(self):
        cron = CronExpression("* * * * *")
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 5, 9, 30)))
        self.assertTrue(cron.matches(datetime.datetime(2026, 12, 31, 23, 59)))

    def test_exact_minute_and_hour(self):
        cron = CronExpression.parse("30 9 * * *")
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 5, 9, 30)))
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 5, 9, 31)))
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 5, 10, 30)))

    def test_requires_five_fields(self):
        for text in ("* * * *", "* * * * * *", "", "   "):
            with self.subTest(text=text):
                with self.assertRaises(CronError):
                    CronExpression(text)
        with self.assertRaises(CronError):
            CronExpression(123)


if __name__ == "__main__":
    unittest.main()
