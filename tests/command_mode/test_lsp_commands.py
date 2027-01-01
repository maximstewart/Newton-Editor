# Python imports

# Lib imports

# Application imports
from ..harness.requirements import RIPGREP, TREE_SITTER
from ..lsp.case import LspCase
from .case import CommandModeMixin



COMMANDS: set[str] = { "definition", "references", "implementations" }



class LspCommands(CommandModeMixin, LspCase):
    """ Commands that the symbols completer adds, and that language servers answer. """

    plugins  = [
        "lsp_manager", "python_lsp_client", "tree_sitter", "symbols_completer", "command_mode"
    ]
    requires = [TREE_SITTER, RIPGREP]

    def setUp(self):
        super(LspCommands, self).setUp()

        self.addCleanup(self.leave)
        self.path   = self.write("a.py", "x = 1\ny = 2\n")
        self.target = {
            "uri":   self.path.as_uri(),
            "range": {
                "start": { "line": 1, "character": 0 },
                "end":   { "line": 1, "character": 1 }
            }
        }
        self.app.open(self.path)

    @property
    def locations(self):
        return self.app.get_plugin("symbols_completer").requests.opener.dialog

    def get_names(self) -> set[str]:
        return { command.name for command in self.mode.registry.get_all() }

    def start_server(self):
        self.server.capabilities = {
            "referencesProvider": True, "implementationProvider": True
        }
        self.start_client("python", self.folder)
        self.toggle()


    def test_either_can_be_loaded_first(self):
        self.assertTrue( COMMANDS <= self.get_names() )
        others = self.get_names() - COMMANDS

        self.app.unload_plugin("symbols_completer")
        self.assertEqual(self.get_names(), others)
        self.app.load_plugin("symbols_completer")
        self.assertEqual(self.get_names(), others | COMMANDS)

        self.app.unload_plugin("command_mode")
        self.app.load_plugin("command_mode")
        self.assertEqual(self.get_names(), others | COMMANDS)

    def test_without_a_client(self):
        self.app.open( self.write("a.cpp", "int x;\n") )
        self.toggle()
        self.assert_error("references", "No language client is running for 'c++src'")
        self.assertEqual(self.state, "COMMAND")

    def test_references_and_implementations(self):
        for command, method in [
            ( "references",      "textDocument/references" ),
            ( "implementations", "textDocument/implementation" )
        ]:
            self.server.answers[method] = [ self.target, self.target ]

        self.start_server()
        for command, method in [
            ( "references",      "textDocument/references" ),
            ( "implementations", "textDocument/implementation" )
        ]:
            if not self.mode.view: self.toggle()
            self.run_command(command)
            self.app.wait_for(self.locations.get_visible, "the list")

            self.assertIn(method, self.server.get_methods("python"))
            self.assertEqual(len(self.locations.store), 2)
            self.assertEqual(self.state, "INSERT")
            self.locations.hide()

    def test_definition(self):
        self.server.answers["textDocument/definition"] = [ self.target ]
        self.start_server()
        self.run_command("definition")
        self.app.wait_for(lambda: self.app.cursor[0] == 1, "the definition")
        self.assertEqual(self.state, "INSERT")

    def test_server_gets_changes(self):
        self.start_server()
        self.run_command("%s/x/xx/")
        self.app.wait_for(
            lambda: self.server.documents.get( self.path.as_uri() ) == "xx = 1\ny = 2\n",
            "the server to get the change"
        )
