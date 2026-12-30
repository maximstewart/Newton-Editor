# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from .log_entry import LogEntry



MAX_ENTRIES: int = 1000
MAX_TOOLTIP: int = 2000



class LogList(Gtk.ScrolledWindow):
    """ Lists log entries, newest at the bottom. Control + c copies the selected. """

    def __init__(self):
        super(LogList, self).__init__()

        self._is_following: bool = True
        self._idle_id: int       = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_hexpand(True)

    def _setup_signals(self):
        self.get_vadjustment().connect("value-changed", self._on_scrolled)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        # Time, level, color, source, message, tooltip, LogEntry
        self.store     = Gtk.ListStore(str, str, str, str, str, str, object)
        self.tree_view = Gtk.TreeView(model = self.store)

        self.tree_view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.tree_view.set_tooltip_column(5)
        self.tree_view.set_search_column(4)
        self.tree_view.append_column( self._create_column("Time", 0) )
        self.tree_view.append_column( self._create_column("Level", 1) )
        self.tree_view.append_column( self._create_column("Source", 3) )
        self.tree_view.append_column( self._create_column("Message", 4) )

        self.add(self.tree_view)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.tree_view.connect("key-press-event", self._on_key_press)
        self.tree_view.connect("size-allocate", self._on_size_allocate)

    def _create_column(self, title: str, column_id: int) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn(title, renderer, text = column_id)

        if title == "Level":
            column.add_attribute(renderer, "foreground", 2)

        if title == "Message":
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            column.set_expand(True)

        column.set_resizable(True)

        return column

    def _on_scrolled(self, adjustment):
        # Note: Adding rows and showing the list the first time move things around
        #       too, which isn't the user scrolling.
        if self._idle_id or not self.get_mapped() or not adjustment.get_page_size():
            return

        end                = adjustment.get_upper() - adjustment.get_page_size()
        self._is_following = adjustment.get_value() >= end - 1

    def _on_size_allocate(self, tree_view, allocation):
        # Note: Rows only get their height after being added, which ends up here.
        self._queue_scroll()

    def _on_key_press(self, tree_view, eve) -> bool:
        if not eve.state & Gdk.ModifierType.CONTROL_MASK:   return False
        if not Gdk.keyval_to_lower(eve.keyval) == Gdk.KEY_c: return False

        self._copy_selected()
        return True

    def add_entry(self, entry: LogEntry):
        self._queue_scroll()

        name, color = entry.severity
        text        = entry.message.strip()[:MAX_TOOLTIP]

        self.store.append([
            f"{entry.time:%H:%M:%S}", name, color, entry.source,
            entry.summary, GLib.markup_escape_text(text), entry
        ])

        if len(self.store) > MAX_ENTRIES:
            self.store.remove( self.store.get_iter_first() )

    def clear(self):
        self.store.clear()
        self._is_following = True

    def focus(self):
        self.tree_view.grab_focus()

    def tear_down(self):
        if self._idle_id: GLib.source_remove(self._idle_id)
        self._idle_id = None

        self.destroy()

    def _queue_scroll(self):
        if self._idle_id: return
        self._idle_id = GLib.idle_add(self._scroll_to_end)

    def _scroll_to_end(self) -> bool:
        self._idle_id = None
        if not self._is_following: return False

        adjustment = self.get_vadjustment()
        adjustment.set_value( adjustment.get_upper() - adjustment.get_page_size() )

        return False

    def _copy_selected(self):
        model, paths = self.tree_view.get_selection().get_selected_rows()
        if not paths: return

        text = "\n".join( str(model[path][6]) for path in paths )
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)
