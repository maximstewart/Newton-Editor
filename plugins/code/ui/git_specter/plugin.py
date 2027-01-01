# Python imports

# Lib imports

# Application imports
from libs.dto.states import SourceViewStates
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as specter_events
from .dto import Target
from .events import ShowFileCommitEvent
from .git_specter import GitSpecter
from .key_handler import BINDING



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.specter: GitSpecter = None
        self.command: Handler    = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if not self.specter: return

        if isinstance(event, ShowFileCommitEvent):
            self._show_commit(event)
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self.specter.close_file(event.file)

    def load(self):
        Event_Factory.register_events( specter_events.__dict__.items() )

        self.specter = GitSpecter()
        self.command = Handler(self.specter)

        self.specter.map_parent( self.request_ui_element("main-window") )
        self._manage_command("register_command")

    def unload(self):
        self._manage_command("unregister_command")
        self.specter.tear_down()

        Event_Factory.unregister_events( specter_events.__dict__.items() )

    def run(self):
        ...

    def _show_commit(self, event: ShowFileCommitEvent):
        file = event.view.command.get_file(event.view)
        if not file: return

        self.specter.open( file, event.view.syntax_theme, Target(event.commit_id, event.line) )

    def _manage_command(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_git_specter",
            command      = self.command,
            binding_mode = "released",
            binding      = BINDING
        )
        self.emit_to("source_views", event)



class Handler:
    def __init__(self, specter: GitSpecter):
        super(Handler, self).__init__()

        self.specter = specter


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Git Specter")
        # Note: Such as the one of a dialog, which doesn't show files.
        if view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]: return

        file = view.command.get_file(view)
        if file: self.specter.toggle(file, view.syntax_theme)
