# Python imports
import re

# Lib imports

# Application imports



ADDRESS: str = r"(?:(?:\d+|\.|\$|'<|'>)(?:[+-]\d+)?|[+-]\d+)"
LINES: str   = (
    rf"(?:(?P<all>%)|(?P<first>{ADDRESS})(?:\s*,\s*(?P<last>{ADDRESS}))?)?"
)
# Note: What these search for, or put in, can end with a space.
KEEPS_END    = ("s", "P", "g", "v")
COMMAND      = re.compile(
    rf"[\s:]*{LINES}\s*"
    r"(?P<name>[A-Za-z]+|[!/?])?(?P<args>.*)",
    re.DOTALL
)



class CommandLineException(Exception):
    ...



class CommandLine:
    """ Takes apart what was typed: the lines, the command's name, and the rest. """

    def __init__(self, text: str):
        super(CommandLine, self).__init__()

        match                    = COMMAND.fullmatch(text)
        self.name: str           = match["name"] or ""
        self.args: str           = self._trim(match["args"])

        self._is_all: bool       = bool(match["all"])
        self._first: str         = match["first"]
        self._last: str          = match["last"] or match["first"]

        if not self.name and self.args:
            raise CommandLineException(f"Not a command: {text.strip()}")


    def _trim(self, args: str) -> str:
        if self.name and self.name in "/?": return args
        return args.lstrip() if self.name in KEEPS_END else args.strip()

    def get_lines(self, buffer) -> tuple[int, int]:
        """ Returns the first and last line, starting at 0, or None if none were given. """
        if self._is_all: return 0, get_last_line(buffer)
        if not self._first: return None

        first = get_line(self._first, buffer)
        last  = get_line(self._last, buffer)

        if first > last: raise CommandLineException("The last line is before the first")
        if first < 0 or last >= buffer.get_line_count():
            raise CommandLineException("There aren't that many lines")

        return first, last



def get_line(address: str, buffer) -> int:
    place, offset = re.fullmatch(r"(\d+|\.|\$|'<|'>)?([+-]\d+)?", address).groups()
    offset        = int(offset or 0)

    if not place or place == ".":
        return buffer.get_iter_at_mark( buffer.get_insert() ).get_line() + offset

    if place.isdecimal(): return max(int(place) - 1, 0) + offset
    if place == "$":      return get_last_line(buffer) + offset

    lines = get_selected_lines(buffer)
    if not lines: raise CommandLineException("Nothing is selected")

    return lines[ place == "'>" ] + offset

def get_target(address: str, buffer) -> int:
    """ The line to put others after, which is -1 for the start of the file. """
    if not re.fullmatch(ADDRESS, address):
        raise CommandLineException("The line to go after is missing, such as 20, $, or 0")

    line = -1 if address == "0" else get_line(address, buffer)
    if not -1 <= line < buffer.get_line_count():
        raise CommandLineException("There aren't that many lines")

    return line

def get_last_line(buffer) -> int:
    """ Gtk counts an empty line after the last line end, which isn't one in the file. """
    line = buffer.get_line_count() - 1
    return line - 1 if line and buffer.get_end_iter().starts_line() else line

def get_selected_lines(buffer) -> tuple[int, int]:
    """ Returns None if nothing is selected. """
    if not buffer.get_has_selection(): return None

    start, end = buffer.get_selection_bounds()
    # Note: Nothing of that line is selected.
    is_past    = end.starts_line() and end.get_line() > start.get_line()

    return start.get_line(), end.get_line() - is_past
