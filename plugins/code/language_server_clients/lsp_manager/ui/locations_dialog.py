# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from .overlay_mixin import OverlayMixin



NOTICE_TIMEOUT: int = 5000



class LocationsDialog(Gtk.Dialog, OverlayMixin):
    """
        Lists places in code. Enter or double click picks one.
        Escape or focusing anything else closes.
    """

    def __init__(self):
        super(LocationsDialog, self).__init__()

        self._on_select: callable = None
        self._locations: list     = []
        self._timeout_id: int     = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_modal(False)
        self.set_decorated(False)
        self.set_vexpand(True)
        self.set_hexpand(True)

    def _setup_signals(self):
        self.connect("delete-event", self._on_delete_event)
        self.connect("focus-out-event", self._on_focus_out_event)
        self.connect("hide", self._on_hide)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        content_area    = self.get_content_area()
        self.title_lbl  = Gtk.Label()
        self.scroll_win = Gtk.ScrolledWindow()
        self.store      = Gtk.ListStore(str, str)
        self.tree_view  = Gtk.TreeView(model = self.store)

        self.title_lbl.set_margin_top(10)
        self.title_lbl.set_margin_bottom(10)
        self.scroll_win.set_vexpand(True)
        self.scroll_win.set_hexpand(True)

        self.tree_view.set_headers_visible(False)
        self.tree_view.append_column(
            self._create_column(0, Pango.EllipsizeMode.START)
        )
        self.tree_view.append_column(
            self._create_column(1, Pango.EllipsizeMode.END)
        )
        self.tree_view.set_search_equal_func(self._is_search_mismatch)
        self.tree_view.connect("row-activated", self._on_row_activated)

        self.scroll_win.add(self.tree_view)
        content_area.add(self.title_lbl)
        content_area.add(self.scroll_win)
        content_area.show_all()

    def _create_column(self, index: int, ellipsize: Pango.EllipsizeMode) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn("", renderer, text = index)

        renderer.set_property("ellipsize", ellipsize)
        column.set_expand(True)

        return column

    def _is_search_mismatch(self, model, column: int, key: str, itr) -> bool:
        """ Gtk expects False on a match. Looks through both the path and preview. """
        return not key.lower() in " ".join( model[itr] ).lower()

    def _on_focus_out_event(self, widget, eve):
        self.hide()

    def _on_hide(self, widget):
        self._clear_timeout()
        if self.get_focus_on_map(): return

        # Note: The window stays marked as one not to focus after a notice, so
        #       the next popup needs a new one.
        self.set_focus_on_map(True)
        self.unrealize()

    def _on_notice_timeout(self) -> bool:
        self._timeout_id = None
        self.hide()

        return False

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        self._on_select( self._locations[ path.get_indices()[0] ] )

        # Note: Selecting can end in 'show_message', which clears the locations.
        #       Hiding first would let the late focus loss close that message.
        if not self._locations: return
        self.hide()

    def show_locations(self, title: str, rows: list[tuple], on_select: callable):
        """ Rows are tuples of: label, preview, location """
        self._clear_timeout()

        self._on_select = on_select
        self._locations = [ location for label, preview, location in rows ]

        self.store.clear()
        for label, preview, location in rows:
            self.store.append([ label, preview ])

        self.title_lbl.set_text(f"{title} ({len(rows)})")
        self.scroll_win.show()
        self.show()

        self.tree_view.set_cursor( Gtk.TreePath.new_first() )
        self.tree_view.grab_focus()

    def show_notice(self, message: str):
        """ For what the user didn't ask for. Must not get in the way of typing. """
        self.set_focus_on_map(False)
        self.show_message(message)

        self._timeout_id = GLib.timeout_add(NOTICE_TIMEOUT, self._on_notice_timeout)

    def show_message(self, message: str):
        self._clear_timeout()
        self._locations = []

        self.store.clear()
        self.title_lbl.set_text(message)
        self.scroll_win.hide()
        self.show()

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
