# Python imports

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.requirements import RIPGREP, TREE_SITTER
from .case import TelescopeMixin



SOURCE: str = '''LIMIT = 1

class Window:
    size = 2

    def load(self): ...

def run(): ...
'''



class WithoutServer(TelescopeMixin, NewtonCase):
    """ The symbol searches also work if no language server runs. """

    plugins  = ["tree_sitter", "symbols_completer", "telescope"]
    requires = [TREE_SITTER, RIPGREP]

    def setUp(self):
        super(WithoutServer, self).setUp()

        self.addCleanup(self.hide)
        (self.folder / ".git").mkdir()
        self.other = self.write("lib/other.py", "class Loader:\n    def unload(self): ...\n")
        self.app.open( self.write("main.py", SOURCE) )

    def test_of_the_file(self):
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "new = 1\n" )
        self.show("symbols")
        self.assert_soon( self.get_rows, [
            ( "LIMIT", "Variable, line 1" ), ( "Window", "Class, line 3" ),
            ( "Window.size", "Property, line 4" ), ( "Window.load", "Method, line 6" ),
            ( "run", "Function, line 8" ), ( "new", "Variable, line 9" )
        ] )
        self.find("wload")
        self.assert_labels("Window.load")
        self.activate()
        self.assertEqual( self.app.cursor, (5, 8) )

    def test_of_the_project(self):
        self.show("project_symbols", "load")
        self.assert_soon( self.get_rows, [
            ( "Window.load", "Method, main.py:6" ), ( "Loader", "Class, lib/other.py:1" ),
            ( "Loader.unload", "Method, lib/other.py:2" )
        ] )
        self.find("loader.un")
        self.assert_labels("Loader.unload")
        self.assert_soon( self.get_preview, self.other.read_text() )
        self.activate()
        self.assert_opened(self.other, 1)
        self.assertEqual( self.app.cursor, (1, 8) )

    def test_unloading_meanwhile(self):
        self.show("project_symbols", "load")
        self.app.unload_plugin("symbols_completer")
        self.app.wait(200)
        self.assertEqual( self.telescope._modes, {} )
        self.hide()

        self.app.load_plugin("symbols_completer")
        self.show("project_symbols", "loade")
        self.assert_labels("Loader")

    def test_either_can_be_loaded_first(self):
        for order in [ ("telescope", "symbols_completer"), ("symbols_completer", "telescope") ]:
            for name in order: self.app.unload_plugin(name)
            for name in order: self.app.load_plugin(name)
            self.assertEqual( set(self.telescope._modes), { "symbols", "project_symbols" } )

    def test_other_languages(self):
        self.app.open( self.write("main.cpp", "int run();\n") )
        for name in ["symbols", "project_symbols"]:
            self.show(name, "run")
            self.assert_status("No language client is running for 'c++src'")
            self.hide()

    def test_closing_meanwhile(self):
        self.show("project_symbols", "load")
        self.hide()
        self.app.wait(200)
        self.assertEqual( self.get_rows(), [] )
        self.show("project_symbols", "unload")
        self.assert_labels("Loader.unload")
