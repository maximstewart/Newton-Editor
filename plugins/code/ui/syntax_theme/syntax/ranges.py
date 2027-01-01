# Python imports

# Lib imports

# Application imports
from ..dto import Edit



class Ranges:
    """ Parts of a text, each with a start and end. They're sorted and don't touch. """

    def __init__(self):
        super(Ranges, self).__init__()

        self._ranges: list[tuple[int, int]] = []


    def __bool__(self) -> bool:
        return bool(self._ranges)

    def get_first(self) -> tuple[int, int]:
        return self._ranges[0]

    def clear(self):
        self._ranges = []

    def add(self, start: int, end: int):
        if start >= end: return

        apart = []
        for _start, _end in self._ranges:
            if _end < start or _start > end:
                apart.append( (_start, _end) )
                continue

            start = min(start, _start)
            end   = max(end, _end)

        self._ranges = sorted([ *apart, (start, end) ])

    def take(self, start: int, end: int) -> list[tuple[int, int]]:
        """ Removes what's in there and returns it. """
        taken = []
        left  = []
        for _start, _end in self._ranges:
            if _end <= start or _start >= end:
                left.append( (_start, _end) )
                continue

            taken.append( (max(start, _start), min(end, _end)) )
            if _start < start: left.append( (_start, start) )
            if _end > end:     left.append( (end, _end) )

        self._ranges = left
        return taken

    def apply(self, edit: Edit):
        """ Moves them along with the text. What's been replaced is added by others. """
        moved        = edit.new_end - edit.old_end
        ranges       = self._ranges
        self._ranges = []
        for start, end in ranges:
            self.add( start, min(end, edit.start) )
            self.add( max(start, edit.old_end) + moved, end + moved )
