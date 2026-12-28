# Python imports
from random import getrandbits
from dataclasses import dataclass, field

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk

# Application imports



@dataclass
class InsertMark:
    mark_id:        str          = \
        field(default_factory = lambda: f"{getrandbits(128):032x}")
    start_iter:     Gtk.TextIter = field(init = False)
    end_iter:       Gtk.TextIter = field(init = False)
    start:          Gtk.TextMark = field(init = False)
    end:            Gtk.TextMark = field(init = False)
    desired_offset: int          = -1
    landed:         tuple        = ()
    is_leader:      bool         = False
    is_selection:   bool         = False
    left_gravity:   bool         = False

    def __post_init__(self):
        self.start = Gtk.TextMark.new(f"multi-insert-start-{self.mark_id}", self.left_gravity)
        self.end   = Gtk.TextMark.new(f"multi-insert-end-{self.mark_id}",   self.left_gravity)


    def set_is_leader(self, is_leader: bool):
        self.is_leader = is_leader

    def refresh_iters(self, buffer: "SourceBuffer"):
        self.start_iter = buffer.get_iter_at_mark(self.start)
        self.end_iter   = buffer.get_iter_at_mark(self.end)

    def clear_iters(self):
        self.start_iter = None
        self.end_iter   = None

    def reset_offset(self):
        self.desired_offset = -1
        self.landed         = None

    def apply_action_to_iters(self, action: str):
        ...

    def apply_move_action_to_iters(
        self, action: str, keep_offset: bool, is_selection: bool
    ):
        self.apply_start_iter_action(action, keep_offset, is_selection)
        self.apply_end_iter_action(action, keep_offset, is_selection)

    def apply_start_iter_action(
        self, action: str, keep_offset: bool, is_selection: bool
    ):
        def _move_vertically(is_forward: bool):
            text_iter = self.start_iter
            position  = (text_iter.get_line(), text_iter.get_line_offset())

            # No target yet, or something else moved the cursor (click, typing)
            if self.desired_offset < 0 or position != self.landed:
                self.desired_offset = position[1]

            line = text_iter.get_line() + (1 if is_forward else -1)

            if 0 <= line < text_iter.get_buffer().get_line_count():
                text_iter.set_line(line)

        def _move_horizontally():
            text_iter = self.start_iter
            line_end  = text_iter.copy()

            # On an empty line, forward_to_line_end() would jump to the next one
            if not line_end.ends_line():
                line_end.forward_to_line_end()

            text_iter.set_line_offset(
                min( self.desired_offset, line_end.get_line_offset() )
            )
            self.landed = ( text_iter.get_line(), text_iter.get_line_offset() )


        if keep_offset:
            is_forward = action == "forward_line"

            _move_vertically(is_forward)
            _move_horizontally()
            return

        # Left/right (char/word) movement drops the target column
        self.reset_offset()
        getattr(self.start_iter, action)()

    def apply_end_iter_action(
        self, action: str, keep_offset: bool, is_selection: bool
    ):
        if not is_selection:
            self.end_iter.assign(self.start_iter)
            return

        if is_selection:
            return

    def highlight_region(self, buffer: "SourceBuffer"):
        tag_table     = buffer.get_tag_table()
        selection_tag = tag_table.lookup(buffer.insert_marker_highlight_key)

        if self.start_iter.compare(self.end_iter) <= 0:
            buffer.apply_tag(selection_tag, self.start_iter, self.end_iter)
        else:
            buffer.apply_tag(selection_tag, self.end_iter, self.start_iter)
