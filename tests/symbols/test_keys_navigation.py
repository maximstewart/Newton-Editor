# Python imports

# Lib imports

# Application imports
from ..harness.cases import KeysCase
from .case import SymbolsCase



MAIN: str  = """from other import Base


class Main(Base):
    def run(self, thing):
        self.load()
        thing.load()
"""
OTHER: str = "class Base:\n    def load(self): ...\n"



class NavigationKeys(SymbolsCase, KeysCase):
    """ All of it works without the LSP manager. """

    plugins = [*SymbolsCase.plugins, "command_mode"]

    def setUp(self):
        super(NavigationKeys, self).setUp()

        self.open_project( { "main.py": MAIN, "other.py": OTHER }, "main.py" )
        self.app.set_cursor(5, 14)
        self.app.view.grab_focus()
        self.app.wait(100)

    @property
    def locations(self):
        return self.app.get_plugin("symbols_completer").requests.opener.dialog

    def assert_place(self, name: str, line: int):
        self.assert_soon(
            lambda: (self.app.file.fpath, self.app.cursor[0]), (str(self.folder / name), line)
        )

    def test_definition(self):
        self.assertIsNone( self.app.get_plugin("lsp_manager") )
        self.press("ctrl+g")
        self.assert_place("other.py", 1)

    def test_implementations(self):
        self.app.set_cursor(0, 20)
        self.press("ctrl+shift+j")
        self.assert_place("main.py", 3)

    def test_keys_change_nothing(self):
        """ Gtk's editor can have keys of its own, such as one that joins lines. """
        # Note: The name leads to itself there, so that the file stays open.
        for key in ["ctrl+g", "ctrl+j", "ctrl+shift+j"]:
            self.app.open(self.folder / "main.py")
            self.app.set_cursor(3, 8)
            self.press(key)
            self.app.wait(300)
            self.locations.hide()

            self.app.open(self.folder / "main.py")
            self.assert_text(MAIN)

    def test_references(self):
        self.app.view.command.exec("toggle_command_mode")
        self.app.wait(100)
        self.type("references")
        self.press("Escape", "Return")
        self.app.wait_for(self.locations.get_visible, "the list")
        self.app.wait(200)
        self.press("Escape")
        self.assert_soon(self.locations.get_visible, False)
        self.assert_place("main.py", 5)

        self.app.view.command.exec("find_references")
        self.app.wait_for(self.locations.get_visible, "the list")
        self.app.wait(200)
        self.press("Down", "Return")
        self.assert_place("other.py", 1)

    def test_references_have_a_key(self):
        self.press("ctrl+j")
        self.app.wait_for(self.locations.get_visible, "the list")
        self.assertEqual( self.locations.title_lbl.get_text(), "References (3, 1 unsure)" )
        self.app.wait(200)
        self.press("Escape")
        self.assert_soon(self.locations.get_visible, False)

    def test_loading_it_again(self):
        """ The keys must not do it twice, or nothing. """
        for _ in range(2):
            self.app.unload_plugin("symbols_completer")
            self.press("ctrl+g")
            self.app.wait(200)
            self.assert_place("main.py", 5)
            self.app.load_plugin("symbols_completer")

        starts   = []
        requests = self.app.get_plugin("symbols_completer").requests
        start    = requests.start
        requests.start = lambda query: ( starts.append(query), start(query) )
        self.press("ctrl+g")
        self.assert_place("other.py", 1)
        self.assertEqual( len(starts), 1 )
