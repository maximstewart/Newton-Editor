# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory



class FileOpener:
    """ Shows an item's file in the active view. """

    def __init__(self):
        super(FileOpener, self).__init__()

        self._emit: callable    = None
        self._emit_to: callable = None


    def set_event_hub(self, emit: callable, emit_to: callable):
        self._emit    = emit
        self._emit_to = emit_to

    def open(self, item: dict) -> bool:
        """ Returns False if the file can't be opened. """
        view = self.get_active_view()
        if not view: return False

        path   = item.get("path")
        buffer = self.get_buffer(item)
        if not buffer and not (path and Path(path).is_file()): return False

        if not buffer:
            # Note: The check for open files that dropping one goes through also takes
            #       'a.py.bak' for open if 'a.py' is.
            view.command.exec_with_args(
                "dnd_load_file_to_buffer", view, Path(path).as_uri()
            )
        elif not buffer == view.get_buffer():
            event = Event_Factory.create_event("set_active_file", buffer = buffer)
            self._emit(event)

        # Note: Loading a file queues a cursor reset so we must queue after it.
        if "line" in item:
            GLib.idle_add(self._move_cursor, view, view.get_buffer(), item)

        return True

    def get_active_view(self):
        event = Event_Factory.create_event("get_active_view")
        self._emit_to("source_views", event)

        return event.response

    def get_buffer(self, item: dict):
        """ Returns None if the file isn't loaded. """
        if item.get("buffer"):   return item["buffer"]
        if not item.get("path"): return

        event = Event_Factory.create_event("get_files")
        self._emit_to("files", event)

        target = Path(item["path"]).resolve()
        for file in event.response or []:
            if file.fpath == "buffer": continue
            if Path(file.fpath).resolve() == target: return file.buffer

    def _move_cursor(self, view, buffer, item: dict) -> bool:
        if not view.get_buffer() == buffer: return False

        itr = buffer.get_iter_at_line( item["line"] )
        # Note: The text may differ from what was searched.
        itr.forward_chars(
            min( item.get("column", 0), max(itr.get_chars_in_line() - 1, 0) )
        )

        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)

        return False
