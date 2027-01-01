# Python imports

# Lib imports
from gi.repository import Gtk

# Application imports
from .messages import ERROR, HINT, INFO, WARNING, get_diagnostic
from .partagaz_case import PartagazCase



class Diagnostics(PartagazCase):
    def report_all(self):
        """ Four severities in two files, and one without any. """
        self.report(
            get_diagnostic(WARNING, 0, 7, "unused <b>&", source = "pyflakes", code = "W1"),
            get_diagnostic(HINT, 1, 0, "hint"),
            get_diagnostic(ERROR, 1, 2, "bad\nmore")
        )
        self.report(
            get_diagnostic(INFO, 1, 0, "info"), get_diagnostic(None, 1, 99, "no severity"),
            path = self.other
        )

    def activate(self, message: str):
        """ As with a double click. """
        self.panel.tree_view.row_activated(
            Gtk.TreePath( self.get_findings().index(message) ), self.panel.tree_view.get_column(0)
        )


    def test_list(self):
        self.report_all()
        self.assertFalse( self.panel.is_visible(), "It should only open if asked to" )
        self.assertEqual( [ (row[0], row[2], row[3], row[4]) for row in self.panel.store ], [
            ( "Error",   "bad",         "python",        "main.py:2" ),
            ( "Error",   "no severity", "python",        "other.py:2" ),
            ( "Warning", "unused <b>&", "pyflakes (W1)", "main.py:1" ),
            ( "Info",    "info",        "python",        "other.py:2" ),
            ( "Hint",    "hint",        "python",        "main.py:2" )
        ] )
        self.assertEqual(
            self.panel.title_lbl.get_text(),
            "Diagnostics (5)   Error: 2   Warning: 1   Info: 1   Hint: 1"
        )

    def test_going_to_one(self):
        self.report_all()
        self.app.view.command.exec("toggle_partagaz")
        self.assertTrue( self.panel.is_visible() )

        # Note: The line is shorter than the column that was reported.
        for message, path, place in [
            ( "no severity", self.other, (1, 5) ), ( "unused <b>&", self.path, (0, 7) )
        ]:
            self.activate(message)
            self.assert_soon( lambda: (self.app.file.fpath, self.app.cursor), (str(path), place) )

    def test_missing_file(self):
        self.report( get_diagnostic(ERROR, 0, 0, "gone"), path = "/usr/nope.py" )
        self.activate("gone")
        self.assertEqual( self.panel.title_lbl.get_text(), "Couldn't open: /usr/nope.py" )

    def test_selection_is_kept(self):
        self.report_all()
        self.panel.open()
        self.select_finding("info")
        self.report( get_diagnostic(ERROR, 0, 0, "new") )
        self.assertEqual( self.get_findings(), ["new", "no severity", "info"] )
        self.assertEqual(self.panel._get_selected().message, "info")

        # Note: What was selected is gone, so the next one takes its place.
        self.report( get_diagnostic(ERROR, 1, 99, "no severity"), path = self.other )
        self.select_finding("new")
        self.report()
        self.assertEqual(self.panel._get_selected().message, "no severity")

    def test_closing_a_client_drops_its_findings(self):
        self.report_all()
        self.start_client("java", self.folder)
        self.report( get_diagnostic(ERROR, 0, 0, "java"), path = "/C.java", language = "java" )

        self.tabs.get_page("python").stop_bttn.clicked()
        self.assert_soon(self.get_findings, ["java"])

        self.app.unload_plugin("lsp_manager")
        self.assert_soon(self.get_findings, [])
        self.assertEqual( self.panel.title_lbl.get_text(), "No diagnostics found..." )
        for name in self.plugins: self.app.load_plugin(name)

    def test_loading_partagaz_later(self):
        from libs.event_factory import Code_Event_Types

        self.app.unload_plugin("partagaz")
        self.assertFalse( hasattr(Code_Event_Types, "UpdatedDiagnosticsEvent") )
        self.server.report(
            "python", self.path.as_uri(), [ get_diagnostic(ERROR, 0, 0, "earlier") ]
        )
        self.app.wait(200)

        # Note: The server still has to get what happens to files.
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "# edit\n" )
        self.app.view.command.exec("save_file")
        self.assert_soon(
            lambda: self.server.documents[ self.path.as_uri() ], self.app.text
        )
        self.app.wait_for(
            lambda: "textDocument/didSave" in self.server.get_methods(), "the server to be told"
        )

        self.app.load_plugin("partagaz")
        self.assert_soon(self.get_findings, ["earlier"])
        self.assertFalse( self.panel.is_visible() )
