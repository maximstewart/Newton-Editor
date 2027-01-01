# Python imports
from pathlib import Path
from urllib.parse import unquote, urlparse

# Lib imports
import gi

from gi.repository import Gio
from gi.repository import GLib

# Application imports
from ..dto import Place
from ..editor import Editor
from ..log import Log
from ..ui import LocationsDialog



class PlaceOpener:
    """
        Goes to a place, or lets the user pick one of several. They're locations as
        language servers send them, and those with 'is_unsure' get a mark.
    """

    def __init__(self, editor: Editor, log: Log):
        super(PlaceOpener, self).__init__()

        self._editor: Editor         = editor
        self._log: Log               = log
        self.dialog: LocationsDialog = LocationsDialog()


    def show(self, title: str, locations: list[dict], root: str, open_other: callable = None):
        """ 'open_other' gets a location that isn't in a file. """
        def goto(location: dict):
            self._goto(location, open_other)

        if len(locations) == 1:
            goto(locations[0])
            return

        self.dialog.show_locations( title, self._to_rows(locations, root), goto )

    def to_location(self, place: Place) -> dict:
        return {
            "uri":       Gio.File.new_for_path(place.path).get_uri(),
            "range":     {
                "start": { "line": place.line, "character": place.column },
                "end":   { "line": place.line, "character": place.column + place.length }
            },
            "is_unsure": not place.is_sure
        }

    def _to_rows(self, locations: list[dict], workspace_path: str) -> list[tuple]:
        rows  = []
        lines = {}

        for location in locations:
            uri  = location["uri"]
            line = location["range"]["start"]["line"]

            if not uri in lines:
                lines[uri] = self._get_lines(uri)

            preview = lines[uri][line].strip() if line < len(lines[uri]) else ""
            mark    = " ?" if location.get("is_unsure") else ""
            rows.append(
                (f"{self._get_label(uri, workspace_path)}:{line + 1}{mark}", preview, location)
            )

        return rows

    def _get_label(self, uri: str, workspace_path: str) -> str:
        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath: return unquote( urlparse(uri).path )

        try:
            return str( Path(fpath).relative_to( Path(workspace_path).resolve() ) )
        except ValueError:
            return fpath

    def _get_lines(self, uri: str) -> list[str]:
        """ Prefers an open file's buffer as it may have unsaved changes. """
        file = self._editor.get_loaded_file(uri)
        if file:
            return file.buffer.get_text(*file.buffer.get_bounds(), True).split("\n")

        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath: return []

        try:
            return Path(fpath).read_text(encoding = "UTF-8", errors = "replace").split("\n")
        except OSError as e:
            logger.debug(f"Couldn't read '{fpath}' for preview: {repr(e)}")
            return []

    def _goto(self, location: dict, open_other: callable):
        uri   = location["uri"]
        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath and open_other:
            open_other(location)
            return

        view = self._editor.get_active_view()
        if not view: return

        file = self._editor.get_loaded_file(uri)
        if not file and not (fpath and Path(fpath).is_file()):
            # Note: A server in a container can point to files only it has.
            self._log.warning("lsp", f"File isn't available on this machine: {fpath or uri}")
            return

        if not file:
            view._on_uri_data_received( [uri] )
        elif not file.buffer == view.get_buffer():
            self._editor.show(file)

        # Note: Loading a file queues a cursor reset so we must queue after it.
        GLib.idle_add( self._move_cursor, view, view.get_buffer(), location["range"] )

    def _move_cursor(self, view, buffer, pointer_pos: dict) -> bool:
        if not view.get_buffer() == buffer: return False

        end = pointer_pos["end"]
        itr = buffer.get_iter_at_line( end["line"] )

        itr.forward_chars( end["character"] )
        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)

        return False
