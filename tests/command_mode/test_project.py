# Python imports
import os
import stat

# Lib imports

# Application imports
from ..harness.pause_watch import PauseWatch
from ..harness.requirements import RIPGREP
from .case import CommandModeCase



FILES: dict[str, str | bytes]    = {
    "main.py":               "old = 1\nprint(old, \"é\")\n",
    "sub/a.py":              "x = old\n",
    "sub/crlf.txt":          "old\r\nkeep\r\nold old\r\n",
    "sub/bom.txt":           b"\xef\xbb\xbfold\n",
    "sub/deep/n w <&>.md":   "old & <b>\n",
    "no_line_end":           "old"
}
LEFT_ALONE: dict[str, str | bytes] = {
    ".gitignore":            "ignored/\n",
    ".hidden":               "old",
    "ignored/a.js":          "old",
    "latin.txt":             b"old \xe9\n",
    "binary.dat":            b"old\0old",
    "without.md":            "nothing",
    "empty":                 ""
}
# Note: Takes ages on a line of many 'a'.
SLOW: str                        = "P s/(a+)+$/x/"



class ProjectReplace(CommandModeCase):
    requires = [RIPGREP]

    def setUp(self):
        super(ProjectReplace, self).setUp()

        self.write_project({ **FILES, **LEFT_ALONE })
        self.app.open(self.folder / "main.py")

    def read(self, name: str) -> bytes:
        return (self.folder / name).read_bytes()

    def get_listed(self) -> list[str]:
        """ The file of each match that's listed. """
        return [
            os.path.relpath(row[1]["path"], self.folder)
            for row in self.panel.output.store if row[1]
        ]

    def assert_unchanged(self, files: dict[str, str | bytes]):
        for name, content in files.items():
            content = content.encode() if isinstance(content, str) else content
            self.assertEqual(self.read(name), content, name)

    def assert_mentioned(self, *texts: str):
        """ That one message has all of these. """
        self.assertTrue(
            any( all(text in message for text in texts) for message in self.messages ),
            f"{texts} isn't in {self.messages}"
        )


    def test_asks_first(self):
        self.run_command("P s/old/new/g")
        self.assertEqual(
            self.prompt, "Replace 9 in 6 files? Enter to replace, Escape to cancel"
        )
        self.assertEqual( set(self.get_listed()), set(FILES) )
        self.assert_mentioned("aren't UTF-8", ": 1")
        self.assert_unchanged({ **FILES, **LEFT_ALONE })

        self.press("Escape")
        self.assert_says("Cancelled")
        self.assertEqual(self.state, "COMMAND")
        self.run_command("")
        self.assert_unchanged(FILES)

    def test_replaces_and_takes_back(self):
        script = self.folder / "sub" / "a.py"
        script.chmod(0o755)
        link   = self.folder / "link.py"
        link.symlink_to(self.folder / "main.py")
        other  = self.folder.parent / f"{self.folder.name}_hard_link"
        other.hardlink_to(script)

        self.run_command("P s/old/new/g")
        self.run_command("")

        for name, content in FILES.items():
            content = content.encode() if isinstance(content, str) else content
            self.assertEqual( self.read(name), content.replace(b"old", b"new"), name )

        self.assert_unchanged(LEFT_ALONE)
        self.assertEqual( stat.S_IMODE( script.stat().st_mode ), 0o755 )
        self.assertEqual( other.read_text(), "x = new\n" )
        self.assertTrue( link.is_symlink() )
        self.assertEqual( list( self.folder.rglob("tmp*") ), [] )

        self.run_command("P undo")
        self.assert_unchanged({ **FILES, **LEFT_ALONE })
        self.run_command("P undo")
        self.assert_says("There is nothing to undo")

    def test_open_files(self):
        self.run_command("P s/old/new/g")
        self.run_command("")
        new = FILES["main.py"].replace("old", "new")
        self.assertFalse( self.app.buffer.get_modified() )
        self.assert_one_undo(FILES["main.py"], new)

    def test_open_file_with_unsaved_changes(self):
        self.app.buffer.insert( self.app.buffer.get_end_iter(), "more old\n" )
        unsaved = self.app.text

        self.run_command("P s/old/new/g")
        self.run_command("")
        self.assert_text( unsaved.replace("old", "new") )
        self.assertTrue( self.app.buffer.get_modified() )
        self.assert_unchanged({ "main.py": FILES["main.py"] })

        self.run_command("P undo")
        self.assert_text(unsaved)

    def test_files_that_change_meanwhile(self):
        names = [ "sub/a.py", "no_line_end", "sub/crlf.txt" ]
        (self.folder / "sub" / "crlf.txt").chmod(0o444)

        self.run_command("P s/old/new/g")
        self.write(names[0], "old and changed\n")
        (self.folder / names[1]).unlink()
        self.run_command("")

        self.assertEqual( self.read(names[0]), b"old and changed\n" )
        self.assertFalse( (self.folder / names[1]).exists() )
        self.assert_unchanged({ names[2]: FILES[names[2]] })
        self.assert_mentioned("no_line_end", "No such")
        self.assert_mentioned("crlf.txt", "read-only")

    def test_open_file_that_changed_elsewhere(self):
        self.write("main.py", "old elsewhere\n")
        self.run_command("P s/old/new/g")
        self.run_command("")
        self.assert_text(FILES["main.py"])
        self.assertEqual( self.read("main.py"), b"old elsewhere\n" )

    def test_undo_leaves_changed_files(self):
        self.run_command("P s/old/new/g")
        self.run_command("")
        self.write("no_line_end", "new!")
        self.run_command("P undo")

        self.assertEqual( self.read("no_line_end"), b"new!" )
        self.assert_mentioned("no_line_end")
        self.assert_unchanged({ "sub/a.py": FILES["sub/a.py"] })

    def test_only_some_files(self):
        # Note: The last one that matches a file counts, as in .gitignore.
        for command, names in [
            ( "P *.py s/old/q/",         ["main.py", "main.py", "sub/a.py"] ),
            ( "P sub/** !*.py s/old/q/", [
                "sub/bom.txt", "sub/crlf.txt", "sub/crlf.txt", "sub/deep/n w <&>.md"
            ] )
        ]:
            self.panel.output.clear()
            self.run_command(command)
            self.assertCountEqual(self.get_listed(), names)
            self.press("Escape")

        self.run_command("P *.zz s/old/q/")
        self.assert_says("Nothing to replace")

    def test_errors(self):
        for command in ["P", "P foo", "P s/a/b/c", "P [ s/old/q/"]: self.assert_error(command, "")

    def test_opening_a_match(self):
        self.run_command("P s/old/new/g")
        item = next(
            row[1] for row in self.panel.output.store
            if row[1] and row[1]["path"].endswith("crlf.txt") and row[1]["line"] == 2
        )
        self.panel.output._on_open(item)
        self.app.wait(300)

        self.assertEqual(self.app.file.fname, "crlf.txt")
        self.assertEqual(self.app.cursor, (2, 0))
        self.assertEqual(self.state, "COMMAND")
        self.assertTrue(self.prompt)
        self.assertTrue( self.panel.entry.is_focus() )

    def test_dropping_the_question(self):
        self.run_command("P s/old/q/")
        self.run_command("1")
        self.assertEqual(self.prompt, "")

        self.run_command("P s/old/q/")
        self.toggle()
        self.toggle()
        self.assertEqual(self.prompt, "")
        self.run_command("")
        self.assert_unchanged(FILES)

    def test_stopping_a_search(self):
        self.write("slow.txt", "a" * 40 + "!\n")
        with PauseWatch() as watch:
            self.start(SLOW)
            self.app.wait(1000)

        self.assertTrue(self.is_busy)
        self.assertLess(watch.longest, 0.5)
        process = self.mode.project._scan._process

        self.press("Escape")
        self.app.wait(100)
        self.assertIsNotNone( process.poll() )
        self.assert_says("Stopped")
        self.assertEqual(self.state, "COMMAND")

        self.start(SLOW)
        self.start("1")
        self.assertFalse(self.is_busy)

        self.start(SLOW)
        process = self.mode.project._scan._process
        self.app.unload_plugin("command_mode")
        self.app.wait(100)
        self.assertIsNotNone( process.poll(), "Unloading should stop it" )
        self.app.load_plugin("command_mode")
