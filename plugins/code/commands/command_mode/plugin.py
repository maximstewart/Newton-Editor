# Python imports

# Lib imports
import gi

gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as command_mode_events
from .command_mode import CommandMode
from .dto import CommandEntry
from .events import RegisterModeCommandEvent, UnregisterModeCommandEvent
from .widgets import BINDING



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.mode: CommandMode = None
        self.commands: list    = []


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.mode: return

        if isinstance(event, RegisterModeCommandEvent):
            self.mode.registry.add( CommandEntry(event.name, event.help, event.handler) )
        elif isinstance(event, UnregisterModeCommandEvent):
            self.mode.registry.remove(event.name)
        elif isinstance(event, Code_Event_Types.RemovedSourceViewEvent):
            if event.view is self.mode.view: self.mode.leave(is_focusing = False)
        elif isinstance(event, Code_Event_Types.PopulateSourceViewPopupEvent):
            self._extend_menu(event)

    def load(self):
        Event_Factory.register_events( command_mode_events.__dict__.items() )

        self.mode     = CommandMode()
        self.commands = [ Toggle(self.mode), FocusLine(self.mode) ]

        self.mode.set_event_hub(self.emit, self.emit_to)

        footer = self.request_ui_element("footer-container")
        footer.add(self.mode.panel)

        self._manage_commands("register_command")

    def unload(self):
        self._manage_commands("unregister_command")
        self.mode.tear_down()

        Event_Factory.unregister_events( command_mode_events.__dict__.items() )

        self.mode     = None
        self.commands = []

    def run(self):
        # Note: Queued as events only get to us once we are done loading.
        GLib.idle_add(self._request_commands)

    def _request_commands(self) -> bool:
        # Note: We could have been unloaded by now.
        if self.mode: self.emit( Event_Factory.create_event("request_mode_commands") )

        return False

    def _extend_menu(self, event: Code_Event_Types.PopulateSourceViewPopupEvent):
        active = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", active)

        view = active.response
        # Note: Others, such as those for settings, aren't for files.
        if not view or not view.get_buffer() == event.buffer: return
        if not view.command.get_file(view):                   return

        item = Gtk.MenuItem(label = "File Type...")
        item.connect("activate", self._on_file_type, view)
        event.menu.append(item)

    def _on_file_type(self, item, view):
        # Note: Queued as the menu gives the focus back once it's closed.
        GLib.idle_add(self._start_file_type, view)

    def _start_file_type(self, view) -> bool:
        if self.mode: self.mode.start_command(view, "filetype")
        return False

    def _manage_commands(self, action: str):
        for command in self.commands:
            event = Event_Factory.create_event(
                action,
                command_name = command.name,
                command      = command,
                binding_mode = "released",
                binding      = command.binding
            )
            self.emit_to("source_views", event)



class Toggle:
    name: str    = "toggle_command_mode"
    binding: str = BINDING

    def __init__(self, mode: CommandMode):
        super(Toggle, self).__init__()

        self.mode: CommandMode = mode


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Command Mode")
        self.mode.toggle(view)



class FocusLine:
    """ Run by the source view's command state, as it doesn't take any keys itself. """

    name: str          = "focus_command_line"
    binding: list[str] = []

    def __init__(self, mode: CommandMode):
        super(FocusLine, self).__init__()

        self.mode: CommandMode = mode


    def execute(self, view: any, *args, **kwargs):
        self.mode.focus_line(view)
