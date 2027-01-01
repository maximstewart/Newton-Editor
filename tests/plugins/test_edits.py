# Python imports
import sys

from unittest import mock

# Lib imports
from gi.repository import Gtk
from gi.repository import GtkSource

# Application imports
from ..command_mode.case import CommandModeMixin
from ..harness.cases import NewtonCase
from ..harness.requirements import RIPGREP



TEXT: str = "ab cd\nef\n"



def _get_range(start: tuple[int, int], end: tuple[int, int]) -> dict:
    return {
        "start": { "line": start[0], "character": start[1] },
        "end":   { "line": end[0],   "character": end[1] }
    }



class EditsCase(NewtonCase):
    def setUp(self):
        super(EditsCase, self).setUp()

        self.app.open( self.write("edits.py", TEXT) )
        self.app.set_text(TEXT)

    def run_command(self, name: str, *args):
        self.app.view.command.exec_with_args(name, self.app.view, *args)
        self.app.step()

    def choose(self, view, *labels: str):
        """ In the right click menu of a view, and the menus in it. """
        # Note: Has to be kept, as its items are gone along with it.
        menu  = Gtk.Menu()
        items = menu
        view.emit("populate-popup", menu)

        for label in labels:
            item  = next( item for item in items.get_children() if item.get_label() == label )
            items = item.get_submenu()

        item.activate()



class OneUndo(EditsCase):
    """ What plugins change is one undo step, however many places it changes. """

    plugins = [
        "autopairs", "commentzar", "search_replace", "prettify_json",
        "extend_source_view_menu", "lsp_manager", "python_lsp_client"
    ]

    def test_pairs(self):
        self.app.set_cursor(0, 2)
        self.run_command("autopairs", "(")
        self.assert_one_undo(TEXT, "ab() cd\nef\n")

    def test_pairs_around_a_selection(self):
        self.app.select(0, 2)
        self.run_command("autopairs", '"')
        buffer = self.app.buffer
        self.assertEqual( buffer.get_text(*buffer.get_selection_bounds(), True), "ab" )
        self.assert_one_undo(TEXT, '"ab" cd\nef\n')

    def test_comments(self):
        self.app.select(0, 8)
        self.run_command("keyboard_tggl_comment")
        commented = "# ab cd\n# ef\n"
        self.assert_one_undo(TEXT, commented)

        self.app.select(0, 11)
        self.run_command("keyboard_tggl_comment")
        self.assert_one_undo(commented, TEXT)

    def test_several_cursors(self):
        buffer = self.app.buffer
        buffer.set_is_multi_insert(True)
        self.addCleanup(buffer.set_is_multi_insert, False)
        for line in (0, 1): buffer.create_insert_mark_at_position(line, 0)

        for name, args, added in [
            ( "autopairs", ["["], "[" ), ( "keyboard_tggl_comment", [], "#" )
        ]:
            self.run_command(name, *args)
            self.assertIn(added, self.app.text)
            self.undo()
            self.assert_text(TEXT)

    def test_search_and_replace(self):
        text   = "foo a foo\nfoo\n"
        widget = sys.modules["search_replace"].search_replace
        self.app.set_text(text)
        widget.active_view = self.app.view

        widget.find_entry.set_text("foo")
        widget.replace_entry.set_text("quux")
        widget._find_entry_search_change(widget.find_entry)
        widget._replace_all_activate(widget.replace_entry)
        self.assert_one_undo(text, "quux a quux\nquux\n")

        self.app.set_text(text)
        widget._find_entry_search_change(widget.find_entry)
        widget.current_index = 0
        widget._replace_entry_activate(widget.replace_entry)
        self.assertEqual(self.app.text.count("quux"), 1)
        self.undo()
        self.assert_text(text)
        widget.clear_highlight(self.app.buffer)

    def test_right_click_menu(self):
        self.app.select( 0, len(TEXT) )
        self.choose(self.app.view, "Change Case", "All Upper Case")
        self.assert_one_undo( TEXT, TEXT.upper() )

        manager = GtkSource.LanguageManager.get_default()
        self.app.buffer.set_language( manager.get_language("json") )
        self.app.set_text('{"a":1}')
        self.choose(self.app.view, "Prettify JSON")
        self.assert_one_undo('{"a":1}', '{\n    "a":1\n}')

    def test_right_click_menu_in_the_lsp_dialog(self):
        manager = self.app.get_plugin("lsp_manager").lsp_manager
        view    = manager.dialog.tabs.get_page("python").source_view
        buffer  = view.get_buffer()
        get     = lambda: buffer.get_text(*buffer.get_bounds(), True)

        self.assertEqual(type(buffer).__name__, "SourceBuffer")
        buffer.set_text('{"a":"b"}')
        self.choose(view, "Prettify JSON")
        self.assertEqual(get(), '{\n    "a":"b"\n}')

        buffer.select_range( *buffer.get_bounds() )
        self.choose(view, "Change Case", "All Upper Case")
        self.assertEqual(get(), '{\n    "A":"B"\n}')



