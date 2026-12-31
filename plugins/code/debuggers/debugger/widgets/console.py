# Python imports
import os

# Lib imports
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Vte', '2.91')

from gi.repository import GLib
from gi.repository import Gtk
from gi.repository import Vte

# Application imports



SCROLLBACK: int = 10000



class Console(Gtk.ScrolledWindow):
    """ The terminal that the program runs in. """

    def __init__(self):
        super(Console, self).__init__()

        self._on_ended: callable = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        self.set_hexpand(True)
        self.set_vexpand(True)

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        self.terminal = Vte.Terminal()

        self.terminal.get_style_context().add_class("vte-widget")
        self.terminal.set_clear_background(False)
        self.terminal.set_scrollback_lines(SCROLLBACK)
        self.terminal.set_scroll_on_output(True)
        self.terminal.set_audible_bell(False)

        self.add(self.terminal)

        self._setup_widget_signals()

    def _setup_widget_signals(self):
        self.terminal.connect("child-exited", self._on_child_exited)

    def clear(self):
        self.terminal.reset(True, True)

    def write(self, text: str):
        self.terminal.feed( text.replace("\r\n", "\n").replace("\n", "\r\n").encode() )

    def run(self, command: dict, on_started: callable, on_ended: callable = None):
        """
            The command has 'args', and maybe 'cwd' and 'env'. 'on_started' gets
            the process id, and an error or an empty text. 'on_ended' gets the
            exit code.
        """
        self._on_ended = on_ended

        environment = { **os.environ, "TERM": "xterm-256color" }
        for name, value in (command.get("env") or {}).items():
            # Note: The protocol has it that those without a value are to be unset.
            environment.pop(name, None)
            if not value is None: environment[name] = value

        def on_spawned(terminal, process_id: int, error, *data):
            on_started( process_id, error.message if error else "" )

        self.terminal.spawn_async(
            Vte.PtyFlags.DEFAULT,
            command.get("cwd") or None,
            command["args"],
            [ f"{name}={value}" for name, value in environment.items() ],
            GLib.SpawnFlags.SEARCH_PATH,
            None, None, -1, None, on_spawned, None
        )

    def _on_child_exited(self, terminal, status: int):
        if not self._on_ended: return

        on_ended       = self._on_ended
        self._on_ended = None
        on_ended( os.waitstatus_to_exitcode(status) )

    def focus(self):
        self.terminal.grab_focus()
