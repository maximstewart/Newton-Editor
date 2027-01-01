# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Completion, CompletionRow



WIDTH: int      = 560
MAX_HEIGHT: int = 260



class CompletionPopup(Gtk.Popover):
    """ What fits to what's typed, above the line. The line keeps the focus. """

    def __init__(self):
        super(CompletionPopup, self).__init__()

        self._completion: Completion = None
        # Note: Nothing is selected until the user goes to it.
        self._index: int             = -1
        self._on_take: callable      = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.get_style_context().add_class("command-mode-completion")
        self.set_modal(False)
        self.set_position(Gtk.PositionType.TOP)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        frame          = Gtk.EventBox()
        box            = Gtk.Box(orientation = Gtk.Orientation.VERTICAL)
        self.title_lbl = Gtk.Label(xalign = 0, ellipsize = Pango.EllipsizeMode.START)
        self.more_lbl  = Gtk.Label(xalign = 0)
        self.scroller  = Gtk.ScrolledWindow()
        # Label, detail
        self.store     = Gtk.ListStore(str, str)
        self.tree_view = Gtk.TreeView(model = self.store)
        label          = Gtk.CellRendererText(family = "Monospace", ypad = 1, xpad = 4)
        detail         = Gtk.CellRendererText(
            ellipsize = Pango.EllipsizeMode.END, ypad = 1, xpad = 8
        )

        self.tree_view.append_column( Gtk.TreeViewColumn("", label, text = 0) )
        self.tree_view.append_column( Gtk.TreeViewColumn("", detail, text = 1) )
        self.tree_view.set_headers_visible(False)
        self.tree_view.set_enable_search(False)
        self.tree_view.set_can_focus(False)
        self.tree_view.set_activate_on_single_click(True)

        self.scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroller.add(self.tree_view)

        for lbl in (self.title_lbl, self.more_lbl):
            lbl.set_margin_start(4)
            lbl.set_margin_top(2)
            lbl.set_margin_bottom(2)

        box.set_size_request(WIDTH, -1)
        box.add(self.title_lbl)
        box.add(self.scroller)
        box.add(self.more_lbl)
        # Note: The stylesheet has popovers see-through, and there's code behind it.
        #       It takes a box for that, but not right inside the popover.
        box.get_style_context().add_class("view")
        frame.add(box)
        frame.show_all()
        self.add(frame)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.tree_view.connect("row-activated", self._on_row_activated)

    def _on_row_activated(self, tree_view, path: Gtk.TreePath, column):
        self._index = path.get_indices()[0]
        self._on_take()

    def set_callback(self, on_take: callable):
        """ For when a row was clicked. """
        self._on_take = on_take

    def open(self, completion: Completion):
        self._completion = completion
        self._index      = -1
        hidden           = completion.count - len(completion.rows)

        self.store.clear()
        for row in completion.rows: self.store.append([ row.label, row.detail ])

        self.title_lbl.set_text(completion.title)
        self.title_lbl.set_visible( bool(completion.title) )
        self.more_lbl.set_text(f"... and {hidden} more")
        self.more_lbl.set_visible(hidden > 0)
        self.scroller.get_vadjustment().set_value(0)
        self._fit_to_rows()

        self.show()

    def _fit_to_rows(self):
        # Note: The list only knows its height some time after its rows were set, and
        #       the popup wouldn't get higher then.
        heights = [
            cell.get_preferred_height(self.tree_view).natural_size
            for column in self.tree_view.get_columns() for cell in column.get_cells()
        ]
        space   = self.tree_view.style_get_property("vertical-separator")
        height  = ( max(heights) + space ) * len(self.store)

        self.scroller.set_size_request( -1, min(height, MAX_HEIGHT) )

    def close(self):
        self._completion = None
        self.hide()

    def is_open(self) -> bool:
        return bool(self._completion)

    def has_selected(self) -> bool:
        return self.is_open() and self._index >= 0

    def move(self, step: int):
        """ Past either end, nothing is selected, and then it goes on at the other one. """
        count       = len(self._completion.rows)
        self._index = (self._index + 1 + step) % (count + 1) - 1

        selection   = self.tree_view.get_selection()
        if self._index < 0:
            selection.unselect_all()
            return

        path = Gtk.TreePath(self._index)
        selection.select_path(path)
        self.tree_view.scroll_to_cell(path)

    def get_taken(self) -> tuple[str, CompletionRow]:
        """ The line with the selected row, or the first one, and the row. """
        row = self._completion.rows[ max(self._index, 0) ]
        return self._completion.before + row.text, row
