# Python imports
from unittest import mock

# Lib imports

# Application imports
from ..harness.requirements import RIPGREP, TREE_SITTER
from ..lsp.messages import (
    ERROR, WARNING, get_diagnostic, get_error, get_location, get_range
)
from ..lsp.partagaz_case import SOURCE, PartagazCase
from .case import TelescopeMixin



SYMBOLS: str = "textDocument/documentSymbol"
PROJECT: str = "workspace/symbol"
CLASS: str   = "jdt://contents/a.class"



class FromServers(TelescopeMixin, PartagazCase):
    """ What Telescope lists with the help of language servers. """

    plugins      = [
        "lsp_manager", "python_lsp_client", "java_lsp_client", "partagaz", "telescope", "tree_sitter",
        "symbols_completer"
    ]
    requires     = [TREE_SITTER, RIPGREP]
    capabilities = { "documentSymbolProvider": True, "workspaceSymbolProvider": { "x": 1 } }

    def setUp(self):
        super(FromServers, self).setUp()

        self.addCleanup(self.hide)
        (self.folder / ".git").mkdir()



class Symbols(FromServers):
    def show_unreadable(self, status: str):
        """ As with languages that we can't read ourselves. """
        indexes = self.app.get_plugin("symbols_completer").indexes
        with mock.patch.object(indexes, "get", return_value = None):
            self.show("symbols")
            self.assert_status(status)


    def test_tree(self):
        self.server.answers[SYMBOLS] = [
            {
                "name": "Window", "kind": 5,
                "range": get_range(0, 0), "selectionRange": get_range(0, 7),
                "children": [ {
                    "name": "load", "kind": 6,
                    "range": get_range(1, 0), "selectionRange": get_range(1, 6)
                } ]
            },
            { "name": "odd", "kind": 99, "range": get_range(0, 0) }
        ]
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "# edit\n" )
        self.server.messages.clear()

        self.show("symbols")
        self.assert_soon( self.get_rows, [
            ( "Window", "Class, line 1" ), ( "Window.load", "Method, line 2" ),
            ( "odd", "Symbol, line 1" )
        ] )
        self.assertEqual( self.server.get_methods()[:2], ["textDocument/didChange", SYMBOLS] )
        self.assert_soon(self.get_preview, f"{SOURCE}# edit\n")

        self.find("wload")
        self.assert_labels("Window.load")
        self.activate()
        self.assert_opened(self.path)
        self.assertEqual( self.app.cursor, (1, 6) )

    def test_flat_list(self):
        self.server.answers[SYMBOLS] = [ {
            "name": "run", "kind": 6, "containerName": "App",
            "location": { "uri": self.path.as_uri(), "range": get_range(1, 0, 2, 0) }
        } ]
        self.show("symbols")
        self.assert_labels("App.run")
        self.activate()
        self.assertEqual( self.app.cursor, (1, 0) )

    def test_none(self):
        self.show("symbols")
        self.assert_status("No results")

    def test_no_client(self):
        self.tabs.get_page("python").stop_bttn.clicked()
        self.wait_for_state("python", "Stopped")
        self.show_unreadable("No language client is running for 'python'")

    def test_unsupported(self):
        self.manager.sessions.get("python").capabilities = {}
        self.show_unreadable("The 'python' language server doesn't support this")



