# Python imports
import html
import re

from types import SimpleNamespace

# Lib imports
from gi.repository import Gdk

# Application imports
from ..harness.cases import NewtonCase



MARKUP        = re.compile("<[^>]*>")
ERROR: str    = "foreground"



class CommandModeMixin:
    """ What tests need for working with command mode. """

    @property
    def mode(self):
        return self.app.get_plugin("command_mode").mode

    @property
    def panel(self):
        return self.mode.panel

    @property
    def line(self) -> str:
        """ What's typed so far. """
        return self.panel.entry.get_text()

    @property
    def prompt(self) -> str:
        """ What's being asked. """
        label = self.panel.prompt_lbl
        return label.get_text() if label.get_visible() else ""

    @property
    def messages(self) -> list[str]:
        """ What's listed above the line. """
        return [
            html.unescape( MARKUP.sub("", row[0]) ).strip() for row in self.panel.output.store
        ]

    @property
    def state(self) -> str:
        return self.app.view.state.name

    @property
    def is_busy(self) -> bool:
        mode = self.mode
        return bool(mode.project._scan or mode._changer.is_busy or mode.shell._process)

    def toggle(self):
        """ As with its key. """
        self.app.view.command.exec("toggle_command_mode")
        self.app.wait(30)
        self.app.step()

    def leave(self):
        if self.app.get_plugin("command_mode"): self.mode.leave()
        self.app.wait(30)

    def start(self, text: str):
        """ Runs a command without waiting for its end. """
        self.panel.set_text(text)
        self.app.step()
        self.panel.entry.emit("activate")

    def run_command(self, text: str, seconds: float = 20):
        self.start(text)
        if self.is_busy: self.app.wait_for(lambda: not self.is_busy, text, seconds)

        self.app.wait(20)
        self.app.step()

    def press(self, *names: str, widget = None):
        """ In the line, unless there is a widget. """
        for name in names:
            event = SimpleNamespace(
                keyval = Gdk.keyval_from_name(name), state = Gdk.ModifierType(0)
            )
            self.panel._on_key_press(widget or self.panel.entry, event)
            self.app.step()

        self.app.wait(20)

    def complete(self, text: str) -> str:
        """ Returns the line after pressing Tab. """
        self.panel.set_text(text)
        self.press("Tab")

        return self.line

    def assert_says(self, text: str):
        """ As the last message. """
        self.assertIn(text, self.messages[-1])

    def assert_error(self, command: str, text: str):
        """ That it's refused with this text, and changes nothing. """
        before = self.app.text
        self.run_command(command)
        self.assert_says(text)
        self.assertIn(ERROR, self.panel.output.store[-1][0], "It should look like an error")
        self.assert_text(before)



class CommandModeCase(CommandModeMixin, NewtonCase):
    """ Each test starts in command mode, with an empty file. """

    plugins = ["command_mode"]

    def setUp(self):
        super(CommandModeCase, self).setUp()

        self.toggle()
        self.addCleanup(self.leave)
