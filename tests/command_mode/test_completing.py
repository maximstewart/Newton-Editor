# Python imports
import time

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from .case import CommandModeCase



MANY: int         = 10000
SHOWN: int        = 200
# Note: In seconds. It takes much less, but the computer could be busy.
KEY_TIME: float   = 0.15
ODD_NAME: str     = "it's $5.txt"



class Completing(CommandModeCase):
    def setUp(self):
        super(Completing, self).setUp()

        self.write_project({
            "main.py": "x = 1\n", "map.py": "", "a b.txt": "", ".hidden": "",
            "src/one.py": "", "src/two.py": "", "src/deep/three.py": "", ODD_NAME: ""
        })
        self.leave()
        self.app.open(self.folder / "main.py")
        self.toggle()

    @property
    def popup(self):
        return self.panel.popup

    def type(self, text: str):
        """ As the user does, unlike 'set_text'. """
        self.panel.set_text("")
        self.panel.entry.set_text(text)
        self.panel.entry.set_position(-1)
        self.app.step()

    def get_labels(self, text: str = None) -> list[str]:
        """ What's shown, for a text if there is one. """
        if not text is None: self.type(text)
        self.assertEqual( self.popup.get_visible(), self.popup.is_open() )

        return [ row[0] for row in self.popup.store ] if self.popup.is_open() else []

    def take(self, text: str) -> str:
        """ Returns the line after taking the first row with Tab. """
        self.type(text)
        self.assertTrue(self.popup.is_open(), text)
        self.press("Tab")
        self.assertTrue( self.panel.entry.is_focus() )
        self.assertEqual( self.panel.entry.get_position(), len(self.line) )

        return self.line



class Commands(Completing):
    def test_matching(self):
        for text, labels in [
            ( "s",       ["s", "sort"] ),
            ( "so",      ["sort"] ),
            ( "w",       ["w", "wa", "wq"] ),
            ( "p",       ["P"] ),
            ( ":tr",     ["transparency"] ),
            ( "%so",     ["sort"] ),
            ( "1,$so",   ["sort"] ),
            ( "'<,'>so", ["sort"] ),
            ( "help",    ["help"] )
        ]:
            with self.subTest(text = text): self.assertEqual(self.get_labels(text), labels)

        self.assertIn("Lists the commands", self.popup.store[0][1])
        self.assertFalse( self.popup.title_lbl.get_visible() )

    def test_nothing_to_show(self):
        for text in [
            "", " ", ":", "%", "12", "/so", "?so", "s/so", "sort n", "zz", "q!", "e!", "!", "!ls"
        ]:
            with self.subTest(text = text): self.assertEqual(self.get_labels(text), [])

    def test_taking(self):
        for text, line in [("so", "sort"), ("%so", "%sort"), (":  TR", ":  transparency")]:
            self.assertEqual(self.take(text), line)
            self.assertFalse( self.popup.is_open() )

    def test_from_other_plugins(self):
        registry = self.mode.registry
        entry    = type( registry.get("help") )("hello", "Says <hello>", None)
        registry.add(entry)
        self.addCleanup(registry.remove, "hello")
        self.assertEqual(self.get_labels("he"), ["help", "hello"])



