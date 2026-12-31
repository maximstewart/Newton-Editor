# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..substitution import SubstitutionException, TextLines, split_fields, to_regex
from ..utils.buffer_edits import get_text



class Search:
    """ Selects the next match in the file, or the previous one. """

    def __init__(self, delimiter: str, last: list[str]):
        """ 'last' is what was searched for before, and is shared by both ways. """
        super(Search, self).__init__()

        self._delimiter: str  = delimiter
        self._last: list[str] = last


    def run(self, request: ModeRequest):
        # Note: The end is optional, as in '/old/'.
        pattern, *rest = split_fields(request.args, self._delimiter, 2)
        if rest and rest[0].strip():
            request.fail(f"Not known after the pattern: {rest[0].strip()}")
            return

        try:
            if pattern: self._last[:] = [ to_regex(pattern, self._delimiter) ]
        except SubstitutionException as e:
            request.fail( str(e) )
            return

        if not self._last:
            request.fail("There is nothing to search for")
            return

        self._select(request)

    def _select(self, request: ModeRequest):
        buffer  = request.view.get_buffer()
        lines   = TextLines( get_text(buffer) )
        matches = [
            ( lines.get_start(line) + match.start(), lines.get_start(line) + match.end() )
            for line, text in enumerate(lines.texts)
            for match in self._last[0].finditer(text)
        ]

        if not matches:
            request.show("Not found")
            return

        index      = self._get_index(
            matches, buffer.get_iter_at_mark( buffer.get_insert() ).get_offset()
        )
        start, end = matches[index]
        itr        = buffer.get_iter_at_offset(start)

        # Note: The cursor is at the start, so that searching again goes on from there.
        buffer.select_range( itr, buffer.get_iter_at_offset(end) )
        request.view.scroll_to_iter(itr, 0.2, False, 0, 0)
        request.show(f"{index + 1} of {len(matches)}, in line {itr.get_line() + 1}")

    def _get_index(self, matches: list[tuple], cursor: int) -> int:
        if self._delimiter == "/":
            return next( (i for i, match in enumerate(matches) if match[0] > cursor), 0 )

        return sum(match[0] < cursor for match in matches) - 1 if matches[0][0] < cursor \
            else len(matches) - 1
