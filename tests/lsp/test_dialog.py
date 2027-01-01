# Python imports
import json

from pathlib import Path

# Lib imports
from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from ..harness.language_server import CLOSED
from .case import LspCase



CLIENTS: list[str] = ["python_lsp_client", "java_lsp_client", "godot_lsp_client"]
CONFIG: str        = '{"initialization-options": {"mine": 1}}'



class DialogCase(LspCase):
    plugins = ["lsp_manager", *CLIENTS]

    def setUp(self):
        super(DialogCase, self).setUp()

        self.history = Path.home() / ".config" / "newton" / "lsp_manager.json"
        self._clear_history()

        self.first  = self.folder / "first"
        self.second = self.folder / "second & <b>"
        for path in (self.first, self.second): path.mkdir()

        self.manager.dialog.show()
        self.addCleanup( lambda: self.manager.dialog.hide() )
        self.page = self.tabs.get_page("python")

    def _clear_history(self):
        """ Loaded again, so that it has no projects from earlier tests. """
        self.app.unload_plugin("lsp_manager")
        self.history.unlink(missing_ok = True)
        self.app.load_plugin("lsp_manager")

    def get_saved(self, language: str = "python") -> list[dict]:
        return json.loads( self.history.read_text() )[language]

    def get_projects(self, page) -> list[str]:
        return [ row.project_path for row in page.project_list.list_box.get_children() ]

    def get_selected(self, page) -> str:
        row = page.project_list.list_box.get_selected_row()
        return row.project_path if row else None

    def select(self, page, index: int):
        rows = page.project_list.list_box
        rows.select_row( rows.get_row_at_index(index) )
        self.app.wait(50)
        self.app.step()

    def remove(self, page, index: int):
        row = page.project_list.list_box.get_row_at_index(index)
        row.get_child().get_children()[1].clicked()
        self.app.wait(50)

    def add(self, page, path: Path, response = Gtk.ResponseType.OK) -> str:
        """ Picks it in the dialog that opens. Returns the folder that's shown first. """
        shown = []

        def pick() -> bool:
            chooser = next(
                item for item in Gtk.Window.list_toplevels()
                if item.get_title() == "Add Project"
            )
            if not shown:
                # Note: It loads folders in the background.
                if not chooser.get_current_folder(): return True
                shown.append( chooser.get_current_folder() )
                chooser.set_filename( str(path) )
                return True

            if not chooser.get_filename() == str(path): return True

            chooser.response(response)
            return False

        GLib.timeout_add(100, pick)
        page.project_list.add_bttn.clicked()
        self.app.wait(50)
        self.app.wait_for(lambda: shown, "the dialog")

        return shown[0]

    def stop(self, page):
        page.stop_bttn.clicked()
        self.app.wait_for(page.start_bttn.get_visible, "the client to stop")



class Tabs(DialogCase):
    def test_a_tab_for_each_client(self):
        self.assertEqual( list(self.tabs._pages), ["python", "java", "gdscript"] )
        self.assertFalse( self.manager.dialog.notice.get_visible() )
        views = len( self.app.get_views() )

        self.app.unload_plugin("java_lsp_client")
        self.assertEqual( list(self.tabs._pages), ["python", "gdscript"] )
        self.assertEqual( len(self.app.get_views()), views - 1 )

        for name in ("python_lsp_client", "godot_lsp_client"): self.app.unload_plugin(name)
        self.assertTrue( self.manager.dialog.notice.get_visible() )
        self.assertFalse( self.tabs.get_visible() )

        for name in CLIENTS: self.app.load_plugin(name)
        self.assertEqual( len(self.app.get_views()), views )

    def test_without_a_path(self):
        self.assertTrue( self.page.start_bttn.get_visible() )
        self.assertFalse( self.page.start_bttn.get_sensitive() )
        self.assertIn( "{workspace.folder}", self.page._get_config() )
        self.assertEqual(self.get_state("python"), "Not started")

    def test_pages_are_separate(self):
        self.set_up_page("python", self.first)
        java = self.tabs.get_page("java")
        self.assertIn( str(self.first), self.page._get_config() )
        self.assertTrue( self.page.start_bttn.get_sensitive() )
        self.assertEqual(java.path_entry.get_text(), "")

    def test_hiding(self):
        self.manager.dialog.hide_bttn.clicked()
        self.assertFalse( self.manager.dialog.get_visible() )



