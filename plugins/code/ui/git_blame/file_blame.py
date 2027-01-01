# Python imports
import re

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from .dto import BlameResult
from .utils import GitReader



# Note: In milliseconds, after the last change.
DELAY: int = 500
LINE_ENDS  = re.compile("\r\n|[\r\n\u2029]")



class FileBlame:
    """
        Who wrote the lines of a file. They move along with edits, and git gets asked
        again after these.
    """

    def __init__(self, file):
        super(FileBlame, self).__init__()

        self.result: BlameResult  = BlameResult()

        self._file                = file
        # Note: The file drops its buffer on closing.
        self._buffer              = file.buffer
        self._reader: GitReader   = None
        self._delay_id: int       = None
        self._on_change: callable = None
        # Note: Not through events, as there are none for the text when it's reloaded.
        self._handlers: list[int] = [
            self._buffer.connect("insert-text", self._on_insert_text),
            self._buffer.connect("delete-range", self._on_delete_range),
            self._buffer.connect("changed", self._on_changed)
        ]


    def set_callback(self, on_change: callable):
        """ For when there is a new result. Gets the buffer. """
        self._on_change = on_change

    def update(self):
        self._stop()

        if self._file.fpath == "buffer":
            self._show( BlameResult(status = "Not saved yet") )
            return

        text         = self._buffer.get_text( *self._buffer.get_bounds(), True )
        self._reader = GitReader(self._file.fpath, text)
        self._reader.start(self._show)

    def tear_down(self):
        self._stop()
        for handler_id in self._handlers: self._buffer.disconnect(handler_id)

        self._handlers = []

    def _stop(self):
        if self._delay_id: GLib.source_remove(self._delay_id)
        if self._reader:   self._reader.stop()

        self._delay_id = None
        self._reader   = None

    def _show(self, result: BlameResult):
        self.result = result
        self._on_change(self._buffer)

    def _on_changed(self, buffer):
        self._stop()
        self._delay_id = GLib.timeout_add(DELAY, self._on_delay)

    def _on_delay(self) -> bool:
        self._delay_id = None
        self.update()

        return False

    def _on_insert_text(self, buffer, location: Gtk.TextIter, text: str, length: int):
        count = len( LINE_ENDS.findall(text) )
        if not count or not self.result.lines: return

        # Note: At the start of a line, it's the line that moves down.
        line = location.get_line() + ( 0 if location.starts_line() else 1 )
        self.result.lines[line:line] = [None] * count

    def _on_delete_range(self, buffer, start: Gtk.TextIter, end: Gtk.TextIter):
        # Note: What's left of both is one line, which is the last if none of the first is.
        offset = 0 if start.starts_line() else 1
        del self.result.lines[start.get_line() + offset:end.get_line() + offset]
