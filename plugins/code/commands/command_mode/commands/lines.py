# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..substitution import TextLines
from ..utils.buffer_edits import (
    FAILED, apply_edits, get_text, is_editable, move_to_line
)
from .command_line import CommandLineException, get_target



def count_lines(count: int) -> str:
    return f"{count} line{'' if count == 1 else 's'}"

def get_range(request: ModeRequest, lines: TextLines, is_all: bool = False) -> tuple:
    """
        The lines to work on: those given, or else all or the current one. Returns
        None, after telling the user, if there is nothing in them.
    """
    line        = request.view.get_buffer().get_iter_at_mark(
        request.view.get_buffer().get_insert()
    ).get_line()
    default     = (0, len(lines) - 1) if is_all else (line, line)
    first, last = request.lines or default

    if first >= len(lines):
        request.fail("That's after the last line")
        return None

    return first, min(last, len(lines) - 1)

def change_lines(request: ModeRequest, edits: list[tuple], line: int) -> bool:
    """ Makes the edits, and goes to the line. Returns False if it can't. """
    buffer = request.view.get_buffer()
    if not is_editable(buffer):
        request.fail("The file is read-only")
        return False

    if not apply_edits(buffer, edits):
        request.fail(FAILED)
        return False

    move_to_line(request.view, line)

    return True



class Delete:
    """ Deletes lines. """

    def run(self, request: ModeRequest):
        if request.args:
            request.fail("Lines go before it: 5,10d")
            return

        lines = TextLines( get_text(request.view.get_buffer()) )
        found = get_range(request, lines)
        if not found: return

        first, last = found
        count       = last - first + 1
        edits       = lines.get_deletes( list(range(first, last + 1)) )

        if change_lines( request, edits, min(first, len(lines) - count - 1) ):
            request.show(f"Deleted {count_lines(count)}")



class Copy:
    """ Copies lines to after another one. """

    def run(self, request: ModeRequest):
        lines = TextLines( get_text(request.view.get_buffer()) )
        found = get_range(request, lines)
        if not found: return

        try:
            target = get_target( request.args, request.view.get_buffer() )
        except CommandLineException as e:
            request.fail( str(e) )
            return

        self._put( request, lines, (*found, min(target + 1, len(lines))) )

    def _put(self, request: ModeRequest, lines: TextLines, places: tuple[int, int, int]):
        first, last, target = places
        count               = last - first + 1
        edits               = lines.get_insert(target, lines.texts[first:last + 1])

        if change_lines(request, edits, target + count - 1):
            request.show(f"Copied {count_lines(count)}")



class Move(Copy):
    """ Moves lines to after another one. """

    def _put(self, request: ModeRequest, lines: TextLines, places: tuple[int, int, int]):
        first, last, target = places
        count               = last - first + 1
        moved               = lines.texts[first:last + 1]

        if first < target <= last:
            request.fail("Lines can't be moved into themselves")
            return

        if target in [first, last + 1]:
            move_to_line(request.view, last)
            request.show("They are there already")
            return

        # Note: As two edits, so that breakpoints on the lines in between stay.
        edits = sorted([
            *lines.get_deletes( list(range(first, last + 1)) ),
            *lines.get_insert(target, moved)
        ])
        line  = target - 1 if target > last else target + count - 1

        if change_lines(request, edits, line):
            request.show(f"Moved {count_lines(count)}")
