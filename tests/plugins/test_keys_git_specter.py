# Python imports

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from ..harness.cases import KeysCase
from .git_mixin import GitSpecterMixin



TOGGLE: str = "ctrl+shift+g"



class GitSpecterKeys(GitSpecterMixin, KeysCase):
    plugins = ["git_specter"]

    def test_looking_through_commits(self):
        self.addCleanup(self.hide)
        self.git("init")
        self.commit("a.py", "a\n", "First")
        self.app.open( self.commit("a.py", "bcd\n", "Second") )
        self.app.view.grab_focus()

        self.press(TOGGLE)
        self.app.wait_for(self.specter.is_active, "the window to get the focus")
        self.assert_soon( self.get_sides, (["1 -|a"], ["1 +|bcd"]) )

        # Note: Selecting and copying, which must not close it.
        place = self.view.right.get_iter_location( self.view.right.buffer.get_start_iter() )
        x, y  = self.view.right.buffer_to_window_coords(
            Gtk.TextWindowType.WIDGET, place.x + 2, place.y + place.height // 2
        )
        self.click(self.view.right, x, y, 2)
        self.press("ctrl+c")
        self.assertEqual( Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text(), "bcd" )
        self.type("x")

        self.click(self.view.right, x, y)
        self.press("ctrl+shift+Right")
        buffer = self.view.right.buffer
        self.assertTrue( buffer.get_has_selection() )
        self.assertEqual( buffer.get_text(*buffer.get_selection_bounds(), True), "bcd" )
        self.assertTrue( self.view.right.is_focus() )

        self.press("Down")
        self.assert_soon( self.get_sides, (["|"], ["1 +|a"]) )
        self.press("ctrl+Down", "ctrl+Up")
        self.assertTrue( self.specter.is_visible() )

        self.press("ctrl+Left")
        self.assertFalse( self.specter.commit_list.get_visible() )
        self.press("ctrl+Right")
        self.assertTrue( self.specter.commit_list.get_visible() )

        before = self.view.get_position()
        self.drag(self.view, before + 2, 200, -80)
        self.assertAlmostEqual( self.view.get_position(), before - 80, delta = 3 )
        self.assertTrue( self.specter.is_visible() )

        button = self.specter.list_bttn
        self.click(button, 5, 5)
        self.assertFalse( self.specter.commit_list.get_visible() )
        self.click(button, 5, 5)

        self.press(TOGGLE)
        self.app.wait(200)
        self.assertFalse( self.specter.is_visible() )
        self.assertTrue( self.app.view.is_focus() )

        self.press(TOGGLE)
        self.app.wait_for(self.specter.is_active, "the window to get the focus")
        self.press("Escape")
        self.assertFalse( self.specter.is_visible() )
        self.assert_text("bcd\n")
