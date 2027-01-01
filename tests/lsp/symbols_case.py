# Python imports

# Lib imports

# Application imports
from ..harness.requirements import RIPGREP, TREE_SITTER
from .completion_case import CompletionCase



SOURCE: str = "class A:\n    def value_2(self): ...\n    def f(self):\n        \n"



class SymbolsLspCase(CompletionCase):
    """ The project's own symbols come first, in a section of their own. """

    plugins  = [*CompletionCase.plugins, "tree_sitter", "symbols_completer"]
    requires = [TREE_SITTER, RIPGREP]

    def setUp(self):
        super(SymbolsLspCase, self).setUp()
        self.app.set_text(SOURCE)
        self.app.wait(700)
        self.app.set_cursor(3, 8)
        self.server.messages.clear()
