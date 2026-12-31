# Python imports

# Lib imports
import gi
gi.require_version('Gdk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gdk
from gi.repository import GtkSource

# Application imports



CATEGORY: str = "debugger-execution-line"
COLOR: tuple  = (0.18, 0.40, 0.68, 0.55)



class ExecutionLine:
    """ Highlights the line where the program stopped. """

    def __init__(self):
        super(ExecutionLine, self).__init__()

        self._buffer = None
        self._mark   = None


    def setup_view(self, view):
        attributes = GtkSource.MarkAttributes()
        attributes.set_background( Gdk.RGBA(*COLOR) )

        view.set_mark_attributes(CATEGORY, attributes, 1)

    def show(self, buffer, line: int):
        self.clear()

        self._buffer = buffer
        self._mark   = buffer.create_source_mark(
            None, CATEGORY, buffer.get_iter_at_line(line)
        )

    def clear(self):
        if self._mark and not self._mark.get_deleted():
            self._buffer.delete_mark(self._mark)

        self._buffer = None
        self._mark   = None

    def is_at(self, buffer, line: int) -> bool:
        if not self._mark or not buffer is self._buffer: return False
        return buffer.get_iter_at_mark(self._mark).get_line() == line
