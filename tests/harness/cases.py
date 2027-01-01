# Python imports
import subprocess
import tempfile
import unittest

from pathlib import Path

# Lib imports

# Application imports
from .app import App
from .requirements import Requirement, find_missing, get_hint



class NewtonCase(unittest.TestCase):
    """
        Tests in a running Newton. Each one starts with a single empty file and a folder
        of its own, and fails if Newton logs an error that it didn't expect.
    """

    # Note: Loaded in this order for the tests of the class.
    plugins: list[str]          = []
    requires: list[Requirement] = []

    @classmethod
    def setUpClass(cls):
        missing = find_missing(cls.requires)
        if missing: raise unittest.SkipTest( f"it needs:\n{get_hint(missing)}" )

        cls.app = App.get()
        for name in cls.plugins: cls.app.load_plugin(name)

    @classmethod
    def tearDownClass(cls):
        for name in reversed(cls.plugins): cls.app.unload_plugin(name)

    def setUp(self):
        self.folder: Path = Path( tempfile.mkdtemp(dir = Path.home()) )
        # Note: These run last to first, after those that tests add.
        self.addCleanup(self._check_errors)
        self.addCleanup(self.app.close_files)
        self.app.focus( self.app.get_views()[0] )
        # Note: Another test could have failed before loading one again.
        for name in self.plugins: self.app.load_plugin(name)

    def _check_errors(self):
        messages = list(self.app.errors.messages)
        self.app.errors.messages.clear()
        self.assertEqual(messages, [], "Newton logged errors")

    def expect_error(self, text: str):
        """ Takes back an error that the test caused on purpose. """
        messages = self.app.errors.messages
        found    = next( (message for message in messages if text in message), None )

        self.assertIsNotNone(found, f"No error about {text!r}: {messages}")
        messages.remove(found)

    def write(self, name: str, content: str | bytes = "") -> Path:
        """ Makes a file in the test's folder, with the folders it's in. """
        path = self.folder / name
        path.parent.mkdir(parents = True, exist_ok = True)
        path.write_bytes( content.encode() if isinstance(content, str) else content )

        return path

    def write_project(self, files: dict[str, str | bytes]) -> Path:
        """ Same for many, in a folder that counts as a project. """
        (self.folder / ".git").mkdir(exist_ok = True)
        for name, content in files.items(): self.write(name, content)

        return self.folder

    def undo(self):
        self.app.buffer.undo()

    def assert_soon(self, get: callable, expected: any):
        """ That it's what we expect, or gets to be that within a few seconds. """
        try:
            self.app.wait_for(lambda: get() == expected)
        except AssertionError:
            self.assertEqual( get(), expected )

        self.app.step()

    def assert_text(self, text: str):
        self.assertEqual(self.app.text, text)

    def assert_one_undo(self, before: str, after: str):
        """ For something that was just done. """
        self.assert_text(after)
        self.undo()
        self.assertEqual(self.app.text, before, "One undo should take all of it back")
        self.app.buffer.redo()
        self.assertEqual(self.app.text, after, "Redo should do all of it again")



class KeysCase(NewtonCase):
    """
        Tests with real keys and clicks. Their module's name has to start with
        'test_keys', as they only work on an X display.
    """

    def setUp(self):
        super(KeysCase, self).setUp()

        self.app.window.present()
        self.app.wait_for(self.app.window.is_active, "the window to get the focus")
        self.app.view.grab_focus()
        self.app.wait(100)

    def press(self, *keys: str):
        """ Such as 'Return', or 'ctrl+i'. """
        for key in keys:
            *modifiers, name = key.split("+")
            # Note: The editor's shortcuts run as the key is let go of, which has to be
            #       before the modifiers are.
            down = [ part for modifier in modifiers for part in ("keydown", modifier) ]
            up   = [ part for modifier in modifiers for part in ("keyup", modifier) ]
            self._run_xdotool(*down, "key", name, *up)

    def type(self, text: str):
        self._run_xdotool("type", "--delay", "15", text)

    def click(self, widget, x: int, y: int, count: int = 1):
        """ At a place in the widget. """
        self._run_xdotool(
            "mousemove", *self._to_screen(widget, x, y),
            "click", "--repeat", str(count), "--delay", "60", "1"
        )

    def drag(self, widget, x: int, y: int, distance: int):
        """ To the right, from a place in the widget. """
        self._run_xdotool("mousemove", *self._to_screen(widget, x, y), "mousedown", "1")
        # Note: In two steps, as Gtk needs some movement to take it as dragging.
        for part in [distance // 2, distance]:
            self._run_xdotool( "mousemove", *self._to_screen(widget, x + part, y) )

        self._run_xdotool("mouseup", "1")

    def _to_screen(self, widget, x: int, y: int) -> tuple[str, str]:
        window_x, window_y = widget.translate_coordinates(widget.get_toplevel(), x, y)
        _, left, top       = widget.get_toplevel().get_window().get_origin()

        return str(left + window_x), str(top + window_y)

    def _run_xdotool(self, *args: str):
        process = subprocess.Popen([ "xdotool", *args ])
        self.app.wait_for(lambda: process.poll() is not None, "xdotool")
        self.app.wait(150)
        self.app.step()
