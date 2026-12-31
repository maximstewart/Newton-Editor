# Python imports
import re

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.dto.states import SourceViewStates
from libs.event_factory import Event_Factory

from .commands import (
    CommandLine, CommandLineException, GoTo, ProjectSubstitute, Registry, Shell,
    get_builtin_commands
)
from .commands.command_line import get_selected_lines
from .dto import ModeRequest
from .project import FileChanger
from .utils import FileOpener, PathCompleter, ProjectRoot
from .widgets import CommandPanel



EDIT           = re.compile(r"(?P<start>[\s:]*e\s+)(?P<path>.*)")
MAX_NAMES: int = 100



class CommandMode:
    """ Puts a source view in command mode, and runs what's typed until it's left. """

    def __init__(self):
        super(CommandMode, self).__init__()

        self.panel: CommandPanel         = CommandPanel()
        self.registry: Registry          = Registry()
        self.file_opener: FileOpener     = FileOpener()
        self.view                        = None

        self._emit: callable             = None
        self._emit_to: callable          = None
        self._root: ProjectRoot          = ProjectRoot()
        self._changer: FileChanger       = FileChanger()
        self._go_to: GoTo                = GoTo()
        self._completer: PathCompleter   = PathCompleter()
        self.project: ProjectSubstitute  = ProjectSubstitute(self.panel.output, self._changer)
        self.shell: Shell                = Shell(self.panel.output, self.get_root)
        self._prompt                     = None
        self._window                     = None
        self._focus_id: int              = None
        self._buffer_id: int             = None

        self._setup_signals()
        self._load_commands()


    def _setup_signals(self):
        self.panel.set_callbacks(self._run, self._cancel, self.leave)
        self.panel.set_completer(self._complete)
        self.panel.output.set_callback(self._open)
        self._changer.set_callback(self.get_files)
        self.project.set_callbacks(self.ask, self.get_root)

    def _load_commands(self):
        for command in get_builtin_commands(self): self.registry.add(command)

    def set_event_hub(self, emit: callable, emit_to: callable):
        self._emit    = emit
        self._emit_to = emit_to
        self.file_opener.set_event_hub(emit, emit_to)

    def toggle(self, view):
        self.leave() if self.view else self.enter(view)

    def enter(self, view):
        if self.view: return
        if not view.state in [SourceViewStates.INSERT, SourceViewStates.MULTIINSERT]: return

        buffer = view.get_buffer()
        lines  = get_selected_lines(buffer)

        if view.state == SourceViewStates.MULTIINSERT: buffer.set_is_multi_insert(False)

        self.view  = view
        view.state = SourceViewStates.COMMAND

        self.panel.open( "'<,'>" if lines and lines[0] < lines[1] else "" )

        self._window    = view.get_toplevel()
        self._focus_id  = self._window.connect("set-focus", self._on_set_focus)
        self._buffer_id = view.connect("notify::buffer", self._on_buffer_set)

    def leave(self, is_focusing: bool = True):
        if not self.view: return

        self._window.disconnect(self._focus_id)
        self.view.disconnect(self._buffer_id)
        while self._cancel(): ...

        view          = self.view
        view.state    = SourceViewStates.INSERT
        self.view     = None
        self._window  = None

        if is_focusing: view.grab_focus()
        self.panel.close()

    def focus_line(self, view):
        # Note: Queued as the view is just getting the focus.
        if view is self.view: GLib.idle_add(self._focus_line)

    def _focus_line(self) -> bool:
        if self.view: self.panel.focus()
        return False

    def tear_down(self):
        self.leave()
        self.panel.destroy()

    def _on_set_focus(self, window, widget):
        if not widget or widget is self.view: return
        if widget.is_ancestor(self.panel): return

        # Note: The user went on elsewhere, such as to another pane.
        self.leave(is_focusing = False)

    def _on_buffer_set(self, view, param):
        # Note: Queued as the file could still be loading.
        GLib.idle_add(self._tell_shown, view)

    def _tell_shown(self, view) -> bool:
        """ Plugins go by the view getting the focus, but we have it. """
        if view is self.view:
            self._emit( Event_Factory.create_event("focused_view", view = view) )

        return False

    def _run(self, text: str):
        if not text.strip():
            self._accept()
            return

        while self._cancel(): ...

        output = self.panel.output
        output.show()
        output.add_command( text.strip().lstrip(":") )

        try:
            line  = CommandLine(text)
            lines = line.get_lines( self.view.get_buffer() )
        except CommandLineException as e:
            output.add_error( str(e) )
            return

        command = self.registry.get(line.name)
        if line.name and not command:
            output.add_error(f"Unknown command: {line.name}. ':help' lists them")
            return

        handler = command.handler if command else self._go_to
        handler.run( self._create_request(line, lines) )

    def _create_request(self, line: CommandLine, lines: tuple) -> ModeRequest:
        return ModeRequest(
            view  = self.view,
            lines = lines,
            args  = line.args,
            show  = self.panel.output.add_message,
            fail  = self.panel.output.add_error,
            leave = self.leave
        )

    def ask(self, prompt):
        self._prompt = prompt

        prompt.start()
        self._show_prompt()

    def _show_prompt(self):
        is_taking_keys = self._prompt.is_taking_keys
        self.panel.show_prompt(
            self._prompt.get_text(), self._on_key if is_taking_keys else None
        )

    def _on_key(self, char: str):
        if not self._prompt.press(char):
            self._show_prompt()
            return

        self._drop_prompt()

    def _drop_prompt(self):
        prompt       = self._prompt
        self._prompt = None
        self.panel.hide_prompt()

        return prompt

    def _accept(self):
        if self._prompt: self._drop_prompt().accept()

    def _cancel(self) -> bool:
        if self.project.stop() or self.shell.stop():
            self.panel.output.add_message("Stopped")
            return True

        if not self._prompt: return False

        self._drop_prompt().cancel()
        return True

    def _complete(self, text: str) -> str:
        match = EDIT.fullmatch(text)
        if not match: return None

        path, names = self._completer.complete( match["path"], self.get_root() )
        if len(names) > 1 and path == match["path"]: self._show_names(names)

        return match["start"] + path

    def _show_names(self, names: list[str]):
        self.panel.output.show()
        self.panel.output.add_messages( names[:MAX_NAMES] )
        if len(names) > MAX_NAMES:
            self.panel.output.add_message(f"... and {len(names) - MAX_NAMES} more")

    def _open(self, item: dict):
        if not self.file_opener.open(item):
            self.panel.output.add_error(f"Couldn't open: {item['path']}")

        self.panel.focus()

    def get_files(self) -> list:
        event = Event_Factory.create_event("get_files")
        self._emit_to("files", event)

        return event.response or []

    def get_root(self) -> str:
        return self._root.get( self.view.command.get_file(self.view) )
