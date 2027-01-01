# Python imports
import os
import time

from types import SimpleNamespace
from unittest import mock

# Lib imports
from gi.repository import Gdk

# Application imports
from ..harness.cases import NewtonCase
from .git_mixin import ALICE, BOB, GitSpecterMixin



FIRST: str       = "one\ntwo\nthree\nfour\n"
SECOND: str      = "zero\none\n2 two\nfour\n"
COMMITS: int     = 2000
LINES: int       = 20000
# Note: In seconds. It takes less, but the computer could be busy.
OPEN_TIME: float = 2
DIFF_TIME: float = 2



class GitSpecter(GitSpecterMixin, NewtonCase):
    plugins = ["git_specter"]

    def setUp(self):
        super(GitSpecter, self).setUp()

        self.addCleanup(self.hide)
        self.git("init", "--initial-branch=main")

    def press(self, *keys: int, control: bool = False):
        state = Gdk.ModifierType.CONTROL_MASK if control else Gdk.ModifierType(0)
        for key in keys:
            self.specter._keys.on_press( None, SimpleNamespace(keyval = key, state = state) )

    def open_two(self):
        self.commit("a.py", FIRST, "First\n\nWith <more>")
        self.app.open( self.commit("a.py", SECOND, "Second", author = BOB) )
        self.open_specter("Second", "First")

    def assert_sides(self, left: list[str], right: list[str]):
        self.assert_soon( self.get_sides, (left, right) )
        self.assertEqual(self.get_status(), "")


    # The list
    def test_going_back(self):
        self.open_two()
        self.assert_sides(
            [ "|",        "1  |one", "2 -|two",   "3 -|three", "4  |four" ],
            [ "1 +|zero", "2  |one", "3 +|2 two", "|",         "4  |four" ]
        )
        commit = self.git("rev-parse", "--short", "HEAD")
        self.assertEqual(self.view.left_lbl.get_text(), f"Before {commit}")
        self.assertEqual(self.view.right_lbl.get_text(), commit)
        self.assertEqual(
            self.specter.commit_lbl.get_text(), f"Second · {BOB}, 3/21/26, 2:16 PM"
        )
        self.assertIn( commit, self.specter.commit_list.store[0][0] )

        self.press(Gdk.KEY_Down)
        self.assert_sides(
            ["|"] * 4, ["1 +|one", "2 +|two", "3 +|three", "4 +|four"]
        )
        self.assertIn( "First\n\nWith &lt;more&gt;", self.specter.commit_list.store[1][1] )
        # Note: Around the end, and then to both ends.
        for key, title in [
            (Gdk.KEY_Down, "Second"), (Gdk.KEY_Page_Down, "First"), (Gdk.KEY_Page_Up, "Second")
        ]:
            self.press(key)
            self.assertEqual( self.specter.commit_list.get_selected().get_title(), title )

    def test_uncommitted(self):
        self.app.open( self.commit("a.py", FIRST, "First") )
        self.app.set_text("one\ntwo!\nthree\nfour\n")
        self.open_specter("Uncommitted", "First")
        self.assert_sides(
            ["1  |one", "2 -|two",  "3  |three", "4  |four"],
            ["1  |one", "2 +|two!", "3  |three", "4  |four"]
        )
        self.assertEqual(self.view.left_lbl.get_text(), "Last commit")
        self.hide()

        # Note: Line ends don't count.
        self.app.set_text( FIRST.replace("\n", "\r\n") )
        self.open_specter("First")

    def test_renames(self):
        self.commit("old é.py", FIRST, "First")
        self.git("mv", "old é.py", "new name.py")
        self.git("commit", "-m", "Move")
        self.app.open( self.commit("sub/new.py", "x\n", "Other") )
        self.app.open( self.commit("new name.py", FIRST + "five\n", "Third") )
        self.open_specter("Third", "Move", "First")
        self.press(Gdk.KEY_Down)
        same = ["1  |one", "2  |two", "3  |three", "4  |four"]
        self.assert_sides(same, same)
        self.assertIn( "No changes to the text", self.specter.commit_lbl.get_text() )

        self.press(Gdk.KEY_Down)
        self.assert_soon( lambda: self.get_sides()[0], ["|"] * 4 )

    def test_copies(self):
        """ They have nothing from the file that they were copied from. """
        self.commit("old.py", FIRST, "First")
        self.commit("copy.py", FIRST, "Copy")
        self.app.open( self.commit("copy.py", FIRST + "x\n", "Change") )
        self.open_specter("Change", "Copy")
        self.press(Gdk.KEY_Down)
        self.assert_soon( lambda: self.get_sides()[0], ["|"] * 4 )

    def test_subfolders_and_links(self):
        path = self.commit("sub/a.py", "x\n", "First")
        link = self.folder / "link.py"
        link.symlink_to(path)
        for name in [path, link]:
            self.app.open(name)
            self.open_specter("First")
            self.assert_sides(["|"], ["1 +|x"])
            self.hide()

    def test_removed_and_added_again(self):
        self.commit("a.py", "x\n", "First")
        self.git("rm", "a.py")
        self.git("commit", "-m", "Remove")
        self.app.open( self.commit("a.py", "y\n", "Again") )
        self.open_specter("Again", "Remove", "First")
        self.assert_sides(["|"], ["1 +|y"])
        self.press(Gdk.KEY_Down)
        self.assert_sides(["1 -|x"], ["|"])

    def test_merges(self):
        self.commit("a.py", "x\n", "First")
        self.git("checkout", "-b", "other")
        self.commit("a.py", "other\n", "Other", time = "2026-03-22T10:00:00")
        self.git("checkout", "main")
        self.commit("b.py", "x\n", "Elsewhere")
        self.git("merge", "other", "-m", "Clean merge")
        self.app.open(self.folder / "a.py")
        self.open_specter("Other", "First")
        self.hide()

        self.commit("a.py", "main\n", "Main")
        self.git("checkout", "other")
        self.commit("a.py", "more\n", "More")
        self.git("checkout", "main")
        with self.assertRaises(Exception): self.git("merge", "other")
        self.app.open( self.commit("a.py", "both\n", "Merge") )
        self.app.file.reload()
        self.toggle()
        self.assert_soon( lambda: self.get_titles()[:1], ["Merge"] )
        self.assertEqual( len( self.get_titles() ), 5 )
        self.assert_sides(["1 -|main"], ["1 +|both"])

    def test_nothing_to_list(self):
        self.app.open( self.write("a.py", "x\n") )
        self.toggle()
        self.assert_soon(self.get_status, "No commits yet")
        self.assertEqual(self.get_titles(), [])
        self.hide()

        self.app.close_files()
        self.toggle()
        self.assertEqual(self.get_status(), "Not saved yet")
        self.hide()

        self.app.open( self.commit("b.py", "x\n") )
        with mock.patch.dict(os.environ, PATH = ""):
            self.toggle()
            self.assert_soon(self.get_status, "Needs git")
        self.hide()

        os.rename(self.folder / ".git", self.folder / "git")
        self.toggle()
        self.assert_soon(self.get_status, "Not in git")


    # The diff
    def test_lining_up(self):
        for name, old, new, left, right in [
            ( "at the end",   "a\n", "a\nb\nc\n",
                ["1  |a", "|", "|"], ["1  |a", "2 +|b", "3 +|c"] ),
            ( "no line end",  "a\nb", "a\nc",     ["1  |a", "2 -|b"],  ["1  |a", "2 +|c"] ),
            ( "emptied",      "a\n\n", "",        ["1 -|a", "2 -|"],   ["|", "|"] ),
            ( "line ends",    "a\r\nb\r\n", "a\nc\n", ["1  |a", "2 -|b"], ["1  |a", "2 +|c"] ),
            ( "odd ends",     "a\u2029b\rc\n", "d\n", ["1 -|a b c"],   ["1 +|d"] ),
            ( "like a diff",  "@@ -1 +1 @@\n", "-- a\n++ b\n",
                ["1 -|@@ -1 +1 @@", "|"], ["1 +|-- a", "2 +|++ b"] ),
            ( "ten lines",    "a\n" * 9, "a\n" * 9 + "b\n",
                [ *[ f" {i}  |a" for i in range(1, 10) ], "|" ],
                [ *[ f" {i}  |a" for i in range(1, 10) ], "10 +|b" ] )
        ]:
            with self.subTest(name):
                file = f"{name}.txt"
                self.commit(file, old, "Old")
                self.app.open( self.commit(file, new, "New") )
                self.open_specter("New", "Old")
                # Note: The digits are as many as the longest number of that side has.
                strip = lambda sides: tuple( [ line.strip() for line in side ] for side in sides )
                self.assert_soon( lambda: strip(self.get_sides()), strip((left, right)) )
                self.hide()

    def test_colors(self):
        self.open_two()
        self.assert_soon( lambda: len( self.get_sides()[0] ), 5 )

        def get_tags(side, line: int, column: int = 0) -> set[str]:
            itr = side.buffer.get_iter_at_line_offset(line, column)
            return { tag.get_property("name") for tag in itr.get_tags() } \
                & { "changed", "filler", "span" }

        left, right = self.view.left, self.view.right
        self.assertEqual(
            [ get_tags(left, i) for i in range(5) ],
            [ {"filler"}, set(), {"changed"}, {"changed"}, set() ]
        )
        # Note: Only the '2 ' is new in that line.
        self.assertEqual(
            [ get_tags(right, 2, i) for i in range(4) ],
            [ {"changed", "span"}, {"changed", "span"}, {"changed"}, {"changed"} ]
        )
        self.assertEqual(get_tags(right, 3), {"filler"})
        self.assertEqual(left.buffer.get_language(), self.app.buffer.get_language())
        self.assertFalse( left.get_editable() or right.get_editable() )

    def test_files_without_a_diff(self):
        for name, content, status in [
            ("a.bin", b"a\0b", "Not a text file"), ("big.txt", b"x\n" * 1100000, "Too big to show")
        ]:
            path = self.commit(name, content, "First")
            path.write_text("x\n")
            self.app.open(path)
            self.open_specter("Uncommitted", "First")
            self.press(Gdk.KEY_Down)
            self.assert_soon(self.get_status, status)
            self.hide()

    def test_scrolling(self):
        lines  = [ f"line {i}" for i in range(LINES) ]
        self.commit("a.py", "\n".join(lines), "First")
        for i in [5000, 12000, 19000]: lines[i] = "x" * 300
        del lines[100:140]
        self.app.open( self.commit("a.py", "\n".join(lines), "Second") )

        start = time.monotonic()
        self.open_specter("Second", "First")
        self.assert_soon( lambda: len( self.get_side(self.view.left) ), LINES )
        self.assertLess(time.monotonic() - start, DIFF_TIME)
        self.assertEqual( len( self.get_side(self.view.right) ), LINES )

        def get_tops() -> list[int]:
            return [ self.get_top_line(side) for side in (self.view.left, self.view.right) ]

        def assert_shown(line: int):
            # Note: Gtk needs a while for the heights of this many lines.
            self.app.wait_for(
                lambda: not self.view._scroll_id and line - 60 < get_tops()[0] <= line,
                f"line {line} to show"
            )
            self.app.wait(100)
            left, right = get_tops()
            self.assertEqual(left, right)
            self.assertTrue(line - 60 < left <= line, f"{left} isn't near {line}")

        assert_shown(100)
        for line, is_back in [
            (5000, False), (12000, False), (19000, False), (19000, False), (12000, True)
        ]:
            self.press(Gdk.KEY_Up if is_back else Gdk.KEY_Down, control = True)
            assert_shown(line)

        # Note: The sizes of the views make no difference.
        self.view.set_position(60)
        assert_shown(12000)

        adjustment = self.view.adjustment
        adjustment.set_value( adjustment.get_upper() / 2 )
        self.app.wait(300)
        self.assertEqual( *get_tops() )

        # Note: The left one has no lines that are this long.
        sideways = [ side.get_hadjustment() for side in (self.view.left, self.view.right) ]
        sideways[1].set_value(500)
        self.assertEqual( sideways[1].get_value(), 500 )
        sideways[1].set_value(0)
        self.assertEqual( sideways[0].get_value(), 0 )

    def test_many_commits(self):
        commits = "".join(
            f"commit refs/heads/main\ncommitter C <c@c> {1700000000 + i} +0000\n"
            f"data {len(str(i))}\n{i}\nM 100644 inline a.py\ndata {len(str(i))}\n{i}\n"
            for i in range(COMMITS)
        )
        self.git("fast-import", "--quiet", text = commits)
        self.git("reset", "--hard")
        self.app.open(self.folder / "a.py")

        start = time.monotonic()
        self.toggle()
        self.assert_soon( lambda: len( self.get_titles() ), COMMITS )
        self.assertLess(time.monotonic() - start, OPEN_TIME)

        # Note: Faster than they can be shown, so only the last one is.
        for _ in range(50):
            self.press(Gdk.KEY_Down)
            self.app.wait(5)
        last = COMMITS - 51
        self.assert_sides([f"1 -|{last - 1}"], [f"1 +|{last}"])


    # The window
    def get_widths(self) -> list[int]:
        """ Of the list, and both views. """
        return [
            widget.get_allocated_width() if widget.get_visible() else 0
            for widget in (self.specter.commit_list, self.view.left, self.view.right)
        ]

    def assert_shares(self, share: float):
        """ How much of both views the left one has. """
        _, left, right = self.get_widths()
        self.assertAlmostEqual( left / (left + right), share, delta = 0.02 )

    def test_sizes(self):
        # Note: Others could have moved the handles.
        self.app.unload_plugin("git_specter")
        self.app.load_plugin("git_specter")
        self.open_two()
        self.assert_soon(self.get_status, "")
        self.app.wait(200)

        start = self.get_widths()
        self.assert_shares(0.5)
        self.assertAlmostEqual( start[0] / self.specter.get_allocated_width(), 0.25, delta = 0.02 )

        self.press(Gdk.KEY_Left, control = True)
        self.app.wait(200)
        hidden = self.get_widths()
        self.assertEqual(hidden[0], 0)
        self.assertGreater( sum(hidden), sum(start) - 30 )
        self.assert_shares(0.5)
        self.press(Gdk.KEY_Down)
        self.assert_soon( lambda: self.get_sides()[0], ["|"] * 4 )
        self.assertIn( "First", self.specter.commit_lbl.get_text() )

        self.specter.list_bttn.clicked()
        self.app.wait(200)
        self.assertEqual( self.get_widths(), start )

        self.view.set_position( self.view.get_position() // 2 )
        self.specter.paned.set_position(100)
        self.app.wait(200)
        self.assert_shares(0.25)
        self.specter.list_bttn.clicked()
        self.app.wait(200)
        self.assert_shares(0.25)

        self.hide()
        self.open_specter("Second", "First")
        self.assert_soon(self.get_status, "")
        self.app.wait(200)
        self.assertEqual( self.get_widths()[0], 0 )
        self.assert_shares(0.25)

        self.press(Gdk.KEY_Right, control = True)
        self.specter._fit_to_parent()
        self.app.wait(200)
        self.assertAlmostEqual( self.get_widths()[0], 100, delta = 2 )
        self.assert_shares(0.25)

        width = self.specter.get_allocated_width()
        self.specter.resize( width + 200, self.specter.get_allocated_height() )
        self.app.wait(300)
        self.assertGreater( self.specter.get_allocated_width(), width )
        self.assert_shares(0.25)

    def test_closing(self):
        self.open_two()
        for name, close in [
            ( "escape", lambda: self.press(Gdk.KEY_Escape) ),
            ( "focus",  lambda: self.specter.emit(
                "focus-out-event", Gdk.Event.new(Gdk.EventType.FOCUS_CHANGE)
            ) ),
            ( "key",    self.toggle ),
            ( "file",   lambda: self.app.view.command.exec("close_file") )
        ]:
            with self.subTest(name):
                if not self.specter.is_visible(): self.open_specter("Second", "First")
                close()
                self.assertFalse( self.specter.is_visible() )
                self.assertEqual( (self.get_titles(), self.get_sides()), ([], ([], [])) )

        # Note: What was still being read mustn't show up later.
        self.app.open(self.folder / "a.py")
        self.toggle()
        self.toggle()
        self.app.wait(300)
        self.assertEqual(self.get_titles(), [])

    def test_keys_with_alt(self):
        """ They aren't for us, and neither are others with Control. """
        self.open_two()
        for key, modifier in [
            *[ (key, Gdk.ModifierType.MOD1_MASK)
               for key in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down) ],
            (Gdk.KEY_c,    Gdk.ModifierType.CONTROL_MASK),
            (Gdk.KEY_Left, Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK)
        ]:
            eve = SimpleNamespace(keyval = key, state = modifier)
            self.assertFalse( self.specter._keys.on_press(None, eve) )

        self.assertTrue( self.specter.commit_list.get_visible() )

    def test_unloading(self):
        self.open_two()
        self.app.unload_plugin("git_specter")
        self.app.wait(300)
        self.app.load_plugin("git_specter")
        self.open_specter("Second", "First")
