# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .completion_case import COMPLETION
from .messages import get_error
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

    def test_late_answers(self):
        """ What's selected meanwhile has to stay, as Enter would take another one. """
        self.server.muted.add(COMPLETION)
        self.type("self.")
        # Note: Each letter of 'self' counts as a word, which the dot then replaces.
        self.server.answer( COMPLETION, error = get_error("cancelled", -32800) )
        self.assert_shown("f()", "value_2()")
        self.press("Down")
        self.app.wait(100)

        self.server.answer( COMPLETION, self.get_list("other", "value_1") )
        self.assert_shown("f()", "value_2()", "other", "value_1")
        self.press("Return")
        self.assert_text( SOURCE[:-1] + "self.value_2\n" )

    def test_late_answers_without_moving(self):
        """ The best entry is the first one, also if that's another one than before. """
        self.app.unload_plugin("symbols_completer")
        self.tell("value_2", "value_3", is_incomplete = True)
        self.type("v")
        self.assert_shown("value_2", "value_3")
        self.tell("value_1", "value_2")
        self.type("a")
        self.assert_shown("value_1", "value_2")
        self.press("Return")
        self.assert_text( SOURCE[:-1] + "value_1\n" )
