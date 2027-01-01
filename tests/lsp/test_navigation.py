# Python imports
from unittest import mock

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from ..harness.requirements import RIPGREP, TREE_SITTER
from .messages import get_error, get_location
from .partagaz_case import PartagazCase



# Note: The name of the command, and of the method that it asks for.
COMMANDS: dict[str, str] = {
    "goto_definition":      "textDocument/definition",
    "find_references":      "textDocument/references",
    "find_implementations": "textDocument/implementation"
}
NAMES: dict[str, str]    = {
    "goto_definition": "definitions", "find_references": "references",
    "find_implementations": "implementations"
}
MISSING: str             = "/usr/nope.py"
CLASS: str               = "jdt://contents/java.base/java.util/ArrayList.class?=x"



class NavigationCase(PartagazCase):
    plugins  = [*PartagazCase.plugins, "tree_sitter", "symbols_completer"]
    requires = [TREE_SITTER, RIPGREP]

    @property
    def locations(self):
        return self.app.get_plugin("symbols_completer").requests.opener.dialog

    def run_command(self, name: str):
        self.app.view.command.exec(name)

    def get_rows(self) -> list[tuple[str, str]]:
        return [ tuple(row) for row in self.locations.store ]

    def pick(self, index: int):
        self.locations.tree_view.row_activated(
            Gtk.TreePath(index), self.locations.tree_view.get_column(0)
        )

    def find_references(self, *locations: dict):
        self.server.answers["textDocument/references"] = list(locations)
        self.run_command("find_references")

    def assert_place(self, path, line: int):
        self.assert_soon( lambda: (self.app.file.fpath, self.app.cursor[0]), (str(path), line) )



class Lists(NavigationCase):
    capabilities = { "referencesProvider": True }

    def test_references(self):
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "unsaved = 1\n" )
        self.server.messages.clear()
        self.find_references(
            get_location(self.other, 1), get_location(self.path, 0),
            get_location(self.other, 0), get_location(MISSING, 4)
        )
        self.app.wait_for(self.locations.get_visible, "the list")

        # Note: The server has to know of the latest edits to find the right places.
        self.assertEqual(
            self.server.get_methods()[:2], ["textDocument/didChange", "textDocument/references"]
        )
        self.assertEqual( self.get_rows(), [
            ("main.py:1", "unsaved = 1"), ("other.py:1", "x = 1"),
            ("other.py:2", "y = 2"), (f"{MISSING}:5", "")
        ] )
        self.assertEqual(self.locations.title_lbl.get_text(), "References (4)")
        self.assertFalse( self.locations.get_modal() )

        self.pick(2)
        self.assert_place(self.other, 1)
        self.assertFalse( self.locations.get_visible() )

    def test_searching_in_the_list(self):
        self.find_references( get_location(self.path, 0), get_location(self.other, 1) )
        self.app.wait_for(self.locations.get_visible, "the list")

        row = self.locations.store.get_iter(1)
        for text, is_mismatch in [ ("Y = 2", False), ("other", False), ("zz", True) ]:
            self.assertEqual(
                self.locations._is_search_mismatch(self.locations.store, 0, text, row), is_mismatch
            )

    def test_losing_focus_closes(self):
        self.find_references( get_location(self.path, 0), get_location(self.other, 1) )
        self.app.wait_for(self.locations.get_visible, "the list")
        self.locations.emit( "focus-out-event", Gdk.Event.new(Gdk.EventType.FOCUS_CHANGE) )
        self.assertFalse( self.locations.get_visible() )

    def test_only_one_place(self):
        self.find_references( get_location(self.other, 1) )
        self.assert_place(self.other, 1)
        self.assertFalse( self.locations.get_visible() )

    def test_nothing_found(self):
        self.server.answers["textDocument/references"] = None
        self.run_command("find_references")
        self.assert_logged( ("python", "Info", "No references found...") )
        self.assertFalse( self.locations.get_visible() )

    def test_missing_file(self):
        count = len( self.app.get_files() )
        self.find_references( get_location(MISSING, 4) )
        self.app.wait_for(lambda: self.get_log(), "the message")
        self.assertIn( MISSING, self.get_log()[-1][2] )
        self.assertEqual( len(self.app.get_files()), count )
        self.app.errors.messages.clear()

    def test_unsupported(self):
        """ By the server, and it's in a language that we can't read ourselves. """
        indexes = self.app.get_plugin("symbols_completer").indexes
        self.server.messages.clear()
        with mock.patch.object(indexes, "get", return_value = None):
            self.run_command("find_implementations")

        self.assert_logged(
            ("python", "Warning", "The server doesn't support finding implementations")
        )
        self.assertEqual(self.server.messages, [])



