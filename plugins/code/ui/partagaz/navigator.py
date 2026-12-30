# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory

from .finding import Finding



class Navigator:
    """ Takes the active view to where a finding is. """

    def __init__(self):
        super(Navigator, self).__init__()

        self._emit: callable    = None
        self._emit_to: callable = None


    def set_event_hub(self, emit: callable, emit_to: callable):
        self._emit    = emit
        self._emit_to = emit_to

    def goto(self, finding: Finding) -> bool:
        """ Returns False if the file can't be opened. """
        view = self._get_active_view()
        if not view: return False

        file = self._get_loaded_file(finding.fpath)
        # Note: A server in a container can point to files only it has.
        if not file and not Path(finding.fpath).is_file(): return False

        if not file:
            view._on_uri_data_received( [finding.uri] )
        elif not file.buffer == view.get_buffer():
            event = Event_Factory.create_event("set_active_file", buffer = file.buffer)
            self._emit(event)

        # Note: Loading a file queues a cursor reset so we must queue after it.
        GLib.idle_add(self._move_cursor, view, view.get_buffer(), finding.start)
        return True

    def focus_view(self):
        view = self._get_active_view()
        if view: view.grab_focus()

    def _get_active_view(self):
        event = Event_Factory.create_event("get_active_view")
        self._emit_to("source_views", event)

        return event.response

    def _get_loaded_file(self, fpath: str):
        event = Event_Factory.create_event("get_files")
        self._emit_to("files", event)

        target = Path(fpath).resolve()
        for file in event.response or []:
            if file.fpath == "buffer": continue
            if Path(file.fpath).resolve() == target: return file

    def _move_cursor(self, view, buffer, start: tuple[int, int]) -> bool:
        if not view.get_buffer() == buffer: return False

        line, column = start
        itr          = buffer.get_iter_at_line(line)

        # Note: The text may have changed since the finding was reported.
        itr.forward_chars( min(column, max(itr.get_chars_in_line() - 1, 0)) )
        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)
        view.grab_focus()

        return False
