# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .cpp_adapter import CppAdapter



NAME: str             = "cpp"
FILE_TYPES: list[str] = ["csrc", "c++src", "chdr", "c++hdr"]



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.adapter: CppAdapter = CppAdapter()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        # Note: The debugger registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestDebugAdaptersEvent"): return
        if isinstance(event, Code_Event_Types.RequestDebugAdaptersEvent):
            self._register_adapter()

    def load(self):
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
            title      = "C/C++",
            file_types = FILE_TYPES,
            handler    = self.adapter
        )
        self.emit(event)
