# Python imports

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..prompts import ChangePrompt
from ..substitution import LineChange, Substitution, SubstitutionException
from ..utils.buffer_edits import FAILED, apply_edits, get_text, is_editable



class Substitute:
    """ Replaces text in the current file. """

    def __init__(self, ask: callable):
        """ 'ask' shows a prompt. """
        super(Substitute, self).__init__()

        self._ask: callable = ask


    def run(self, request: ModeRequest, wanted: set[int] = None):
        """ 'wanted' has the only lines to change, if it isn't for all that were given. """
        buffer = request.view.get_buffer()

        try:
            substitution = Substitution(request.args)
        except SubstitutionException as e:
            request.fail( str(e) )
            return

        line        = buffer.get_iter_at_mark( buffer.get_insert() ).get_line()
        first, last = request.lines or (line, line)
        changes     = substitution.find( get_text(buffer), first, last )

        if not wanted is None:
            changes = [ change for change in changes if change.line in wanted ]

        if not changes:
            request.show("Nothing to replace")
            return

        if not is_editable(buffer):
            request.fail("The file is read-only")
            return

        if substitution.is_confirming:
            self._ask( ChangePrompt(request, changes, self._apply) )
            return

        self._apply(request, changes)

    def _apply(self, request: ModeRequest, changes: list[LineChange]):
        buffer = request.view.get_buffer()
        edits  = [ edit for change in changes for edit in change.edits ]
        if not edits:
            request.show("Nothing was replaced")
            return

        if not apply_edits(buffer, edits):
            request.fail(FAILED)
            return

        # Note: The last line that changed, as in nvim.
        moved  = sum( len(new) - (end - start) for start, end, new in edits )
        itr    = buffer.get_iter_at_offset(edits[-1][1] + moved)
        itr.set_line_offset(0)

        buffer.place_cursor(itr)
        request.view.scroll_to_iter(itr, 0.2, False, 0, 0)

        lines = len(changes)
        request.show(
            f"Replaced {len(edits)} in {lines} line{'' if lines == 1 else 's'}"
        )
