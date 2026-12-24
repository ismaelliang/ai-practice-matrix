import datetime
import unittest

from cron_expr import CronError, CronExpression


class ParsingAndValidationTests(unittest.TestCase):
    def test_whitespace_and_parse_classmethod(self):
        cron = CronExpression.parse("  */15   9-10 * JAN,mar  MON-FRI  ")
        self.assertIsInstance(cron, CronExpression)
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 5, 9, 0)))
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 5, 9, 5)))
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 4, 9, 0)))

    def test_invalid_expressions_raise_cron_error(self):
        bad = [
            123,
            "",
            "* * * *",
            "* * * * * *",
            "60 * * * *",
            "* 24 * * *",
            "* * 0 * *",
            "* * 32 * *",
            "* * * 13 *",
            "* * * * 8",
            "FOO * * * *",
            "* * * SEPT *",
            "* * * * FUNDAY",
            "1,,2 * * * *",
            "1, * * * *",
            "5-2 * * * *",
            "5- * * * *",
            "-5 * * * *",
            "5-6-7 * * * *",
            "*/0 * * * *",
            "*/2/3 * * * *",
            "5/ * * * *",
            "/5 * * * *",
            "5/x * * * *",
            "? * * * *",
            "* * * * * extra",
        ]
        for text in bad:
            with self.subTest(expression=text):
                with self.assertRaises(CronError):
                    CronExpression(text)
        self.assertTrue(issubclass(CronError, ValueError))

    def test_matches_rejects_non_datetime(self):
        cron = CronExpression("* * * * *")
        for value in (
            datetime.date(2026, 1, 5),
            "2026-01-05 09:00",
            None,
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    cron.matches(value)
        with self.assertRaises(ValueError):
            cron.next_after(datetime.date(2026, 1, 5))


class FieldSyntaxTests(unittest.TestCase):
    def test_lists_ranges_and_steps(self):
        self.assertTrue(
            CronExpression("0,30 9-10 * * *").matches(datetime.datetime(2026, 1, 5, 10, 30))
        )
        self.assertFalse(
            CronExpression("0,30 9-10 * * *").matches(datetime.datetime(2026, 1, 5, 11, 0))
        )
        every_twenty = CronExpression("*/20 * * * *")
        for minute in (0, 20, 40):
            self.assertTrue(every_twenty.matches(datetime.datetime(2026, 1, 5, 9, minute)))
        self.assertFalse(every_twenty.matches(datetime.datetime(2026, 1, 5, 9, 10)))
        offset_step = CronExpression("5/15 * * * *")
        for minute in (5, 20, 35, 50):
            self.assertTrue(offset_step.matches(datetime.datetime(2026, 1, 5, 9, minute)))
        self.assertFalse(offset_step.matches(datetime.datetime(2026, 1, 5, 9, 0)))
        bounded_step = CronExpression("10-20/5 * * * *")
        for minute in (10, 15, 20):
            self.assertTrue(bounded_step.matches(datetime.datetime(2026, 1, 5, 9, minute)))
        self.assertFalse(bounded_step.matches(datetime.datetime(2026, 1, 5, 9, 25)))

    def test_month_and_weekday_names(self):
        cron = CronExpression("0 0 1 JAN,mar,Dec *")
        for month in (1, 3, 12):
            self.assertTrue(cron.matches(datetime.datetime(2026, month, 1, 0, 0)))
        self.assertFalse(cron.matches(datetime.datetime(2026, 2, 1, 0, 0)))
        weekdays = CronExpression("0 12 * * mon-fri")
        self.assertTrue(weekdays.matches(datetime.datetime(2026, 1, 5, 12, 0)))  # Monday
        self.assertTrue(weekdays.matches(datetime.datetime(2026, 1, 9, 12, 0)))  # Friday
        self.assertFalse(weekdays.matches(datetime.datetime(2026, 1, 10, 12, 0)))  # Saturday
        self.assertFalse(weekdays.matches(datetime.datetime(2026, 1, 4, 12, 0)))  # Sunday
        step_days = CronExpression("0 12 * * MON-FRI/2")
        self.assertTrue(step_days.matches(datetime.datetime(2026, 1, 5, 12, 0)))  # Mon
        self.assertTrue(step_days.matches(datetime.datetime(2026, 1, 7, 12, 0)))  # Wed
        self.assertTrue(step_days.matches(datetime.datetime(2026, 1, 9, 12, 0)))  # Fri
        self.assertFalse(step_days.matches(datetime.datetime(2026, 1, 6, 12, 0)))  # Tue

    def test_sunday_zero_seven_and_name(self):
        sunday = datetime.datetime(2026, 1, 4, 12, 0)
        monday = datetime.datetime(2026, 1, 5, 12, 0)
        saturday = datetime.datetime(2026, 1, 10, 12, 0)
        for field in ("0", "7", "SUN", "sun"):
            cron = CronExpression("0 12 * * " + field)
            self.assertTrue(cron.matches(sunday), field)
            self.assertFalse(cron.matches(monday), field)
        self.assertTrue(CronExpression("0 12 * * 1").matches(monday))
        self.assertTrue(CronExpression("0 12 * * 6").matches(saturday))
        full_week = CronExpression("0 12 * * 0-7")
        for day in (sunday, monday, saturday):
            self.assertTrue(full_week.matches(day))
        self.assertTrue(CronExpression("0 12 * * 5-7").matches(sunday))
        self.assertTrue(CronExpression("0 12 * * 5-7").matches(saturday))


class DaySemanticsTests(unittest.TestCase):
    def test_day_of_month_and_weekday_or_when_both_restricted(self):
        cron = CronExpression("0 9 13 * 5")
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 13, 9, 0)))  # 13th, Tuesday
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 16, 9, 0)))  # Friday
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 15, 9, 0)))
        only_dom = CronExpression("0 9 13 * *")
        self.assertTrue(only_dom.matches(datetime.datetime(2026, 1, 13, 9, 0)))
        self.assertFalse(only_dom.matches(datetime.datetime(2026, 1, 16, 9, 0)))
        only_dow = CronExpression("0 9 * * 5")
        self.assertTrue(only_dow.matches(datetime.datetime(2026, 1, 16, 9, 0)))
        self.assertFalse(only_dow.matches(datetime.datetime(2026, 1, 13, 9, 0)))

    def test_step_field_is_restricted_for_or_semantics(self):
        cron = CronExpression("0 9 */2 * 5")
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 1, 9, 0)))  # odd day
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 16, 9, 0)))  # Friday
        self.assertFalse(cron.matches(datetime.datetime(2026, 1, 14, 9, 0)))  # even, Wed
        self.assertTrue(cron.matches(datetime.datetime(2026, 1, 3, 9, 0)))  # odd day

    def test_leap_day_and_seconds_ignored(self):
        leap = CronExpression("0 0 29 2 *")
        self.assertTrue(leap.matches(datetime.datetime(2028, 2, 29, 0, 0)))
        self.assertFalse(leap.matches(datetime.datetime(2027, 2, 28, 0, 0)))
        self.assertTrue(
            CronExpression("30 9 * * *").matches(datetime.datetime(2026, 1, 5, 9, 30, 45, 123456))
        )


