# Python imports
import logging

# Lib imports
import gi
gi.require_version('GtkSource', '4')

from gi.repository import GtkSource

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from lsp_manager.response_handlers.default import DefaultHandler



class JavaHandler(DefaultHandler):
    """Java-specific: overrides definition, handles classFileContents, logs status."""

    def __init__(self):
        super(JavaHandler, self).__init__()

        self._last_status: str = ""


    def handle(self, method: str, response, controller):
        match method:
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
