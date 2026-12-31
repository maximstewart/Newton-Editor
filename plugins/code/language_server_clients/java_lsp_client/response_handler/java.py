# Python imports
import logging

# Lib imports
import gi

from gi.repository import GLib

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
        # Note: Which class was asked for last, and the line in it.
        self._class: tuple[str, int]     = ("", 0)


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
            self._class = (uri, response[0]["range"]["start"]["line"])
            if not self._show_loaded_class(): controller._lsp_java_class_file_contents(uri)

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
        """ Its tab has no file, so that nothing takes it for a part of the project. """
        uri, line = self._class
        view      = self._get_view()
        file      = view.command.exec("new_file")

        file._load_data(text or "")
        file.buffer.set_language( view.language_manager.get_language("java") )

        # Note: Set last, as files with a name are looked for on the disk while loading.
        file.fname        = self._get_class_name(uri)
        # Note: What the debugger knows it by.
        file.library_uri  = uri
        file.library_type = "java"

        # Note: Has the tab show the name.
        self.emit( Event_Factory.create_event("file_path_set", file = file) )
        view.command.exec("update_info_bar")
        self._queue_cursor(view, line)

    def _show_loaded_class(self) -> bool:
        """ Returns False if it isn't open yet. """
        uri, line = self._class
        event     = Event_Factory.create_event("get_files")
        self.emit_to("files", event)

        for file in event.response or []:
            # Note: The rest is about which project it was found through.
            library_uri = getattr(file, "library_uri", "")
            if not library_uri.partition("?")[0] == uri.partition("?")[0]: continue

            self.emit( Event_Factory.create_event("set_active_file", buffer = file.buffer) )
            self._queue_cursor(self._get_view(), line)
            return True

        return False

    def _get_view(self):
        event = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", event)

        return event.response

    def _get_class_name(self, uri: str) -> str:
        # Note: Nested classes are in the file of the outer one.
        name = uri.partition("?")[0].rpartition("/")[2]
        return f"{name.removesuffix('.class').partition('$')[0]}.java"

    def _queue_cursor(self, view, line: int):
        # Note: Loading and showing it queue moves of the cursor, so ours must come after.
        GLib.idle_add(self._move_cursor, view, view.get_buffer(), line)

    def _move_cursor(self, view, buffer, line: int) -> bool:
        if not view.get_buffer() == buffer: return False

        itr = buffer.get_iter_at_line(line)
        buffer.place_cursor(itr)
        view.scroll_to_iter(itr, 0.2, False, 0, 0)

        return False
