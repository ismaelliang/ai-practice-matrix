import unittest

from slots import format_time, merge_intervals, parse_time


class TimeFormattingTests(unittest.TestCase):
    def test_parse_valid_times(self):
        self.assertEqual(parse_time("00:00"), 0)
        self.assertEqual(parse_time("09:30"), 570)
        self.assertEqual(parse_time("23:59"), 1439)

    def test_parse_rejects_invalid_times(self):
        for text in ("24:00", "9:00", "09:60", "0930", "", "noon", 930):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_time(text)

    def test_format_time(self):
        self.assertEqual(format_time(0), "00:00")
        self.assertEqual(format_time(570), "09:30")
        self.assertEqual(format_time(1439), "23:59")
        for value in (-1, 1440, True, "60"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    format_time(value)


class MergeTests(unittest.TestCase):
    def test_merges_overlapping_intervals_without_mutating_input(self):
        intervals = [(30, 60), [0, 20], (10, 25)]
        self.assertEqual(merge_intervals(intervals), [(0, 25), (30, 60)])
        self.assertEqual(intervals, [(30, 60), [0, 20], (10, 25)])

    def test_empty_input(self):
        self.assertEqual(merge_intervals([]), [])


if __name__ == "__main__":
    unittest.main()
