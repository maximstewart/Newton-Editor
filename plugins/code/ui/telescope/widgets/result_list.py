# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..utils.fuzzy_filter import FuzzyFilter



class ResultList(Gtk.ScrolledWindow):
    """ Lists what was found. The focus stays on the query. """

    def __init__(self):
        super(ResultList, self).__init__()

        self._on_select: callable   = None
        self._on_activate: callable = None
        self._marked: str           = ""

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_hexpand(True)
        self.set_vexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        # Label, detail, item
        self.store         = Gtk.ListStore(str, str, object)
        self.tree_view     = Gtk.TreeView(model = self.store)
        self.label_column  = self._create_column(Pango.EllipsizeMode.START)
        self.detail_column = self._create_column(Pango.EllipsizeMode.END)

        self.label_column.set_cell_data_func(
            self.label_column.get_cells()[0], self._render_label
        )
        self.detail_column.add_attribute(self.detail_column.get_cells()[0], "text", 1)

        self.tree_view.append_column(self.label_column)
        self.tree_view.append_column(self.detail_column)
        self.tree_view.set_headers_visible(False)
        self.tree_view.set_can_focus(False)
        self.tree_view.set_enable_search(False)
        # Note: Keeps it fast with a lot of rows.
        self.tree_view.set_fixed_height_mode(True)

        self.add(self.tree_view)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.tree_view.get_selection().connect("changed", self._on_selection_changed)
        self.tree_view.connect("row-activated", lambda *args: self._on_activate())

    def _create_column(self, ellipsize: Pango.EllipsizeMode) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn("", renderer)

        renderer.set_property("ellipsize", ellipsize)
        column.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        column.set_expand(True)

        return column

    def _render_label(self, column, renderer, model, itr, data):
        label     = model[itr][0]
        positions = set( FuzzyFilter.get_positions(self._marked, label) ) if self._marked else []

        renderer.set_property(
            "markup",
            "".join(
                f"<b><u>{GLib.markup_escape_text(char)}</u></b>" if i in positions
                else GLib.markup_escape_text(char)
                for i, char in enumerate(label)
            )
        )

    def _on_selection_changed(self, selection):
        self._on_select( self.get_selected() )

    def set_callbacks(self, on_select: callable, on_activate: callable):
        self._on_select   = on_select
        self._on_activate = on_activate

    def set_marked(self, query: str):
        """ Which letters to mark in the labels. """
        self._marked = query

    def clear(self):
        self.store.clear()

    def add_items(self, items: list[dict]):
        if not items: return

        if not len(self.store):
            self.detail_column.set_visible( bool(items[0].get("detail")) )

        for item in items:
            self.store.append([ item["label"], item.get("detail", ""), item ])

        if not self.get_selected(): self._select(0)

    def show_items(self, items: list[dict], selected: dict = None):
        """ Replaces what is listed. """
        self.clear()
        self.add_items(items)

        for index, item in enumerate(items):
            if item is selected: return self._select(index)

    def get_selected(self) -> dict:
        model, itr = self.tree_view.get_selection().get_selected()
        return model[itr][2] if itr else None

    def move(self, step: int):
        """ Goes around at the ends, unless it's more than a row. """
        count      = len(self.store)
        model, itr = self.tree_view.get_selection().get_selected()
        if not itr: return

        index = model.get_path(itr).get_indices()[0] + step
        self._select( index % count if abs(step) == 1 else max(0, min(index, count - 1)) )

    def _select(self, index: int):
        path = Gtk.TreePath.new_from_indices([index])

        self.tree_view.get_selection().select_path(path)
        self.tree_view.scroll_to_cell(path, None, False, 0, 0)
