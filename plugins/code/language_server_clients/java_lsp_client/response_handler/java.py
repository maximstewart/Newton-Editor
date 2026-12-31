# Python imports
import logging

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GLib
from gi.repository import GtkSource

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from lsp_manager.response_handlers.default import DefaultHandler



DELETED: int       = 3
FILES_TIMEOUT: int = 30000



class JavaHandler(DefaultHandler):
    """Java-specific: overrides definition, handles classFileContents, logs status."""

    def __init__(self):
        super(JavaHandler, self).__init__()

        self._last_status: str           = ""
        # Note: What to call once jdtls tells about these files, which don't exist.
        self._marks: dict[str, callable] = {}
        self._mark_count: int            = 0


    def wait_for_files(self, controller, on_done: callable):
        """
            jdtls puts changed files in a queue, and builds after each. It can't be
            asked if it's done, but clears the diagnostics of deleted ones once it
            gets to them. So one that never existed tells that the rest is done.
        """
        self._mark_count += 1
        uri               = f"file:///newton-mark-{self._mark_count}"
        self._marks[uri]  = on_done

        controller._lsp_did_change_watched_files([ { "uri": uri, "type": DELETED } ])
        GLib.timeout_add(FILES_TIMEOUT, self._pass_mark, uri)

    def _pass_mark(self, uri: str) -> bool:
        on_done = self._marks.pop(uri, None)
        if on_done: on_done()

        return False

    def handle(self, method: str, response, controller):
        match method:
            case "textDocument/publishDiagnostics" if response["uri"] in self._marks:
                self._pass_mark( response["uri"] )
            case "textDocument/definition":
                self._handle_definition(response, controller)
            case "java/classFileContents":
                self._handle_class_file_contents(response)
            case "language/status":
                self._handle_status(response, controller)
            case _:
                super().handle(method, response, controller)

    def _handle_definition(self, response, controller):
        if not response: return

        uri = response[0]["uri"]
        if "jdt://" in uri:
            controller._lsp_java_class_file_contents(uri)
            return

        self._prompt_goto_request(uri, response[0]["range"])

    def _handle_status(self, params: dict, controller):
        """ How starting up and loading projects goes. """
        message = (params.get("message") or "").strip()
        if not message or message == self._last_status: return

        self._last_status = message
        level             = logging.ERROR if params.get("type") == "Error" else logging.INFO
        self.context.log.add(controller._language, level, message)

    def _handle_class_file_contents(self, text: str):
        event = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", event)

        view = event.response
        file = view.command.exec("new_file")
        buffer = view.get_buffer()
        itr = buffer.get_iter_at_mark(buffer.get_insert())
        lm = GtkSource.LanguageManager.get_default()
        language = lm.get_language("java")
        file.ftype = "java"

        buffer.set_language(language)
        buffer.insert(itr, text, -1)
