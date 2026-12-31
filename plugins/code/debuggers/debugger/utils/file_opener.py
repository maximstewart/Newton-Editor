# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory

from ..dto import Frame



class FileOpener:
    """ Shows where a frame is in the active view. """

    def __init__(self):
        super(FileOpener, self).__init__()

        self._emit: callable    = None
        self._emit_to: callable = None


    def set_event_hub(self, emit: callable, emit_to: callable):
        self._emit    = emit
        self._emit_to = emit_to

    def open(self, frame: Frame) -> bool:
        """ Returns False if the file can't be opened. """
        view = self.get_active_view()
        if not view: return False

        file = self.get_file(frame.path)
        if not file and not Path(frame.path).is_file(): return False

        if not file:
            view._on_uri_data_received( [Path(frame.path).as_uri()] )
        else:
            self._activate(view, file)

        self._queue_cursor(view, frame)
        return True

    def show(self, file, frame: Frame):
        """ Same, but for one that's loaded, and may not have a path. """
        view = self.get_active_view()
        if not view: return

        self._activate(view, file)
        self._queue_cursor(view, frame)

    def get_active_view(self):
        event = Event_Factory.create_event("get_active_view")
        self._emit_to("source_views", event)

        return event.response

    def get_views(self) -> list:
        event = Event_Factory.create_event("get_source_views")
        self._emit_to("source_views", event)

        return event.response or []

    def get_files(self) -> list:
        """ Without those that were never saved. """
        return [ file for file in self.get_all_files() if not file.fpath == "buffer" ]

    def get_all_files(self) -> list:
        event = Event_Factory.create_event("get_files")
        self._emit_to("files", event)

        return event.response or []

    def get_file(self, path: str):
        """ Returns None if the file isn't loaded. """
        if not path: return

        target = Path(path).resolve()
        for file in self.get_files():
            if Path(file.fpath).resolve() == target: return file

    def _activate(self, view, file):
        if file.buffer == view.get_buffer(): return

        event = Event_Factory.create_event("set_active_file", buffer = file.buffer)
        self._emit(event)

    def _queue_cursor(self, view, frame: Frame):
        # Note: Loading a file queues a cursor reset so we must queue after it.
        GLib.idle_add(self._move_cursor, view, view.get_buffer(), frame)

    def _move_cursor(self, view, buffer, frame: Frame) -> bool:
        if not view.get_buffer() == buffer: return False

        # Note: The text may differ from what is running.
        itr = buffer.get_iter_at_line(frame.line)
        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)

        return False
