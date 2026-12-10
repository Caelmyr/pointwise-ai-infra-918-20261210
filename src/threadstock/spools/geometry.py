from dataclasses import dataclass
import re


CODE = re.compile(r'[A-Za-z][A-Za-z0-9_.-]{0,47}\Z')
MAX_MM = 10_000_000


def reference(value, description='reference'):
    if not isinstance(value, str) or not CODE.fullmatch(value):
        raise ValueError(f'invalid {description}')
    return value


def integer(value, title, low=0, high=MAX_MM):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'{title} must be an integer between {low} and {high}')
    return value


@dataclass(frozen=True, order=True)
class Range:
    first: int
    stop: int

    @classmethod
    def read(cls, bounds, length):
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ValueError('a span needs two endpoints')
        first, stop = bounds
        integer(first, 'start', 0, length)
        integer(stop, 'end', 0, length)
        if stop <= first:
            raise ValueError('span must be nonempty and forward')
        return cls(first, stop)

    @property
    def length(self):
        return self.stop - self.first

    def covers(self, other):
        return self.first <= other.first and other.stop <= self.stop

    def overlaps(self, other):
        return max(self.first, other.first) < min(self.stop, other.stop)

    def pair(self):
        return [self.first, self.stop]


def ordered_ranges(bounds, length):
    if not isinstance(bounds, list) or len(bounds) > 10000:
        raise ValueError('range list outside workshop capacity')
    parsed = sorted(Range.read(pair, length) for pair in bounds)
    if any(part.overlaps(following) for part, following in zip(parsed, parsed[1:])):
        raise ValueError('approved ranges overlap')
    return parsed


def subtract(source, blockers):
    usable = []
    for piece in source:
        cursor = piece.first
        for block in blockers:
            if block.stop <= cursor or block.first >= piece.stop:
                continue
            if block.first > cursor:
                usable.append(Range(cursor, block.first))
            cursor = max(block.stop, cursor)
        if cursor < piece.stop:
            usable.append(Range(cursor, piece.stop))
    return usable
