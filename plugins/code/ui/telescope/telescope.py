# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from .fuzzy_filter import FuzzyFilter
from .mode_bar import ModeBar
from .preview import Preview
from .result_list import ResultList
from .search_entry import SearchEntry
from .search_mode import SearchMode
from .search_request import SearchRequest



MAX_ROWS: int       = 1000
MAX_LISTED: int     = 100000
MIN_LIVE_QUERY: int = 2
PAGE_STEP: int      = 10
REFRESH_DELAY: int  = 150



class Telescope(Gtk.Dialog):
    """
        Runs the searches that plugins registered, and lets the user pick a result.

        Up and Down select. Enter opens. Control + Left and Right switch the
        search. Escape, losing focus, and the key of the shown search close.
    """

    def __init__(self):
        super(Telescope, self).__init__()

        self._modes: dict[str, SearchMode] = {}
        self._mode: SearchMode             = None
        self._request: SearchRequest       = None
        self._filter: FuzzyFilter          = FuzzyFilter()
        self._root: str                    = ""
        self._is_searching: bool           = False

        self._on_open: callable            = None
        self._parent                       = None
        self._size_allocate_id: int        = None
        self._timeout_id: int              = None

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
        self.connect("key-press-event", self._on_key_press)
        self.connect("key-release-event", self._on_key_release)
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

        self.paned.pack1(self.result_list, True, False)
        self.paned.pack2(self.preview, True, False)

        content_area.add(self.mode_bar)
        content_area.add(self.paned)
        content_area.add(self.search_entry)

        self._setup_widget_signals()

        content_area.show_all()

    def _setup_widget_signals(self):
        self.mode_bar.set_callback(self._show_mode)
        self.result_list.set_callbacks(self._on_select, self._activate)
        self.search_entry.set_callback(self._on_query_changed)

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

    def add_mode(self, mode: SearchMode):
        self._modes[mode.name] = mode
        self._update_mode_bar()

    def remove_mode(self, name: str):
        is_shown = self._mode is self._modes[name]
        if is_shown:
            self.hide()
            self._mode = None

        del self._modes[name]
        self._update_mode_bar()

    def toggle(self, name: str, root: str):
        if self.is_visible() and self._mode and self._mode.name == name:
            self.hide()
            return

        self.open(name, root)

    def open(self, name: str, root: str):
        self._stop_search()

        self._root = root
        self._mode = None

        # Note: The main window may not have changed its size since we were loaded.
        self._fit_to_parent()
        self.mode_bar.show_root( root.replace(os.path.expanduser("~"), "~", 1) )
        self.show()
        self.search_entry.focus()
        self._show_mode(name)

    def _get_sorted_modes(self) -> list[SearchMode]:
        # Note: Plugins load in any order.
        return sorted(self._modes.values(), key = lambda mode: mode.title)

    def _update_mode_bar(self):
        self.mode_bar.set_modes( self._get_sorted_modes() )
        if self._mode: self.mode_bar.select(self._mode.name)

    def _show_mode(self, name: str):
        if not self.is_visible(): return
        if self._mode and self._mode.name == name: return

        self._stop_search()
        self._mode = self._modes[name]
        self.mode_bar.select(name)

        self._start_search()

    def _show_next_mode(self, step: int):
        names = [ mode.name for mode in self._get_sorted_modes() ]
        index = names.index(self._mode.name) + step

        self._show_mode( names[index % len(names)] )

    def _start_search(self):
        self._stop_search()
        self._filter.clear()
        self.result_list.clear()

        query = self.search_entry.get_query()
        # Note: The fuzzy filter doesn't find what a live search matched on.
        self.result_list.set_marked("" if self._mode.is_live else query)

        if self._mode.is_live and len(query) < MIN_LIVE_QUERY:
            self.search_entry.show_status(f"Type {MIN_LIVE_QUERY} or more letters")
            return

        limit         = MAX_ROWS if self._mode.is_live else MAX_LISTED
        self._request = SearchRequest(query, self._root, limit)
        self._request.set_callbacks(self._on_items, self._on_finish)

        self._is_searching = True
        self.search_entry.show_status("Searching...")
        self._mode.handler.search(self._request)

    def _stop_search(self):
        self._is_searching = False

        if self._timeout_id:
            GLib.source_remove(self._timeout_id)
            self._timeout_id = None

        if not self._request: return

        self._request.cancel()
        self._request = None
        self._mode.handler.stop()

    def _on_query_changed(self):
        if not self.is_visible() or not self._mode: return

        if self._mode.is_live:
            self._start_search()
            return

        # Note: What matches best changed, so start from the top.
        self._refresh(is_kept = False)

    def _on_items(self, items: list[dict]):
        if self._mode.is_live:
            self.result_list.add_items(items)
            return

        self._filter.add(items)

        # Note: Filters everything again, so not on each of a lot of batches.
        if self._timeout_id: return
        self._timeout_id = GLib.timeout_add(REFRESH_DELAY, self._on_refresh_timeout)

    def _on_refresh_timeout(self) -> bool:
        self._timeout_id = None
        self._refresh()

        return False

    def _on_finish(self, message: str):
        self._is_searching = False

        if self._timeout_id:
            GLib.source_remove(self._timeout_id)
            self._timeout_id = None

        if not self._mode.is_live:
            self._refresh()
        else:
            self._show_count( len(self.result_list.store), self._request.is_full )

        if message: self.search_entry.show_status(message)

    def _refresh(self, is_kept: bool = True):
        query        = self.search_entry.get_query()
        items, count = self._filter.find(query, MAX_ROWS)
        selected     = self.result_list.get_selected() if is_kept else None

        if not selected and not query:
            selected = next( (item for item in items if item.get("selected")), None )

        self.result_list.set_marked(query)
        self.result_list.show_items(items, selected)
        self._show_count( count, bool(self._request and self._request.is_full) )

    def _show_count(self, count: int, is_more: bool):
        text = "No results" if not count else f"{count}{'+' if is_more else ''} result{'' if count == 1 else 's'}"
        if count > MAX_ROWS:   text = f"{text}, showing {MAX_ROWS}"
        if self._is_searching: text = "Searching..."

        self.search_entry.show_status(text)

    def _on_select(self, item: dict):
        if not item:
            self.preview.clear()
            return

        self.preview.show_item(item)

    def _activate(self):
        item = self.result_list.get_selected()
        if not item: return

        mode     = self._mode
        activate = getattr(mode.handler, "activate", None)

        self.hide()
        if activate and activate(item): return
        self._on_open(item)

    def _on_hide(self, widget):
        self._stop_search()
        self._filter.clear()
        self.result_list.clear()

    def _on_delete_event(self, widget, eve) -> bool:
        self.hide()
        return True

    def _on_focus_out_event(self, widget, eve):
        self.hide()

    def _on_key_press(self, widget, eve) -> bool:
        pressed    = eve.state & Gtk.accelerator_get_default_mod_mask()
        is_control = pressed == Gdk.ModifierType.CONTROL_MASK

        match eve.keyval:
            case Gdk.KEY_Escape:
                self.hide()
            case Gdk.KEY_Return | Gdk.KEY_KP_Enter:
                self._activate()
            case Gdk.KEY_Up:
                self.result_list.move(-1)
            case Gdk.KEY_Down:
                self.result_list.move(1)
            case Gdk.KEY_Page_Up:
                self.result_list.move(-PAGE_STEP)
            case Gdk.KEY_Page_Down:
                self.result_list.move(PAGE_STEP)
            case Gdk.KEY_Left if is_control:
                self._show_next_mode(-1)
            case Gdk.KEY_Right if is_control:
                self._show_next_mode(1)
            case Gdk.KEY_Tab | Gdk.KEY_ISO_Left_Tab:
                # Note: The focus stays on the query.
                ...
            case _:
                return False

        return True

    def _on_key_release(self, widget, eve) -> bool:
        # Note: The editor opens us on release too, so closing on press would have
        #       it get the release and open us again.
        pressed = eve.state & Gtk.accelerator_get_default_mod_mask()
        if not pressed: return False

        for mode in list( self._modes.values() ):
            keyval, modifiers = Gtk.accelerator_parse(mode.binding)
            if not Gdk.keyval_to_lower(eve.keyval) == keyval: continue
            if not pressed == modifiers: continue

            self.hide() if mode is self._mode else self._show_mode(mode.name)
            return True

        return False

    def _on_parent_resize(self, parent, allocation):
        self._fit_to_parent()

    def _fit_to_parent(self):
        parent_x,     \
        parent_y      = self._parent.get_position()
        parent_width, \
        parent_height = self._parent.get_size()

        if parent_width == 0 or parent_height == 0: return

        width  = int(parent_width  * 0.75)
        height = int(parent_height * 0.75)

        self.resize(width, height)
        self.move(
            parent_x + (parent_width  - width)  // 2,
            parent_y + (parent_height - height) // 2
        )
