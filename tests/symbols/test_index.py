# Python imports
import os

from unittest import mock

# Lib imports

# Application imports
from .case import SymbolsCase



MAIN: str  = "from base import Base\nclass Main(Base):\n    def f(self):\n        self.^\n"
FILES: dict[str, str] = {
    "main.py":     MAIN,
    "base.py":     "class Base:\n    one = 1\n",
    ".gitignore":  "build/\n",
    "build/b.py":  "generated = 1\n"
}



class Index(SymbolsCase):
    def setUp(self):
        super(Index, self).setUp()
        self.open_project(FILES, "main.py")
        self.assert_names("f", "one")

    def refresh(self):
        """ As when coming back to the editor a while later. """
        for index in self.cache._indexes.values(): index._refreshed_at = None
        self.cache.prepare(self.app.file)
        self.wait_until_read()

    def assert_after(self, *names: str):
        # Note: The list is kept while only its own word is typed.
        self.app.set_text("")
        self.assert_at(MAIN, *names)


    def test_changed_elsewhere(self):
        self.write("base.py", "class Base:\n    one = 1\n    two = 2\n")
        self.refresh()
        self.assert_after("f", "one", "two")

        (self.folder / "base.py").unlink()
        self.refresh()
        self.assert_after("f")

        self.write("base.py", "class Base:\n    three = 1\n")
        self.refresh()
        self.assert_after("f", "three")

    def test_only_changed_files_are_read(self):
        index = list( self.cache._indexes.values() )[-1]
        with mock.patch.object(index, "_read", wraps = index._read) as read:
            self.refresh()
            self.assertEqual(read.call_count, 0)
            self.write("more.py", "a = 1\n")
            self.refresh()
            self.assertEqual( [ call.args[0] for call in read.call_args_list ], [ str(self.folder / "more.py") ] )

    def test_saving(self):
        self.app.open(self.folder / "base.py")
        self.app.set_text("class Base:\n    saved = 1\n")
        self.app.view.command.exec("save_file")
        self.wait_until_read()
        self.app.open(self.folder / "main.py")
        self.app.wait(100)
        self.assert_after("f", "saved")

    def test_edits_below_the_word(self):
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "    def g(self): ...\n" )
        self.app.buffer.insert_at_cursor("x")
        self.app.buffer.undo()
        self.assert_after("f", "one")
        self.assert_at(f"{MAIN}    def g(self): ...\n", "f", "g", "one")

    def test_ignored_and_odd_files(self):
        self.write("bytes.py", b"class \xff\x00Odd:\n  odd_one = 1\n")
        self.write("huge.py", "huge = 1\n" * 200000)
        self.write("other.java", "class Other {}")
        os.symlink( "nowhere.py", self.folder / "link.py" )
        self.refresh()
        for word in ["gener", "hug", "Othe"]: self.assert_at(f"{word}^\n")

    def test_folders_that_are_not_projects(self):
        folder = self.folder / "plain"
        with mock.patch( f"{type(self.cache._root).__module__}.MARKERS", () ):
            for name in ["a.py", "near/b.py", "near/far/c.py"]:
                self.write(f"plain/{name}", f"found_{name[-4]} = 1\n")

            self.app.open(folder / "a.py")
            self.wait_until_read()
            self.assert_at("foun^\n", "found_b")

    def test_unsaved_and_other_files(self):
        self.app.view.command.exec("new_file")
        self.assert_at("class A:\n    a = 1\nA.^\n")
        self.app.open( self.write("notes.txt", "") )
        self.assert_at("Ma^\n")

    def test_unloading(self):
        index = list( self.cache._indexes.values() )[-1]
        self.write("more.py", "a = 1\n")
        index._refreshed_at = None
        index.refresh()
        self.app.wait(300)
        index.read_again( str(self.folder / "more.py") )
        with mock.patch.object(index, "_read") as read:
            self.app.unload_plugin("symbols_completer")
            self.app.wait(200)
            self.assertEqual(read.call_count, 0)

        names = [ item.get_name() for item in self.app.view.get_completion().get_providers() ]
        self.assertNotIn("Project Symbols", names)

        self.app.load_plugin("symbols_completer")
        self.wait_until_read()
        self.assert_after("f", "one")
