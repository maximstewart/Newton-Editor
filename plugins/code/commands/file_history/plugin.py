# Python imports
from pathlib import Path

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .closed_search import ClosedSearch
from .file_history import FileHistory



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.history: FileHistory        = FileHistory()
        self.closed_search: ClosedSearch = ClosedSearch(self.history)
        self.command: Handler            = Handler(self.history)


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, Code_Event_Types.RemovedFileEvent):
            if event.file.ftype == "buffer": return

            self.history.add(event.file.fpath)

        # Note: Telescope registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestSearchModesEvent"): return
        if isinstance(event, Code_Event_Types.RequestSearchModesEvent):
            self._register_mode()

    def load(self):
        self.history.load()
        self._manage_signals("register_command")

        if hasattr(Code_Event_Types, "RegisterSearchModeEvent"):
            self._register_mode()

    def unload(self):
        self._manage_signals("unregister_command")

        if hasattr(Code_Event_Types, "UnregisterSearchModeEvent"):
            self.emit( Event_Factory.create_event("unregister_search_mode", name = "closed") )

    def _register_mode(self):
        event = Event_Factory.create_event(
            "register_search_mode",
            name    = "closed",
            title   = "Closed",
            is_live = False,
            handler = self.closed_search
        )
        self.emit(event)

    def _manage_signals(self, action: str):
        event = Event_Factory.create_event(action,
            command_name = "file_history_pop",
            command      = self.command,
            binding_mode = "released",
            binding      = "<Shift><Control>t"
        )

        self.emit_to("source_views", event)

    def run(self):
        ...



class Handler:
    def __init__(self, history: FileHistory):
        super(Handler, self).__init__()

        self.history: FileHistory = history


    def execute(
        self,
        view: any,
        char_str: str,
        *args,
        **kwargs
    ):
        logger.debug("Command: File History")

        path = self.history.pop()
        if not path: return

        view._on_uri_data_received( [Path(path).as_uri()] )