class FixesOfLanguageServers(EditsCase):
    plugins = ["lsp_manager"]

    def apply(self, *edits: tuple):
        """ Takes the start, the end, and the new text of each. """
        module = sys.modules["lsp_manager.fixes.text_edits"]
        module.TextEdits([
            { "range": _get_range(start, end), "newText": text } for start, end, text in edits
        ]).apply(self.app.buffer)

    def assert_refused(self, message: str, *edits: tuple):
        module = sys.modules["lsp_manager.fixes.text_edits"]
        with self.assertRaisesRegex(module.TextEditsException, message): self.apply(*edits)


    def test_edits(self):
        self.apply( ((0, 0), (0, 2), "1"), ((1, 0), (1, 0), "x") )
        self.assert_one_undo(TEXT, "1 cd\nxef\n")

    def test_overlapping(self):
        self.assert_refused( "overlap", ((0, 0), (0, 3), "1"), ((0, 1), (0, 2), "x") )
        self.assert_text(TEXT)

    def test_failing_halfway(self):
        with _fail_at_insert(self.app.buffer, 2):
            self.assert_refused( "failed", ((0, 0), (0, 2), "1"), ((1, 0), (1, 2), "x") )

        self.expect_error("boom")
        self.undo()
        self.assert_text(TEXT)



class FailingHalfway(CommandModeMixin, NewtonCase):
    """ Undo has to go on working if an edit of command mode fails. """

    plugins  = ["command_mode"]
    requires = [RIPGREP]

    def setUp(self):
        super(FailingHalfway, self).setUp()

        self.addCleanup(self.leave)
        self.write_project({ "a.txt": "o\no\n" })
        self.app.open(self.folder / "a.txt")
        self.toggle()

    def assert_undone(self):
        self.expect_error("boom")
        self.undo()
        self.assert_text("o\no\n")


    def test_replacing(self):
        with _fail_at_insert(self.app.buffer, 2): self.run_command("%s/o/0/g")
        self.assert_says("failed")
        self.assert_undone()

    def test_copying_lines(self):
        with _fail_at_insert(self.app.buffer, 1): self.run_command("1t2")
        self.assert_says("failed")
        self.expect_error("boom")

    def test_replacing_in_the_project(self):
        with _fail_at_insert(self.app.buffer, 2):
            self.run_command("P s/o/0/")
            self.run_command("")

        self.assertTrue( any("failed" in text for text in self.messages) )
        self.assertTrue( any("Replaced 0" in text for text in self.messages) )
        self.assertEqual( (self.folder / "a.txt").read_text(), "o\no\n" )
        self.assert_undone()



def _fail_at_insert(buffer, number: int):
    """ Has the buffer raise an error at the insert with that number. """
    insert = buffer.insert
    calls  = []

    def fail(*args):
        calls.append(args)
        if len(calls) == number: raise RuntimeError("boom")
        insert(*args)

    return mock.patch.object(buffer, "insert", fail)
