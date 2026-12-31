# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from ..dto import Breakpoint



ENTRY_WIDTH: int = 32
STYLE: bytes     = b"popover { background: @theme_bg_color; color: @theme_fg_color; }"



class BreakpointPopover(Gtk.Popover):
    """
        Edits a breakpoint. Enter or clicking anywhere else keeps the changes.
        Escape drops them.
    """

    def __init__(self, breakpoint: Breakpoint):
        super(BreakpointPopover, self).__init__()

        self._breakpoint: Breakpoint = breakpoint
        self._is_canceled: bool      = False
        self._on_changed: callable   = None
        self._on_remove: callable    = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        # Note: Newton's own style makes them see-through, but this is over text.
        provider = Gtk.CssProvider()
        provider.load_from_data(STYLE)

        self.get_style_context().add_provider(
            provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
        )

    def _setup_signals(self):
        self.connect("key-press-event", self._on_key_press)
        self.connect("closed", self._on_closed)

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        grid                 = Gtk.Grid(row_spacing = 6, column_spacing = 8, border_width = 10)
        self.enabled_bttn    = Gtk.CheckButton(label = "Enabled")
        self.condition_entry = self._create_entry("total > 10", self._breakpoint.condition)
        self.hits_entry      = self._create_entry("5, >= 5, or % 5", self._breakpoint.hit_condition)
        self.log_entry       = self._create_entry("total is {total}", self._breakpoint.log_message)
        self.remove_bttn     = Gtk.Button(label = "Remove")

        self.enabled_bttn.set_active(self._breakpoint.is_enabled)
        grid.attach(self.enabled_bttn, 0, 0, 1, 1)

        self.remove_bttn.set_halign(Gtk.Align.END)
        grid.attach(self.remove_bttn, 1, 0, 1, 1)

        for row, (title, entry, tooltip) in enumerate([
            ("Condition", self.condition_entry, "Only stop if this is true"),
            ("Hit count", self.hits_entry, "Only stop at these times of getting here"),
            ("Log", self.log_entry, "Write this to the console instead of stopping")
        ], start = 1):
            label = Gtk.Label(label = title, xalign = 0.0)

            label.set_tooltip_text(tooltip)
            entry.set_tooltip_text(tooltip)
            grid.attach(label, 0, row, 1, 1)
            grid.attach(entry, 1, row, 1, 1)

        self.add(grid)
        grid.show_all()

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.remove_bttn.connect("clicked", self._on_remove_clicked)

        for entry in [self.condition_entry, self.hits_entry, self.log_entry]:
            entry.connect("activate", lambda widget: self.popdown())

    def _create_entry(self, example: str, text: str) -> Gtk.Entry:
        entry = Gtk.Entry(text = text, width_chars = ENTRY_WIDTH)
        entry.set_placeholder_text(example)

        return entry

    def set_callbacks(self, on_changed: callable, on_remove: callable):
        """ Both get the breakpoint. """
        self._on_changed = on_changed
        self._on_remove  = on_remove

    def set_supported(self, supports: callable):
        """ Gets the name of a capability, and tells if the server has it. """
        for entry, capability in {
            self.condition_entry: "supportsConditionalBreakpoints",
            self.hits_entry:      "supportsHitConditionalBreakpoints",
            self.log_entry:       "supportsLogPoints"
        }.items():
            if supports(capability): continue

            entry.set_sensitive(False)
            entry.set_placeholder_text("Not supported by this debugger")

    def open(self, widget, place: Gdk.Rectangle):
        """ Points at a place in the widget. """
        self.set_relative_to(widget)
        self.set_pointing_to(place)
        self.set_position(Gtk.PositionType.BOTTOM)
        self.popup()
        self.condition_entry.grab_focus()

    def _on_remove_clicked(self, widget):
        self._is_canceled = True
        self.popdown()
        self._on_remove(self._breakpoint)

    def _on_key_press(self, widget, eve) -> bool:
        if eve.keyval == Gdk.KEY_Escape: self._is_canceled = True
        return False

    def _on_closed(self, widget):
        if not self._is_canceled: self._apply()

        # Note: It's still in use by whoever closed it.
        GLib.idle_add(self.destroy)

    def _apply(self):
        values = {
            "is_enabled":    self.enabled_bttn.get_active(),
            "condition":     self.condition_entry.get_text().strip(),
            "hit_condition": self.hits_entry.get_text().strip(),
            "log_message":   self.log_entry.get_text().strip()
        }
        if all( getattr(self._breakpoint, name) == value for name, value in values.items() ): return

        for name, value in values.items():
            setattr(self._breakpoint, name, value)

        self._on_changed(self._breakpoint)
