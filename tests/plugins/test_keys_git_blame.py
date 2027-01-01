# Python imports

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from ..harness.cases import KeysCase
from .git_blame_mixin import ALICE, GitBlameMixin



TOGGLE: str = "ctrl+shift+b"
TEXT: str   = "def f():\n    return 1\n\nx = f()\n"



class GitBlameKeys(GitBlameMixin, KeysCase):
    plugins = ["code_fold", "git_blame"]

    def test_toggling_and_clicking(self):
        self.git("init")
        self.app.open( self.commit("a.py", TEXT) )
        self.app.view.grab_focus()
        self.press(TOGGLE)
        shown  = f"3/21/26 {ALICE}"
        self.assert_soon(self.get_shown, [shown, shown, shown, shown, ""])
        self.app.wait(200)

        view   = self.app.view
        # Note: The first line can be folded, which is for clicks at its arrow.
        place  = view.get_iter_location( self.app.buffer.get_start_iter() )
        _, top = view.buffer_to_window_coords(
            Gtk.TextWindowType.WIDGET, place.x, place.y + place.height // 2
        )
        self.click(view, 20, top)
        self.assertEqual(
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text(),
            self.git("rev-parse", "HEAD")
        )
        self.assert_text(TEXT)
        self.assertTrue( view.is_focus() )

        self.press(TOGGLE)
        self.assertIsNone( self.get_shown() )
