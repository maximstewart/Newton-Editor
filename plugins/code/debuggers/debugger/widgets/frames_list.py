# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import Frame



class FramesList(Gtk.Box):
    """ The call stack of a thread, with the latest call on top. """

    def __init__(self):
        super(FramesList, self).__init__()

        self._on_select_frame: callable  = None
        self._on_select_thread: callable = None
        self._is_updating: bool          = False

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.VERTICAL)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.threads   = Gtk.ComboBoxText()
        scroll_win     = Gtk.ScrolledWindow()
        # Name, location, path, Frame
        self.store     = Gtk.ListStore(str, str, str, object)
        self.tree_view = Gtk.TreeView(model = self.store)

        self.tree_view.set_headers_visible(False)
        self.tree_view.set_tooltip_column(2)
        self.tree_view.set_search_column(0)
        self.tree_view.append_column( self._create_column(0) )
        self.tree_view.append_column( self._create_column(1) )

        scroll_win.set_vexpand(True)
        scroll_win.add(self.tree_view)

        self.add(self.threads)
        self.add(scroll_win)

        self._setup_widget_signals()

        # Note: Most programs have a single thread, so it's shown once needed.
        self.threads.set_no_show_all(True)

    def _setup_widget_signals(self):
        self.threads.connect("changed", self._on_thread_changed)
        self.tree_view.get_selection().connect("changed", self._on_selection_changed)

    def _create_column(self, column_id: int) -> Gtk.TreeViewColumn:
        renderer = Gtk.CellRendererText()
        column   = Gtk.TreeViewColumn("", renderer, text = column_id)

        renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
        column.set_expand(True)

        return column

    def set_callbacks(self, on_select_frame: callable, on_select_thread: callable):
        self._on_select_frame  = on_select_frame
        self._on_select_thread = on_select_thread

    def show_threads(self, threads: dict[int, str], thread_id: int):
        self._is_updating = True

        self.threads.remove_all()
        for _id, name in threads.items():
            self.threads.append( str(_id), name )

        self.threads.set_active_id( str(thread_id) )
        self.threads.set_visible( len(threads) > 1 )

        self._is_updating = False

    def show_frames(self, frames: list[Frame], selected: Frame):
        self._is_updating = True

        self.store.clear()
        for frame in frames:
            name  = os.path.basename(frame.path) or (frame.source_name if frame.address else "")
            place = f"{name}:{frame.line + 1}" if name else ""
            self.store.append([ frame.name, place, frame.path or frame.name, frame ])

        if selected:
            path = Gtk.TreePath( frames.index(selected) )
            self.tree_view.set_cursor(path, None, False)

        self._is_updating = False

    def clear(self):
        self.show_threads({}, None)
        self.show_frames([], None)

    def _on_thread_changed(self, widget):
        if self._is_updating or not widget.get_active_id(): return
        self._on_select_thread( int( widget.get_active_id() ) )

    def _on_selection_changed(self, selection):
        if self._is_updating: return

        model, itr = selection.get_selected()
        if itr: self._on_select_frame( model[itr][3] )
