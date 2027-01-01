# Python imports
import os
import subprocess

from unittest import mock

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.requirements import RIPGREP
from .case import TelescopeMixin



ODD_NAME: str                 = "sub dir/żó/ünï code.py"
FILES: dict[str, str | bytes] = {
    "a b.py":                 "import os\n",
    "b.py":                   "x = 1\n",
    "binary.dat":             b"\0\1needle\0" * 50,
    "latin.txt":              "caf\xe9 needle\n".encode("latin-1"),
    "sub dir/min.js":         f"{'x' * 5000}needle{'y' * 5000}\n",
    "sub dir/window_main.py": "class Window:\n    Needle = 1\n",
    ODD_NAME:                 'a\nb = "é漢" + needle\n' + "z\n" * 200 + "foo(bar\n"
}
LEFT_OUT: dict[str, str]      = {
    ".gitignore": "ignored/\n", "ignored/x.py": "needle", ".hidden.py": "needle"
}



class SearchCase(TelescopeMixin, NewtonCase):
    plugins  = [
        "telescope_files", "telescope_buffers", "telescope", "telescope_ripgrep", "file_history"
    ]
    requires = [RIPGREP]

    def setUp(self):
        super(SearchCase, self).setUp()

        self.addCleanup(self.hide)
        self.write_project({ **FILES, **LEFT_OUT })
        self.app.open(self.folder / "b.py")



class Files(SearchCase):
    def test_list(self):
        self.show("files")
        self.assert_labels(*FILES)
        self.assert_status(f"{len(FILES)} results")
        self.assertTrue(
            self.telescope.mode_bar.root_lbl.get_text().endswith(self.folder.name)
        )

    def test_filtering(self):
        self.show("files")
        self.find("wmain")
        self.assert_labels("sub dir/window_main.py")
        self.assert_soon(
            self.get_preview, FILES["sub dir/window_main.py"]
        )
        self.assertEqual( self.telescope.preview.buffer.get_language().get_id(), "python" )

        self.find("zzz")
        self.assert_status("No results")
        self.assertEqual( self.get_rows(), [] )
        self.assert_soon(self.get_preview, "")

        self.find("BIN")
        self.assert_soon(self.get_preview, "Not a text file...")

        self.find("b.py")
        self.assert_soon( lambda: self.get_labels()[:1], ["b.py"] )

    def test_opening(self):
        self.show("files")
        self.find("ünï")
        self.assert_labels(ODD_NAME)
        self.activate()
        self.assert_opened(self.folder / ODD_NAME)



class Text(SearchCase):
    def test_finding(self):
        self.show("text", "n")
        self.assert_status("Type 2 or more letters")

        self.find("needle")
        self.assert_labels(
            f"{ODD_NAME}:2", "sub dir/min.js:1", "latin.txt:1", "sub dir/window_main.py:2"
        )
        self.assertTrue( self.telescope.result_list.detail_column.get_visible() )
        line = dict( self.get_rows() )["sub dir/min.js:1"]
        self.assertLessEqual(len(line), 300)
        self.assertIn("needle", line)

    def test_capitals_count_if_typed(self):
        self.show("text", "Needle")
        self.assert_labels("sub dir/window_main.py:2")

    def test_regex(self):
        self.show("text", "b = .*needle$")
        self.assert_labels(f"{ODD_NAME}:2")

        # Note: It isn't a valid one, so it's taken as plain text.
        self.find("foo(")
        self.assert_soon( self.get_rows, [ (f"{ODD_NAME}:203", "foo(bar") ] )

    def test_opening_goes_to_the_place(self):
        self.show("text", "+ needle")
        self.assert_labels(f"{ODD_NAME}:2")
        self.activate()
        self.assert_opened(self.folder / ODD_NAME, 1)
        self.assertEqual( self.app.cursor, (1, 9) )

    def test_preview_has_unsaved_text(self):
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "# unsaved\n" )
        self.show("text", "x = 1")
        self.assert_labels("b.py:1")
        self.assert_soon(self.get_preview, "# unsaved\nx = 1\n")



