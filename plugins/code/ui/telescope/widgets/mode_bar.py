# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Pango', '1.0')

from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto.search_mode import SearchMode



class ModeBar(Gtk.Box):
    """ A button per search, and the folder that gets searched. """

    def __init__(self):
        super(ModeBar, self).__init__()

        self._on_select: callable                 = None
        self._buttons: dict[str, Gtk.RadioButton] = {}

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.HORIZONTAL)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.button_box = Gtk.Box()
        self.root_lbl   = Gtk.Label()

        self.button_box.get_style_context().add_class("linked")
        self.root_lbl.set_ellipsize(Pango.EllipsizeMode.START)
        self.root_lbl.set_xalign(1.0)

        self.pack_start(self.button_box, False, False, 0)
        self.pack_end(self.root_lbl, True, True, 5)

    def set_callback(self, on_select: callable):
        self._on_select = on_select

    def set_modes(self, modes: list[SearchMode]):
        for button in self._buttons.values():
            button.destroy()

        self._buttons = {}
        group         = None
        for mode in modes:
            group = Gtk.RadioButton.new_with_label_from_widget(group, mode.title)

            group.set_mode(False)
            # Note: The query must keep the focus.
            group.set_can_focus(False)
            group.set_focus_on_click(False)
            group.set_tooltip_text(mode.binding or None)
            group.connect("toggled", self._on_toggled, mode.name)
            self.button_box.add(group)

            self._buttons[mode.name] = group

        self.button_box.show_all()

    def select(self, name: str):
        self._buttons[name].set_active(True)

    def show_root(self, root: str):
        self.root_lbl.set_text(root)

    def _on_toggled(self, button, name: str):
        if button.get_active(): self._on_select(name)
