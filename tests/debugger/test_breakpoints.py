# Python imports
import json

from pathlib import Path

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from .case import DebuggerCase



SOURCE: str = "".join( f"a{i} = {i}\n" for i in range(10) )
TEXT: str   = "a5 = 5"



class Breakpoints(DebuggerCase):
    def setUp(self):
        super(Breakpoints, self).setUp()
        self.path = self.open("main.py", SOURCE)

    @property
    def tab(self):
        return self.panel.breakpoints_tab

    def get_rows(self) -> list[tuple[bool, str]]:
        """ If each one is enabled, and its place. """
        return [ (row[0], row[1]) for row in self.tab.store ]

    def reload_debugger(self, content: str = None):
        """ As if Newton was started again, with this in the file. """
        self.app.unload_plugin("debugger")
        if not content is None:
            (Path.home() / ".config" / "newton" / "debugger.json").write_text(content)

        self.app.load_plugin("debugger")
        self.app.wait(100)


    def test_setting(self):
        self.toggle(2, 5)
        self.assertEqual( self.get_lines(), [2, 5] )
        saved = self.saved["breakpoints"][ str(self.path) ]["breakpoints"]
        self.assertEqual( [ item["line"] for item in saved ], [2, 5] )

        self.toggle(2)
        self.assertEqual( self.get_lines(), [5] )
        self.assertFalse( self.panel.is_visible() )

    def test_following_edits(self):
        self.toggle(TEXT)
        buffer = self.app.buffer

        # Note: The second one is right before the text of its own line.
        for line in (0, 5):
            buffer.insert( buffer.get_iter_at_line(line), "new = 1\n" )
            self.app.wait(50)
            self.assertEqual( self.get_lines(), [ self.find_line(TEXT) ] )
            self.undo()
            self.app.wait(50)
            self.assertEqual( self.get_lines(), [5] )

    def test_deleting_its_line(self):
        self.toggle(4, 5)
        buffer = self.app.buffer
        buffer.delete( buffer.get_iter_at_line(4), buffer.get_iter_at_line(5) )
        self.app.wait(50)
        self.assertEqual( self.get_lines(), [4] )

    def test_replacing_all_of_the_text(self):
        self.toggle(TEXT)
        buffer = self.app.buffer
        buffer.begin_user_action()
        buffer.delete( *buffer.get_bounds() )
        buffer.insert_at_cursor(SOURCE)
        buffer.end_user_action()
        self.app.wait(100)
        self.assertEqual( self.get_lines(), [5] )

    def test_file_that_others_changed(self):
        self.toggle(TEXT)
        for content, lines in [ (f"{SOURCE}more = 1\n", [5]), ("a = 1\n", []) ]:
            self.path.write_text(content)
            self.app.file.reload()
            self.app.wait(100)
            self.assertEqual( self.get_lines(), lines )

    def test_closed_file(self):
        self.toggle(TEXT)
        self.app.view.command.exec("close_file")
        self.app.wait(100)
        self.assertEqual( self.get_lines(self.path), [5] )
        self.assertEqual( self.get_rows(), [ (True, "main.py:6") ] )

        self.tab._on_row_activated(None, Gtk.TreePath(0), None)
        self.assert_soon( lambda: (self.app.file.fpath, self.app.cursor[0]), (str(self.path), 5) )

    def test_list(self):
        other = self.open("other.py", SOURCE)
        self.toggle(1)
        self.app.open(self.path)
        self.toggle(2)
        self.assertEqual(
            sorted( self.get_rows() ), [ (True, "main.py:3"), (True, "other.py:2") ]
        )

        self.tab._on_toggled(None, "0")
        self.assertFalse( self.tab.store[0][0] )

        key        = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        key.keyval = Gdk.KEY_Delete
        self.tab.tree_view.set_cursor( Gtk.TreePath(0), None, False )
        self.tab._on_key_press(self.tab.tree_view, key)
        self.assertEqual( len( self.get_rows() ), 1 )
        self.assertEqual( len( self.get_lines(self.path) + self.get_lines(other) ), 1 )

    def test_after_a_restart(self):
        self.toggle(TEXT)
        self.change(TEXT, condition = "a5 > 1", is_enabled = False)
        self.reload_debugger()

        self.assertEqual( self.get_lines(), [5] )
        found = self.get_breakpoint(5)
        self.assertEqual( (found.condition, found.is_enabled), ("a5 > 1", False) )
        self.assertEqual(list(self.debugger._adapters), ["python"])

        # Note: It has to follow the text again too.
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "\n" )
        self.app.wait(50)
        self.assertEqual( self.get_lines(), [6] )

    def test_broken_file(self):
        for content in [
            "[1", '{"breakpoints": {"/x.py": 5}}',
            '{"projects": {"/x": 5}, "exceptions": 3, "breakpoints": []}'
        ]:
            with self.subTest(content = content):
                self.reload_debugger(content)
                self.assertEqual( self.get_rows(), [] )
                self.toggle(1)
                self.assertEqual( self.get_lines(), [1] )

    def test_file_without_a_name(self):
        self.app.view.command.exec("new_file")
        self.app.wait(50)
        self.app.set_text(SOURCE)
        self.toggle(1)
        self.assertEqual( self.get_rows(), [] )
        self.assertEqual(self.status, "Save the file to set breakpoints in it")
