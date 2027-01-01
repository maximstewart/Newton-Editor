# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .dto import BlameLine
from .git_blame import GitBlame



BINDING: str = "<Control><Shift>b"



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.git_blame: GitBlame = GitBlame()
        self.command: Handler    = Handler(self.git_blame)


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, Code_Event_Types.CreatedSourceViewEvent):
            self.git_blame.add_view(event.view)
        elif isinstance(event, Code_Event_Types.RemovedSourceViewEvent):
            self.git_blame.remove_view(event.view)
        elif isinstance(event, Code_Event_Types.FocusedViewEvent):
            # Note: There could be new commits since.
            self.git_blame.update( event.view.get_buffer() )
        elif isinstance(event, (
            Code_Event_Types.SavedFileEvent, Code_Event_Types.FilePathSetEvent
        )):
            self.git_blame.update(event.file.buffer)
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self.git_blame.remove_file(event.file.buffer)

    def load(self):
        self.git_blame.set_callback(self._on_open)

        event = Event_Factory.create_event("get_source_views")
        self.emit_to("source_views", event)
        for view in event.response or []: self.git_blame.add_view(view)

        self._manage_command("register_command")

    def unload(self):
        self._manage_command("unregister_command")
        self.git_blame.tear_down()

    def run(self):
        ...

    def _on_open(self, view, line: BlameLine):
        # Note: Git Specter registers it, so it only exists while that's loaded.
        if not hasattr(Code_Event_Types, "ShowFileCommitEvent"):
            logger.debug("Git Blame: Showing a commit needs the Git Specter plugin")
            return

        self.emit( Event_Factory.create_event(
            "show_file_commit",
            view      = view,
            commit_id = line.commit.id,
            line      = line.number
        ) )

    def _manage_command(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_git_blame",
            command      = self.command,
            binding_mode = "released",
            binding      = BINDING
        )
        self.emit_to("source_views", event)



class Handler:
    def __init__(self, git_blame: GitBlame):
        super(Handler, self).__init__()

        self.git_blame = git_blame


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Git Blame")
        self.git_blame.toggle(view)
