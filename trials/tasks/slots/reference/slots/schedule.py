"""Small interval scheduling helpers for a single day."""

import re

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def parse_time(text):
    """Parse a strict zero-padded HH:MM string into minutes since midnight."""
    if not isinstance(text, str):
        raise ValueError("time must be a string")
    match = _TIME_RE.match(text)
    if match is None:
        raise ValueError("invalid time: %r" % (text,))
    return int(match.group(1)) * 60 + int(match.group(2))


def format_time(minutes):
    """Format minutes since midnight as zero-padded HH:MM."""
    if isinstance(minutes, bool) or not isinstance(minutes, int):
        raise ValueError("minutes must be an integer")
    if minutes < 0 or minutes > 1439:
        raise ValueError("minutes out of range: %r" % (minutes,))
    return "%02d:%02d" % divmod(minutes, 60)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_intervals(intervals):
    if isinstance(intervals, (str, bytes)):
        raise ValueError("intervals must be a sequence of pairs")
    try:
        items = list(intervals)
    except TypeError:
        raise ValueError("intervals must be a sequence of pairs")
    parsed = []
    for item in items:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("interval must be a (start, end) pair")
        start, end = item
        if not _is_int(start) or not _is_int(end):
            raise ValueError("interval bounds must be integers")
        if start >= end:
            raise ValueError("interval start must be less than end")
        parsed.append((start, end))
    return parsed


def merge_intervals(intervals):
    """Merge overlapping and touching busy intervals."""
    items = sorted(_parse_intervals(intervals))
    merged = []
    for start, end in items:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def free_slots(busy, day_start, day_end, min_minutes=1):
    """Return free gaps inside [day_start, day_end)."""
    if not _is_int(day_start) or not _is_int(day_end):
        raise ValueError("day bounds must be integers")
    if day_start < 0 or day_end > 1440 or day_start >= day_end:
        raise ValueError("invalid day bounds")
    if not _is_int(min_minutes) or min_minutes <= 0:
        raise ValueError("min_minutes must be a positive integer")
    busy_items = _parse_intervals(busy)
    clipped = []
    for start, end in busy_items:
        clipped_start = max(start, day_start)
        clipped_end = min(end, day_end)
        if clipped_start < clipped_end:
            clipped.append((clipped_start, clipped_end))
    merged = merge_intervals(clipped)
    gaps = []
    cursor = day_start
    for start, end in merged:
        if start > cursor and start - cursor >= min_minutes:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if day_end > cursor and day_end - cursor >= min_minutes:
        gaps.append((cursor, day_end))
    return gaps


def book(busy, start, end):
    """Book [start, end) and return the merged busy intervals."""
    if not _is_int(start) or not _is_int(end):
        raise ValueError("booking bounds must be integers")
    if start < 0 or end > 1440 or start >= end:
        raise ValueError("invalid booking bounds")
    busy_items = _parse_intervals(busy)
    for busy_start, busy_end in busy_items:
        if max(start, busy_start) < min(end, busy_end):
            raise ValueError("booking conflicts with an existing interval")
    return merge_intervals(busy_items + [(start, end)])
