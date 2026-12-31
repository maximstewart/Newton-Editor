# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as debugger_events
from .debugger import Debugger
from .dto import Adapter
from .events import RegisterDebugAdapterEvent, UnregisterDebugAdapterEvent
from .widgets.debugger_panel import BINDING, DebuggerPanel



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.debugger: Debugger = None
        self.command: Handler   = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.debugger: return

        if isinstance(event, RegisterDebugAdapterEvent):
            self.debugger.add_adapter(
                Adapter(event.name, event.title, event.file_types, event.handler)
            )
        elif isinstance(event, UnregisterDebugAdapterEvent):
            self.debugger.remove_adapter(event.name)
        elif isinstance(event, Code_Event_Types.LoadedNewFileEvent):
            self.debugger.breakpoints.attach(event.file)
        elif isinstance(event, Code_Event_Types.FilePathSetEvent):
            self._on_path_set(event.file)
        elif isinstance(event, Code_Event_Types.FileTypeChangedEvent):
            self.debugger.breakpoints.update_type(event.file)
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self.debugger.breakpoints.detach(event.file)
        elif isinstance(event, Code_Event_Types.SavedFileEvent):
            self.debugger.save_breakpoints()
        elif isinstance(event, Code_Event_Types.TextChangedEvent):
            self.debugger.note_edit(event.file)
        elif isinstance(event, Code_Event_Types.CreatedSourceViewEvent):
            self.debugger.editor.add_view(event.view)
        elif isinstance(event, Code_Event_Types.FocusedViewEvent):
            # Note: On startup, views are made before we get loaded.
            self.debugger.setup_views()
            self.debugger.update_project()
        elif isinstance(event, Code_Event_Types.SetActiveFileEvent):
            # Note: Queued as the view doesn't show it yet.
            GLib.idle_add(self.debugger.update_project)
        elif isinstance(event, Code_Event_Types.PopulateSourceViewPopupEvent):
            self.debugger.add_menu_items(event.buffer, event.menu)
        elif isinstance(event, Code_Event_Types.RemovedSourceViewEvent):
            self.debugger.editor.remove_view(event.view)
        elif isinstance(event, Code_Event_Types.ShuttingDownEvent):
            self.debugger.shut_down()

    def load(self):
        Event_Factory.register_events( debugger_events.__dict__.items() )

        self.debugger = Debugger()
        self.command  = Handler(self.debugger.panel)

        self.debugger.file_opener.set_event_hub(self.emit, self.emit_to)
        self.debugger.load()

        footer = self.request_ui_element("footer-container")
        footer.add(self.debugger.panel)

        self._manage_command("register_command")

    def unload(self):
        self._manage_command("unregister_command")
        self.debugger.tear_down()

        Event_Factory.unregister_events( debugger_events.__dict__.items() )

    def run(self):
        # Note: Queued as events only get to us once we are done loading.
        GLib.idle_add(self._request_adapters)

    def _request_adapters(self) -> bool:
        # Note: We could have been unloaded by now.
        if hasattr(Code_Event_Types, "RequestDebugAdaptersEvent"):
            self.emit( Event_Factory.create_event("request_debug_adapters") )

        return False

    def _on_path_set(self, file):
        self.debugger.breakpoints.copy_to(file)
        self.debugger.breakpoints.detach(file)

        # Note: On loading, the text isn't there yet.
        GLib.idle_add(self._attach, file)

    def _attach(self, file) -> bool:
        if file in self.debugger.file_opener.get_files():
            self.debugger.breakpoints.attach(file)

        return False

    def _manage_command(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_debugger",
            command      = self.command,
            binding_mode = "released",
            binding      = BINDING
        )
        self.emit_to("source_views", event)



class Handler:
    def __init__(self, panel: DebuggerPanel):
        super(Handler, self).__init__()

        self.panel = panel


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Debugger")
        self.panel.toggle()
