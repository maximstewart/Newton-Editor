# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .buffers_search import BuffersSearch



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.handler: BuffersSearch = BuffersSearch()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        # Note: Telescope registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestSearchModesEvent"): return
        if isinstance(event, Code_Event_Types.RequestSearchModesEvent):
            self._register_mode()

    def load(self):
        self.handler.set_event_hub(self.emit_to)

        if hasattr(Code_Event_Types, "RegisterSearchModeEvent"):
            self._register_mode()

    def unload(self):
        if not hasattr(Code_Event_Types, "UnregisterSearchModeEvent"): return
        self.emit( Event_Factory.create_event("unregister_search_mode", name = "buffers") )

    def run(self):
        ...

    def _register_mode(self):
        event = Event_Factory.create_event(
            "register_search_mode",
            name    = "buffers",
            title   = "Buffers",
            binding = "<Control>b",
            is_live = False,
            handler = self.handler
        )
        self.emit(event)
