# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk
from gi.repository import Pango

# Application imports
from ..dto import SessionState



class Toolbar(Gtk.Box):
    """
        Top row:    Tabs of the panel, and how the program is doing.
        Bottom row: What to start, and the controls of the program.
    """

    def __init__(self):
        super(Toolbar, self).__init__()

        self._on_action: callable = None
        self._on_select: callable = None
        self._is_updating: bool   = False
        self._can_step_out: bool  = True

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
        self.status_row     = Gtk.Box()
        controls_row        = Gtk.Box()

        self.configurations = Gtk.ComboBoxText()
        self.edit_bttn      = Gtk.Button(label = "Edit")
        self.start_bttn     = Gtk.Button(label = "Start")
        self.pause_bttn     = Gtk.Button(label = "Pause")
        self.stop_bttn      = Gtk.Button(label = "Stop")
        self.step_over_bttn = Gtk.Button(label = "Step Over")
        self.step_into_bttn = Gtk.Button(label = "Step Into")
        self.step_out_bttn  = Gtk.Button(label = "Step Out")
        self.status_lbl     = Gtk.Label()
        self.hide_bttn      = Gtk.Button(label = "X")

        for widget, tooltip in {
            self.configurations: "What to start",
            self.edit_bttn:      "Edit the project's configurations",
            self.pause_bttn:     "Stop where the program is right now",
            self.stop_bttn:      "End the program",
            self.step_over_bttn: "Run this line",
            self.step_into_bttn: "Go into what this line calls",
            self.step_out_bttn:  "Run until this function is done"
        }.items():
            widget.set_tooltip_text(tooltip)

        for renderer in self.configurations.get_cells():
            renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
            renderer.set_property("width-chars", 16)

        for bttns in [
            [self.configurations, self.edit_bttn],
            [self.start_bttn, self.pause_bttn, self.stop_bttn],
            [self.step_over_bttn, self.step_into_bttn, self.step_out_bttn]
        ]:
            box = Gtk.Box()
            box.get_style_context().add_class("linked")
            for bttn in bttns: box.add(bttn)

            controls_row.pack_start(box, False, False, 3)

        self.status_lbl.set_xalign(0.0)
        self.status_lbl.set_ellipsize(Pango.EllipsizeMode.END)

        self.status_row.pack_start(self.status_lbl, True, True, 5)
        self.status_row.pack_start(self.hide_bttn, False, False, 0)

        self.add(self.status_row)
        self.add(controls_row)

        self._setup_widget_signals()
        self.show_configurations([], -1)
        self.show_state(SessionState.ENDED, "")

    def _setup_widget_signals(self):
        for bttn, action in {
            self.edit_bttn:      "edit",
            self.start_bttn:     "start",
            self.pause_bttn:     "pause",
            self.stop_bttn:      "stop",
            self.step_over_bttn: "step_over",
            self.step_into_bttn: "step_into",
            self.step_out_bttn:  "step_out",
            self.hide_bttn:      "hide"
        }.items():
            bttn.connect("clicked", self._on_clicked, action)
        self.configurations.connect("changed", self._on_configuration_changed)

    def _on_clicked(self, widget, action: str):
        self._on_action(action)

    def _on_configuration_changed(self, widget):
        if not self._is_updating: self._on_select( widget.get_active() - 1 )

    def set_callbacks(self, on_action: callable, on_select: callable):
        """
            'on_action' gets the name of what the user wants. 'on_select' gets the
            index of the configuration, which is -1 for the current file.
        """
        self._on_action = on_action
        self._on_select = on_select

    def add_switcher(self, switcher: Gtk.StackSwitcher):
        self.status_row.pack_start(switcher, False, False, 0)
        self.status_row.reorder_child(switcher, 0)

    def show_configurations(self, names: list[str], index: int):
        self._is_updating = True

        self.configurations.remove_all()
        for name in ["Current file", *names]:
            self.configurations.append_text(name)

        self.configurations.set_active(index + 1)
        self._is_updating = False

    def set_can_step_out(self, can_step_out: bool):
        self._can_step_out = can_step_out

    def show_state(self, state: SessionState, message: str):
        is_stopped = state == SessionState.STOPPED

        self.start_bttn.set_label("Resume" if is_stopped else "Start")
        self.start_bttn.set_tooltip_text(
            "Run until the next breakpoint" if is_stopped else "Debug what's picked on the left"
        )
        self.start_bttn.set_sensitive( state in [SessionState.STOPPED, SessionState.ENDED] )
        self.pause_bttn.set_sensitive(state == SessionState.RUNNING)
        self.stop_bttn.set_sensitive(not state == SessionState.ENDED)

        for bttn in [self.step_over_bttn, self.step_into_bttn, self.step_out_bttn]:
            bttn.set_sensitive(is_stopped)

        if not self._can_step_out: self.step_out_bttn.set_sensitive(False)

        self.show_message(message)

        # Note: Gtk takes the focus from what gets disabled, so stepping on with
        #       the keyboard would need the mouse first.
        window = self.get_toplevel()
        if is_stopped and window.is_toplevel() and not window.get_focus():
            self.step_over_bttn.grab_focus()

    def show_message(self, message: str):
        # Note: Exceptions can have several lines.
        self.status_lbl.set_text( message.strip().split("\n")[0] )
        self.status_lbl.set_tooltip_text(message or None)
