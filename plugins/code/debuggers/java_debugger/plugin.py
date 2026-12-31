# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .java_adapter import JavaAdapter



NAME: str = "java"



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.adapter: JavaAdapter = JavaAdapter()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        # Note: The debugger registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestDebugAdaptersEvent"): return
        if isinstance(event, Code_Event_Types.RequestDebugAdaptersEvent):
            self._register_adapter()

    def load(self):
        self.adapter.set_event_hub(self.emit_to)

        if hasattr(Code_Event_Types, "RegisterDebugAdapterEvent"):
            self._register_adapter()

    def unload(self):
        if not hasattr(Code_Event_Types, "UnregisterDebugAdapterEvent"): return
        self.emit( Event_Factory.create_event("unregister_debug_adapter", name = NAME) )

    def run(self):
        ...

    def _register_adapter(self):
        event = Event_Factory.create_event(
            "register_debug_adapter",
            name       = NAME,
            title      = "Java",
            file_types = ["java"],
            handler    = self.adapter
        )
        self.emit(event)