class Starting(DialogCase):
    def test_states(self):
        self.server.muted.update(["initialize", "shutdown"])
        self.set_up_page("python", self.first)
        self.page.start_bttn.clicked()
        self.assertEqual(self.get_state("python"), "Connecting")
        self.assertTrue( self.page.stop_bttn.get_visible() )

        self.wait_for_state("python", "Starting")
        self.app.wait_for(
            lambda: "initialize" in self.server.get_methods(), "the server to be asked"
        )
        self.server.answer( "initialize", { "capabilities": {} } )
        self.wait_for_state("python", "Ready")
        self.assertEqual( self.page.status_label.get_text(), f"Ready: {self.first}" )

        # Note: It doesn't wait forever for a server that doesn't answer.
        self.page.stop_bttn.clicked()
        self.wait_for_state("python", "Stopping")
        self.wait_for_state("python", "Stopped")
        self.assertTrue( self.page.start_bttn.get_visible() )

    def test_own_config(self):
        self.set_up_page("python", self.first)
        self.page.source_view.get_buffer().set_text(CONFIG)
        self.page.start_bttn.clicked()
        self.wait_for_state("python", "Ready")
        self.assertEqual(
            self.server.get_params("initialize")[-1]["initializationOptions"], { "mine": 1 }
        )
        self.assertEqual(self.get_saved()[0]["config"], CONFIG)

        self.page.default_bttn.clicked()
        self.assertIn( "pylsp", self.page._get_config() )

    def test_bad_config(self):
        self.set_up_page("python", self.first)
        for config in ["{ nope", "[]"]:
            self.page.source_view.get_buffer().set_text(config)
            self.page.start_bttn.clicked()
            self.assertTrue(
                self.page.status_label.get_text().startswith("The config isn't valid JSON")
            )
            self.expect_error("The config isn't valid JSON")

        self.app.wait(100)
        self.assertEqual(self.server.messages, [])
        self.assertFalse( self.history.exists() )

    def test_no_server(self):
        self.set_up_page("python", self.first)
        # Note: Nothing can listen there.
        self.page.port_bttn.set_value(1)
        self.page.start_bttn.clicked()
        self.wait_for_state("python", "Failed")
        self.assertIn( "couldn't be reached", self.page.status_label.get_text() )
        self.expect_error("couldn't be reached")
        self.assertTrue( self.page.start_bttn.get_visible() )

    def test_two_languages(self):
        java = self.start_client("java", self.first)
        self.start_client("python", self.second)

        self.server.drop_connection("python")
        self.wait_for_state("python", "Failed")
        self.assertIn( "lost", self.page.status_label.get_text() )
        self.expect_error("lost")
        self.assertEqual(self.get_state("java"), "Ready")
        self.assertEqual( self.get_projects(java), [str(self.first)] )

    def test_unloading_a_client_that_runs(self):
        self.start_client("java", self.first)
        self.server.muted.add("shutdown")
        self.app.unload_plugin("java_lsp_client")
        self.app.load_plugin("java_lsp_client")

        java = self.tabs.get_page("java")
        self.assertEqual(self.get_state("java"), "Stopping")
        self.assertEqual( java.path_entry.get_text(), str(self.first) )
        self.wait_for_state("java", "Stopped")
        self.assertTrue( java.start_bttn.get_visible() )

    def test_unloading_the_manager(self):
        self.start_client("java", self.first)
        self.app.unload_plugin("lsp_manager")
        self.app.wait_for(
            lambda: self.server.get_methods("java")[-2:] == ["exit", CLOSED], "it to close"
        )
        self.app.load_plugin("lsp_manager")



