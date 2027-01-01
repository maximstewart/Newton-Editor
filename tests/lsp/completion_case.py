# Python imports
import re

# Lib imports
from gi.repository import Gtk

# Application imports
from .partagaz_case import PartagazCase



COMPLETION: str = "textDocument/completion"
CANCEL: str     = "$/cancelRequest"



class CompletionCase(PartagazCase):
    """ Each test starts on an empty line, with the server telling 'names' if asked. """

    plugins      = ["lsp_manager", "python_lsp_client", "partagaz"]
    capabilities = { "completionProvider": { "triggerCharacters": ["."] } }

    def setUp(self):
        super(CompletionCase, self).setUp()

        self.app.set_text("a = 1\n\nb = 2\n")
        self.app.wait(700)
        self.app.set_cursor(1)
        self.app.view.grab_focus()
        self.addCleanup( self.app.view.get_completion().hide )
        self.tell("value_1", "value_2", "other")
        self.server.messages.clear()

    def tell(self, *names: str, **more):
        self.server.answers[COMPLETION] = self.get_list(*names, **more)

    def get_list(self, *names: str, is_incomplete: bool = False) -> dict:
        return { "isIncomplete": is_incomplete, "items": [ { "label": name } for name in names ] }

    def insert(self, text: str):
        """ Letter by letter, as if it was typed. """
        for letter in text:
            self.app.buffer.insert_at_cursor(letter)
            self.app.wait(5)

    def get_requests(self) -> list[tuple[int, int]]:
        """ Where it was asked at. """
        positions = [ params["position"] for params in self.server.get_params(COMPLETION) ]
        return [ (item["line"], item["character"]) for item in positions ]

    def get_shown(self) -> list[str]:
        """ What the popup lists. It's empty if there's none. """
        return [ name for name, is_section in self._get_rows() if not is_section ]

    def get_sections(self) -> list[str]:
        """ The names of the providers that the popup lists. """
        return [ re.sub("<.*?>", "", name) for name, is_section in self._get_rows() if is_section ]

    def _get_rows(self) -> list[tuple[str, bool]]:
        for window in Gtk.Window.list_toplevels():
            if not window.get_visible(): continue

            if not type(window).__name__ == "CompletionInfo": continue

            # Note: The last column tells which are the providers' names.
            model = self.app.find_widget("TreeView", window).get_model()
            return [ (row[0], row[6]) for row in model ]

        return []

    def assert_requests(self, *positions: tuple[int, int]):
        """ That these are all, also a little later. """
        self.assert_soon( self.get_requests, list(positions) )
        self.app.wait(200)
        self.assertEqual( self.get_requests(), list(positions) )

    def assert_shown(self, *names: str):
        self.assert_soon( self.get_shown, list(names) )
