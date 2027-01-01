# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .completion_case import CompletionCase



class CompletionKeys(CompletionCase, KeysCase):
    def setUp(self):
        super(CompletionKeys, self).setUp()
        self.app.view.grab_focus()
        self.app.wait(100)

    def test_typing_and_taking(self):
        self.tell("value_1", "value_2", "value_10")
        self.type("va")
        self.assert_shown("value_1", "value_10", "value_2")
        self.type("lue_1")
        self.assert_shown("value_1", "value_10")
        self.press("BackSpace")
        self.assert_shown("value_1", "value_10", "value_2")
        self.assertEqual( len( self.get_requests() ), 1 )

        self.press("Down", "Return")
        self.assert_text("a = 1\nvalue_10\nb = 2\n")
        self.app.wait(300)
        self.assertEqual( self.get_shown(), [] )

    def test_typing_on_after_taking(self):
        self.tell("value", "value_2")
        self.type("va")
        self.assert_shown("value", "value_2")
        self.press("Return")
        self.app.wait(500)
        self.assertEqual( self.get_shown(), [] )
        self.type("_")
        self.assert_shown("value_2")

    def test_after_a_dot(self):
        self.type("a.")
        self.assert_shown("other", "value_1", "value_2")
        self.type("o")
        self.assert_shown("other")
        self.press("Return")
        self.assert_text("a = 1\na.other\nb = 2\n")

    def test_shortcut(self):
        self.press("ctrl+space")
        self.assert_shown("other", "value_1", "value_2")
        self.press("Escape")
        self.assert_shown()
        self.assert_text("a = 1\n\nb = 2\n")
