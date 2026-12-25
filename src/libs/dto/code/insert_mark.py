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
    mark_id:      str          = field(default_factory = lambda: f"{getrandbits(128):032x}")
    start_iter:   Gtk.TextIter = field(init = False)
    end_iter:     Gtk.TextIter = field(init = False)
    start:        Gtk.TextMark = field(init = False)
    end:          Gtk.TextMark = field(init = False)
    offset:       int          = -1
    is_selection: bool         = False
    left_gravity: bool         = False

    def __post_init__(self):
        self.start = Gtk.TextMark.new(f"multi-insert-start-{self.mark_id}", self.left_gravity)
        self.end   = Gtk.TextMark.new(f"multi-insert-end-{self.mark_id}",   self.left_gravity)

    def refresh_iters(self, buffer: "SourceBuffer"):
        self.start_iter = buffer.get_iter_at_mark(self.start)
        self.end_iter   = buffer.get_iter_at_mark(self.end)
        self.offset     = self.start_iter.get_line_offset()

    def clear_iters(self):
        self.start_iter = None
        self.end_iter   = None

    def apply_action_to_iters(self, action: str):
        ...

    def apply_move_action_to_iters(
        self, action: str, keep_offset: bool, is_selection: bool
    ):
        self.apply_start_iter_action(action, keep_offset)
        if is_selection: return
        self.apply_end_iter_action(action, keep_offset)

    def apply_start_iter_action(self, action: str, keep_offset: bool):
        getattr(self.start_iter, action)()

        if keep_offset:
            self.start_iter.forward_chars(self.offset)

    def apply_end_iter_action(self, action: str, keep_offset: bool):
        getattr(self.end_iter, action)()

        if keep_offset:
            self.end_iter.forward_chars(self.offset)