class Java(NavigationCase):
    """ The code of libraries isn't in files, so the server has to be asked for it. """

    def start_java(self, content: str):
        path = self.write("C.java", content)
        self.app.open(path)
        self.server.capabilities = {}
        self.start_client("java", self.folder)

        return path

    def test_definitions(self):
        path = self.start_java("class C {\n    int a;\n    int b;\n}\n")
        self.server.answers["java/classFileContents"] = "package java.util;\n\nclass ArrayList {}"
        for target, text, line in [
            ( get_location(path, 2), "int b", 2 ), ( get_location(CLASS, 2), "ArrayList", 2 )
        ]:
            self.server.answers["textDocument/definition"] = [target]
            self.run_command("goto_definition")
            self.assert_soon( lambda: (text in self.app.text, self.app.cursor[0]), (True, line) )

        self.assertEqual(self.app.file.fname, "ArrayList.java")

    def test_links_to_classes(self):
        path = self.start_java("class C {}\n")

        # Note: Servers can also tell later what they support.
        self.server.ask( "java", "client/registerCapability", { "registrations": [
            { "id": "1", "method": "textDocument/implementation" }
        ] } )
        self.app.wait_for(lambda: self.server.replies, "the reply")

        target = get_location(CLASS, 3)
        self.server.answers["java/classFileContents"]      = "class ArrayList {}"
        self.server.answers["textDocument/implementation"] = [
            { "targetUri": CLASS, "targetSelectionRange": target["range"] },
            get_location(path, 0)
        ]
        self.run_command("find_implementations")
        self.app.wait_for(self.locations.get_visible, "the list")
        self.assertEqual( self.get_rows(), [
            ("C.java:1", "class C {}"), ("/java.base/java.util/ArrayList.class:4", "")
        ] )

        self.pick(1)
        self.app.wait_for(
            lambda: "java/classFileContents" in self.server.get_methods("java"), "the request"
        )



class FailingRequests(NavigationCase):
    capabilities = { "referencesProvider": True, "implementationProvider": True }

    def test_errors_are_only_logged(self):
        for command, method in COMMANDS.items():
            with self.subTest(command = command):
                self.clear_log()
                self.server.errors[method] = get_error("broke")
                self.run_command(command)
                # Note: We look for it ourselves then, and there is nothing at an 'import'.
                self.assert_logged(
                    ("python", "Error", f"'{method}' failed: broke"),
                    ("python", "Info", f"No {NAMES[command]} found...")
                )
                self.expect_error("broke")

                self.assertFalse( self.locations.get_visible() )
                self.assertFalse( self.panel.is_visible() )

    def test_outdated_requests_are_quiet(self):
        for command, method in COMMANDS.items():
            self.server.errors[method] = get_error("modified", -32801)
            self.run_command(command)
            self.app.wait_for(lambda: method in self.server.get_methods(), "the request")
            self.app.wait(100)

        self.assert_logged()

    def test_completion(self):
        self.server.errors["textDocument/completion"] = get_error("broke")
        self.app.buffer.insert_at_cursor("x")
        self.assert_logged( ("python", "Error", "'textDocument/completion' failed: broke") )
        self.expect_error("broke")
        self.assertEqual(self.get_state("python"), "Ready")
