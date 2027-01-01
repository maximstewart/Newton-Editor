# Python imports

# Lib imports

# Application imports
from ..harness.requirements import DEBUGPY
from .case import DebuggerCase



SOURCE: str = """
class Thing:
    def __init__(self):
        self.size = 3


def add(items):
    total = 0
    for item in items:
        total += item
    return total


def main():
    thing  = Thing()
    result = add([1, 2, 3])
    print("result", result)
    print("hello", input("name? "))


main()
"""
ADDING: str = "total += item"



class Running(DebuggerCase):
    requires = [DEBUGPY]

    def setUp(self):
        super(Running, self).setUp()
        self.path = self.open("main.py", SOURCE)

    def test_stopping(self):
        self.toggle(ADDING)
        self.act("start")
        self.assertIs( self.panel.stack.get_visible_child(), self.panel.console )
        self.assertTrue( self.panel.toolbar.stop_bttn.get_sensitive() )
        self.assertFalse( self.panel.toolbar.start_bttn.get_sensitive() )

        self.wait_until_stopped(ADDING)
        self.assertEqual(self.status, "Stopped at a breakpoint")
        self.assertEqual( self.get_frames(), ["add", "main", "<module>"] )
        self.assertEqual( self.get_value("total"), "0" )
        self.assertEqual( self.get_value("items"), "[1, 2, 3]" )

        line = self.find_line(ADDING)
        self.assertIn( "total = 0", self.get_inline_values()[line] )
        self.assertTrue( self.debugger.editor.execution_line.is_at(self.app.buffer, line) )
        self.assertIs( self.panel.stack.get_visible_child(), self.panel.paned )
        self.assertEqual( self.panel.toolbar.start_bttn.get_label(), "Resume" )
        self.assertFalse( self.panel.toolbar.pause_bttn.get_sensitive() )

    def test_stepping(self):
        self.toggle(ADDING)
        self.start(ADDING)
        self.expand("items")
        self.go("step_over", "for item in items")
        self.assertEqual(self.status, "Stopped after a step")
        self.assertEqual( self.get_value("total"), "1" )
        self.assertEqual( self.get_inside("items")["0"], "1", "It should stay expanded" )

        self.toggle(ADDING)
        self.go("step_out", "result = add")
        self.assertEqual( self.get_frames(), ["main", "<module>"] )
        self.go("step_over", 'print("result"')
        self.assertEqual( self.get_value("result"), "6" )

    def test_going_to_a_line(self):
        self.toggle(ADDING)
        self.start(ADDING)
        self.toggle(ADDING)
        line = self.find_line('print("result"')
        self.session.run_to( str(self.path), line )
        self.app.wait_for(lambda: self.is_stopped() and self.app.cursor[0] == line, "the line")
        self.assertEqual( self.get_lines(), [] )

    def test_looking_into_earlier_calls(self):
        self.toggle(ADDING)
        self.start(ADDING)
        self.select_frame(1)
        line = self.find_line("result = add")
        self.assertEqual(self.app.cursor[0], line)
        self.assertIn( "Thing", self.get_value("thing") )
        self.assertTrue( self.debugger.editor.execution_line.is_at(self.app.buffer, line) )

    def test_running_to_the_end(self):
        self.act("start")
        self.wait_for_console("name?")
        self.assertTrue( self.panel.toolbar.pause_bttn.get_sensitive() )
        self.answer("bob")
        self.wait_until_ended()

        for text in ("result 6", "hello bob"): self.assertIn( text, self.get_console() )
        self.assertEqual(self.status, "Ended with exit code 0")
        self.assertEqual( self.panel.toolbar.start_bttn.get_label(), "Start" )
        self.assertEqual( self.get_frames() + self.get_tree(), [] )
        self.assertEqual( self.get_inline_values(), {} )
        self.assert_no_processes("debugpy")

    def test_edits(self):
        self.toggle(ADDING)
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "# edit\n" )
        self.start(ADDING)
        self.assertTrue( self.path.read_text().endswith("# edit\n"), "It should be saved first" )

        self.app.buffer.insert( self.app.buffer.get_end_iter(), "# more\n" )
        self.app.wait(100)
        self.assertIn("files were edited", self.status)

    def test_changing_breakpoints_while_stopped(self):
        self.toggle(ADDING)
        self.start(ADDING)
        self.toggle(ADDING, 'print("result"')
        self.app.wait_for(
            lambda: self.get_breakpoint('print("result"').server_id is not None, "the server"
        )
        self.resume('print("result"')

    def test_breakpoint_in_another_file(self):
        library = self.open("library.py", "def two():\n    q = 1\n    return q\n")
        self.toggle(1)
        self.app.view.command.exec("close_file")
        self.app.wait(100)
        self.open("uses.py", "import library\nlibrary.two()\n")

        self.start(1)
        self.assertEqual( self.app.file.fpath, str(library) )
        self.app.view.command.exec("close_file")
        self.app.wait(100)
        self.go("step_over", 2)
        self.assertEqual( self.app.file.fpath, str(library) )

    def test_linked_folder(self):
        path = self.write("real/file.py", "a = 1\nb = 2\n")
        link = self.folder / "link"
        link.symlink_to(path.parent)
        self.app.open(link / "file.py")
        self.toggle(1)
        self.start(1)
