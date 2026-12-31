# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types



LANG_ID: str       = "java"
# Note: It would go by what it still remembers of the files otherwise.
FIRST_COMMAND: str = "vscode.java.resolveMainMethod"
NO_CLIENT: str     = "Start the Java client first, as it's what debugs (LSP Manager)"
NO_BUNDLE: str     = \
    "The Java client can't debug. Its config needs the 'java.debug.plugin' jar in 'bundles'"



class LanguageServer:
    """ Has the running Java client do what we need. """

    def __init__(self):
        super(LanguageServer, self).__init__()

        self._emit_to: callable = None


    def set_event_hub(self, emit_to: callable):
        self._emit_to = emit_to

    def get_client(self):
        """ Returns how the client is set up, or None if there's none running. """
        # Note: The LSP manager registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "GetLspClientEvent"): return

        event = Event_Factory.create_event("get_lsp_client", lang_id = LANG_ID)
        self._emit_to("lsp_manager", event)

        return event.response

    def get_symbols(self, path: str, on_done: callable):
        """ Same as for commands, but gets what the file defines. """
        event = Event_Factory.create_event(
            "get_lsp_symbols", lang_id = LANG_ID, path = path, on_done = on_done
        )
        self._emit_to("lsp_manager", event)

    def get_source(self, uri: str, on_done: callable):
        """ Same as for commands, but gets code of a library. """
        # Note: Breakpoints in it can be looked at before a start.
        if not self.get_client():
            on_done(None, NO_CLIENT)
            return

        event = Event_Factory.create_event(
            "get_lsp_source", lang_id = LANG_ID, uri = uri, on_done = on_done
        )
        self._emit_to("lsp_manager", event)

    def run(self, command: str, arguments: list, on_done: callable):
        """ 'on_done' gets the result, and an error or an empty text. """
        if not self.get_client():
            on_done(None, NO_CLIENT)
            return

        def on_answer(result: any, error: str):
            on_done( result, NO_BUNDLE if "doesn't know the command" in error else error )

        event = Event_Factory.create_event(
            "run_lsp_command",
            lang_id     = LANG_ID,
            command     = command,
            arguments   = arguments,
            on_done     = on_answer,
            needs_files = command == FIRST_COMMAND
        )
        self._emit_to("lsp_manager", event)
