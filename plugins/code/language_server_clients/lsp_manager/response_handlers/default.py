# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import Gio
from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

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
                ...
            case "textDocument/implementation":
                ...
            case "textDocument/publishDiagnostics":
                ...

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
            "label": label,
            "text":  text,
            "info":  info
        }

    def _handle_definition(self, response: dict | list, controller):
        if not response: return

        # Note: Servers may send a Location, a list of them, or a list of LocationLinks.
        location = response if isinstance(response, dict) else response[0]
        uri      = location.get("uri") or location.get("targetUri")
        range    = location.get("range") or location.get("targetSelectionRange")

        if not uri or not range: return
        self._prompt_goto_request(uri, range)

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

        file = self._get_loaded_file(uri)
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
            provider = self.context._provider
        )
        self.emit_to("completion", event)
