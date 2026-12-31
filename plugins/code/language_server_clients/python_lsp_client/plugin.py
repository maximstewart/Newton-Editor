# Python imports
from os import path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode



LANG_ID: str      = "python"
SHEBANG_TYPE: str = "python3"



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        # Note: Plugins get events before the LSP manager does, so the type is
        #       right by the time it looks for a client.
        if isinstance(
            event,
            (
                Code_Event_Types.FilePathSetEvent,
                Code_Event_Types.FileTypeChangedEvent
            )
        ):
            self._fix_type(event.file)
            return

        # Note: The LSP manager registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestLspClientsEvent"): return
        if isinstance(event, Code_Event_Types.RequestLspClientsEvent):
            self._register_client()

    def load(self):
        if hasattr(Code_Event_Types, "RegisterLspClientEvent"):
            self._register_client()

        self._fix_loaded_files()

    def unload(self):
        if not hasattr(Code_Event_Types, "UnregisterLspClientEvent"): return

        event  = Event_Factory.create_event("unregister_lsp_client",
            lang_id = LANG_ID
        )
        self.emit_to("lsp_manager", event)

    def run(self):
        ...

    def _register_client(self):
        # Note: They build on the LSP manager's code, so it has to be loaded first.
        from .response_handler import PythonHandler

        dirPth = path.dirname( path.realpath(__file__) )
        with open(f"{dirPth}/config/lsp-server-config.json", "r") as f:
            config = f.read()
            event  = Event_Factory.create_event("register_lsp_client",
                lang_id     = LANG_ID,
                lang_config = config,
                handler     = PythonHandler
            )
            self.emit_to("lsp_manager", event)

    def _fix_loaded_files(self):
        event = Event_Factory.create_event("get_files")
        self.emit_to("files", event)

        for file in event.response or []:
            self._fix_type(file)

    def _fix_type(self, file):
        """ Python files with a 'python3' shebang get a type of their own. """
        if not file.ftype == SHEBANG_TYPE: return

        file.ftype = LANG_ID
