# Python imports
from os import path

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        # Note: The LSP manager registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestLspClientsEvent"): return
        if isinstance(event, Code_Event_Types.RequestLspClientsEvent):
            self._register_client()

    def load(self):
        if hasattr(Code_Event_Types, "RegisterLspClientEvent"):
            self._register_client()

    def unload(self):
        if not hasattr(Code_Event_Types, "UnregisterLspClientEvent"): return

        event  = Event_Factory.create_event("unregister_lsp_client",
            lang_id = "gdscript"
        )
        self.emit_to("lsp_manager", event)

    def run(self):
        ...

    def _register_client(self):
        # Note: They build on the LSP manager's code, so it has to be loaded first.
        from .client import GodotClient
        from .response_handler import GDScriptHandler

        dirPth = path.dirname( path.realpath(__file__) )
        with open(f"{dirPth}/config/lsp-server-config.json", "r") as f:
            config = f.read()
            event  = Event_Factory.create_event("register_lsp_client",
                lang_id     = "gdscript",
                lang_config = config,
                handler     = GDScriptHandler,
                client      = GodotClient
            )
            self.emit_to("lsp_manager", event)
