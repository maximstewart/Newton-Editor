# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports



class SearchEntry(Gtk.Box):
    """ The query, with how the search is going beside it. """

    def __init__(self):
        super(SearchEntry, self).__init__()

        self._on_changed: callable = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.HORIZONTAL)
        self.set_spacing(10)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.entry      = Gtk.SearchEntry()
        self.status_lbl = Gtk.Label()

        self.pack_start(self.entry, True, True, 0)
        self.pack_end(self.status_lbl, False, False, 5)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.entry.connect("search-changed", lambda widget: self._on_changed())

    def set_callback(self, on_changed: callable):
        self._on_changed = on_changed

    def get_query(self) -> str:
        return self.entry.get_text()

    def show_status(self, message: str):
        self.status_lbl.set_text(message)

    def focus(self):
        """ Also selects the text, so that typing replaces it. """
        self.entry.grab_focus()
