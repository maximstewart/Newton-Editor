# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .client_form import ClientForm
from .overlay_mixin import OverlayMixin



class Dialog(Gtk.Dialog, OverlayMixin):
    """ Shows the ClientForm. """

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
        content_area = self.get_content_area()
        self.form    = ClientForm()

        self.form.connect("hide-requested", lambda widget: self.hide())

        content_area.set_vexpand(True)
        content_area.set_hexpand(True)
        content_area.add(self.form)
        content_area.show()
