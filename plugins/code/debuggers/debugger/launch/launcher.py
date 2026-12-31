# Python imports
import os

# Lib imports

# Application imports
from ..dto import Adapter, Configuration, RunConfig, SessionState
from ..projects import Projects
from ..utils.file_opener import FileOpener
from ..utils.library_files import LibraryFiles
from ..utils.project_root import ProjectRoot
from ..widgets.configuration_dialog import ConfigurationDialog
from ..widgets.debugger_panel import DebuggerPanel
from .builder import Builder
from .launch_options import LaunchOptions



class Launcher:
    """ Lets the user pick what to start, and gets it ready to run. """

    def __init__(self, panel: DebuggerPanel, projects: Projects, file_opener: FileOpener):
        super(Launcher, self).__init__()

        self.dialog: ConfigurationDialog = ConfigurationDialog()

        self._panel: DebuggerPanel       = panel
        self._projects: Projects         = projects
        self._file_opener: FileOpener    = file_opener
        self._project_root: ProjectRoot  = ProjectRoot()
        self._options: LaunchOptions     = LaunchOptions()
        self._builder: Builder           = Builder()
        self._libraries: LibraryFiles    = None
        self._on_ready: callable         = None
        # Note: The latest one that was started.
        self._file                       = None

        self._setup_signals()


    def _setup_signals(self):
        self._builder.set_callback(self._panel.console.run)
        self.dialog.set_callbacks(self._create_configuration, self._on_dialog_closed)

    def set_libraries(self, libraries: LibraryFiles):
        self._libraries = libraries

    def set_callback(self, on_ready: callable):
        """ Gets the adapter, and the RunConfig to run with it. """
        self._on_ready = on_ready

    def set_adapters(self, adapters: dict[str, Adapter]):
        self._options.set_adapters(adapters)
        self.dialog.set_adapters( list( adapters.values() ) )

    def tear_down(self):
        self.dialog.destroy()

    def shut_down(self):
        self._builder.stop()
        self.dialog.hide()

    def update_project(self):
        """ Shows what belongs to the project of the active file. """
        if self._builder.is_active() or self.dialog.is_visible(): return

        root = self._project_root.get( self._get_active_file() )
        if root and self._projects.open(root): self._show_configurations()

    def start(self):
        self._start(self._get_options)

    def start_at(self, line: int):
        """ Runs only what's at that line of the active file, such as a test. """
        self._start( lambda: self._get_file_options(line) )

    def get_line_action(self, file) -> str:
        """ Returns what to call it, or an empty text if that can't be done. """
        adapter = self._options.get_adapter(file) if file else None
        return adapter.get("get_line_action", lambda file: "")(file) if adapter else ""

    def _start(self, get_options: callable):
        if self._builder.is_active(): return

        self.update_project()

        try:
            adapter, config = get_options()
        except ValueError as e:
            self._panel.toolbar.show_message( str(e) )
            return

        self._save_files(self._projects.root)
        self._panel.console.clear()
        self._panel.show_console()

        if not config.build:
            self._on_ready(adapter, config)
            return

        self._panel.toolbar.show_state(SessionState.STARTING, "Building...")
        self._builder.start( config, lambda error: self._on_built(error, adapter, config) )

    def stop(self):
        if not self._builder.is_active(): return

        self._builder.stop()
        self._panel.toolbar.show_state(SessionState.ENDED, "Stopped")

    def select(self, index: int):
        """ -1 is for the current file. """
        configurations = self._projects.current.configurations
        self._projects.select( configurations[index] if index >= 0 else None )

    def open_dialog(self):
        self.update_project()

        if not self._projects.root:
            self._panel.toolbar.show_message("Open a file of the project first")
            return

        self.dialog.open(
            self._panel.get_toplevel(), self._projects.current, self._projects.root
        )

    def _get_options(self) -> tuple[Adapter, RunConfig]:
        root     = self._projects.root
        selected = self._projects.current.selected
        if selected: return self._options.for_configuration(selected, root)

        self._file = self._get_active_file()
        return self._options.for_file(self._file, root)

    def _get_file_options(self, line: int) -> tuple[Adapter, RunConfig]:
        self._file      = self._get_active_file()
        adapter, config = self._options.for_file(self._file, self._projects.root)
        config.line     = line

        return adapter, config

    def _get_active_file(self):
        view = self._file_opener.get_active_view()
        file = view.command.get_file(view) if view else None
        if not file or not self._libraries.has_buffer(file.buffer): return file

        # Note: Debugging can end there, but it's the program that is started again.
        return self._file if self._file in self._file_opener.get_files() else file

    def _save_files(self, root: str):
        for file in self._file_opener.get_files():
            is_inside = os.path.realpath(file.fpath).startswith(f"{os.path.realpath(root)}{os.sep}")
            if is_inside and file.buffer.get_modified(): file.save()

    def _on_built(self, error: str, adapter: Adapter, config: RunConfig):
        if error:
            self._panel.toolbar.show_state(SessionState.ENDED, error)
            return

        self._on_ready(adapter, config)

    def _create_configuration(self) -> Configuration:
        """ Starts from the active file, if it can be debugged. """
        root          = self._projects.root
        configuration = Configuration(name = "New")

        try:
            adapter, config = self._options.for_file( self._get_active_file(), root )
        except ValueError:
            return configuration

        configuration.name    = config.name
        configuration.adapter = adapter.name
        configuration.build   = config.build
        is_inside             = config.program.startswith(f"{root}{os.sep}")
        configuration.program = \
            os.path.relpath(config.program, root) if is_inside else config.program

        return configuration

    def _on_dialog_closed(self, selected: Configuration):
        self._projects.select(selected)
        self._show_configurations()

    def _show_configurations(self):
        project = self._projects.current
        names   = [ item.name for item in project.configurations ]
        index   = project.configurations.index(project.selected) if project.selected else -1

        self._panel.toolbar.show_configurations(names, index)
