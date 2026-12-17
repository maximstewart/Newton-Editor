# Python imports

# Lib imports
import gi

gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from libs.event_factory import Event_Factory
from libs.text_utils import offset_for_line_col



def execute(view: GtkSource.View, *args, **kwargs):
    logger.debug("Command: Duplicate Line")

    buffer = view.get_buffer()

    if buffer.get_has_selection():
        has_selection = True
        start_itr, \
        end_itr       = buffer.get_selection_bounds()
        start_line    = start_itr.get_line()
        end_line      = end_itr.get_line()
        scol          = start_itr.get_line_offset()
        ecol          = end_itr.get_line_offset()
    else:
        has_selection = False
        itr           = buffer.get_iter_at_mark(buffer.get_insert())
        start_line    = end_line = itr.get_line()
        col           = itr.get_line_offset()

    start_itr = buffer.get_iter_at_line(start_line)
    end_itr   = buffer.get_iter_at_line(end_line)

    if not end_itr.ends_line():
        end_itr.forward_to_line_end()

    if not end_itr.is_end():
        end_itr.forward_char()

    text       = buffer.get_text(start_itr, end_itr, True)
    insert_itr = buffer.get_iter_at_line(end_line)

    insert_itr.forward_to_line_end()
    if not insert_itr.is_end():
        insert_itr.forward_char()

    insert_offset = insert_itr.get_offset()

    full_text  = buffer.get_text(
        buffer.get_start_iter(), buffer.get_end_iter(), True
    )
    final_text = full_text[:insert_offset] + text + full_text[insert_offset:]

    cursor_offset = None
    selection     = None

    if has_selection:
        selection = (
            offset_for_line_col(final_text, end_line + 1, scol),
            offset_for_line_col(
                final_text, end_line + 1 + (end_line - start_line), ecol
            )
        )
    else:
        cursor_offset = offset_for_line_col(final_text, end_line + 1, col)

    event = Event_Factory.create_event(
        "edit_ranges",
        view          = view,
        buffer        = buffer,
        ranges        = [ (insert_offset, insert_offset, text) ],
        cursor_offset = cursor_offset,
        selection     = selection,
        reason        = "duplicate_line"
    )
    view.command.emit_to("editing", event)