class AddingProjects(DialogCase):
    def test_adding(self):
        self.page.address_entry.set_text("localhost")
        self.page.port_bttn.set_value(1234)
        self.assertEqual( self.add(self.page, self.first), str( Path.home() ) )
        self.assertEqual( self.add(self.page, self.second), str(self.folder) )

        paths = [ str(self.second), str(self.first) ]
        self.assertEqual(self.get_projects(self.page), paths)
        self.assertEqual(self.get_selected(self.page), paths[0])
        self.assertEqual( self.page.path_entry.get_text(), paths[0] )
        self.assertTrue( self.page.start_bttn.get_sensitive() )
        self.assertEqual( self.get_saved(), [
            { "path": path, "address": "localhost", "port": 1234, "config": "" } for path in paths
        ] )

        # Note: Nothing is started, and other languages don't get it.
        self.assertEqual(self.get_state("python"), "Not started")
        self.assertEqual(self.server.messages, [])
        self.assertEqual( self.get_projects( self.tabs.get_page("java") ), [] )

    def test_cancelling(self):
        self.add(self.page, self.first, Gtk.ResponseType.CANCEL)
        self.assertEqual(self.get_projects(self.page), [])
        self.assertEqual(self.page.path_entry.get_text(), "")
        self.assertFalse( self.history.exists() )

    def test_one_that_is_listed(self):
        self.start_client("python", self.first)
        self.add(self.page, self.second)
        self.assertTrue( self.page.stop_bttn.get_visible() )

        before = self.get_saved()
        self.page.port_bttn.set_value(1234)
        self.add(self.page, self.first)
        self.assertEqual(self.get_saved(), before)
        self.assertEqual( self.get_selected(self.page), str(self.first) )
        self.assertEqual( self.page.port_bttn.get_value_as_int(), self.server.port )



class Projects(DialogCase):
    def setUp(self):
        super(Projects, self).setUp()

        self.start_client("python", self.first)
        self.stop(self.page)
        self.set_up_page("python", self.second)
        self.page.source_view.get_buffer().set_text(CONFIG)
        self.page.address_entry.set_text("localhost")
        self.page.start_bttn.clicked()
        self.wait_for_state("python", "Ready")


    def test_latest_first(self):
        paths = [ str(self.second), str(self.first) ]
        self.assertEqual(self.get_projects(self.page), paths)
        self.assertEqual(self.get_selected(self.page), paths[0])
        self.assertEqual(self.get_saved(), [
            { "path": paths[0], "address": "localhost", "port": self.server.port, "config": CONFIG },
            # Note: The default isn't saved, so that it can change in later versions.
            { "path": paths[1], "address": "127.0.0.1", "port": self.server.port, "config": "" }
        ])

    def test_selecting_shows_the_settings(self):
        self.select(self.page, 1)
        self.assertEqual( self.page.path_entry.get_text(), str(self.first) )
        self.assertEqual(self.page.address_entry.get_text(), "127.0.0.1")
        self.assertIn( str(self.first), self.page._get_config() )
        # Note: The other one still runs.
        self.assertTrue( self.page.stop_bttn.get_visible() )
        self.assertEqual( self.page.status_label.get_text(), f"Ready: {self.second}" )

        self.select(self.page, 0)
        self.assertEqual(self.page._get_config(), CONFIG)
        self.assertEqual(self.page.address_entry.get_text(), "localhost")

    def test_path_that_is_new(self):
        self.page.path_entry.set_text( str(self.folder) )
        self.assertIsNone( self.get_selected(self.page) )
        self.assertIn( str(self.folder), self.page._get_config() )

    def test_removing(self):
        self.remove(self.page, 1)
        self.assertEqual( self.get_projects(self.page), [str(self.second)] )
        self.assertEqual( len(self.get_saved()), 1 )

        self.remove(self.page, 0)
        self.assertEqual(self.get_projects(self.page), [])
        self.assertEqual( self.page.path_entry.get_text(), str(self.second) )

    def test_history_is_kept(self):
        self.app.unload_plugin("lsp_manager")
        self.app.load_plugin("lsp_manager")
        page = self.tabs.get_page("python")
        self.assertEqual( page.path_entry.get_text(), str(self.second) )
        self.assertEqual(page._get_config(), CONFIG)

    def test_broken_history_file(self):
        self.stop(self.page)
        for content in ["nope", "[1]", '{"python": [{"x": 1}]}', '{"python": 3}']:
            with self.subTest(content = content):
                self.app.unload_plugin("lsp_manager")
                self.history.write_text(content)
                self.app.load_plugin("lsp_manager")
                self.assertEqual( self.get_projects( self.tabs.get_page("python") ), [] )
