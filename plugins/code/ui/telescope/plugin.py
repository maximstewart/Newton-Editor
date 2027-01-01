# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as telescope_events
from .dto.search_mode import SearchMode
from .events import RegisterSearchModeEvent, UnregisterSearchModeEvent
from .key_handler import BINDING
from .telescope import Telescope
from .utils.file_opener import FileOpener
from .utils.project_root import ProjectRoot



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.telescope: Telescope          = None
        self.file_opener: FileOpener       = FileOpener()
        self.project_root: ProjectRoot     = ProjectRoot()
        self.commands: dict[str, Handler]  = {}
        self.toggle_command: ToggleHandler = ToggleHandler()


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, RegisterSearchModeEvent):
            self._register_mode(event)
        elif isinstance(event, UnregisterSearchModeEvent):
            self._unregister_mode(event.name)

    def load(self):
        Event_Factory.register_events( telescope_events.__dict__.items() )

        self.telescope = Telescope()
        self.telescope.map_parent( self.request_ui_element("main-window") )

        self._setup_signals()
        self._manage_toggle("register_command")

    def unload(self):
        self._manage_toggle("unregister_command")
        for name in list(self.commands):
            self._unregister_mode(name)

        self.telescope.tear_down()

        Event_Factory.unregister_events( telescope_events.__dict__.items() )

    def run(self):
        # Note: Queued as events only get to us once we are done loading.
        GLib.idle_add(self._request_modes)

    def _setup_signals(self):
        self.file_opener.set_event_hub(self.emit, self.emit_to)
        self.telescope.set_callbacks(self._on_open, self.file_opener.get_buffer)
        self.toggle_command.set_callback(self._on_toggle_last)

    def _request_modes(self) -> bool:
        # Note: We could have been unloaded by now.
        if hasattr(Code_Event_Types, "RequestSearchModesEvent"):
            self.emit( Event_Factory.create_event("request_search_modes") )

        return False

    def _register_mode(self, event: RegisterSearchModeEvent):
        # Note: Plugins may register on loading, and again when we ask.
        if event.name in self.commands: return

        mode = SearchMode(
            name    = event.name,
            title   = event.title,
            binding = event.binding,
            is_live = event.is_live,
            handler = event.handler
        )
        command = Handler(mode)
        command.set_callback(self._on_toggle)

        self.commands[mode.name] = command
        self.telescope.add_mode(mode)
        self._manage_command("register_command", command)

    def _unregister_mode(self, name: str):
        command = self.commands.pop(name, None)
        if not command: return

        self._manage_command("unregister_command", command)
        self.telescope.remove_mode(name)

    def _manage_command(self, action: str, command):
        event = Event_Factory.create_event(
            action,
            command_name = f"telescope_{command.mode.name}",
            command      = command,
            binding_mode = "released",
            # Note: An empty text would be taken as a key.
            binding      = command.mode.binding or []
        )
        self.emit_to("source_views", event)

    def _manage_toggle(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_telescope",
            command      = self.toggle_command,
            binding_mode = "released",
            binding      = BINDING
        )
        self.emit_to("source_views", event)

    def _on_toggle(self, mode: SearchMode, view):
        self.telescope.toggle( mode.name, self._prepare(view) )

    def _on_toggle_last(self, view):
        self.telescope.toggle_last( self._prepare(view) )

    def _prepare(self, view) -> str:
        """ Returns the folder to search. """
        self.telescope.preview.set_style_scheme(view.syntax_theme)
        return self.project_root.get( view.command.get_file(view) )

    def _on_open(self, item: dict):
        if self.file_opener.open(item): return
        logger.warning(f"Telescope: Couldn't open '{item.get('path') or item['label']}'")



class Handler:
    def __init__(self, mode: SearchMode):
        super(Handler, self).__init__()

        self.mode: SearchMode     = mode
        self._on_toggle: callable = None


    def set_callback(self, on_toggle: callable):
        self._on_toggle = on_toggle

    def execute(self, view: any, *args, **kwargs):
        logger.debug(f"Command: Telescope {self.mode.title}")
        self._on_toggle(self.mode, view)



class ToggleHandler:
    def __init__(self):
        super(ToggleHandler, self).__init__()

        self._on_toggle: callable = None


    def set_callback(self, on_toggle: callable):
        self._on_toggle = on_toggle

    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Telescope")
        self._on_toggle(view)