class ProjectSymbols(FromServers):
    def get_symbol(self, name: str, path, line: int = 1) -> dict:
        return { "name": name, "kind": 5, "location": get_location(path, line) }


    def test_finding(self):
        self.server.answers[PROJECT] = [
            self.get_symbol("Found", self.other),
            { "name": "Lib", "kind": 5, "location": { "uri": CLASS } }
        ]
        self.show("project_symbols")
        self.assert_status("Type 2 or more letters")

        self.find("fo")
        self.assert_soon( self.get_rows, [
            ( "Found", "Class, other.py:2" ), ( "Lib", f"Class, {CLASS}:1" )
        ] )
        self.assertEqual( self.server.get_params(PROJECT), [ { "query": "fo" } ] )

        self.telescope.result_list.move(1)
        self.assert_soon(self.get_preview, "")
        self.telescope.result_list.move(-1)
        self.activate()
        self.assert_opened(self.other, 1)

    def test_the_project_goes_first(self):
        self.server.answers[PROJECT] = [
            self.get_symbol("Library", CLASS), self.get_symbol("Outside", "/usr/lib/o.py"),
            self.get_symbol("Mine", self.other),
            self.get_symbol("Sibling", f"{self.folder}x/s.py"),
            *[ self.get_symbol(f"Library {i}", CLASS) for i in range(1200) ],
            self.get_symbol("Mine too", self.other)
        ]
        self.show("project_symbols", "mi")
        self.assert_soon( lambda: self.get_labels()[:6], [
            "Mine", "Mine too", "Outside", "Sibling", "Library", "Library 0"
        ] )
        self.assertEqual( len( self.get_rows() ), 1000 )

    def test_late_answers(self):
        self.server.muted.add(PROJECT)
        self.show("project_symbols", "fox")
        self.app.wait_for(lambda: len( self.server.get_params(PROJECT) ) == 1, "the first")
        self.find("foxy")
        self.app.wait_for(lambda: len( self.server.get_params(PROJECT) ) == 2, "the second")

        self.server.answer( PROJECT, [ self.get_symbol("Late", self.other) ], index = 0 )
        self.app.wait(200)
        self.assertEqual( self.get_rows(), [] )
        self.assertEqual( self.get_status(), "Searching..." )

        self.server.answer( PROJECT, error = get_error("boom") )
        self.assert_status("The server failed: boom")
        self.expect_error("boom")

    def test_we_answer_if_the_server_can_not(self):
        self.app.open( self.write("loader.py", "class Loader: ...\n") )
        self.app.wait(300)
        rows = [ ( "Loader", "Class, loader.py:1" ) ]
        self.show("project_symbols", "load")
        self.assert_soon(self.get_rows, rows)
        self.hide()

        self.server.errors[PROJECT] = get_error("boom")
        self.show("project_symbols", "load")
        self.assert_soon(self.get_rows, rows)
        self.expect_error("boom")

    def test_server_stops_meanwhile(self):
        self.server.muted.add(PROJECT)
        self.show("project_symbols", "fox")
        self.app.wait_for(lambda: PROJECT in self.server.get_methods(), "the request")
        self.manager.sessions.close("python")
        self.assert_status("The language server stopped")



class Diagnostics(FromServers):
    def test_finding(self):
        self.report(
            get_diagnostic(WARNING, 1, 2, "unused  thing\nmore"),
            get_diagnostic(ERROR, 0, 4, "undefined name"),
            path = self.other
        )
        self.show("diagnostics")
        self.assert_soon( self.get_rows, [
            ( "other.py:1", "Error: undefined name" ),
            ( "other.py:2", "Warning: unused thing more" )
        ] )

        self.find("unused")
        self.assert_labels("other.py:2")
        self.find("other.py:1")
        self.assert_soon( lambda: self.get_labels()[:1], ["other.py:1"] )
        self.activate()
        self.assert_opened(self.other)
        self.assertEqual( self.app.cursor, (0, 4) )

    def test_unloading(self):
        names = { "symbols", "project_symbols", "diagnostics" }
        self.assertEqual(set(self.telescope._modes), names)

        # Note: The symbols can also be searched without a server.
        self.app.unload_plugin("lsp_manager")
        self.assertEqual(set(self.telescope._modes), names)
        for name in ["partagaz", "symbols_completer"]: self.app.unload_plugin(name)
        self.assertEqual( set(self.telescope._modes), set() )
        for name in ["symbols_completer", "lsp_manager", "partagaz"]: self.app.load_plugin(name)
        self.assertEqual(set(self.telescope._modes), names)

        for name in ["telescope", "partagaz", "symbols_completer"]: self.app.unload_plugin(name)
        for name in self.plugins: self.app.load_plugin(name)
        self.assertEqual(set(self.telescope._modes), names)
