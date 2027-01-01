# Python imports
from os import path

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Project



WIDTH: int = 220



class ProjectList(Gtk.Box):
    """ The projects of a language client, latest first, and a button to add one. """

    def __init__(self):
        super(ProjectList, self).__init__()

        self._on_select: callable = None
        self._on_remove: callable = None
        self._on_add: callable    = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.VERTICAL)
        self.set_spacing(8)
        self.set_size_request(WIDTH, -1)
        self.set_vexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        scrolled_win  = Gtk.ScrolledWindow()
        self.list_box = Gtk.ListBox()
        self.add_bttn = Gtk.Button(label = "Add Project...")
        placeholder   = Gtk.Label(label = "No projects added yet")

        placeholder.set_margin_top(12)
        placeholder.get_style_context().add_class("dim-label")
        placeholder.show()

        self.list_box.set_placeholder(placeholder)
        scrolled_win.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled_win.add(self.list_box)

        self.pack_start(scrolled_win, True, True, 0)
        self.pack_start(self.add_bttn, False, False, 0)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.list_box.connect("row-selected", self._on_row_selected)
        self.add_bttn.connect("clicked", lambda widget: self._on_add())

    def set_callbacks(self, on_select: callable, on_remove: callable, on_add: callable):
        """ The first two get the project's path. """
        self._on_select = on_select
        self._on_remove = on_remove
        self._on_add    = on_add

    def set_projects(self, projects: list[Project]):
        for row in self.list_box.get_children():
            row.destroy()

        for project in projects:
            self.list_box.add( self._create_row(project.path) )

        self.list_box.show_all()

    def select(self, project_path: str):
        """ Selects nothing if the project isn't listed. """
        for row in self.list_box.get_children():
            if not row.project_path == project_path: continue

            self.list_box.select_row(row)
            return

        self.list_box.unselect_all()

    def _create_row(self, project_path: str) -> Gtk.ListBoxRow:
        row    = Gtk.ListBoxRow()
        box    = Gtk.Box(spacing = 6, border_width = 4)
        labels = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)
        name   = Gtk.Label(
            label     = path.basename( project_path.rstrip("/") ) or project_path,
            xalign    = 0,
            ellipsize = Pango.EllipsizeMode.END
        )
        # Note: The end of the path tells more than its start.
        folder = Gtk.Label(
            label     = path.dirname( project_path.rstrip("/") ),
            xalign    = 0,
            ellipsize = Pango.EllipsizeMode.START
        )
        remove_bttn = Gtk.Button(label = "X", valign = Gtk.Align.CENTER)

        folder.get_style_context().add_class("dim-label")
        remove_bttn.set_relief(Gtk.ReliefStyle.NONE)
        remove_bttn.set_tooltip_text("Remove from this list")
        remove_bttn.connect("clicked", lambda widget: self._on_remove(project_path))

        labels.add(name)
        labels.add(folder)
        box.pack_start(labels, True, True, 0)
        box.pack_start(remove_bttn, False, False, 0)

        row.project_path = project_path
        row.set_tooltip_text(project_path)
        row.add(box)

        return row

    def _on_row_selected(self, widget, row: Gtk.ListBoxRow):
        if row: self._on_select(row.project_path)
