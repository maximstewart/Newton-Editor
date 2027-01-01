# Python imports

# Lib imports

# Application imports
from .symbols_case import SymbolsLspCase



class SymbolsWithLsp(SymbolsLspCase):
    def test_both(self):
        self.insert("self.")
        self.assert_shown("f()", "value_2()", "other", "value_1")
        self.insert("v")
        self.assert_shown("value_2()", "value_1")
        self.assertEqual( self.get_sections(), ["Project Symbols", "LSP Code Completion"] )

    def test_what_servers_add_to_names(self):
        self.tell("value_2(int a)", "value_22()", "f")
        self.insert("self.")
        self.assert_shown("f()", "value_2()", "value_22()")

    def test_only_the_servers(self):
        self.insert("nope.")
        self.assert_shown("other", "value_1", "value_2")
        self.assertEqual( self.get_sections(), ["LSP Code Completion"] )

    def test_without_the_symbols(self):
        self.app.unload_plugin("symbols_completer")
        self.insert("self.")
        self.assert_shown("other", "value_1", "value_2")

    def test_without_a_server(self):
        self._stop_clients()
        self.insert("self.")
        self.assert_shown("f()", "value_2()")
        self.insert("v")
        self.assert_shown("value_2()")

    def test_comments(self):
        self.insert("# self.")
        self.app.wait(300)
        self.assertEqual( self.get_shown(), [] )
