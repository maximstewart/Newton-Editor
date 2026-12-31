# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.controllers.controller_manager import ControllerManagerException
from libs.dto.states import SourceViewStates
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as lsp_events
from .commands import Definition, Implementation, ModeCommand, References, Toggle
from .manager import LSPManager
from .provider import Provider, ProviderResponseCache



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.lsp_manager: LSPManager = None
        self.provider: Provider      = None
        self.commands: list          = []
        self.mode_commands: list     = []


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.lsp_manager: return

        # Note: Telescope and command mode register these, so they only exist while
        #       those are loaded.
        if self._is_event(event, "RequestSearchModesEvent"):
            self.lsp_manager.symbols.register_modes()
        elif self._is_event(event, "RequestModeCommandsEvent"):
            self._register_mode_commands()

    def load(self):
        self.provider                = Provider()
        self.provider.response_cache = ProviderResponseCache()
        lsp_manager                  = LSPManager(self.provider)

        try:
            self.register_controller("lsp_manager", lsp_manager)
        except ControllerManagerException as e:
            logger.error(f"LSP Manager: Is another LSP Manager loaded? Not loading... {e}")
            lsp_manager.tear_down()
            LSPManager.destroy()
            return

        self.lsp_manager = lsp_manager
        self.commands    = [
            command(lsp_manager)
            for command in [Toggle, Definition, References, Implementation]
        ]

        toggle, definition, references, implementation = self.commands
        self.mode_commands = [
            ModeCommand("definition", "Goes to where it's defined", definition),
            ModeCommand("references", "Lists where it's used", references),
            ModeCommand("implementations", "Lists its implementations", implementation)
        ]

        Event_Factory.register_events( lsp_events.__dict__.items() )

        self._manage_commands("register_command")
        self._manage_provider("register_provider")
        self._load_dialog()

        if hasattr(Code_Event_Types, "RegisterSearchModeEvent"):
            self.lsp_manager.symbols.register_modes()

        if hasattr(Code_Event_Types, "RegisterModeCommandEvent"):
            self._register_mode_commands()

    def unload(self):
        if not self.lsp_manager: return

        if hasattr(Code_Event_Types, "UnregisterModeCommandEvent"):
            self._unregister_mode_commands()

        if hasattr(Code_Event_Types, "UnregisterSearchModeEvent"):
            self.lsp_manager.symbols.unregister_modes()

        self._manage_provider("unregister_provider")
        self._manage_commands("unregister_command")
        self._unload_dialog()

        self.lsp_manager.tear_down()
        self.unregister_controller("lsp_manager")
        LSPManager.destroy()

        Event_Factory.unregister_events( lsp_events.__dict__.items() )

        self.lsp_manager   = None
        self.provider      = None
        self.commands      = []
        self.mode_commands = []

    def run(self):
        # Note: Queued as clients that load along with us might not be done yet.
        GLib.idle_add(self._request_clients)

    def _request_clients(self) -> bool:
        # Note: We could have been unloaded by now, or refused to load.
        if self.lsp_manager:
            self.emit( Event_Factory.create_event("request_lsp_clients") )

        return False

    def _is_event(self, event: Code_Event_Types.CodeEvent, name: str) -> bool:
        return hasattr(Code_Event_Types, name) \
            and isinstance( event, getattr(Code_Event_Types, name) )

    def _register_mode_commands(self):
        for command in self.mode_commands:
            event = Event_Factory.create_event(
                "register_mode_command",
                name    = command.name,
                help    = command.help,
                handler = command
            )
            self.emit(event)

    def _unregister_mode_commands(self):
        for command in self.mode_commands:
            self.emit(
                Event_Factory.create_event("unregister_mode_command", name = command.name)
            )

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

    def _manage_provider(self, action: str):
        event = Event_Factory.create_event(
            action,
            provider_name = "LSP Completer",
            provider      = self.provider,
            language_ids  = []
        )
        self.emit_to("completion", event)

    def _load_dialog(self):
        self.lsp_manager.map_parent( self.request_ui_element("main-window") )
        self.lsp_manager.dialog.tabs.set_view_callbacks(
            self._create_view, self._remove_view
        )

    def _unload_dialog(self):
        self.lsp_manager.dialog.tabs.remove_all()

    def _create_view(self) -> tuple:
        event = Event_Factory.create_event(
            "create_source_view",
            state = SourceViewStates.INDEPENDENT
        )
        self.emit_to("source_views", event)

        return event.response

    def _remove_view(self, source_view):
        event = Event_Factory.create_event(
            "remove_source_view",
            view = source_view
        )
        self.emit_to("source_views", event)
