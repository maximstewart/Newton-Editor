# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .symbols_case import SOURCE, SymbolsLspCase



class SymbolsKeys(SymbolsLspCase, KeysCase):
    def setUp(self):
        super(SymbolsKeys, self).setUp()
        self.app.view.grab_focus()
        self.app.wait(100)

    def test_typing_and_taking(self):
        self.type("self.v")
        self.assert_shown("value_2()", "value_1")
        self.press("Return")
        self.assert_text( SOURCE[:-1] + "self.value_2\n" )

    def test_taking_from_the_servers(self):
        self.type("self.v")
        self.assert_shown("value_2()", "value_1")
        self.press("Down", "Return")
        self.assert_text( SOURCE[:-1] + "self.value_1\n" )
