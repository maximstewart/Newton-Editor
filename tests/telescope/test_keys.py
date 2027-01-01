# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from ..harness.requirements import RIPGREP
from .case import TelescopeMixin



TOGGLE: str = "ctrl+b"
TEXT: str   = "l0\nl1\nfind_me here\n"



class TelescopeKeys(TelescopeMixin, KeysCase):
    plugins  = ["telescope", "telescope_buffers", "telescope_files", "telescope_ripgrep"]
    requires = [RIPGREP]

    def setUp(self):
        super(TelescopeKeys, self).setUp()

        self.addCleanup(self.hide)
        # Note: It'd open in what the test before had shown last.
        self.app.unload_plugin("telescope")
        self.app.load_plugin("telescope")
        self.app.wait_for(lambda: len( self.telescope.get_modes() ) == 3, "the searches")
        self.write_project({ "start.py": "x = 1\n", "target.py": TEXT })
        self.app.open(self.folder / "start.py")
        self.app.view.grab_focus()

    def open_telescope(self):
        self.press(TOGGLE)
        self.app.wait_for(self.telescope.is_active, "Telescope to get the focus")

    def switch_to(self, mode: str):
        for _ in self.telescope.get_modes():
            if self.mode == mode: return
            self.press("ctrl+Right")

        self.fail(f"Didn't get to {mode}")


    def test_opening_and_closing(self):
        self.open_telescope()
        self.assertEqual(self.mode, "buffers")
        self.assertTrue( self.telescope.search_entry.entry.is_focus() )

        size   = self.telescope.get_size()
        parent = self.app.window.get_size()
        for part, whole in zip(size, parent): self.assertAlmostEqual(part, whole * 0.75, delta = 3)

        for key in [TOGGLE, "Escape"]:
            if not self.mode: self.open_telescope()
            self.press(key)
            self.app.wait_for(self.app.window.is_active, "the editor to get the focus")
            self.assertEqual(self.mode, "")
            self.assertIs( self.app.window.get_focus(), self.app.view )

        self.assert_text("x = 1\n")

    def test_losing_focus_closes(self):
        self.open_telescope()
        self.app.window.present()
        self.app.wait_for(lambda: not self.mode, "it to close")

    def test_switching_modes(self):
        self.open_telescope()
        seen = [self.mode]
        for key in ["ctrl+Right", "ctrl+Right", "ctrl+Right", "ctrl+Left"]:
            self.press(key)
            seen.append(self.mode)

        self.assertEqual(seen, ["buffers", "files", "text", "buffers", "text"])

    def test_staying_on_the_last_mode(self):
        for mode in ["files", "text"]:
            self.open_telescope()
            self.switch_to(mode)
            self.press(TOGGLE)
            self.app.wait_for(self.app.window.is_active, "the editor to get the focus")
            self.assertEqual(self.mode, "", "It should close in any of them")

            self.open_telescope()
            self.assertEqual(self.mode, mode)
            self.press("Escape")
            self.app.wait_for(self.app.window.is_active, "the editor to get the focus")

        # Note: The first one again if it's gone.
        self.app.unload_plugin("telescope_ripgrep")
        self.open_telescope()
        self.assertEqual(self.mode, "buffers")
        self.press(TOGGLE)
        self.app.load_plugin("telescope_ripgrep")

    def test_typing(self):
        self.open_telescope()
        self.switch_to("files")
        self.type("targ")
        self.assert_labels("target.py")

        entry = self.telescope.search_entry.entry
        self.press("Left", "Left")
        self.assertEqual(entry.get_position(), 2)
        self.press("ctrl+shift+Left")
        self.assertTrue( entry.get_selection_bounds() )
        self.press("ctrl+Tab")
        self.assertTrue( entry.is_focus() )
        self.assertEqual(self.mode, "files")

    def test_opening_a_result(self):
        self.open_telescope()
        self.switch_to("text")
        self.type("find_me")
        self.assert_labels("target.py:3")
        self.press("Return")
        self.app.wait(300)
        self.assert_opened(self.folder / "target.py", 2)
        self.assert_text(TEXT)
