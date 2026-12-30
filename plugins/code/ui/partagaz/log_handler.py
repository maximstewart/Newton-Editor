# Python imports
import logging
import traceback

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from .log_entry import LogEntry



class LogHandler(logging.Handler):
    """ Passes on Newton's own warnings and errors. """

    def __init__(self):
        super(LogHandler, self).__init__(logging.WARNING)

        self._on_entry: callable = None


    def set_callback(self, on_entry: callable):
        self._on_entry = on_entry

    def emit(self, record: logging.LogRecord):
        # Note: Was sent to us as an event too.
        if getattr(record, "is_reported", False): return

        # Note: Threads log too, and Gtk may only be used from the main one.
        GLib.idle_add(self._send, record)

    def _send(self, record: logging.LogRecord) -> bool:
        if self._on_entry: self._on_entry( self._to_entry(record) )
        return False

    def _to_entry(self, record: logging.LogRecord) -> LogEntry:
        message = record.getMessage()
        details = f"{record.pathname}:{record.lineno}"

        if record.exc_info and record.exc_info[1]:
            message = f"{message}: {repr(record.exc_info[1])}"
            details = "".join( traceback.format_exception(*record.exc_info) )

        return LogEntry("newton", record.levelno, f"{message}\n\n{details}")