class Buffers(SearchCase):
    def test_open_files(self):
        self.app.open(self.folder / "a b.py", self.folder / "latin.txt")
        self.show("buffers")
        self.app.wait_for(lambda: len( self.get_rows() ) >= 3, "the files")
        self.assertIs( self.telescope.result_list.get_selected()["buffer"], self.app.buffer )

        self.find("a b")
        self.assert_soon( lambda: self.get_labels()[:1], ["a b.py"] )
        self.activate()
        self.assert_opened(self.folder / "a b.py")

    def test_closed_files(self):
        self.app.open(self.folder / ODD_NAME)
        self.app.view.command.exec("close_file")
        self.app.wait(100)
        self.show("closed")
        self.app.wait_for(lambda: self.get_labels(), "the files")
        self.assertTrue( self.get_labels()[0].endswith(ODD_NAME) )
        self.activate()
        self.assert_opened(self.folder / ODD_NAME)

        history = self.app.get_plugin("file_history").history
        self.assertNotIn( str(self.folder / ODD_NAME), history.get_all() )



class Modes(SearchCase):
    def test_switching_keeps_the_query(self):
        self.show("files", "b.py")
        modes = [ mode.name for mode in self.telescope.get_modes() ]
        self.assertEqual(modes, ["buffers", "closed", "files", "text"])

        seen = []
        for step in [1, 1, 1, 1, -1]:
            self.telescope.show_next_mode(step)
            seen.append(self.mode)

        self.assertEqual(seen, ["text", "buffers", "closed", "files", "closed"])
        self.assertEqual(self.query, "b.py")

    def test_its_own_key_closes(self):
        self.show("text")
        self.toggle("text")
        self.assertEqual(self.mode, "")

    def test_toggling_without_any(self):
        modes = ["telescope_files", "telescope_buffers", "telescope_ripgrep", "file_history"]
        for name in modes: self.app.unload_plugin(name)
        self.app.view.command.exec("toggle_telescope")
        self.assertFalse( self.telescope.is_visible() )
        for name in modes: self.app.load_plugin(name)

    def test_outdated_searches(self):
        self.show("text")
        for query in ["ne", "need", "needle", "xyzzy"]:
            self.find(query)
            self.telescope._on_query_changed()

        self.assert_status("No results")
        self.app.wait(300)
        self.assertEqual( self.get_rows(), [] )

        self.find("needle")
        self.telescope._on_query_changed()
        self.hide()
        self.app.wait(300)
        children = subprocess.run([ "pgrep", "-P", str(os.getpid()), "rg" ], capture_output = True)
        self.assertEqual(children.stdout, b"")

    def test_without_ripgrep(self):
        with mock.patch.dict( os.environ, { "PATH": "/nope" } ):
            for mode in ["text", "files"]:
                self.show(mode, "abc")
                self.assert_status("Needs ripgrep (rg), which isn't installed")

    def test_without_a_folder(self):
        self.app.close_files()
        self.show("files")
        self.assert_labels(*FILES)

        self.app.get_plugin("telescope").project_root._root = ""
        for mode in ["files", "text"]:
            self.show(mode, "abc")
            self.assert_status("No folder to search, save the file first")

        self.show("buffers")
        self.app.wait_for(lambda: self.get_rows(), "the files")

    def test_unloading(self):
        self.show("files")
        self.app.unload_plugin("telescope_files")
        self.assertFalse( self.telescope.is_visible() )
        self.assertNotIn("files", self.telescope._modes)
        self.app.load_plugin("telescope_files")
        self.assertIn("files", self.telescope._modes)

        self.show("buffers")
        self.app.unload_plugin("telescope")
        for name in ["telescope_ripgrep"]:
            self.app.unload_plugin(name)
            self.app.load_plugin(name)

        self.app.load_plugin("telescope")
        self.assertEqual( len(self.telescope.get_modes()), 4 )
        self.show("files")
        self.assert_labels(*FILES)

        self.app.unload_plugin("file_history")
        self.assertNotIn("closed", self.telescope._modes)
        self.app.load_plugin("file_history")
