# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from libs.dto.states import SourceViewStates

from .breakpoints import Breakpoints
from .dto import Adapter, Frame, RunConfig, SessionCallbacks, SessionState
from .session import Session
from .store import Store
from .utils.execution_line import ExecutionLine
from .utils.file_opener import FileOpener
from .utils.project_root import ProjectRoot
from .widgets.breakpoint_column import BreakpointColumn
from .widgets.debugger_panel import DebuggerPanel



CLEAR_DELAY: int = 200



class Debugger:
    """ Brings the editor, the panel, and the running session together. """

    def __init__(self):
        super(Debugger, self).__init__()

        self.panel: DebuggerPanel           = DebuggerPanel()
        self.breakpoints: Breakpoints       = Breakpoints()
        self.file_opener: FileOpener        = FileOpener()
        self.session: Session               = None

        self._store: Store                  = Store()
        self._project_root: ProjectRoot     = ProjectRoot()
        self._execution_line: ExecutionLine = ExecutionLine()
        self._adapters: dict[str, Adapter]  = {}
        self._columns: dict                 = {}
        self._is_outdated: bool             = False
        self._clear_id: int                 = None

        self._setup_signals()


    def _setup_signals(self):
        self.breakpoints.set_callback(self._on_breakpoints_changed)

        self.panel.set_callback(self._on_panel_closed)
        self.panel.toolbar.set_callback(self._on_action)
        self.panel.frames_list.set_callbacks(self._show_frame, self._on_select_thread)
        self.panel.variables_tree.set_callback(self._on_get_variables)

    def load(self):
        self._store.load()

        try:
            self.breakpoints.load( self._store.data.get("breakpoints", {}) )
        except (AttributeError, KeyError, TypeError) as e:
            logger.warning(f"Debugger: Couldn't read the saved breakpoints: {repr(e)}")

        for file in self.file_opener.get_files():
            self.breakpoints.attach(file)

        self.setup_views()

    def tear_down(self):
        self.shut_down()

        for view in list(self._columns):
            self.remove_view(view)

        self.breakpoints.tear_down()
        self.panel.destroy()

    def shut_down(self):
        """ Newton may quit right after, so nothing may be left for later. """
        if self.session: self.session.kill()

        self._cancel_clear()
        self.save_breakpoints()

    def add_adapter(self, adapter: Adapter):
        self._adapters[adapter.name] = adapter

    def remove_adapter(self, name: str):
        if self._is_active() and self.session.adapter.name == name: self.session.kill()
        self._adapters.pop(name, None)

    def setup_views(self):
        for view in self.file_opener.get_views():
            self.add_view(view)

    def add_view(self, view):
        # Note: Such as the one of a dialog, which doesn't show files.
        if view.state in [SourceViewStates.INDEPENDENT, SourceViewStates.READONLY]: return
        if view in self._columns: return

        column = BreakpointColumn()
        column.set_callbacks(
            self.breakpoints.get_at, self._execution_line.is_at, self._on_column_clicked
        )

        view.get_gutter(Gtk.TextWindowType.LEFT).insert(column, -40)
        self._execution_line.setup_view(view)
        self._columns[view] = column

    def remove_view(self, view):
        column = self._columns.pop(view, None)
        if column: view.get_gutter(Gtk.TextWindowType.LEFT).remove(column)

    def save_breakpoints(self):
        self._store.save( "breakpoints", self.breakpoints.to_dict() )

    def note_edit(self, file):
        """ The program still runs what was there when it started. """
        if not self._is_active() or self._is_outdated:        return
        if not file.ftype in self.session.adapter.file_types: return

        self._is_outdated = True
        self._update_toolbar()

    def _is_active(self) -> bool:
        return bool(self.session) and self.session.is_active()

    def _on_action(self, action: str):
        if action == "hide":
            self.panel.close()
            return

        if action == "start":
            self.session.resume() if self._is_active() else self._start()
            return

        if self._is_active(): getattr(self.session, action)()

    def _start(self):
        view   = self.file_opener.get_active_view()
        file   = view.command.get_file(view) if view else None
        reason = self._get_obstacle(file)
        if reason:
            self.panel.toolbar.show_message(reason)
            return

        root    = self._project_root.get(file)
        adapter = self._get_adapter(file)
        self._save_files(root)

        options = adapter.handler.get_default_config(file, root)
        if options.get("error"):
            self.panel.toolbar.show_message( options["error"] )
            return

        self._run( adapter, RunConfig(name = file.fname, **options) )

    def _get_obstacle(self, file) -> str:
        """ Returns an empty text if the file can be debugged. """
        if not file:                    return "No file is open"
        if file.fpath == "buffer":      return "Save the file first"
        if not self._get_adapter(file): return f"No debugger is loaded for '{file.ftype}'"

        return ""

    def _get_adapter(self, file) -> Adapter:
        return next(
            ( adapter for adapter in self._adapters.values() if file.ftype in adapter.file_types ),
            None
        )

    def _save_files(self, root: str):
        for file in self.file_opener.get_files():
            is_inside = os.path.realpath(file.fpath).startswith(f"{os.path.realpath(root)}{os.sep}")
            if is_inside and file.buffer.get_modified(): file.save()

    def _run(self, adapter: Adapter, config: RunConfig):
        self._is_outdated = False
        self.session      = Session(adapter, config)

        self.session.set_callbacks(
            SessionCallbacks(
                on_state       = self._on_state,
                on_frames      = self._on_frames,
                on_output      = self.panel.console.write,
                on_terminal    = self.panel.console.run,
                on_breakpoints = self._redraw_columns
            )
        )

        self.panel.console.clear()
        self.panel.show_console()
        self.session.start( self.breakpoints.get_for(adapter.file_types) )

    def _on_state(self):
        if self.session.state == SessionState.RUNNING:
            # Note: Most steps are done right away, and it would flicker.
            self._queue_clear()
            return

        self._cancel_clear()
        self._update_toolbar()

        if self.session.is_stopped():
            self.panel.show_debugger()
        elif not self._is_active():
            self._clear()
            self.breakpoints.reset()
            self._redraw_columns()

    def _update_toolbar(self):
        message = self.session.message
        if self._is_outdated and self._is_active():
            message = f"{message} (files were edited, so lines can be off)"

        self.panel.toolbar.show_state(self.session.state, message)

    def _on_frames(self):
        frames   = self.session.frames
        selected = next( (frame for frame in frames if os.path.isfile(frame.path)), None )
        selected = selected or next( iter(frames), None )

        self.panel.frames_list.show_threads(self.session.threads, self.session.thread_id)
        self.panel.frames_list.show_frames(frames, selected)

        if not selected:
            self._clear()
            return

        self._show_frame(selected)

    def _show_frame(self, frame: Frame):
        self._execution_line.clear()

        if frame.path and self.file_opener.open(frame):
            self._execution_line.show( self.file_opener.get_file(frame.path).buffer, frame.line )

        self._redraw_columns()
        self.session.get_scopes(frame, self.panel.variables_tree.show_scopes)

    def _on_select_thread(self, thread_id: int):
        self.session.select_thread(thread_id)

    def _on_get_variables(self, reference: int, on_variables: callable):
        self.session.get_variables(reference, on_variables)

    def _on_panel_closed(self):
        view = self.file_opener.get_active_view()
        if view: view.grab_focus()

    def _on_column_clicked(self, buffer, line: int):
        if self.breakpoints.toggle(buffer, line): return

        self.panel.toolbar.show_message("Save the file to set breakpoints in it")
        self.panel.show()

    def _on_breakpoints_changed(self, path: str):
        self._redraw_columns()

        # Note: Lines only match the file on disk once it's saved.
        file = self.file_opener.get_file(path)
        if not file or not file.buffer.get_modified(): self.save_breakpoints()

        if not self._is_active(): return
        if not self.breakpoints.get_type(path) in self.session.adapter.file_types: return

        self.session.set_breakpoints( path, self.breakpoints.get_all_in(path) )

    def _redraw_columns(self):
        for column in self._columns.values():
            column.queue_draw()

    def _queue_clear(self):
        if self._clear_id: return
        self._clear_id = GLib.timeout_add(CLEAR_DELAY, self._on_clear_timeout)

    def _cancel_clear(self):
        if not self._clear_id: return

        GLib.source_remove(self._clear_id)
        self._clear_id = None

    def _on_clear_timeout(self) -> bool:
        self._clear_id = None
        self._update_toolbar()
        self._clear()

        return False

    def _clear(self):
        """ While the program runs, there is nothing to look into. """
        self._execution_line.clear()
        self.panel.frames_list.clear()
        self.panel.variables_tree.clear()
        self._redraw_columns()
