# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from .breakpoints import Breakpoints, ExceptionFilters
from .dto import (
    Adapter, Breakpoint, ExceptionFilter, Frame, RunConfig, SessionCallbacks, SessionState
)
from .editor import Editor
from .inspector import Inspector
from .launch import Launcher
from .projects import Projects
from .session import Session
from .store import Store
from .utils.addresses import is_address
from .utils.file_opener import FileOpener
from .utils.library_files import LibraryFiles
from .widgets.breakpoint_popover import BreakpointPopover
from .widgets.debugger_panel import DebuggerPanel



CLEAR_DELAY: int = 200



class Debugger:
    """ Brings the editor, the panel, and the running session together. """

    def __init__(self):
        super(Debugger, self).__init__()

        self.panel: DebuggerPanel          = DebuggerPanel()
        self.breakpoints: Breakpoints      = Breakpoints()
        self.exceptions: ExceptionFilters  = ExceptionFilters()
        self.file_opener: FileOpener       = FileOpener()
        self.libraries: LibraryFiles       = LibraryFiles(self.file_opener)
        self.editor: Editor                = Editor()
        self.session: Session              = None

        self._store: Store                 = Store()
        self.projects: Projects            = Projects(self._store)
        self.inspector: Inspector          = Inspector(self.panel, self.editor, self.file_opener)

        self.launcher: Launcher            = Launcher(self.panel, self.projects, self.file_opener)

        self._adapters: dict[str, Adapter] = {}
        self._is_outdated: bool            = False
        self._clear_id: int                = None

        self._setup_signals()


    def _setup_signals(self):
        self.breakpoints.set_callback(self._on_breakpoints_changed)
        self.inspector.set_projects(self.projects)
        self.inspector.set_libraries(self.libraries)
        self.launcher.set_libraries(self.libraries)
        self.editor.set_callbacks(
            self.breakpoints.get_at, self._on_column_clicked, self._edit_breakpoint
        )

        self.launcher.set_callback(self._run)
        self.panel.set_callback(self._on_panel_closed)
        self.panel.toolbar.set_callbacks(self._on_action, self.launcher.select)
        self.panel.breakpoints_tab.set_callbacks(
            self.breakpoints.note_change, self._remove_breakpoint, self._on_exception_toggled
        )
        self.panel.breakpoints_tab.set_place_callbacks(self._go_to, self._edit_breakpoint)

    def load(self):
        self._store.load()

        for name, loads in {
            "breakpoints": self.breakpoints.load,
            "exceptions":  self.exceptions.load
        }.items():
            self._load_saved(name, lambda: loads( self._store.data.get(name, {}) ))

        self._load_saved("projects", self.projects.load)

        for file in self.file_opener.get_all_files():
            self.attach(file)

        self.setup_views()
        self.update_project()
        self._show_breakpoints()

    def tear_down(self):
        self.shut_down()

        self.editor.tear_down()
        self.breakpoints.tear_down()
        self.launcher.tear_down()
        self.panel.destroy()

    def shut_down(self):
        """ Newton may quit right after, so nothing may be left for later. """
        self.launcher.shut_down()
        if self.session: self.session.kill()

        self._cancel_clear()
        self.save_breakpoints()

    def add_adapter(self, adapter: Adapter):
        self._adapters[adapter.name] = adapter
        self._update_adapters()

        for file in self.libraries.get_all():
            self.attach(file)

    def remove_adapter(self, name: str):
        if self._is_active() and self.session.adapter.name == name: self.session.kill()

        self._adapters.pop(name, None)
        self._update_adapters()

    def attach(self, file):
        """ Has the file show its breakpoints, and get new ones. """
        if self.libraries.has_buffer( getattr(file, "buffer", None) ):
            adapter = self._get_adapter(file.library_type)
            if not adapter or not self.libraries.has_lines(file, adapter): return

            self.libraries.protect(file)

        self.breakpoints.attach(file)
        self.editor.redraw()

    def setup_views(self):
        for view in self.file_opener.get_views():
            self.editor.add_view(view)

    def save_breakpoints(self):
        self._store.save( "breakpoints", self.breakpoints.to_dict() )

    def update_project(self) -> bool:
        # Note: What's running stays shown, even if it opens files of others.
        if not self._is_active(): self.launcher.update_project()
        return False

    def note_edit(self, file):
        """ The program still runs what was there when it started. """
        if not self._is_active() or self._is_outdated:        return
        if not file.ftype in self.session.adapter.file_types: return

        self._is_outdated = True
        self._update_toolbar()

    def add_menu_items(self, buffer, menu: Gtk.Menu):
        view = self.file_opener.get_active_view()
        path = self.breakpoints.get_path(buffer)
        if not path or not view or not view.get_buffer() is buffer: return

        line = self.editor.get_clicked_line(view)
        if not self._is_active():
            label = self.launcher.get_line_action( self.file_opener.get_file(path) )
            run   = lambda widget: self.launcher.start_at(line)
        else:
            label = "Run to Here" if self.session.is_stopped() else ""
            run   = lambda widget: self.session.run_to(path, line)

        if not label: return

        item = Gtk.MenuItem(label = label)
        item.connect("activate", run)
        menu.prepend( Gtk.SeparatorMenuItem() )
        menu.prepend(item)

    def _load_saved(self, name: str, load: callable):
        try:
            load()
        except (AttributeError, KeyError, TypeError) as e:
            logger.warning(f"Debugger: Couldn't read the saved {name}: {repr(e)}")

    def _is_active(self) -> bool:
        return bool(self.session) and self.session.is_active()

    def _on_action(self, action: str):
        if action == "hide":
            self.panel.close()
            return

        if action == "edit":
            self.launcher.open_dialog()
            return

        if self._is_active():
            self.session.resume() if action == "start" else getattr(self.session, action)()
            return

        if action == "start": self.launcher.start()
        if action == "stop":  self.launcher.stop()

    def _run(self, adapter: Adapter, config: RunConfig):
        if adapter.get("needs_terminal", False) and not config.is_attached():
            config.terminal = self.panel.console.open_terminal()

        self._is_outdated = False
        self.session      = Session(adapter, config)

        self.inspector.set_session(self.session)
        self.panel.toolbar.set_can_step_out( self.session.can_step_out() )
        self.session.set_callbacks(
            SessionCallbacks(
                on_state       = self._on_state,
                on_frames      = self.inspector.show,
                on_output      = self.panel.console.write,
                on_terminal    = self.panel.console.run,
                on_breakpoints = self._show_breakpoints,
                on_exceptions  = self._on_exceptions
            )
        )

        self.session.start(
            self.breakpoints.get_for(adapter.file_types),
            self.exceptions.get_enabled(adapter.name)
        )

    def _on_state(self):
        if self.session.state == SessionState.RUNNING:
            # Note: What's shown stays for a moment, but isn't what's looked into anymore.
            self.libraries.cancel()
            # Note: Most steps are done right away, and it would flicker.
            self._queue_clear()
            return

        self._cancel_clear()
        self._update_toolbar()

        if self.session.is_stopped():
            self.panel.show_debugger()
        elif not self._is_active():
            self.inspector.clear()
            self.breakpoints.reset()
            self._show_breakpoints()
            self.update_project()

    def _update_toolbar(self):
        message = self.session.message
        if self._is_outdated and self._is_active():
            message = f"{message} (files were edited, so lines can be off)"

        self.panel.toolbar.show_state(self.session.state, message)

    def _update_adapters(self):
        self.launcher.set_adapters(self._adapters)
        self._show_exceptions()

    def _on_panel_closed(self):
        view = self.file_opener.get_active_view()
        if view: view.grab_focus()

    def _on_column_clicked(self, buffer, line: int):
        if self.breakpoints.toggle(buffer, line): return

        self.panel.toolbar.show_message(
            "Breakpoints can't be set in decompiled code, as its lines don't match"
            if self.libraries.has_buffer(buffer) else "Save the file to set breakpoints in it"
        )
        self.panel.show()

    def _edit_breakpoint(self, widget, place, breakpoint: Breakpoint):
        popover = BreakpointPopover(breakpoint)
        popover.set_callbacks(self.breakpoints.note_change, self._remove_breakpoint)
        # Note: Only known once a server has told.
        if self._is_active(): popover.set_supported(self.session.supports)

        # Note: Queued as the click that asks for it would also close it.
        GLib.idle_add(popover.open, widget, place)

    def _remove_breakpoint(self, breakpoint: Breakpoint):
        self.breakpoints.remove( self.breakpoints.get_path_of(breakpoint), breakpoint )

    def _go_to(self, path: str, line: int):
        if not is_address(path):
            self.file_opener.open( Frame(path = path, line = line) )
            return

        adapter = self._get_adapter( self.breakpoints.get_type(path) )
        if not adapter:
            self.panel.toolbar.show_message("The debugger for this language isn't loaded")
            return

        def on_shown(buffer, message: str):
            if message: self.panel.toolbar.show_message(message)

        name = self.breakpoints.get_names()[path]
        self.libraries.show(
            Frame(address = path, line = line, source_name = name), adapter, on_shown
        )

    def _get_adapter(self, file_type: str) -> Adapter:
        """ Returns None if there's none for the language. """
        return next(
            (item for item in self._adapters.values() if file_type in item.file_types), None
        )

    def _on_breakpoints_changed(self, path: str):
        self._show_breakpoints()

        # Note: Lines only match the file on disk once it's saved.
        file = self.file_opener.get_file(path)
        if not file or not file.buffer.get_modified(): self.save_breakpoints()

        if not self._is_active(): return
        if not self.breakpoints.get_type(path) in self.session.adapter.file_types: return

        self.session.breakpoints.set_breakpoints( path, self.breakpoints.get_all_in(path) )

    def _show_breakpoints(self):
        self.editor.redraw()
        self.panel.breakpoints_tab.show_breakpoints(
            self.breakpoints.get_all(), self.breakpoints.get_names()
        )

    def _on_exceptions(self, filters: list[ExceptionFilter]):
        self.exceptions.update(self.session.adapter.name, filters)
        self._store.save( "exceptions", self.exceptions.to_dict() )
        self._show_exceptions()

    def _on_exception_toggled(self, adapter: str, filter_id: str, is_enabled: bool):
        for item in self.exceptions.get(adapter):
            if item.id == filter_id: item.is_enabled = is_enabled

        self._store.save( "exceptions", self.exceptions.to_dict() )

        if self._is_active() and self.session.adapter.name == adapter:
            self.session.breakpoints.set_exceptions( self.exceptions.get_enabled(adapter) )

    def _show_exceptions(self):
        self.panel.breakpoints_tab.show_exceptions({
            adapter.name: ( adapter.title, self.exceptions.get(adapter.name) )
            for adapter in self._adapters.values()
        })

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
        self.inspector.clear()

        return False