class Paths(Completing):
    def test_listing(self):
        for text, labels in [
            ( "e ",         ["a b.txt", ODD_NAME, "main.py", "map.py", "src/"] ),
            ( "e ma",       ["main.py", "map.py"] ),
            ( "e .",        [".git/", ".hidden"] ),
            ( "e src/",     ["deep/", "one.py", "two.py"] ),
            ( "e src/o",    ["one.py"] ),
            ( "e src/../m", ["main.py", "map.py"] ),
            ( "e a ",       ["a b.txt"] ),
            ( "e zz",       [] ),
            ( "e nope/",    [] ),
            ( "e main.py/", [] ),
            ( f"e {self.folder}/src/t", ["two.py"] )
        ]:
            with self.subTest(text = text): self.assertEqual(self.get_labels(text), labels)

    def test_title(self):
        for text, title in [
            ("e ", f"~/{self.folder.name}"), ("e src/", f"~/{self.folder.name}/src"), ("e /", "/")
        ]:
            self.type(text)
            self.assertEqual(self.popup.title_lbl.get_text(), title)
            self.assertTrue( self.popup.title_lbl.get_visible() )

    def test_going_through_folders(self):
        self.assertEqual(self.take("e sr"), "e src/")
        self.assertEqual( self.get_labels(), ["deep/", "one.py", "two.py"] )
        self.press("Tab")
        self.assertEqual(self.line, "e src/deep/")
        self.press("Tab")
        self.assertEqual(self.line, "e src/deep/three.py")
        self.assertFalse( self.popup.is_open() )

        self.panel.entry.emit("activate")
        self.app.wait(100)
        self.assertEqual(self.app.file.fname, "three.py")

    def test_home(self):
        self.assertEqual(self.take(f"e ~/{self.folder.name}/ma"), f"e ~/{self.folder.name}/main.py")

    def test_without_a_folder(self):
        self.leave()
        self.app.close_files()
        self.toggle()
        self.mode._root._root = ""
        self.assertEqual(self.get_labels("e ma"), [])
        self.assertEqual( self.get_labels(f"e {self.folder}/map"), ["map.py"] )

    def test_many(self):
        folder = self.folder / "many"
        folder.mkdir()
        for i in range(MANY): (folder / f"f{i:05}").touch()

        start = time.monotonic()
        self.type("e many/f")
        self.assertLess(time.monotonic() - start, KEY_TIME)
        self.assertEqual( len( self.get_labels() ), SHOWN )
        self.assertEqual( self.popup.more_lbl.get_text(), f"... and {MANY - SHOWN} more" )
        self.assertTrue( self.popup.more_lbl.get_visible() )
        self.type("e many/f0000")
        self.assertFalse( self.popup.more_lbl.get_visible() )



class ShellPaths(Completing):
    def test_taking(self):
        for text, line in [
            ( "!cat ma",            "!cat main.py" ),
            ( "%!cat src/o",        "%!cat src/one.py" ),
            ( "!cat a",             r"!cat a\ b.txt" ),
            ( r"!cat a\ b",         r"!cat a\ b.txt" ),
            ( '!cat "a ',           '!cat "a b.txt"' ),
            ( '!cat src/"o',        '!cat src/"one.py"' ),
            ( '!cat "src/o',        '!cat "src/one.py"' ),
            ( '!cat "src"/o',       '!cat "src"/one.py' ),
            ( "!cat it",            r"!cat it\'s\ \$5.txt" ),
            ( '!cat "it',           r'''!cat "it's \$5.txt"''' ),
            ( "!cat 'it",           r"""!cat 'it'\''s $5.txt'""" ),
            ( "!cat main.py>ma",    "!cat main.py>main.py" ),
            ( "!ls|cat src/t",      "!ls|cat src/two.py" ),
            ( "!src/o",             "!src/one.py" ),
            ( "! cat  'sr",         "! cat  'src/" ),
            ( f"!cat ~/{self.folder.name}/ma", f"!cat ~/{self.folder.name}/main.py" )
        ]:
            with self.subTest(text = text): self.assertEqual(self.take(text), line)

    def test_what_is_taken_works(self):
        (self.folder / ODD_NAME).write_text("found it\n")
        for text in ["!cat it", '!cat "it', "!cat 'it"]:
            self.run_command( self.take(text) )
            self.assert_says("found it")

    def test_programs(self):
        for text in ["!ma", "! ma", "!ls; ma", "!ls | ma", "!ls && ma"]:
            self.assertEqual(self.get_labels(text), [], text)

        # Note: It isn't the home folder in quotes.
        self.assertEqual(self.get_labels(f"!cat '~/{self.folder.name}/ma"), [])



