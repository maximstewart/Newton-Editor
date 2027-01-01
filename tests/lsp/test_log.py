# Python imports
import sys
import threading

from pathlib import Path
from unittest import mock

# Lib imports
from gi.repository import Gtk

# Application imports
from .partagaz_case import PartagazCase



class Log(PartagazCase):
    def setUp(self):
        super(Log, self).setUp()

        self.addCleanup(self.clear_log)
        self.panel._set_unseen(0)

    @property
    def title(self) -> str:
        """ Of its tab, which has the count of what wasn't seen yet. """
        return self.panel.stack.child_get_property(self.panel.log_list, "title")

    def open(self):
        self.panel.stack.set_visible_child(self.panel.log_list)
        self.panel.open()
        self.app.wait(200)

    def get_first_shown(self) -> str:
        """ The message of the entry at the top of what's visible. """
        start, _ = self.panel.log_list.tree_view.get_visible_range()
        return self.panel.log_list.store[start][4]

    def is_at_end(self) -> bool:
        adjustment = self.panel.log_list.get_vadjustment()
        return adjustment.get_value() >= adjustment.get_upper() - adjustment.get_page_size() - 1


    def test_what_servers_say(self):
        for method in ["window/logMessage", "window/showMessage"]:
            for kind in range(1, 6):
                self.server.notify(
                    "python", method, { "type": kind, "message": f"{kind}\nmore" }
                )

        # Note: The others are only for debugging the server.
        entries = [
            ( "python", "Error", "1" ), ( "python", "Warning", "2" ), ( "python", "Info", "3" )
        ]
        self.assert_logged(*entries, *entries)
        for _ in range(2): self.expect_error("1")

    def test_progress_of_java(self):
        self.start_client("java", self.folder)
        self.clear_log()

        for kind, message in [
            ( "Starting", "10% x" ), ( "Starting", "10% x" ), ( "Message", "" ),
            ( "Message", None ), ( "ServiceReady", "ServiceReady" )
        ]:
            self.server.notify("java", "language/status", { "type": kind, "message": message })

        self.assert_logged( ("java", "Info", "10% x"), ("java", "Info", "ServiceReady") )
        self.assertEqual(self.title, "Log")

        self.server.notify("java", "language/status", { "type": "Error", "message": "broke" })
        self.assert_soon(lambda: self.title, "Log (1)")
        self.expect_error("broke")

    def test_what_newton_logs(self):
        logger.debug("debug")
        logger.info("info")
        logger.warning("warning %d", 1)
        logger.error("error")

        thread = threading.Thread( target = lambda: logger.warning("from a thread") )
        thread.start()
        thread.join()

        try:
            1 / 0
        except ZeroDivisionError:
            sys.excepthook( *sys.exc_info() )

        self.assert_logged(
            ( "newton", "Warning", "warning 1" ),
            ( "newton", "Error",   "error" ),
            ( "newton", "Warning", "from a thread" ),
            ( "newton", "Error",   "Uncaught exception: ZeroDivisionError('division by zero')" )
        )
        self.assertIn( "Traceback", self.panel.log_list.store[-1][5] )
        self.assertEqual(self.title, "Log (4)")
        for text in ("error", "ZeroDivisionError"): self.expect_error(text)

        self.open()
        self.assertEqual(self.title, "Log")
        logger.warning("seen")
        self.app.wait(100)
        self.assertEqual(self.title, "Log")

    def test_scrolling(self):
        self.open()
        for i in range(1100): logger.warning("%d", i)
        self.assert_soon( lambda: self.get_log()[-1:], [ ("newton", "Warning", "1099") ] )
        self.assertEqual( len(self.get_log()), 1000 )
        self.app.wait_for(self.is_at_end, "it to follow")

        # Note: Rows only get their height a bit after being added.
        self.app.wait(500)
        self.panel.log_list.get_vadjustment().set_value(5000)
        self.app.wait(100)
        entry = self.get_first_shown()
        for _ in range(3): logger.warning("more")
        self.app.wait(300)
        self.assertEqual( self.get_first_shown(), entry, "It should stay where the user is" )

    def test_opening_shows_the_latest(self):
        for i in range(100): logger.warning("%d", i)
        self.app.wait(100)
        self.open()
        self.app.wait_for(self.is_at_end, "it to show the latest")

    def test_clearing(self):
        logger.warning("something")
        self.open()
        self.assertTrue( self.panel.clear_bttn.get_visible() )
        self.panel.clear_bttn.clicked()
        self.assertEqual( self.get_log(), [] )

        self.panel.stack.set_visible_child(self.panel.paned)
        self.assertFalse( self.panel.clear_bttn.get_visible() )

    def test_copying(self):
        for text in ("first", "second", "third"): logger.warning(text)
        self.open()
        selection = self.panel.log_list.tree_view.get_selection()
        selection.unselect_all()
        for row in (1, 2): selection.select_path( Gtk.TreePath(row) )

        # Note: So that it doesn't end up on the user's clipboard.
        with mock.patch.object(Gtk.Clipboard, "get") as get:
            self.panel.log_list._copy_selected()

        text = get.return_value.set_text.call_args.args[0]
        self.assertNotIn("first", text)
        for part in ("Warning newton: second", "Warning newton: third"): self.assertIn(part, text)

    def test_unloading(self):
        count = len(logger.handlers)
        logger.warning("on its way")
        self.app.unload_plugin("partagaz")
        self.assertEqual( len(logger.handlers), count - 1 )

        self.manager.log.error("java", "without partagaz")
        self.expect_error("without partagaz")
        log = Path.home() / ".config" / "newton" / "application.log"
        self.assertIn( "LSP (java): without partagaz", log.read_text() )

        self.app.load_plugin("partagaz")
        self.assertEqual( len(logger.handlers), count )
        self.clear_log()
        self.manager.log.error("java", "once")
        self.assert_logged( ("java", "Error", "once") )
        self.expect_error("once")
