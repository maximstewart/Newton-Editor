# Python imports
import unittest

# Lib imports

# Application imports
from tests.harness.cases import NewtonCase



NAMES: list[str] = [
    "foo.py", "foo.py.bak", "foo.py.d/inside.py", "a b.py", "é.py", "a#%.py", "q'(1).py"
]



class OpeningFiles(NewtonCase):
    plugins = ["tabs_bar", "file_state_watcher", "file_history", "split_pane"]

    def setUp(self):
        super(OpeningFiles, self).setUp()

        for name in NAMES: self.write(name, f"{name}\n")

    def open(self, *names: str, **options):
        self.app.open(*[ self.folder / name for name in names ], **options)

    def send(self, event: str, data):
        """ As if another Newton was started with files. """
        event_system.emit(event, (data,))
        self.app.wait(100)

    def get_tab(self) -> str:
        """ The name on the tab that's marked. """
        tabs = self.app.find_widget("TabsWidget")
        tab  = tabs.get_tab_label( tabs.get_nth_page(tabs.get_current_page()) )

        return tab.file.fname

    def assert_shown(self, name: str):
        self.assertEqual( self.app.file.fpath, str(self.folder / name) )
        self.assertEqual( self.get_tab(), self.app.file.fname )

    def assert_opened_once(self, *names: str):
        for name in names:
            self.assertEqual( self.app.get_paths().count( str(self.folder / name) ), 1, name )


    def test_each_name_opens_once(self):
        # Note: Some contain the path of one that's open already, or look different in URIs.
        for name in NAMES:
            with self.subTest(name = name):
                self.open(name)
                self.assert_shown(name)
                self.assert_text(f"{name}\n")

                self.open(name)
                self.assert_opened_once(name)

    def test_open_file_is_shown(self):
        for name in NAMES: self.open(name)

        count = len( self.app.get_files() )
        for name in NAMES:
            self.open(name)
            self.assert_shown(name)

        self.assertEqual( len(self.app.get_files()), count )

    def test_cursor_is_kept_and_seen(self):
        self.write( "long.py", "line\n" * 300 )
        self.open("long.py")
        self.app.set_cursor(250)
        self.open("foo.py")
        self.open("long.py")
        self.app.wait(300)

        view = self.app.view
        area = view.get_visible_rect()
        line = view.get_iter_location( self.app.buffer.get_iter_at_line(250) )

        self.assertEqual(self.app.cursor[0], 250)
        self.assertTrue(area.y <= line.y <= area.y + area.height)

    def test_several_that_are_open(self):
        self.open("foo.py", "a b.py", "é.py")
        self.open("a b.py", "foo.py")
        self.assert_shown("a b.py")

    def test_several_with_new_ones(self):
        self.open("foo.py")
        self.open("foo.py", "a b.py", "é.py")
        self.assert_shown("a b.py")
        self.assert_opened_once("foo.py", "a b.py", "é.py")

    def test_nothing_to_open(self):
        # Note: Happens if the file dialog is cancelled.
        self.open("foo.py")
        self.open()
        self.assert_shown("foo.py")

    def test_files_from_another_newton(self):
        for name in ["foo.py", "a b.py", "é.py"]:
            self.send( "handle-file", str(self.folder / name) )
            self.assert_shown(name)

        self.send( "handle-file", str(self.folder / "a b.py") )
        self.assert_shown("a b.py")
        self.send( "handle-files", [(self.folder / "é.py").as_uri()] )
        self.assert_shown("é.py")
        self.assert_opened_once("foo.py", "a b.py", "é.py")

    def test_reopening_a_closed_file(self):
        self.open("foo.py")
        self.app.view.command.exec("close_file")
        self.app.wait(50)
        self.open("foo.py")
        self.open("a b.py")

        self.app.view.command.exec_with_args("file_history_pop", self.app.view, "T")
        self.app.wait(100)
        self.assert_shown("foo.py")
        self.assert_opened_once("foo.py")

    def test_dropping_on_another_pane(self):
        self.open("foo.py", "a b.py")
        first  = self.app.view
        second = self.app.split_view()
        self.addCleanup(self.app.close_split, second)

        self.app.focus(first)
        self.open("a b.py", view = second)

        self.assertIs(self.app.view, second)
        self.assert_shown("a b.py")
        self.assertEqual(first.command.get_file(first).fname, "foo.py")



if __name__ == "__main__":
    unittest.main()
