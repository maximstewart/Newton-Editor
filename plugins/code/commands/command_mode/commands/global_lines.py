# Python imports
from dataclasses import replace

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..substitution import (
    SubstitutionException, TextLines, is_delimiter, split_fields, to_regex
)
from ..utils.buffer_edits import get_text
from .lines import change_lines, count_lines, get_range
from .substitute import Substitute



class GlobalLines:
    """ Deletes the lines that match, or replaces text in them. """

    def __init__(self, substitute: Substitute, is_inverted: bool = False):
        """ 'is_inverted' takes the lines that don't match. """
        super(GlobalLines, self).__init__()

        self._substitute: Substitute = substitute
        self._is_inverted: bool      = is_inverted


    def run(self, request: ModeRequest):
        text        = request.args.removeprefix("!")
        is_inverted = self._is_inverted or not text == request.args
        delimiter   = text[:1]
        fields      = split_fields(text[1:], delimiter, 2) if is_delimiter(delimiter) else []
        action      = fields[1].lstrip() if len(fields) == 2 else ""

        if not action.strip() == "d" and not (action[:1] == "s" and is_delimiter(action[1:2])):
            request.fail("It has to look like: g/pattern/d or g/pattern/s/old/new/")
            return

        try:
            regex = to_regex(fields[0], delimiter)
        except SubstitutionException as e:
            request.fail( str(e) )
            return

        lines = TextLines( get_text(request.view.get_buffer()) )
        found = get_range(request, lines, is_all = True)
        if not found: return

        first, last = found
        wanted      = [
            line for line in range(first, last + 1)
            if bool( regex.search(lines.texts[line]) ) is not is_inverted
        ]

        if not wanted:
            request.show("No lines match")
        elif action[0] == "d":
            self._delete(request, lines, wanted)
        else:
            self._substitute.run( replace(request, args = action[1:], lines = found), set(wanted) )

    def _delete(self, request: ModeRequest, lines: TextLines, wanted: list[int]):
        line = min(wanted[-1] - len(wanted) + 1, len(lines) - len(wanted) - 1)

        if change_lines( request, lines.get_deletes(wanted), line ):
            request.show(f"Deleted {count_lines( len(wanted) )}")
