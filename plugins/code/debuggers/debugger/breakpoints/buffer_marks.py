# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from ..dto import Breakpoint



class BufferMarks:
    """ Has breakpoints stay with their text while a buffer gets edited. """

    def __init__(self, buffer, breakpoints: list[Breakpoint]):
        super(BufferMarks, self).__init__()

        self.buffer                                 = buffer
        self.breakpoints: list[Breakpoint]          = breakpoints

        self._marks: dict[Breakpoint, Gtk.TextMark] = {}
        self._is_replaced: bool                     = False
        self._on_changed: callable                  = None
        self._handler_ids: list[int]                = [
            buffer.connect("delete-range", self._on_delete_range),
            buffer.connect_after("changed", self._on_buffer_changed)
        ]

        self._place_marks()


    def set_callback(self, on_changed: callable):
        self._on_changed = on_changed

    def add(self, breakpoint: Breakpoint):
        self.breakpoints.append(breakpoint)
        self._place_mark(breakpoint)

    def remove(self, breakpoint: Breakpoint):
        self.breakpoints.remove(breakpoint)
        self._remove_mark(breakpoint)

    def tear_down(self):
        for handler_id in self._handler_ids:
            self.buffer.disconnect(handler_id)

        for breakpoint in list(self._marks):
            self._remove_mark(breakpoint)

    def _place_marks(self):
        """ Those that the text has no line for are dropped. """
        for breakpoint in list(self.breakpoints):
            if breakpoint.line < self.buffer.get_line_count():
                self._place_mark(breakpoint)
            else:
                self.remove(breakpoint)

    def _place_mark(self, breakpoint: Breakpoint):
        self._remove_mark(breakpoint)

        # Note: Right gravity, so that it moves if a line is added before its text.
        itr                     = self.buffer.get_iter_at_line(breakpoint.line)
        self._marks[breakpoint] = self.buffer.create_mark(None, itr, False)

    def _remove_mark(self, breakpoint: Breakpoint):
        mark = self._marks.pop(breakpoint, None)
        if mark: self.buffer.delete_mark(mark)

    def _on_delete_range(self, buffer, start: Gtk.TextIter, end: Gtk.TextIter):
        # Note: Reloading and formatting replace all of the text, which moves
        #       every mark to the same place.
        if start.is_start() and end.is_end(): self._is_replaced = True

    def _on_buffer_changed(self, buffer):
        if self._is_replaced:
            if not buffer.get_char_count(): return

            self._is_replaced = False
            if not self.breakpoints: return

            self._place_marks()
            self._on_changed(self)
            return

        if self.breakpoints and self._update_lines(): self._on_changed(self)

    def _update_lines(self) -> bool:
        """ Returns True if one has moved. """
        is_moved = False
        lines    = set()

        for breakpoint in list(self.breakpoints):
            line = self.buffer.get_iter_at_mark( self._marks[breakpoint] ).get_line()

            # Note: Removing the lines between two of them leaves them on the same.
            if line in lines:
                self.remove(breakpoint)
                is_moved = True
                continue

            lines.add(line)
            if line == breakpoint.line: continue

            breakpoint.line = line
            is_moved        = True
            self._place_mark(breakpoint)

        return is_moved
