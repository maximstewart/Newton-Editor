# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .commands import Definition, Implementation, ModeCommand, References
from .editor import Editor
from .index import Indexes
from .language_server import LanguageServer
from .log import Log
from .navigation import Navigator, Requests
from .provider import Provider
from .searches import DocumentSymbols, ProjectSymbols



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.editor: Editor                  = Editor()
        self.log: Log                        = Log()
        self.language_server: LanguageServer = LanguageServer()

        self.provider: Provider              = None
        self.indexes: Indexes                = None
        self.navigator: Navigator            = None
        self.requests: Requests              = None
        self.commands: list                  = []
        self.mode_commands: list             = []
        self.searches: list                  = []


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.provider: return

        # Note: Files can have been changed elsewhere when coming back to the editor.
        if isinstance(event, Code_Event_Types.FocusedViewEvent):
            self.indexes.prepare( self.editor.get_file( event.view.get_buffer() ) )
        elif isinstance(event, Code_Event_Types.TextChangedEvent):
            self.provider.response_cache.handle_change(event.buffer)
        elif isinstance(event, Code_Event_Types.FileTypeChangedEvent):
            self.indexes.prepare(event.file)
        # Note: Telescope and command mode register these, so they only exist while
        #       those are loaded.
        elif self._is_event(event, "RequestSearchModesEvent"):
            self._register_searches()
        elif self._is_event(event, "RequestModeCommandsEvent"):
            self._register_mode_commands()

    def load(self):
        self.editor.set_event_hub(self.emit, self.emit_to)
        self.log.set_event_hub(self.emit)
        self.language_server.set_event_hub(self.emit_to)

        self.indexes   = Indexes()
        self.navigator = Navigator(self.indexes)
        self.requests  = Requests(self.navigator, self.editor, self.log)
        self.provider  = Provider(self.indexes)
        self.searches  = [
            search(self.navigator, self.editor, self.language_server)
            for search in [DocumentSymbols, ProjectSymbols]
        ]
        self.commands  = [
            command(self.requests) for command in [Definition, References, Implementation]
        ]

        definition, references, implementation = self.commands
        self.mode_commands = [
            ModeCommand("definition", "Goes to where it's defined", definition),
            ModeCommand("references", "Lists where it's used", references),
            ModeCommand("implementations", "Lists its implementations", implementation)
        ]

        self.navigator.set_files_callback(self.editor.get_files)
        self.requests.set_language_server(self.language_server)
        self.requests.opener.dialog.map_parent( self.request_ui_element("main-window") )
        self.provider.response_cache.set_file_callback(self.editor.get_file)

        self._manage_provider("register_provider")
        self._manage_commands("register_command")

        if hasattr(Code_Event_Types, "RegisterSearchModeEvent"):  self._register_searches()
        if hasattr(Code_Event_Types, "RegisterModeCommandEvent"): self._register_mode_commands()

        for file in self.editor.get_files(): self.indexes.prepare(file)

    def unload(self):
        if hasattr(Code_Event_Types, "UnregisterModeCommandEvent"):
            self._unregister("unregister_mode_command", self.mode_commands)

        if hasattr(Code_Event_Types, "UnregisterSearchModeEvent"):
            self._unregister("unregister_search_mode", self.searches)

        self._manage_commands("unregister_command")
        self._manage_provider("unregister_provider")

        self.requests.close()
        self.navigator.close()
        for search in self.searches: search.stop()
        self.indexes.close()

        self.provider      = None
        self.indexes       = None
        self.navigator     = None
        self.requests      = None
        self.commands      = []
        self.mode_commands = []
        self.searches      = []

    def run(self):
        ...

    def _is_event(self, event: Code_Event_Types.CodeEvent, name: str) -> bool:
        return hasattr(Code_Event_Types, name) \
            and isinstance( event, getattr(Code_Event_Types, name) )

    def _manage_provider(self, action: str):
        event = Event_Factory.create_event(
            action,
            provider_name = "Symbols Completer",
            provider      = self.provider,
            language_ids  = []
        )
        self.emit_to("completion", event)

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

    def _register_searches(self):
        for search in self.searches:
            event = Event_Factory.create_event(
                "register_search_mode",
                name    = search.name,
                title   = search.title,
                is_live = search.is_live,
                handler = search
            )
            self.emit(event)

    def _register_mode_commands(self):
        for command in self.mode_commands:
            event = Event_Factory.create_event(
                "register_mode_command",
                name    = command.name,
                help    = command.help,
                handler = command
            )
            self.emit(event)

    def _unregister(self, action: str, items: list):
        for item in items:
            self.emit( Event_Factory.create_event(action, name = item.name) )
