# Python imports
from pathlib import Path
from urllib.parse import unquote, urlparse

# Lib imports
import gi

from gi.repository import Gio
from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from ..provider import get_companions
from .base_handler import BaseHandler



class DefaultHandler(BaseHandler):
    """ Generic LSP handling. Languages extend this to override what they need. """

    def handle(self, method: str, response, controller):
        match method:
            case "initialize":
                controller.send_initialized_notification()
            case "textDocument/completion":
                self._handle_completion(response)
            case "textDocument/definition":
                self._handle_definition(response, controller)
            case "textDocument/references":
                self._handle_locations("References", response, controller)
            case "textDocument/implementation":
                self._handle_locations("Implementations", response, controller)
            case "textDocument/publishDiagnostics":
                self._handle_diagnostics(response, controller)

    def _handle_diagnostics(self, params: dict, controller):
        self.context.diagnostics.update(
            controller._language, params["uri"], params.get("diagnostics") or []
        )

    def _handle_completion(self, result: dict | list):
        items = result.get("items", []) if isinstance(result, dict) else result

        self.response_cache.set_items(
            [ self._to_entry(item) for item in items or [] if item.get("label") ]
        )

        if not items: return
        self._prompt_completion_request()

    def _to_entry(self, item: dict) -> dict:
        label  = item["label"]
        detail = item.get("detail")
        doc    = item.get("documentation")
        text   = (
            item.get("insertText")
            or (item.get("textEdit") or {}).get("newText")
            or item.get("textEditText")
            or label
        )

        if detail:
            info = detail
        elif isinstance(doc, dict):
            info = doc.get("value", "")
        else:
            info = str(doc) if doc else ""

        return {
            "label":  label,
            "text":   text,
            "info":   info,
            "filter": item.get("filterText"),
            "sort":   item.get("sortText")
        }

    def _handle_definition(self, response: dict | list, controller):
        locations = self._to_locations(response)
        if not locations: return

        self._prompt_goto_request(locations[0]["uri"], locations[0]["range"])

    def _handle_locations(self, title: str, response: dict | list, controller):
        locations = self._to_locations(response)

        # Note: Goes through the definition handling so that languages which
        #       override it for special uris (Java) get that here too.
        def goto(location: dict):
            self._handle_definition([ location ], controller)

        if not locations:
            self.context.log.info(
                controller._language, f"No {title.lower()} found..."
            )
            return

        if len(locations) == 1:
            goto(locations[0])
            return

        locations.sort(
            key = lambda location: (location["uri"], location["range"]["start"]["line"])
        )

        self.context.locations_ui.show_locations(
            title, self._to_rows(locations, controller._workspace_path), goto
        )

    def _to_locations(self, response: dict | list) -> list[dict]:
        """ Servers may send a Location, a list of them, or a list of LocationLinks. """
        if not response: return []

        items     = [ response ] if isinstance(response, dict) else response
        locations = [
            {
                "uri":   item.get("uri") or item.get("targetUri"),
                "range": item.get("range") or item.get("targetSelectionRange")
            } for item in items
        ]

        return [ item for item in locations if item["uri"] and item["range"] ]

    def _to_rows(self, locations: list[dict], workspace_path: str) -> list[tuple]:
        rows  = []
        lines = {}

        for location in locations:
            uri  = location["uri"]
            line = location["range"]["start"]["line"]

            if not uri in lines:
                lines[uri] = self._get_lines(uri)

            preview = lines[uri][line].strip() if line < len(lines[uri]) else ""
            rows.append(
                (f"{self._get_label(uri, workspace_path)}:{line + 1}", preview, location)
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
        file = self._get_loaded_file(uri)
        if file:
            return file.buffer.get_text(*file.buffer.get_bounds(), True).split("\n")

        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath: return []

        try:
            return Path(fpath).read_text(encoding = "UTF-8", errors = "replace").split("\n")
        except OSError as e:
            logger.debug(f"Couldn't read '{fpath}' for preview: {repr(e)}")
            return []

    def _get_active_view(self):
        event = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", event)

        return event.response

    def _get_loaded_file(self, uri: str):
        fpath = Gio.File.new_for_uri(uri).get_path()
        if not fpath: return

        event = Event_Factory.create_event("get_files")
        self.emit_to("files", event)

        target = Path(fpath).resolve()
        for file in event.response or []:
            if file.fpath == "buffer": continue
            if Path(file.fpath).resolve() == target: return file

    def _prompt_goto_request(self, uri: str, pointer_pos: dict):
        view = self._get_active_view()
        if not view: return

        file  = self._get_loaded_file(uri)
        fpath = Gio.File.new_for_uri(uri).get_path()
        if not file and not (fpath and Path(fpath).is_file()):
            # Note: A server in a container can point to files only it has.
            self.context.log.warning(
                "lsp", f"File isn't available on this machine: {fpath or uri}"
            )
            return

        if not file:
            view._on_uri_data_received( [uri] )
        elif not file.buffer == view.get_buffer():
            event = Event_Factory.create_event(
                "set_active_file",
                buffer = file.buffer
            )
            self.emit(event)

        # Note: Loading a file queues a cursor reset so we must queue after it.
        GLib.idle_add(self._move_cursor, view, view.get_buffer(), pointer_pos)

    def _move_cursor(self, view, buffer, pointer_pos: dict) -> bool:
        if not view.get_buffer() == buffer: return False

        end = pointer_pos["end"]
        itr = buffer.get_iter_at_line( end["line"] )

        itr.forward_chars( end["character"] )
        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)

        return False

    def _prompt_completion_request(self):
        view = self._get_active_view()
        if not view: return

        event = Event_Factory.create_event(
            "request_completion",
            view     = view,
            provider = [ *get_companions( view.get_completion() ), self.context._provider ]
        )
        self.emit_to("completion", event)
