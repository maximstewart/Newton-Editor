# Python imports
from pathlib import Path

# Lib imports
import gi

from gi.repository import Gio
from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from ..provider import Selection, get_companions
from .base_handler import BaseHandler



class DefaultHandler(BaseHandler):
    """ Generic LSP handling. Languages extend this to override what they need. """

    def handle(self, method: str, response, controller):
        match method:
            case "initialize":
                controller.send_initialized_notification()
            case "textDocument/completion":
                self._handle_completion(response)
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

    def _handle_definition(self, response: list[dict], controller):
        """ Opens the first location. Only gets those that aren't in a file. """
        self._prompt_goto_request(response[0]["uri"], response[0]["range"])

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
        # Note: The user could be at another entry already, if the server took a while.
        selection = Selection()
        label     = selection.get()
        self.emit_to("completion", event)
        selection.restore(label)
