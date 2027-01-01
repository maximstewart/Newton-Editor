# Python imports
from pathlib import Path

# Lib imports

# Application imports
from .case import CommandModeCase



class Files(CommandModeCase):
    plugins = ["tabs_bar", "file_state_watcher", "command_mode"]

    def setUp(self):
        super(Files, self).setUp()

        self.write_project({
            "foo.py":             "one\ntwo\nthree\n",
            "foo.py.bak":         "bak",
            "fox.md":             "fox",
            ".hidden":            "h",
            "sub/with space.txt": "sp\n"
        })
        self.app.open(self.folder / "foo.py")

    def run_command(self, text: str, **options):
        super(Files, self).run_command(text, **options)
        self.app.wait(50)

    def assert_shown(self, name: str):
        self.assertEqual( self.app.file.fpath, str(self.folder / name) )
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.entry.is_focus() )


    def test_opening(self):
        for name in ["foo.py.bak", "sub/with space.txt"]:
            self.run_command(f"e {name}")
            self.assert_shown(name)
            self.assert_text( (self.folder / name).read_text() )

        self.run_command( f"e {self.folder / 'fox.md'}" )
        self.assert_shown("fox.md")

    def test_opening_an_open_file(self):
        self.run_command("e foo.py.bak")
        count = len( self.app.get_files() )

        for path, name in [
            ( "foo.py",            "foo.py" ),
            ( "sub/../foo.py.bak", "foo.py.bak" )
        ]:
            self.run_command(f"e {path}")
            self.assert_shown(name)
            self.assertEqual( len(self.app.get_files()), count )

    def test_opening_fails(self):
        unreadable = self.write("unreadable", "x")
        unreadable.chmod(0)

        self.assert_error("e sub", "It's a folder")
        self.assert_error("e unreadable", "Couldn't open")
        self.assert_shown("foo.py")

    def test_new_file(self):
        path = self.folder / "sub" / "new one.py"
        self.run_command("e sub/new one.py")
        self.assert_shown("sub/new one.py")
        self.assert_says("New file")
        self.assertFalse( path.exists() )
        self.assertEqual(self.app.file.ftype, "python")

        self.leave()
        self.app.buffer.insert_at_cursor("x = 1\n")
        self.app.view.command.exec("save_file")
        self.app.wait(200)

        self.assertEqual(path.read_text(), "x = 1\n")
        self.assertFalse( self.app.buffer.get_modified() )
        self.assertFalse(self.app.file.was_deleted)

    def test_new_file_in_a_missing_folder(self):
        self.run_command("e missing/a.txt")
        self.assert_says("doesn't exist")

        self.app.buffer.set_text("unsaved")
        self.assert_error("w", "Couldn't save")
        self.expect_errors()
        self.assert_error("q", "unsaved")
        self.assert_shown("missing/a.txt")

        self.run_command("q!")
        self.assert_shown("foo.py")

    def expect_errors(self):
        # Note: Saving logs why it failed too.
        self.app.errors.messages.clear()

    def test_home_folder(self):
        self.run_command("e ~/none.txt")
        self.assertEqual( self.app.file.fpath, str(Path.home() / "none.txt") )

    def test_reloading(self):
        self.run_command("2")
        self.app.buffer.insert_at_cursor("NEW")
        self.assert_error("e", "unsaved")

        self.write("foo.py", "1\n2\n3\n4\n")
        self.run_command("e!")
        self.assert_text("1\n2\n3\n4\n")
        self.assertEqual(self.app.cursor, (1, 0))
        self.assertFalse( self.app.buffer.get_modified() )

        self.write("foo.py", b"\xff")
        self.assert_error("e!", "Couldn't reload")
        self.write("foo.py", "1\n")

    def test_saving(self):
        path = self.folder / "foo.py"
        self.app.buffer.set_text("first")
        self.run_command("w")
        self.assertEqual(path.read_text(), "first")
        self.assertFalse( self.app.buffer.get_modified() )
        self.assert_says(f"Saved '{path}'")

        self.app.buffer.set_text("second")
        self.run_command("wa")
        self.assertEqual(path.read_text(), "second")
        self.assert_says("Saved 1 file")

        self.app.buffer.set_text("third")
        path.chmod(0o444)
        self.assert_error("w", "Couldn't save")
        self.expect_errors()
        self.assertTrue( self.app.buffer.get_modified() )
        path.chmod(0o644)

    def test_saving_and_closing(self):
        self.app.buffer.set_text("saved\n")
        self.run_command("wq")
        self.assertEqual( (self.folder / "foo.py").read_text(), "saved\n" )
        self.assert_says("Closed 'foo.py'")
        self.assertNotIn( str(self.folder / "foo.py"), self.app.get_paths() )

    def test_switching(self):
        for name in ["fox.md", "foo.py.bak"]: self.run_command(f"e {name}")
        paths = self.app.get_paths()

        seen = []
        for _ in paths:
            seen.append(self.app.file.fpath)
            self.run_command("bn")

        self.assertCountEqual(seen, paths)
        self.assertEqual(self.app.file.fpath, seen[0])
        self.run_command("bp")
        self.assertEqual(self.app.file.fpath, seen[-1])

    def test_closing_all(self):
        for name in ["fox.md", "foo.py.bak"]: self.run_command(f"e {name}")
        self.assert_error("q x", "Not known")

        for _ in self.app.get_files(): self.run_command("q!")
        self.assertEqual(self.app.get_paths(), ["buffer"])
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue( self.panel.entry.is_focus() )

        self.run_command("bn")
        self.assert_says("There is no other file")

    def test_closing_another_way(self):
        self.app.view.command.exec("close_file")
        self.app.wait(100)
        self.assertEqual(self.state, "COMMAND")

    def test_completing_paths(self):
        (Path.home() / "some folder").mkdir(exist_ok = True)

        for text, completed in [
            ( "e foo",       "e foo.py" ),
            ( ":e fox",      ":e fox.md" ),
            ( "e su",        "e sub/" ),
            ( "e sub/w",     "e sub/with space.txt" ),
            ( "e .h",        "e .hidden" ),
            ( "e ~/some f",  "e ~/some folder/" ),
            ( "e zz",        "e zz" ),
            ( "e missing/z", "e missing/z" )
        ]:
            with self.subTest(text = text):
                self.assertEqual(self.complete(text), completed)
                self.assertTrue( self.panel.entry.is_focus() )

    def test_listing_paths(self):
        self.assertEqual(self.complete("e fo"), "e fo")
        self.assertEqual(self.messages, ["foo.py", "foo.py.bak", "fox.md"])
