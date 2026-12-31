# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .client_tabs import ClientTabs
from .overlay_mixin import OverlayMixin



class Dialog(Gtk.Dialog, OverlayMixin):
    """ Shows the language clients, or how to get one. """

    def __init__(self):
        super(Dialog, self).__init__()

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_modal(True)
        self.set_decorated(False)
        self.set_vexpand(True)
        self.set_hexpand(True)

    def _setup_signals(self):
        self.connect("delete-event", self._on_delete_event)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        content_area   = self.get_content_area()
        header         = Gtk.Box()
        title          = Gtk.Label(label = "Language Clients")
        self.hide_bttn = Gtk.Button(label = "X")
        self.tabs      = ClientTabs()
        self.notice    = Gtk.Label(
            label = "No language clients are loaded. Turn one on in the plugins list."
        )

        header.set_center_widget(title)
        header.pack_end(self.hide_bttn, False, False, 0)
        self.notice.set_vexpand(True)

        content_area.set_border_width(8)
        content_area.set_spacing(8)
        content_area.add(header)
        content_area.add(self.notice)
        content_area.add(self.tabs)
        header.show_all()

        self._setup_widget_signals()
        self._update_notice()

    def _setup_widget_signals(self):
        self.hide_bttn.connect("clicked", lambda widget: self.hide())
        self.tabs.connect("page-added", self._update_notice)
        self.tabs.connect("page-removed", self._update_notice)

    def _update_notice(self, *args):
        has_clients = self.tabs.get_n_pages() > 0

        self.tabs.set_visible(has_clients)
        self.notice.set_visible(not has_clients)
