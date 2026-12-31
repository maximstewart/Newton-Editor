# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gtk

# Application imports



class EvaluateBar(Gtk.Box):
    """ Enter evaluates what's written, and the button keeps it as a watch. """

    def __init__(self):
        super(EvaluateBar, self).__init__()

        self._on_evaluate: callable = None
        self._on_watch: callable    = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_orientation(Gtk.Orientation.HORIZONTAL)
        self.get_style_context().add_class("linked")

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.entry      = Gtk.Entry()
        self.watch_bttn = Gtk.Button(label = "Watch")

        self.entry.set_placeholder_text("Evaluate an expression...")
        self.watch_bttn.set_tooltip_text("Evaluate it again on every stop")

        self.pack_start(self.entry, True, True, 0)
        self.pack_start(self.watch_bttn, False, False, 0)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.entry.connect("activate", self._on_activate)
        self.watch_bttn.connect("clicked", self._on_clicked)

    def set_callbacks(self, on_evaluate: callable, on_watch: callable):
        """ Both get the expression. """
        self._on_evaluate = on_evaluate
        self._on_watch    = on_watch

    def _on_activate(self, widget):
        expression = self.entry.get_text().strip()
        if not expression: return

        self._on_evaluate(expression)
        self.entry.select_region(0, -1)

    def _on_clicked(self, widget):
        expression = self.entry.get_text().strip()
        if not expression: return

        self._on_watch(expression)
        self.entry.set_text("")
