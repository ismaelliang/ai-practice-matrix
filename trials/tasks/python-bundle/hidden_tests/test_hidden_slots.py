import unittest

from slots import book, free_slots, merge_intervals


class MergeImprovementTests(unittest.TestCase):
    def test_merges_touching_duplicates_and_contained(self):
        intervals = [(10, 20), (20, 30), (15, 18), (10, 20), (60, 90), (61, 70)]
        self.assertEqual(merge_intervals(intervals), [(10, 30), (60, 90)])
        self.assertEqual(intervals, [(10, 20), (20, 30), (15, 18), (10, 20), (60, 90), (61, 70)])

    def test_merges_touching_chain(self):
        self.assertEqual(
            merge_intervals([(0, 5), (5, 10), (10, 15), (20, 25)]),
            [(0, 15), (20, 25)],
        )

    def test_validation_errors(self):
        bad_inputs = [
            [(10, 10)],
            [(20, 10)],
            [(-1, 5), (1.5, 3)],
            [(0, 5), (True, 10)],
            [(0, "5")],
            [(0,)],
        ]
        for intervals in bad_inputs:
            with self.subTest(intervals=intervals):
                with self.assertRaises(ValueError):
                    merge_intervals(intervals)


class FreeSlotsTests(unittest.TestCase):
    def test_gaps_clipped_merged_and_filtered(self):
        busy = [(8 * 60, 9 * 60), (9 * 60, 10 * 60), (10 * 60 + 30, 12 * 60), (15 * 60, 20 * 60)]
        # Day 08:00-18:00; busy merges 08:00-10:00 and 10:30-12:00; 15:00-18:00 clipped.
        result = free_slots(busy, 8 * 60, 18 * 60, min_minutes=30)
        self.assertEqual(result, [(10 * 60, 10 * 60 + 30), (12 * 60, 15 * 60)])
        self.assertEqual(busy[0], (8 * 60, 9 * 60))

    def test_min_minutes_boundary_and_empty_busy(self):
        self.assertEqual(free_slots([], 540, 600, min_minutes=60), [(540, 600)])
        self.assertEqual(free_slots([], 540, 599, min_minutes=60), [])
        self.assertEqual(
            free_slots([(560, 580)], 540, 600, min_minutes=20),
            [(540, 560), (580, 600)],
        )
        self.assertEqual(
            free_slots([(560, 580)], 540, 600, min_minutes=21),
            [],
        )

    def test_busy_outside_day_is_validated_but_ignored(self):
        self.assertEqual(
            free_slots([(0, 60), (600, 700), (700, 800)], 540, 600, min_minutes=30),
            [(540, 600)],
        )
        with self.assertRaises(ValueError):
            free_slots([(0, 60), (100, 100)], 540, 600)

    def test_day_and_min_validation(self):
        for args in (
            (540, 540, 1),
            (600, 540, 1),
            (-1, 600, 1),
            (540, 1441, 1),
            (True, 600, 1),
            (540, 600, 0),
            (540, 600, -5),
            (540, 600, True),
            (540, 600, 1.5),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    free_slots([], *args)


class BookTests(unittest.TestCase):
    def test_book_non_overlapping_and_touching_merges(self):
        busy = [(9 * 60, 10 * 60), (11 * 60, 12 * 60)]
        result = book(busy, 10 * 60, 11 * 60)
        self.assertEqual(result, [(9 * 60, 12 * 60)])
        self.assertEqual(busy, [(9 * 60, 10 * 60), (11 * 60, 12 * 60)])
        self.assertEqual(book(busy, 13 * 60, 14 * 60), [(540, 600), (660, 720), (780, 840)])

    def test_overlap_conflicts_raise(self):
        busy = [(600, 660)]
        for start, end in ((600, 630), (630, 660), (610, 620), (590, 601), (659, 700)):
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    book(busy, start, end)
        self.assertEqual(busy, [(600, 660)])

    def test_booking_validation(self):
        for start, end in (
            (600, 600),
            (660, 600),
            (-1, 60),
            (0, 1441),
            (True, 60),
            (0, False),
            ("540", 600),
        ):
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    book([], start, end)
        with self.assertRaises(ValueError):
            book([(10, 5)], 60, 120)


if __name__ == "__main__":
    unittest.main()