class Size(Completing):
    def test_height(self):
        """ It has to fit to what's shown, also if it was lower before. """
        for text in ["so", "s", "t", "w", "e ", "e src/"]:
            self.type(text)
            self.app.wait(100)
            last = Gtk.TreePath( len(self.popup.store) - 1 )
            area = self.popup.tree_view.get_background_area(last)
            self.assertAlmostEqual(
                self.popup.scroller.get_allocated_height(), area.y + area.height,
                delta = 2, msg = text
            )



class Keys(Completing):
    def get_selected(self) -> str:
        """ The label. """
        model, itr = self.popup.tree_view.get_selection().get_selected()
        return model[itr][0] if itr else None

    def test_going_through_it(self):
        self.type("w")
        seen = [ self.get_selected() ]
        for key in ["Down", "Down", "Down", "Up", "Up"]:
            self.press(key)
            seen.append( self.get_selected() )

        self.assertEqual(seen, ["w", "wa", "wq", "w", "wq", "wa"])
        self.assertEqual(self.line, "w", "It should only change once it's taken")
        self.press("Tab")
        self.assertEqual(self.line, "wa")

    def test_enter(self):
        """ The first one only takes what's selected, unless the line is done. """
        self.app.set_text("b\na\n")
        self.type("so")
        self.press("Return")
        self.assertEqual(self.line, "sort")
        self.assert_text("b\na\n")
        self.assertFalse( self.popup.is_open() )

        self.type("sort")
        self.panel.entry.emit("activate")
        self.assertFalse( self.popup.is_open() )
        self.assert_text("a\nb\n")

    def test_lines_that_are_done(self):
        for text, is_done in [
            ("w", True), ("wa", True), ("so", False), ("%so", False), ("%sort", True), ("W", False),
            ("filetype ", True), ("filetype p", False), ("filetype python", True),
            ("!ls src/", True), ("!ls src", True), ("!ls sr", False), ("!ls src/o", False),
            ("!cat src/one.py", True), ("e ", True), ("e src/one.py", True), ("e src/on", False)
        ]:
            self.type(text)
            self.assertTrue(self.popup.is_open(), text)
            self.assertEqual(self.popup.is_done(text), is_done, text)

    def test_what_was_gone_to_is_taken(self):
        self.type("w")
        self.press("Down", "Return")
        self.assertEqual(self.line, "wa")
        self.type("filetype ")
        self.press("Down", "Up", "Return")
        self.assertEqual(self.line, "filetype auto")

        # Note: Only until something else is typed.
        self.type("wa")
        self.press("Down")
        self.type("w")
        self.assertEqual(self.get_selected(), "w")
        self.assertTrue( self.popup.is_done("w") )

    def test_escape(self):
        self.type("w")
        self.press("Escape")
        self.assertFalse( self.popup.is_open() )
        self.assertEqual( (self.state, self.line), ("COMMAND", "w") )
        self.press("Escape")
        self.assertEqual(self.state, "INSERT")

    def test_earlier_commands(self):
        for command in ["help", "w"]: self.run_command(command)
        self.press("Up")
        self.assertEqual(self.line, "w")
        self.assertFalse( self.popup.is_open() )
        self.press("Up")
        self.assertEqual(self.line, "help")

    def test_clicking(self):
        self.type("w")
        self.popup.tree_view.row_activated( Gtk.TreePath(2), self.popup.tree_view.get_column(0) )
        self.assertEqual(self.line, "wq")
        self.assertFalse( self.popup.is_open() )

    def test_closing(self):
        self.type("w")
        self.panel.entry.emit( "focus-out-event", Gdk.Event.new(Gdk.EventType.FOCUS_CHANGE) )
        self.assertFalse( self.popup.is_open() )

        self.type("w")
        self.leave()
        self.assertFalse( self.popup.is_open() )

    def test_while_something_is_asked(self):
        self.app.set_text("a a\n")
        self.run_command("s/a/b/gc")
        self.assertTrue(self.prompt)
        self.panel.entry.set_text("w")
        self.assertFalse( self.popup.is_open() )
        self.press("Escape")

        self.type("w")
        self.assertTrue( self.popup.is_open() )
