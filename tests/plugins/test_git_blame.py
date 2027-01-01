# Python imports
import os
import sys
import time

from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest import mock

# Lib imports
from gi.repository import Gdk
from gi.repository import Gtk

# Application imports
from ..harness.cases import NewtonCase
from .git_mixin import ALICE, BOB, GitBlameMixin, GitSpecterMixin



A: str            = f"3/21/26 {ALICE}"
B: str            = f"12/1/25 {BOB}"
MANY: int         = 20000
# Note: In seconds. It takes much less, but the computer could be busy.
KEY_TIME: float   = 0.05



class Tooltip:
    def set_text(self, text: str):
        self.text = text



class GitBlame(GitBlameMixin, NewtonCase):
    plugins = ["split_pane", "git_blame"]

    def setUp(self):
        super(GitBlame, self).setUp()

        self.git("init")
        self.path = self.commit("a.py", "one\ntwo\nthree\n", "First\n\nWith <more>")
        self.commit("a.py", "one\n2\nthree\n", author = BOB, time = "2025-12-01T00:05:00")
        self.app.open(self.path)

    def toggle(self, view = None):
        view = view or self.app.view
        view.command.exec("toggle_git_blame")

    def start(self):
        self.toggle()
        self.assert_soon(self.get_shown, [A, B, A, ""])

    def insert(self, line: int, column: int, text: str):
        itr = self.app.buffer.get_iter_at_line(line)
        itr.forward_chars(column)
        self.app.buffer.insert(itr, text)

    def delete(self, start: tuple[int, int], end: tuple[int, int]):
        itrs = [ self.app.buffer.get_iter_at_line_offset(*place) for place in (start, end) ]
        self.app.buffer.delete(*itrs)


    def test_only_after_toggling(self):
        other = self.commit("b.py", "x\n")
        self.app.wait(300)
        self.assertIsNone( self.get_shown() )

        self.start()
        self.app.open(other)
        self.app.wait(300)
        self.assertEqual(self.app.file.fname, "b.py")
        self.assertIsNone( self.get_shown() )

        self.app.open(self.path)
        self.app.view.command.exec_with_args(
            "set_buffer", self.app.view,
            next(file for file in self.app.get_files() if file.fname == "a.py")
        )
        self.assertEqual( self.get_shown(), [A, B, A, ""] )

        blame = self.blame._blames[self.app.buffer]
        self.toggle()
        self.assertIsNone( self.get_shown() )
        self.insert(0, 0, "x\n")
        self.assertIsNone(blame._delay_id, "It shouldn't ask git anymore")
        self.assertIsNone( self.get_shown() )

    def test_off_after_closing(self):
        self.start()
        self.app.close_files()
        self.assertEqual(self.blame._blames, {})
        self.app.open(self.path)
        self.app.wait(300)
        self.assertIsNone( self.get_shown() )

    def test_split_views(self):
        self.start()
        first = self.app.view
        view  = self.app.split_view()
        self.addCleanup(self.app.close_split, view)
        view.set_buffer( first.get_buffer() )
        self.assertEqual( self.get_shown(view), [A, B, A, ""] )
        self.toggle(view)
        self.assertEqual( (self.get_shown(view), self.get_shown(first)), (None, None) )

    def test_commit_of_a_line(self):
        self.start()
        column  = self.get_column()
        tooltip = Tooltip()
        itr     = self.app.buffer.get_iter_at_line(0)
        self.assertTrue( column.do_query_tooltip(itr, None, 0, 0, tooltip) )
        commit  = self.git("rev-parse", "HEAD~1")
        self.assertEqual(
            tooltip.text,
            f"Commit: {commit}\nAuthor: {ALICE}\nDate: 3/21/26, 2:16 PM\n\nFirst\n\nWith <more>"
        )

        column.do_activate( itr, None, SimpleNamespace(get_time = lambda: 1000) )
        self.assertEqual( Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text(), commit )

        itr = self.app.buffer.get_iter_at_line(3)
        self.assertFalse( column.do_query_tooltip(itr, None, 0, 0, tooltip) )

    def test_lines_move_right_away(self):
        self.start()
        for name, edit, shown in [
            ( "above",        lambda: self.insert(0, 0, "x\ny\n"),    ["", "", A, B, A, ""] ),
            ( "splitting",    lambda: self.insert(0, 1, "\n"),        [A, "", B, A, ""] ),
            ( "at the end",   lambda: self.insert(0, 3, "\r\nx"),     [A, "", B, A, ""] ),
            ( "a whole line", lambda: self.delete((0, 0), (1, 0)),    [B, A, ""] ),
            ( "joining",      lambda: self.delete((0, 3), (1, 0)),    [A, A, ""] ),
            ( "everything",   lambda: self.delete((0, 0), (3, 0)),    [""] )
        ]:
            with self.subTest(name):
                self.app.buffer.set_text("one\n2\nthree\n")
                self.blame.update(self.app.buffer)
                self.assert_soon(self.get_shown, [A, B, A, ""])
                edit()
                self.assertEqual( self.get_shown(), shown )

    def test_asking_again_after_edits(self):
        self.start()
        self.insert(0, 3, "!")
        self.assertEqual( self.get_shown(), [A, B, A, ""] )
        self.assert_soon(self.get_shown, ["", B, A, ""])
        self.undo()
        self.assert_soon(self.get_shown, [A, B, A, ""])

    def test_new_commits(self):
        self.start()
        self.insert(3, 0, "four\n")
        self.app.file.save()
        self.assert_soon(self.get_shown, [A, B, A, "", ""])

        self.git("commit", "-am", "More", author = BOB, time = "2025-12-01T00:05:00")
        self.app.focus(self.app.view)
        self.assert_soon(self.get_shown, [A, B, A, B, ""])

    def test_reloading(self):
        self.start()
        self.path.write_text("new\none\n2\n")
        self.app.file.reload()
        self.assert_soon(self.get_shown, ["", A, B, ""])

    def test_nothing_to_show(self):
        self.app.open( self.write("new.py", "x\ny\n") )
        self.toggle()
        self.assert_soon(self.get_shown, ["Not in git", "", ""])

        self.app.close_files()
        self.toggle()
        self.assertEqual( self.get_shown(), ["Not saved yet"] )
        # Note: This one stays open for the other tests.
        self.toggle()

        with mock.patch.dict(os.environ, PATH = ""):
            self.app.open(self.path)
            self.toggle()
            self.assert_soon(self.get_shown, ["Needs git", "", "", ""])

        self.app.set_text("all\nnew\n")
        self.assert_soon(self.get_shown, ["Nothing committed", "", ""])

    def test_paths(self):
        for name in ["sub/with space é.py", "-dash.py"]:
            self.app.open( self.commit(name, "x") )
            self.toggle()
            self.assert_soon(self.get_shown, [A])

        link = self.folder.parent / f"{self.folder.name}-link.py"
        link.symlink_to(self.path)
        self.addCleanup(link.unlink)
        self.app.open(link)
        self.toggle()
        self.assert_soon(self.get_shown, [A, B, A, ""])

    def test_odd_line_ends(self):
        self.app.open( self.commit("odd.txt", "a\r\nb\u2029c\rd\n") )
        self.toggle()
        # Note: For git, the ones in the middle are a single line.
        self.assert_soon(self.get_shown, [A, "", "", "", ""])

    def test_long_names(self):
        self.app.open( self.commit("long.py", "x", author = "Somebody With A Long Name") )
        self.toggle()
        self.assert_soon(self.get_shown, ["3/21/26 Somebody With A Lon…"])

    def test_dates(self):
        now = datetime.now()
        for days, text in [(0, "Today"), (1, "Yesterday")]:
            moment = (now - timedelta(days = days)).isoformat(timespec = "seconds")
            self.app.open( self.commit(f"{days}.py", "x", time = moment) )
            self.toggle()
            self.assert_soon(self.get_shown, [f"{text} {ALICE}"])

        utils   = sys.modules["git_blame.utils"]
        to_date = utils.to_date
        new     = date(2027, 1, 1)
        self.assertEqual(to_date(datetime(2026, 12, 31, 23, 59), new), "Yesterday")
        self.assertEqual(to_date(datetime(2026, 12, 30, 23, 59), new), "12/30/26")
        self.assertEqual(to_date(datetime(2026, 1, 1), new), "1/1/26")
        self.assertEqual(to_date(datetime(2027, 1, 2), new), "1/2/27")
        self.assertEqual(utils.to_date_time( datetime(2026, 3, 1, 0, 5) ), "3/1/26, 12:05 AM")
        self.assertEqual(utils.to_date_time( datetime(2026, 3, 1, 12, 5) ), "3/1/26, 12:05 PM")

    def test_big_files(self):
        self.app.open( self.commit("big.py", "x = 1\n" * MANY) )
        self.toggle()
        self.assert_soon(lambda: bool( self.get_shown() ), True)

        times = []
        for _ in range(20):
            start = time.monotonic()
            self.insert(5, 0, "y\n")
            self.app.step()
            times.append(time.monotonic() - start)

        self.assertLess(sorted(times)[10], KEY_TIME)

    def test_unloading(self):
        self.start()
        column = self.get_column()
        self.app.unload_plugin("git_blame")
        self.assertIsNone( column.get_view() )
        self.insert(0, 0, "x\n")
        self.app.wait(700)
        self.app.load_plugin("git_blame")
        self.toggle()
        self.assert_soon(self.get_shown, ["", A, B, A, ""])



