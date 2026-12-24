"""Five-field cron expression matcher."""

import datetime

MONTH_NAMES = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
}
DOW_NAMES = {
    "SUN": 0,
    "MON": 1,
    "TUE": 2,
    "WED": 3,
    "THU": 4,
    "FRI": 5,
    "SAT": 6,
}
FIELDS = (
    ("minute", 0, 59, None),
    ("hour", 0, 23, None),
    ("day-of-month", 1, 31, None),
    ("month", 1, 12, MONTH_NAMES),
    ("day-of-week", 0, 7, DOW_NAMES),
)


class CronError(ValueError):
    """Raised when a cron expression is malformed or unsatisfiable."""


def _is_digits(text):
    return bool(text) and all("0" <= char <= "9" for char in text)


def _resolve_atom(atom, lo, hi, names):
    if _is_digits(atom):
        value = int(atom)
    elif names is not None and atom.upper() in names:
        value = names[atom.upper()]
    else:
        raise CronError("invalid field value: %r" % (atom,))
    if value < lo or value > hi:
        raise CronError("field value out of range: %r" % (atom,))
    return value


def _parse_item(item, lo, hi, names):
    if not item:
        raise CronError("empty list item")
    if item.count("/") > 1 or item.startswith("/") or item.endswith("/"):
        raise CronError("malformed step: %r" % (item,))
    step = None
    base = item
    if "/" in item:
        base, step_text = item.split("/", 1)
        if not _is_digits(step_text):
            raise CronError("invalid step: %r" % (step_text,))
        step = int(step_text)
        if step <= 0:
            raise CronError("step must be positive")
    if not base:
        raise CronError("empty step base")
    if base == "*":
        if step is None:
            return set(range(lo, hi + 1))
        return set(range(lo, hi + 1, step))
    if "-" in base:
        if base.count("-") != 1:
            raise CronError("malformed range: %r" % (base,))
        left, right = base.split("-", 1)
        if not left or not right:
            raise CronError("malformed range: %r" % (base,))
        start = _resolve_atom(left, lo, hi, names)
        end = _resolve_atom(right, lo, hi, names)
        if start > end:
            raise CronError("range start is after range end: %r" % (base,))
        if step is None:
            return set(range(start, end + 1))
        return set(range(start, end + 1, step))
    value = _resolve_atom(base, lo, hi, names)
    if step is None:
        return {value}
    return set(range(value, hi + 1, step))


def _parse_field(text, name, lo, hi, names):
    if not text:
        raise CronError("%s field is empty" % name)
    values = set()
    for item in text.split(","):
        if not item:
            raise CronError("%s field has an empty list item" % name)
        values.update(_parse_item(item, lo, hi, names))
    if name == "day-of-week" and 7 in values:
        values.discard(7)
        values.add(0)
    return tuple(sorted(values))


class CronExpression:
    def __init__(self, expression):
        if not isinstance(expression, str):
            raise CronError("expression must be a string")
        fields = expression.split()
        if len(fields) != 5:
            raise CronError("expected 5 fields, got %d" % len(fields))
        self.expression = expression
        self.raw_fields = tuple(fields)
        parsed = []
        for raw, (name, lo, hi, names) in zip(fields, FIELDS):
            parsed.append(_parse_field(raw, name, lo, hi, names))
        self.minute_values = parsed[0]
        self.hour_values = parsed[1]
        self.dom_values = parsed[2]
        self.month_values = parsed[3]
        self.dow_values = parsed[4]
        self.dom_restricted = fields[2] != "*"
        self.dow_restricted = fields[4] != "*"

    @classmethod
    def parse(cls, expression):
        return cls(expression)

    def _day_matches(self, day):
        dom_match = day.day in self.dom_values
        dow_code = (day.weekday() + 1) % 7
        dow_match = dow_code in self.dow_values
        if self.dom_restricted and self.dow_restricted:
            return dom_match or dow_match
        return dom_match and dow_match

    def matches(self, when):
        if not isinstance(when, datetime.datetime):
            raise ValueError("when must be a datetime.datetime")
        if when.minute not in self.minute_values:
            return False
        if when.hour not in self.hour_values:
            return False
        if when.month not in self.month_values:
            return False
        return self._day_matches(when)

    def next_after(self, when):
        if not isinstance(when, datetime.datetime):
            raise ValueError("when must be a datetime.datetime")
        start = when.replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)
        start_date = start.date()
        tzinfo = when.tzinfo
        times = [
            (hour, minute)
            for hour in self.hour_values
            for minute in self.minute_values
        ]
        for offset in range(1831):
            day = start_date + datetime.timedelta(days=offset)
            if day.month not in self.month_values:
                continue
            if not self._day_matches(day):
                continue
            for hour, minute in times:
                candidate = datetime.datetime(
                    day.year, day.month, day.day, hour, minute, tzinfo=tzinfo
                )
                if candidate >= start:
                    return candidate
        raise CronError("no matching datetime within 5 years")
