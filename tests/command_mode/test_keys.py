# Python imports

# Lib imports
from gi.repository import Gtk

# Application imports
from ..harness.cases import KeysCase
from .case import CommandModeMixin



TOGGLE: str = "ctrl+i"
SOURCE: str = (
    "import os\n\n\ndef old_name(value):\n    return value + 1\n\n\n"
    + "".join(f"item_{i} = old_name({i})\n" for i in range(30))
)



class RealKeys(CommandModeMixin, KeysCase):
    plugins = ["tabs_bar", "split_pane", "command_mode"]

    def setUp(self):
        super(RealKeys, self).setUp()

        self.addCleanup(self.leave)
        self.write_project({
            "src/main.py":      SOURCE,
            "src/main_test.py": "t = 1\n",
            "src/util.py":      "from main import old_name\n\nprint( old_name(4), \"old_name\" )\n"
        })
        self.app.open(self.folder / "src" / "main.py")
        self.app.wait(300)
        self.app.view.grab_focus()

    def press(self, *keys: str):
        # Note: Both parents have one, and here it's the real keys that are wanted.
        KeysCase.press(self, *keys)

    def enter(self, text: str):
        self.type(text)
        self.press("Return")
        self.app.wait_for(lambda: not self.is_busy, text)
        self.app.wait(200)


    def test_opening_and_closing(self):
        self.press(TOGGLE)
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.entry.is_focus() )

        self.press(TOGGLE)
        self.assertEqual(self.state, "INSERT")
        self.assertTrue( self.app.view.is_focus() )
        self.assert_text(SOURCE)

        self.type("q")
        self.assert_text(f"q{SOURCE}")

    def test_replacing(self):
        self.press(TOGGLE)
        self.enter("%s/old_name/new_name/gi")
        self.assert_text( SOURCE.replace("old_name", "new_name") )
        self.assert_says("Replaced 31 in 31 lines")

        self.press("Up")
        self.assertEqual(self.line, "%s/old_name/new_name/gi")

    def test_asking_for_each(self):
        self.press(TOGGLE)
        self.enter("%s/i/I/gc")
        self.type("ynq")
        self.assertEqual(self.app.text.count("I"), 1)
        self.assertEqual(self.line, "")

    def test_replacing_in_the_project(self):
        self.press(TOGGLE)
        self.enter(r"P s/old_name\((.+)\)/new_name(x=\1)/g")
        self.assertTrue(self.prompt)

        row    = next(
            i for i, row in enumerate(self.panel.output.store)
            if row[1] and row[1]["path"].endswith("util.py")
        )
        output = self.panel.output.tree_view
        output.scroll_to_cell( Gtk.TreePath(row) )
        self.app.wait(300)

        area   = output.get_cell_area( Gtk.TreePath(row), output.get_column(0) )
        place  = output.convert_bin_window_to_widget_coords(area.x + 60, area.y + 6)
        self.click(output, *place, count = 2)
        self.app.wait(400)

        self.assertEqual(self.app.file.fname, "util.py")
        self.assertTrue( self.panel.entry.is_focus() )
        self.assertTrue(self.prompt)

        self.press("Return")
        self.app.wait_for(lambda: not self.is_busy, "the files to be changed")
        self.assertIn( "new_name(x=4), \"old_name\"", (self.folder / "src" / "util.py").read_text() )
        self.assertIn( "new_name(x=value)", (self.folder / "src" / "main.py").read_text() )

    def test_completing_a_path(self):
        self.press(TOGGLE)
        self.type("e s")
        self.press("Tab")
        self.assertEqual(self.line, "e src/")
        self.type("m")
        self.press("Down", "Down")
        self.assertTrue( self.panel.entry.is_focus() )
        self.press("Return")
        self.assertEqual(self.line, "e src/main_test.py")
        self.assertFalse( self.panel.popup.get_visible() )

        self.press("Return")
        self.app.wait(400)
        self.assertEqual(self.app.file.fname, "main_test.py")
        self.assertTrue( self.panel.entry.is_focus() )

        tabs = self.app.find_widget("TabsWidget")
        tab  = tabs.get_tab_label( tabs.get_nth_page(tabs.get_current_page()) )
        self.assertEqual(tab.file.fname, "main_test.py")

    def test_picking_a_command(self):
        self.press(TOGGLE)
        self.type("w")
        popup = self.panel.popup
        self.assertTrue( popup.get_visible() )
        self.app.wait(300)

        area  = popup.tree_view.get_cell_area( Gtk.TreePath(1), popup.tree_view.get_column(0) )
        self.click(popup.tree_view, area.x + 10, area.y + area.height // 2)
        self.assertEqual(self.line, "wa")
        self.assertTrue( self.panel.entry.is_focus() )
        self.assertEqual(self.state, "COMMAND")

        self.press("ctrl+a")
        self.type("so")
        self.press("Escape")
        self.assertEqual( (self.state, popup.get_visible()), ("COMMAND", False) )
        self.press("Escape")
        self.assertEqual(self.state, "INSERT")
        self.assert_text(SOURCE)

    def test_clicks_in_the_editor(self):
        self.press(TOGGLE)
        self.click(self.app.view, 200, 100)
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.entry.is_focus() )

    def test_file_type(self):
        self.press(TOGGLE)
        self.type("filetype gds")
        self.press("Down", "Return", "Return")
        self.assertEqual(self.app.buffer.get_language().get_id(), "gdscript")
        self.app.view.command.exec_with_args("set_file_type", self.app.view, "")

    def test_escape_from_the_output(self):
        self.press(TOGGLE)
        self.enter("help")
        self.press("Tab")
        self.assertTrue( self.panel.output.tree_view.is_focus() )
        self.press("Escape")
        self.assertEqual(self.state, "INSERT")
        self.assertTrue( self.app.view.is_focus() )

    def test_click_in_another_pane(self):
        first  = self.app.view
        second = self.app.split_view()
        self.addCleanup(self.app.close_split, second)

        first.grab_focus()
        self.app.wait(200)
        self.press(TOGGLE)
        self.assertEqual(first.state.name, "COMMAND")

        self.click(second, 150, 60)
        self.assertEqual(first.state.name, "INSERT")
        self.assertFalse( self.panel.get_visible() )
        self.assertIs(self.app.view, second)
        self.assertTrue( second.is_focus() )