class OpeningGitSpecter(GitBlameMixin, GitSpecterMixin, NewtonCase):
    """ With a double click on a line in the gutter. """

    plugins = ["git_blame", "git_specter"]

    def setUp(self):
        super(OpeningGitSpecter, self).setUp()

        self.addCleanup(self.hide)
        self.git("init")
        lines     = [ f"line {i}" for i in range(300) ]
        self.path = self.commit("old.py", "\n".join(lines), "First")
        # Note: These are 30 lines further down in the editor.
        lines[20], lines[100], lines[200] = "here", "between", "there"
        self.commit("old.py", "\n".join(lines), "Second")
        self.git("mv", "old.py", "a.py")
        self.git("commit", "-m", "Move")
        self.commit("a.py", "\n".join([ "new" ] * 30 + lines), "Third")

        self.app.open(self.folder / "a.py")
        self.app.view.command.exec("toggle_git_blame")
        self.assert_soon(lambda: bool( self.get_shown() ), True)

    def press(self, line: int, time: int):
        """ The time is in milliseconds. """
        itr = self.app.buffer.get_iter_at_line(line)
        eve = SimpleNamespace(
            type = Gdk.EventType.BUTTON_PRESS, button = SimpleNamespace(button = 1),
            get_time = lambda: time
        )
        if not self.get_column().do_query_activatable(itr, None, eve): return

        self.get_column().do_activate(itr, None, eve)
        self.app.step()

    def double_click(self, line: int):
        self.get_column()._last_press = None
        for time in [1000, 1100]: self.press(line, time)

    def assert_shown(self, title: str, line: int):
        """ The line is the one that's scrolled to, starting at 0. """
        self.assertTrue( self.specter.is_visible() )
        self.assert_soon( lambda: title in self.specter.commit_lbl.get_text(), True )
        self.assertEqual( self.specter.commit_list.get_selected().get_title(), title )
        self.assertEqual(self.view._line, line)
        self.assertEqual(self.get_status(), "")
        self.app.wait(200)
        top = self.get_top_line(self.view.right)
        self.assertTrue(line - 30 < top <= line, top)

    def test_at_the_line(self):
        self.double_click(230)
        self.assert_shown("Second", 200)
        self.assertEqual( self.get_titles(), ["Third", "Move", "Second", "First"] )
        self.view.move_change(-1)
        self.assertEqual(self.view._line, 100)
        # Note: Other commits start at their first change.
        self.specter.commit_list.move(-10)
        self.assert_shown("Third", 0)

        # Note: Also while it's open, and for lines that moved in the editor since.
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "x\n" )
        self.double_click(51)
        self.assert_shown("Second", 20)
        self.assertEqual( self.get_titles()[0], "Uncommitted" )
        self.double_click(40)
        self.assert_shown("First", 9)

        # Note: Opening it by key is as always.
        self.hide()
        self.toggle()
        self.assert_shown("Uncommitted", 0)

    def test_only_double_clicks(self):
        for line, time in [(230, 1000), (231, 1100), (230, 1200), (230, 5000)]:
            self.press(line, time)
            self.assertFalse( self.specter.is_visible(), (line, time) )

        self.press(230, 5100)
        self.assertTrue( self.specter.is_visible() )
        self.hide()
        self.press(230, 5200)
        self.assertFalse( self.specter.is_visible() )

    def test_uncommitted_lines(self):
        self.app.buffer.insert( self.app.buffer.get_start_iter(), "x\n" )
        self.double_click(0)
        self.assertFalse( self.specter.is_visible() )

    def test_commits_that_are_not_listed(self):
        self.app.emit(
            "show_file_commit", view = self.app.view, commit_id = "abcdef0123", line = 1
        )
        self.assert_soon(self.get_status, "abcdef0 isn't in the list")
        self.assertEqual( len( self.get_titles() ), 4 )
        self.specter.commit_list.move(1)
        self.assert_shown("Third", 0)

    def test_without_git_specter(self):
        self.app.unload_plugin("git_specter")
        self.double_click(230)
        self.app.load_plugin("git_specter")
        self.double_click(230)
        self.assert_shown("Second", 200)
