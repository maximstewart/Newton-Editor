# Python imports
from os import path
import json

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkSource', '4')

from gi.repository import Gtk
from gi.repository import GtkSource
from gi.repository import Pango

# Application imports
from core.widgets.code.source_buffer import SourceBuffer

from ..dto import ClientCallbacks, Project
from ..lsp.config import get_lsp_host_addr, get_lsp_host_port
from .project_list import ProjectList



class ClientPage(Gtk.Grid):
    """
        The projects of a language, and the settings its client gets started with.
        The path that's entered decides which project is shown.
    """

    def __init__(self, lang_id: str, lang_config: str):
        super(ClientPage, self).__init__()

        self._lang_id: str               = lang_id
        self._lang_config: str           = lang_config
        self._projects: list[Project]    = []
        self._is_active: bool            = False
        self.source_view                 = None

        self._callbacks: ClientCallbacks = ClientCallbacks()

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()

        self.show_all()
        self._update_buttons()


    def _setup_styling(self):
        self.set_border_width(8)
        self.set_column_spacing(8)
        self.set_row_spacing(8)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.project_list  = ProjectList()
        self.path_entry    = Gtk.SearchEntry()
        self.path_bttn     = Gtk.FileChooserButton.new(
            title  = "Workspace Folder",
            action = Gtk.FileChooserAction.SELECT_FOLDER
        )
        self.address_entry = Gtk.Entry()
        self.port_bttn     = Gtk.SpinButton()
        self.default_bttn  = Gtk.Button(label = "Use Default Config")
        self.start_bttn    = Gtk.Button(label = "Start Client")
        self.stop_bttn     = Gtk.Button(label = "Stop Client")
        self.status_label  = Gtk.Label(
            label = "Not started", xalign = 0, ellipsize = Pango.EllipsizeMode.END
        )
        adjustment         = Gtk.Adjustment(
            value          = get_lsp_host_port(),
            lower          = 1,
            upper          = 65535,
            step_increment = 1,
            page_increment = 10,
            page_size      = 0
        )

        self.path_entry.set_can_focus(False)
        self.path_entry.set_hexpand(True)
        self.path_entry.set_placeholder_text("Workspace Folder...")

        self.address_entry.set_placeholder_text("Address...")
        self.address_entry.set_text( get_lsp_host_addr() )
        self.port_bttn.set_adjustment(adjustment)
        self.port_bttn.set_digits(0)  # integers only

        # Note: Visibility is handled by '_update_buttons'.
        self.start_bttn.set_no_show_all(True)
        self.stop_bttn.set_no_show_all(True)

        paths    = Gtk.Box(spacing = 8)
        settings = Gtk.Box(spacing = 8)

        paths.pack_start(self.path_entry, True, True, 0)
        paths.pack_start(self.path_bttn, False, False, 0)
        settings.pack_start(self.address_entry, True, True, 0)
        settings.pack_start(self.port_bttn, False, False, 0)
        settings.pack_start(self.default_bttn, False, False, 0)
        settings.pack_start(self.start_bttn, False, False, 0)
        settings.pack_start(self.stop_bttn, False, False, 0)

        self.attach(child = self.project_list, left = 0, top = 0, width = 1, height = 4)
        self.attach(child = paths,             left = 1, top = 0, width = 1, height = 1)
        self.attach(child = settings,          left = 1, top = 1, width = 1, height = 1)
        self.attach(child = self.status_label, left = 1, top = 2, width = 1, height = 1)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        # Note: Setting the same path again doesn't emit 'changed', so selecting
        #       the project of the path that was set ends there.
        self.project_list.set_callbacks(
            self.path_entry.set_text,
            lambda project_path: self._callbacks.on_forget(self._lang_id, project_path),
            self._on_add_project
        )
        self.path_entry.connect("changed", self._on_path_changed)
        self.path_bttn.connect("file-set", self._on_file_set)
        self.default_bttn.connect("clicked", lambda widget: self._show_config(""))
        self.start_bttn.connect("clicked", lambda widget: self._callbacks.on_start(self._lang_id))
        self.stop_bttn.connect("clicked", lambda widget: self._callbacks.on_stop(self._lang_id))

    def _on_path_changed(self, widget):
        project_path = widget.get_text()
        project      = self._find_project(project_path)

        if project_path:
            self.path_bttn.set_filename(project_path)
        else:
            self.path_bttn.unselect_all()

        if project:
            self.address_entry.set_text(project.address)
            self.port_bttn.set_value(project.port)

        self.project_list.select(project_path)
        self._show_config(project.config if project else "")
        self._update_buttons()

    def _on_file_set(self, widget):
        self.path_entry.set_text( widget.get_filename() or "" )

    def _on_add_project(self):
        project_path = self._choose_folder()
        if project_path: self._callbacks.on_add(self._lang_id, project_path)

    def _choose_folder(self) -> str:
        """ Returns an empty text if it was cancelled. """
        chooser = Gtk.FileChooserDialog(
            title         = "Add Project",
            transient_for = self.get_toplevel(),
            action        = Gtk.FileChooserAction.SELECT_FOLDER
        )
        chooser.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        chooser.set_default_response(Gtk.ResponseType.OK)
        # Note: Projects tend to be next to each other.
        chooser.set_current_folder(
            path.dirname( self.path_entry.get_text() ) or path.expanduser("~")
        )

        response     = chooser.run()
        project_path = chooser.get_filename()
        chooser.destroy()

        return project_path or "" if response == Gtk.ResponseType.OK else ""

    def _find_project(self, project_path: str) -> Project:
        return next(
            (project for project in self._projects if project.path == project_path), None
        )

    def _get_default_config(self) -> str:
        project_path = self.path_entry.get_text() or "{workspace.folder}"

        return self._lang_config \
            .replace("{workspace.folder}", project_path) \
            .replace("{user.home}", path.expanduser("~"))

    def _get_config(self) -> str:
        buffer = self.source_view.get_buffer()
        return buffer.get_text(*buffer.get_bounds(), True)

    def _show_config(self, config: str):
        self.source_view.get_buffer().set_text(config or self._get_default_config(), -1)

    def _update_buttons(self):
        self.start_bttn.set_visible(not self._is_active)
        self.start_bttn.set_sensitive( bool( self.path_entry.get_text() ) )
        self.stop_bttn.set_visible(self._is_active)

    def set_callbacks(self, callbacks: ClientCallbacks):
        self._callbacks = callbacks

    def set_source_view(self, scrolled_win: Gtk.ScrolledWindow, source_view):
        # Note: Plugins expect ours, and views start with one from Gtk.
        buffer           = SourceBuffer()
        language         = GtkSource.LanguageManager.get_default().get_language("json")
        self.source_view = source_view

        source_view.set_buffer(buffer)
        buffer.set_language(language)
        buffer.set_style_scheme(source_view.syntax_theme)

        self.attach(child = scrolled_win, left = 1, top = 3, width = 1, height = 1)
        self._show_config("")

    def show_project(self, project_path: str):
        """ With the default config, and the address that's shown now, if it's a new one. """
        self.path_entry.set_text(project_path)

    def set_projects(self, projects: list[Project]):
        self._projects = projects
        self.project_list.set_projects(projects)

        # Note: Most of the time the latest is wanted again.
        if projects and not self.path_entry.get_text():
            self.path_entry.set_text( projects[0].path )
            return

        self.project_list.select( self.path_entry.get_text() )

    def set_status(self, status: str, detail: str, is_active: bool):
        self._is_active = is_active

        self.show_message(f"{status}: {detail}")
        self._update_buttons()

    def show_message(self, message: str):
        self.status_label.set_text(message)
        self.status_label.set_tooltip_text(message)

    def get_project(self) -> Project:
        config = self._get_config()

        return Project(
            path    = self.path_entry.get_text(),
            address = self.address_entry.get_text(),
            port    = self.port_bttn.get_value_as_int(),
            config  = "" if config == self._get_default_config() else config
        )

    def get_init_opts(self) -> dict:
        """ Raises ValueError if the shown config was edited into invalid JSON. """
        config = json.loads( self._get_config() )
        if not isinstance(config, dict): raise ValueError("it has to be in { }")

        return config.get("initialization-options", {})
