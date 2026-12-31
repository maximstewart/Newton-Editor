# Python imports
import re

# Lib imports

# Application imports



ADDRESS: str = r"(?:\d+|\.|\$|'<|'>)(?:[+-]\d+)?"
COMMAND      = re.compile(
    rf"[\s:]*(?:(?P<all>%)|(?P<first>{ADDRESS})(?:\s*,\s*(?P<last>{ADDRESS}))?)?\s*"
    r"(?P<name>[A-Za-z]*)(?P<args>.*)",
    re.DOTALL
)



class CommandLineException(Exception):
    ...



class CommandLine:
    """ Takes apart what was typed: the lines, the command's name, and the rest. """

    def __init__(self, text: str):
        super(CommandLine, self).__init__()

        match                    = COMMAND.fullmatch(text)
        self.name: str           = match["name"]
        self.args: str           = match["args"].strip()

        self._is_all: bool       = bool(match["all"])
        self._first: str         = match["first"]
        self._last: str          = match["last"] or match["first"]

        if not self.name and self.args:
            raise CommandLineException(f"Not a command: {text.strip()}")


    def get_lines(self, buffer) -> tuple[int, int]:
        """ Returns the first and last line, starting at 0, or None if none were given. """
        if self._is_all: return 0, buffer.get_line_count() - 1
        if not self._first: return None

        first = self._get_line(self._first, buffer)
        last  = self._get_line(self._last, buffer)

        if first > last: raise CommandLineException("The last line is before the first")
        if first < 0 or last >= buffer.get_line_count():
            raise CommandLineException("There aren't that many lines")

        return first, last

    def _get_line(self, address: str, buffer) -> int:
        place, offset = re.fullmatch(r"(.+?)([+-]\d+)?", address).groups()
        offset        = int(offset or 0)

        if place.isdecimal(): return max(int(place) - 1, 0) + offset
        if place == "$":      return buffer.get_line_count() - 1 + offset
        if place == ".":
            return buffer.get_iter_at_mark( buffer.get_insert() ).get_line() + offset

        lines = get_selected_lines(buffer)
        if not lines: raise CommandLineException("Nothing is selected")

        return lines[ place == "'>" ] + offset



def get_selected_lines(buffer) -> tuple[int, int]:
    """ Returns None if nothing is selected. """
    if not buffer.get_has_selection(): return None

    start, end = buffer.get_selection_bounds()
    # Note: Nothing of that line is selected.
    is_past    = end.starts_line() and end.get_line() > start.get_line()

    return start.get_line(), end.get_line() - is_past
