# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .test_fallback import FallbackCase



class FallbackKeys(FallbackCase, KeysCase):
    def setUp(self):
        super(FallbackKeys, self).setUp()

        self.stop()
        self.app.view.grab_focus()
        self.app.wait(100)

    def test_keys(self):
        self.press("ctrl+g")
        self.assert_place(self.other, 1)

        self.app.open(self.path)
        self.app.set_cursor(0, 20)
        self.press("ctrl+shift+j")
        self.assert_place(self.path, 3)

    def test_picking(self):
        self.run_command("find_references")
        self.app.wait_for(self.locations.get_visible, "the list")
        self.app.wait(200)
        self.press("Down", "Return")
        self.assert_place(self.other, 1)
        self.assertFalse( self.locations.get_visible() )
