# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import Gio

# Application imports
from libs.event_factory import Event_Factory



class Editor:
    """ What we need to know of the editor's files and views. """

    def __init__(self):
        super(Editor, self).__init__()

        self._emit: callable    = None
        self._emit_to: callable = None


    def set_event_hub(self, emit: callable, emit_to: callable):
        self._emit    = emit
        self._emit_to = emit_to

    def get_file(self, buffer):
        return self._ask("files", "get_file", buffer = buffer)

    def get_files(self) -> list:
        return self._ask("files", "get_files") or []

    def get_active_view(self):
        """ Returns None until one had the focus. """
        return self._ask("source_views", "get_active_view")

    def get_active_file(self):
        view = self.get_active_view()
        return self.get_file( view.get_buffer() ) if view else None

    def get_loaded_file(self, uri: str):
        """ Returns None if it isn't open. """
        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath: return

        target = Path(fpath).resolve()
        for file in self.get_files():
            if file.fpath == "buffer": continue
            if Path(file.fpath).resolve() == target: return file

    def show(self, file):
        self._emit( Event_Factory.create_event("set_active_file", buffer = file.buffer) )

    def _ask(self, controller: str, event_type: str, **details) -> any:
        event = Event_Factory.create_event(event_type, **details)
        self._emit_to(controller, event)

        return event.response
