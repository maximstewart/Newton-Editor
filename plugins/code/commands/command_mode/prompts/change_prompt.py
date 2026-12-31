# Python imports
from dataclasses import replace

# Lib imports

# Application imports
from ..dto import ModeRequest
from ..substitution import LineChange



class ChangePrompt:
    """
        Goes through the matches in a file, and asks for each. They're all replaced at
        the end, so that it's one undo step.
    """

    is_taking_keys: bool = True

    def __init__(self, request: ModeRequest, changes: list[LineChange], on_done: callable):
        super(ChangePrompt, self).__init__()

        self._request: ModeRequest      = request
        self._changes: list[LineChange] = changes
        self._on_done: callable         = on_done
        self._buffer                    = request.view.get_buffer()

        self._edits: list[tuple]        = [ edit for item in changes for edit in item.edits ]
        self._accepted: set[tuple]      = set()
        self._index: int                = 0


    def get_text(self) -> str:
        new = self._edits[self._index][2].replace("\n", "\\n")
        return f"{self._index + 1} of {len(self._edits)}: Replace with '{new}'? " \
            "y yes, n no, a all, q quit"

    def start(self):
        self._show_match()

    def press(self, char: str) -> bool:
        """ Returns True once there is nothing left to ask. """
        match char:
            case "y":
                self._accepted.add( self._edits[self._index] )
            case "a":
                self._accepted.update( self._edits[self._index:] )
            case "n" | "q":
                ...
            case _:
                return False

        self._index += 1
        if char in "yn" and self._index < len(self._edits):
            self._show_match()
            return False

        self._finish()
        return True

    def cancel(self):
        self._finish()

    def _show_match(self):
        self._clear_match()

        start, end, new = self._edits[self._index]
        start_itr       = self._buffer.get_iter_at_offset(start)

        self._buffer.apply_tag(
            self._get_tag(), start_itr, self._buffer.get_iter_at_offset(end)
        )
        self._request.view.scroll_to_iter(start_itr, 0.2, False, 0, 0)

    def _clear_match(self):
        self._buffer.remove_tag( self._get_tag(), *self._buffer.get_bounds() )

    def _get_tag(self):
        return self._buffer.get_tag_table().lookup(self._buffer.search_highlight_key)

    def _finish(self):
        self._clear_match()

        # Note: Another file could be shown by now.
        if not self._request.view.get_buffer() is self._buffer:
            self._request.show("Cancelled, as another file is shown")
            return

        changes = [
            replace( change, edits = [ edit for edit in change.edits if edit in self._accepted ] )
            for change in self._changes
        ]
        self._on_done( self._request, [ change for change in changes if change.edits ] )