class NextAfterTests(unittest.TestCase):
    def test_next_after_minute_and_hour_rollover(self):
        every_minute = CronExpression("* * * * *")
        self.assertEqual(
            every_minute.next_after(datetime.datetime(2026, 1, 5, 9, 30)),
            datetime.datetime(2026, 1, 5, 9, 31),
        )
        self.assertEqual(
            every_minute.next_after(datetime.datetime(2026, 1, 5, 9, 30, 45)),
            datetime.datetime(2026, 1, 5, 9, 31),
        )
        self.assertEqual(
            every_minute.next_after(datetime.datetime(2026, 1, 5, 23, 59)),
            datetime.datetime(2026, 1, 6, 0, 0),
        )
        daily = CronExpression("30 9 * * *")
        self.assertEqual(
            daily.next_after(datetime.datetime(2026, 1, 5, 9, 29)),
            datetime.datetime(2026, 1, 5, 9, 30),
        )
        self.assertEqual(
            daily.next_after(datetime.datetime(2026, 1, 5, 9, 30)),
            datetime.datetime(2026, 1, 6, 9, 30),
        )

    def test_next_after_or_semantics_and_leap_day(self):
        cron = CronExpression("0 9 13 * 5")
        self.assertEqual(
            cron.next_after(datetime.datetime(2026, 1, 10, 10, 0)),
            datetime.datetime(2026, 1, 13, 9, 0),
        )
        self.assertEqual(
            cron.next_after(datetime.datetime(2026, 1, 13, 9, 0)),
            datetime.datetime(2026, 1, 16, 9, 0),
        )
        leap = CronExpression("0 0 29 2 *")
        self.assertEqual(
            leap.next_after(datetime.datetime(2026, 1, 1, 0, 0)),
            datetime.datetime(2028, 2, 29, 0, 0),
        )

    def test_next_after_impossible_and_timezone(self):
        with self.assertRaises(CronError):
            CronExpression("0 0 31 2 *").next_after(datetime.datetime(2026, 1, 1))
        tz = datetime.timezone(datetime.timedelta(hours=2))
        result = CronExpression("0 12 * * *").next_after(
            datetime.datetime(2026, 1, 5, 12, 0, tzinfo=tz)
        )
        self.assertEqual(
            result, datetime.datetime(2026, 1, 6, 12, 0, tzinfo=tz)
        )
        self.assertEqual(result.tzinfo, tz)


if __name__ == "__main__":
    unittest.main()
