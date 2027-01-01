# Python imports

# Lib imports
from gi.repository import Gtk

# Application imports
from ..harness.cases import KeysCase
from ..harness.requirements import DEBUGPY
from .case import DebuggerCase



TOGGLE: str = "ctrl+shift+d"
SOURCE: str = """
def add(items):
    total = 0
    for item in items:
        total += item
    return total

add([1, 2, 3])
print("hello", input("name? "))
"""
ADDING: str = "total += item"



class DebuggerKeys(DebuggerCase, KeysCase):
    requires = [DEBUGPY]

    def setUp(self):
        super(DebuggerKeys, self).setUp()

        self.open("main.py", SOURCE)
        self.panel.stack.set_visible_child(self.panel.paned)
        self.app.view.grab_focus()
        self.app.wait(200)

    @property
    def focus(self):
        return self.app.window.get_focus()

    def click_column(self, line: str, button: int = 1):
        """ Next to the line numbers. """
        view    = self.app.view
        kind    = Gtk.TextWindowType.LEFT
        window  = view.get_window(kind)
        gutter  = view.get_gutter(kind)
        place   = view.get_iter_location( self.app.buffer.get_iter_at_line( self.find_line(line) ) )
        _, y    = view.buffer_to_window_coords(kind, 0, place.y + place.height // 2)
        column  = self.debugger.editor._columns[view]
        x       = next(
            x for x in range( window.get_width() ) if gutter.get_renderer_at_pos(x, y) is column
        )
        _, left, top = window.get_origin()

        self._run_xdotool( "mousemove", str(left + x + 8), str(top + y), "click", str(button) )
        self.app.wait(300)

    def click_button(self, widget):
        self.click( widget, widget.get_allocated_width() // 2, widget.get_allocated_height() // 2 )


    def test_clicking_breakpoints(self):
        for lines in ( [4], [] ):
            self.click_column(ADDING)
            self.assertEqual( self.get_lines(), lines )

        self.assert_text(SOURCE)

    def test_editing_breakpoints(self):
        self.click_column(ADDING)
        for text, key, kept in [
            ( "total >= 1", "Return", "total >= 1" ), ( "junk", "Escape", "total >= 1" )
        ]:
            self.click_column(ADDING, 3)
            self.app.wait(300)
            self.assertIsInstance(self.focus, Gtk.Entry)
            self.press("ctrl+a")
            self.type(text)
            self.press(key)
            self.app.wait(400)
            self.assertEqual(self.get_breakpoint(ADDING).condition, kept)

        self.assertEqual( self.get_lines(), [4] )

    def test_opening_and_closing(self):
        for key in (TOGGLE, "Escape"):
            self.press(TOGGLE)
            self.assertIs(self.focus, self.panel.frames_list.tree_view)
            self.press(key)
            self.assertFalse( self.panel.is_visible() )
            self.assertIs(self.focus, self.app.view)

        self.assert_text(SOURCE)

    def test_buttons(self):
        self.click_column(ADDING)
        self.press(TOGGLE)
        self.click_button(self.panel.toolbar.start_bttn)
        self.wait_until_stopped(ADDING)

        self.click_button(self.panel.toolbar.step_over_bttn)
        self.assert_soon( lambda: self.app.cursor[0], self.find_line("for item") )
        self.wait_until_stopped()
        # Note: The button keeps the focus, so that one can go on with the same key.
        self.press("space")
        self.assert_soon( lambda: self.app.cursor[0], self.find_line(ADDING) )
        self.wait_until_stopped()

        self.click_button(self.panel.evaluate_bar.entry)
        self.type("len(items)")
        self.press("Return")
        self.assert_soon( lambda: self.get_tree()[0][1:], ("len(items)", "3") )

    def test_console(self):
        self.act("start")
        self.wait_for_console("name?")
        self.panel.show_console()
        self.app.wait(200)
        self.click_button(self.panel.console.terminal)
        self.type("bo")
        self.press(TOGGLE)
        self.assertFalse( self.panel.is_visible() )
        self.press(TOGGLE)
        self.assertIs(self.focus, self.panel.console.terminal)

        self.type("b")
        self.press("Return")
        self.wait_until_ended()
        self.assertIn( "hello bob", self.get_console() )
