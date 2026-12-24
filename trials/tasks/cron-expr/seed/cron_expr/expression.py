"""Five-field cron expression matcher (seed: '*' and single numbers only)."""


class CronError(ValueError):
    """Raised when a cron expression is malformed."""


class CronExpression:
    def __init__(self, expression):
        if not isinstance(expression, str):
            raise CronError("expression must be a string")
        self.expression = expression
        self.fields = expression.split()
        if len(self.fields) != 5:
            raise CronError("expected 5 fields, got %d" % len(self.fields))

    @classmethod
    def parse(cls, expression):
        return cls(expression)

    def matches(self, when):
        values = [
            when.minute,
            when.hour,
            when.day,
            when.month,
            (when.weekday() + 1) % 7,
        ]
        for field, value in zip(self.fields, values):
            if field == "*":
                continue
            if not field.isdigit():
                return False
            if int(field) != value:
                return False
        return True

    def next_after(self, when):
        raise NotImplementedError("next_after is not implemented yet")
