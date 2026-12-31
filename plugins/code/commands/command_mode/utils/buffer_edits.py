# Python imports

# Lib imports

# Application imports
from ..dto import FileChange



FAILED: str    = "Changing the text failed, undo takes back what was changed"
# Note: Plugins go through the whole text on each edit, also on undoing them.
MAX_EDITS: int = 10



def get_text(buffer) -> str:
    return buffer.get_text(*buffer.get_bounds(), True)

def is_editable(buffer) -> bool:
    # Note: Library code is made read-only by a tag over all of it.
    return buffer.get_start_iter().editable(True)

def apply_edits(buffer, edits: list[tuple]) -> bool:
    """
        As one undo step. Edits are as in 'FileChange'. Returns False if it failed, which
        can leave some of them made.
    """
    replace = _replace_all if len(edits) > MAX_EDITS else _replace_each

    # Note: Errors only get logged there, and it returns None then.
    return bool( buffer.buffer_action_as_user(replace, buffer, edits) )

def move_to_line(view, line: int):
    buffer = view.get_buffer()
    itr    = buffer.get_iter_at_line( min(max(line, 0), buffer.get_line_count() - 1) )

    buffer.place_cursor(itr)
    view.scroll_to_iter(itr, 0.2, False, 0, 0)

def _replace_each(buffer, edits: list[tuple]) -> bool:
    # Note: From the bottom up, so that offsets still to be used stay right.
    for start, end, new in reversed(edits):
        if not start == end:
            buffer.delete(
                buffer.get_iter_at_offset(start), buffer.get_iter_at_offset(end)
            )

        if new: buffer.insert(buffer.get_iter_at_offset(start), new, -1)

    return True

def _replace_all(buffer, edits: list[tuple]) -> bool:
    text   = FileChange( text = get_text(buffer), edits = edits ).get_new_text()
    itr    = buffer.get_iter_at_mark( buffer.get_insert() )
    line   = itr.get_line()
    column = itr.get_line_offset()

    buffer.delete( *buffer.get_bounds() )
    buffer.insert(buffer.get_start_iter(), text, -1)

    itr = buffer.get_iter_at_line( min(line, buffer.get_line_count() - 1) )
    itr.forward_chars( min( column, max(itr.get_chars_in_line() - 1, 0) ) )
    buffer.place_cursor(itr)

    return True
