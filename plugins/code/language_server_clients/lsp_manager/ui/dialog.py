# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports
from .client_form import ClientForm



class Dialog(Gtk.Dialog):
    """ Window handling only. What is shown in it lives in ClientForm. """

    def __init__(self):
        super(Dialog, self).__init__()

        self._parent                = None
        self._size_allocate_id: int = None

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

    def _on_delete_event(self, widget, eve) -> bool:
        # Note: Escape would otherwise destroy the dialog.
        self.hide()
        return True

    def _on_parent_resize(self, parent, allocation):
        parent_x,     \
        parent_y      = parent.get_position()
        parent_width, \
        parent_height = parent.get_size()

        if parent_width == 0 or parent_height == 0: return

        width  = int(parent_width  * 0.75)
        height = int(parent_height * 0.75)

        self.resize(width, height)
        self.move(
            parent_x + (parent_width  - width)  // 2,
            parent_y + (parent_height - height) // 2
        )

    def map_parent(self, parent):
        self._parent           = parent
        self._size_allocate_id = parent.connect("size-allocate", self._on_parent_resize)

        self.set_transient_for(parent)

    def unmap_parent(self):
        if not self._parent: return

        self._parent.disconnect(self._size_allocate_id)
        self.set_transient_for(None)

        self._parent           = None
        self._size_allocate_id = None
