# Python imports

# Lib imports

# Application imports
from .messages import get_error, get_location
from .test_navigation import NavigationCase



MAIN: str  = '''from other import Base


class Main(Base):
    def run(self, thing):
        self.load()
        thing.load()
'''
OTHER: str = "class Base:\n    def load(self): ...\n"
NO_SERVER: str = " Libraries need a language server."



class FallbackCase(NavigationCase):
    """ What's found without a server, or if it finds nothing. """

    plugins      = [*NavigationCase.plugins, "command_mode"]
    capabilities = { "referencesProvider": True }

    def setUp(self):
        super(FallbackCase, self).setUp()

        self.write("other.py", OTHER)
        self.app.set_text(MAIN)
        self.app.set_cursor(5, 14)
        self.app.wait(700)
        self.server.messages.clear()

    def stop(self):
        self.tabs.get_page("python").stop_bttn.clicked()
        self.wait_for_state("python", "Stopped")
        self.clear_log()

    def assert_list(self, title: str, *rows: tuple[str, str]):
        self.app.wait_for(self.locations.get_visible, "the list")
        self.assertEqual( self.get_rows(), list(rows) )
        self.assertEqual(self.locations.title_lbl.get_text(), title)
        self.locations.hide()

    def assert_references(self):
        self.assert_list(
            "References (3, 1 unsure)",
            ("main.py:6", "self.load()"), ("other.py:2", "def load(self): ..."),
            ("main.py:7 ?", "thing.load()")
        )



class WithoutServer(FallbackCase):
    def setUp(self):
        super(WithoutServer, self).setUp()
        self.stop()

    def test_definition(self):
        self.run_command("goto_definition")
        self.assert_place(self.other, 1)
        self.assertEqual( self.app.cursor, (1, 12) )

    def test_references(self):
        self.run_command("find_references")
        self.assert_references()
        self.pick(2)
        self.assert_place(self.path, 6)

    def test_implementations(self):
        # Note: At 'Base', which is a class.
        self.app.set_cursor(0, 20)
        self.run_command("find_implementations")
        self.assert_place(self.path, 3)

    def test_nothing_found(self):
        self.app.set_text("import os\nos.path\n")
        for column, command, title in [
            (4, "goto_definition", "definitions"), (4, "find_implementations", "implementations")
        ]:
            self.clear_log()
            self.app.set_cursor(1, column)
            self.run_command(command)
            self.assert_logged( ("python", "Info", f"No {title} found...{NO_SERVER}") )

    def test_moving_on(self):
        """ The user doesn't want to end up elsewhere then. """
        for command in ["goto_definition", "find_references"]:
            self.app.set_cursor(5, 14)
            self.run_command(command)
            self.app.set_cursor(0, 0)
            self.app.wait(300)
            self.assertEqual( (self.app.file.fpath, self.app.cursor), (str(self.path), (0, 0)) )
            self.assertFalse( self.locations.get_visible() )

    def test_other_languages(self):
        self.app.open( self.write("main.cpp", "int a;\n") )
        self.run_command("goto_definition")
        self.assert_logged( ("c++src", "Warning", "No language client is running for 'c++src'") )

    def test_unsaved_files(self):
        self.app.view.command.exec("new_file")
        self.app.file.ftype = "python"
        self.run_command("goto_definition")
        self.assert_logged( ("python", "Warning", "Save the file first") )

    def test_command_mode(self):
        mode = self.app.get_plugin("command_mode").mode
        for text, line in [ (":definition", 1), (":references", None) ]:
            self.app.open(self.path)
            self.app.set_cursor(5, 14)
            self.app.view.command.exec("toggle_command_mode")
            mode.panel.entry.set_text( text.lstrip(":") )
            mode.panel.entry.activate()
            if line: self.assert_place(self.other, line)
            else:    self.assert_references()



class WithServer(FallbackCase):
    def test_it_answers_first(self):
        self.server.answers["textDocument/definition"] = get_location(self.path, 3)
        self.run_command("goto_definition")
        self.assert_place(self.path, 3)
        self.app.wait(300)
        self.assert_place(self.path, 3)

    def test_it_finds_nothing(self):
        for answer in [ None, [] ]:
            self.app.open(self.path)
            self.app.set_cursor(5, 14)
            self.server.answers["textDocument/definition"] = answer
            self.run_command("goto_definition")
            self.assert_place(self.other, 1)

    def test_it_fails(self):
        self.server.errors["textDocument/references"] = get_error("boom")
        self.run_command("find_references")
        self.assert_references()
        self.expect_error("boom")

    def test_it_does_not_support_it(self):
        self.run_command("find_implementations")
        self.assert_logged( ("python", "Info", "No implementations found...") )

    def test_moving_on(self):
        self.server.muted.add("textDocument/definition")
        self.run_command("goto_definition")
        self.app.wait(100)
        self.app.set_cursor(0, 0)
        self.server.answer("textDocument/definition", None)
        self.app.wait(300)
        self.assertEqual( (self.app.file.fpath, self.app.cursor), (str(self.path), (0, 0)) )

    def test_it_stops_meanwhile(self):
        self.server.muted.add("textDocument/definition")
        self.run_command("goto_definition")
        self.app.wait(100)
        self.server.muted.clear()
        self.stop()
        self.assert_place(self.other, 1)

    def test_unloading_the_manager_meanwhile(self):
        self.server.muted.add("textDocument/definition")
        self.run_command("goto_definition")
        self.app.wait(100)
        self.server.muted.clear()
        self.app.unload_plugin("lsp_manager")
        self.assert_place(self.other, 1)

        for name in [None, "lsp_manager"]:
            if name: self.app.load_plugin(name)
            self.app.open(self.path)
            self.app.set_cursor(5, 14)
            self.run_command("goto_definition")
            self.assert_place(self.other, 1)

    def test_unloading_the_symbols_meanwhile(self):
        self.server.muted.add("textDocument/definition")
        self.run_command("goto_definition")
        self.app.wait(100)
        self.app.unload_plugin("symbols_completer")
        self.server.answer( "textDocument/definition", get_location(self.other, 1) )
        self.app.wait(300)
        self.assertEqual( (self.app.file.fpath, self.app.cursor), (str(self.path), (5, 14)) )
        self.app.load_plugin("symbols_completer")

    def test_outdated_answers(self):
        self.server.muted.add("textDocument/definition")
        for _ in range(2): self.run_command("goto_definition")
        self.app.wait(100)
        self.server.answer("textDocument/definition", None, index = 0)
        self.app.wait(300)
        self.assertEqual( self.app.cursor, (5, 14) )

        self.server.answer( "textDocument/definition", get_location(self.path, 3) )
        self.assert_place(self.path, 3)
