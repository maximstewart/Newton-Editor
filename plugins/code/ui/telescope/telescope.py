# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .mixins.telescope_mixin import TelescopeMixin
from .dto.search_mode import SearchMode

from .widgets.mode_bar import ModeBar
from .widgets.preview import Preview
from .widgets.result_list import ResultList
from .widgets.search_entry import SearchEntry

from .searches.base_search import BaseSearch
from .searches.list_search import ListSearch
from .searches.live_search import LiveSearch

from .key_handler import KeyHandler



class Telescope(Gtk.Dialog, TelescopeMixin):
    """
        Runs the searches that plugins registered, and lets the user pick a result.

        Up and Down select. Enter opens. Control + Left and Right switch the
        search. Escape, losing focus, and the key that opened it close.
    """

    def __init__(self):
        super(Telescope, self).__init__()

        self._modes: dict[str, SearchMode] = {}
        self._mode: SearchMode             = None
        self._search: BaseSearch           = None
        self._root: str                    = ""
        self._keys: KeyHandler             = KeyHandler(self)

        self._on_open: callable            = None
        self._parent                       = None
        self._size_allocate_id: int        = None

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
        self.connect("key-press-event", self._keys.on_press)
        self.connect("key-release-event", self._keys.on_release)
        self.connect("hide", self._on_hide)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        content_area      = self.get_content_area()
        self.paned        = Gtk.Paned()

        self.mode_bar     = ModeBar()
        self.result_list  = ResultList()
        self.preview      = Preview()
        self.search_entry = SearchEntry()

        self._live_search = LiveSearch(self.result_list, self.search_entry)
        self._list_search = ListSearch(self.result_list, self.search_entry)

        self.paned.pack1(self.result_list, True, False)
        self.paned.pack2(self.preview, True, False)

        content_area.add(self.mode_bar)
        content_area.add(self.paned)
        content_area.add(self.search_entry)

        self._setup_widget_signals()

        content_area.show_all()

    def set_callbacks(self, on_open: callable, get_buffer: callable):
        self._on_open = on_open
        self.preview.set_callback(get_buffer)

    def map_parent(self, parent):
        self._parent           = parent
        self._size_allocate_id = parent.connect("size-allocate", self._on_parent_resize)

        self.set_transient_for(parent)

    def tear_down(self):
        self.hide()
        self._parent.disconnect(self._size_allocate_id)
        self.preview.tear_down()
        self.destroy()

    def get_modes(self) -> list[SearchMode]:
        # Note: Plugins load in any order.
        return sorted(self._modes.values(), key = lambda mode: mode.title)

    def add_mode(self, mode: SearchMode):
        self._modes[mode.name] = mode
        self._update_mode_bar()

    def remove_mode(self, name: str):
        if self._mode is self._modes[name]:
            self.hide()
            self._mode = None

        del self._modes[name]
        self._update_mode_bar()

    def toggle(self, name: str, root: str):
        if self.is_showing(name):
            self.hide()
            return

        self.open(name, root)

    def toggle_last(self, root: str):
        """ Opens in the search that was shown last, or else the first one. """
        if self.is_visible():
            self.hide()
            return

        modes = self.get_modes()
        if not modes: return

        self.open( (self._mode or modes[0]).name, root )

    def is_showing(self, name: str) -> bool:
        return bool(self.is_visible() and self._mode and self._mode.name == name)

    def show_next_mode(self, step: int):
        names = [ mode.name for mode in self.get_modes() ]
        index = names.index(self._mode.name) + step

        self.show_mode( names[index % len(names)] )

    def show_mode(self, name: str):
        if not self.is_visible(): return
        if self._mode and self._mode.name == name: return

        self._clear_search()

        self._mode   = self._modes[name]
        self._search = self._live_search if self._mode.is_live else self._list_search

        self.mode_bar.select(name)
        self._search.start(self._mode, self._root)

    def activate_selected(self):
        item = self.result_list.get_selected()
        if not item: return

        mode     = self._mode
        activate = getattr(mode.handler, "activate", None)

        self.hide()
        if activate and activate(item): return
        self._on_open(item)

    def open(self, name: str, root: str):
        self._clear_search()

        self._root = root
        self._mode = None

        # Note: The main window may not have changed its size since we were loaded.
        self._fit_to_parent()
        self.mode_bar.show_root( root.replace(os.path.expanduser("~"), "~", 1) )
        self.show()
        self.search_entry.focus()
        self.show_mode(name)
