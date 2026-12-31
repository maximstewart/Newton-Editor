# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Breakpoint, ExceptionFilter
from ..utils.addresses import get_identity



class BreakpointsTab(Gtk.Box):
    """ All breakpoints, and which exceptions to stop at. """

    def __init__(self):
        super(BreakpointsTab, self).__init__()

        self._on_open: callable      = None
        self._on_edit: callable      = None
        self._on_changed: callable   = None
        self._on_remove: callable    = None
        self._on_exception: callable = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.HORIZONTAL)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        scroll_win          = Gtk.ScrolledWindow()
        exceptions_win      = Gtk.ScrolledWindow()
        self.exceptions_box = Gtk.Box(orientation = Gtk.Orientation.VERTICAL, border_width = 6)
        # Is enabled, location, details, tooltip, path, Breakpoint
        self.store          = Gtk.ListStore(bool, str, str, str, str, object)
        self.tree_view      = Gtk.TreeView(model = self.store)
        self.toggle         = Gtk.CellRendererToggle()

        self.tree_view.set_headers_visible(False)
        self.tree_view.set_tooltip_column(3)
        self.tree_view.set_search_column(1)
        self.tree_view.append_column( Gtk.TreeViewColumn("", self.toggle, active = 0) )
        self.tree_view.append_column( self._create_column(1) )
        self.tree_view.append_column( self._create_column(2, True) )

        scroll_win.set_vexpand(True)
        scroll_win.add(self.tree_view)
        exceptions_win.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        exceptions_win.add(self.exceptions_box)

        self.pack_start(scroll_win, True, True, 0)
        self.pack_start(exceptions_win, False, False, 0)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.toggle.connect("toggled", self._on_toggled)
        self.tree_view.connect("row-activated", self._on_row_activated)
        self.tree_view.connect("button-press-event", self._on_button_press)
        self.tree_view.connect("key-press-event", self._on_key_press)

    def _create_column(self, column_id: int, is_expanding: bool = False) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn("", renderer, text = column_id)

        if is_expanding:
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)

        column.set_expand(is_expanding)

        return column

    def set_callbacks(self, on_changed: callable, on_remove: callable, on_exception: callable):
        """
            The first two get the breakpoint. 'on_exception' gets the name of the
            adapter, the id of the filter, and whether it's enabled.
        """
        self._on_changed   = on_changed
        self._on_remove    = on_remove
        self._on_exception = on_exception

    def set_place_callbacks(self, on_open: callable, on_edit: callable):
        """
            'on_open' gets the path and line. 'on_edit' gets the widget, where in
            it the breakpoint is, and the breakpoint.
        """
        self._on_open = on_open
        self._on_edit = on_edit

    def show_breakpoints(
        self, breakpoints: list[tuple[str, Breakpoint]], names: dict[str, str]
    ):
        """ 'names' has those of files that aren't in their path. """
        selected = self._get_selected()

        self.store.clear()
        for path, breakpoint in breakpoints:
            place   = f"{names.get(path) or os.path.basename(path)}:{breakpoint.line + 1}"
            details = breakpoint.get_details() or breakpoint.message
            tooltip = f"{get_identity(path)}\nDouble click goes there, and right click edits it"

            itr = self.store.append([
                breakpoint.is_enabled, place, details, GLib.markup_escape_text(tooltip), path, breakpoint
            ])
            if breakpoint is selected: self.tree_view.get_selection().select_iter(itr)

    def show_exceptions(self, adapters: dict[str, tuple[str, list[ExceptionFilter]]]):
        """ By the name of the adapter, with its title and filters. """
        for child in self.exceptions_box.get_children(): child.destroy()

        for adapter, (title, filters) in adapters.items():
            self._add_label(f"{title} exceptions to stop at:")
            if not filters: self._add_label("Listed after the first start")

            for item in filters:
                bttn = Gtk.CheckButton(label = item.label)

                bttn.set_active(item.is_enabled)
                bttn.connect("toggled", self._on_exception_toggled, adapter, item.id)
                self.exceptions_box.add(bttn)

        self.exceptions_box.show_all()

    def _add_label(self, text: str):
        self.exceptions_box.add( Gtk.Label(label = text, xalign = 0.0) )

    def _get_selected(self) -> Breakpoint:
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][5] if itr else None

    def _on_toggled(self, widget, path: str):
        breakpoint            = self.store[path][5]
        breakpoint.is_enabled = not breakpoint.is_enabled
        self._on_changed(breakpoint)

    def _on_exception_toggled(self, widget, adapter: str, filter_id: str):
        self._on_exception( adapter, filter_id, widget.get_active() )

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        self._on_open( self.store[path][4], self.store[path][5].line )

    def _on_button_press(self, tree_view, eve) -> bool:
        if not eve.button == 3: return False

        place = tree_view.get_path_at_pos( int(eve.x), int(eve.y) )
        if not place: return False

        tree_view.set_cursor(place[0], None, False)

        area       = tree_view.get_cell_area( place[0], tree_view.get_column(1) )
        area.x,    \
        area.y     = tree_view.convert_bin_window_to_widget_coords(area.x, area.y)
        self._on_edit( tree_view, area, self.store[ place[0] ][5] )

        return True

    def _on_key_press(self, tree_view, eve) -> bool:
        breakpoint = self._get_selected()
        if not eve.keyval == Gdk.KEY_Delete or not breakpoint: return False

        self._on_remove(breakpoint)
        return True
