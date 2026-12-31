# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports



class ClientTab(Gtk.Box):
    """ The name of a language, and how its client is doing. """

    def __init__(self, lang_id: str):
        super(ClientTab, self).__init__()

        self._lang_id: str = lang_id

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()

        self.show_all()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.VERTICAL)
        self.set_border_width(4)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        # Note: As wide as the longest status, so that the tabs don't change size.
        name              = Gtk.Label(label = self._lang_id, xalign = 0)
        self.status_label = Gtk.Label(label = "Not started", xalign = 0, width_chars = 11)

        self.status_label.get_style_context().add_class("dim-label")

        self.add(name)
        self.add(self.status_label)

    def set_status(self, status: str):
        self.status_label.set_text(status)
