# Python imports

# Lib imports
import cairo

from gi.repository import Gtk

# Application imports
from .case import CommandModeCase



# Note: In pixels.
SIZE: int = 10



class Transparency(CommandModeCase):
    def setUp(self):
        super(Transparency, self).setUp()
        self.addCleanup(self.run_command, f"transparency {self.value}")

    @property
    def value(self) -> int:
        return settings_manager.settings.theming.transparency

    def get_solidity(self) -> float:
        """ How much the background covers, from 0 to 1. """
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
        context = self.app.window.get_child().get_style_context()
        Gtk.render_background(context, cairo.Context(surface), 0, 0, SIZE, SIZE)
        surface.flush()

        # Note: Each pixel is blue, green, red, and alpha.
        return surface.get_data()[3] / 255


    def test_setting(self):
        for text, value in [("20", 20), ("5", 5), ("90%", 90), ("0", 0), ("100", 100)]:
            with self.subTest(text = text):
                self.run_command(f"transparency {text}")
                self.assertEqual(self.value, value)
                self.assertAlmostEqual(self.get_solidity(), value / 100, delta = 0.01)

    def test_asking(self):
        self.run_command("transparency 42")
        self.run_command("transparency")
        self.assert_says("It's 42")
        self.assertEqual(self.value, 42)

    def test_bad_values(self):
        before = self.value
        for text in ["101", "-5", "abc", "1.5", "5 5", "²"]:
            self.assert_error(f"transparency {text}", "a number from 0 to 100")

        self.assertEqual(self.value, before)
