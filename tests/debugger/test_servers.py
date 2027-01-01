# Python imports
import sys
import time

from pathlib import Path

# Lib imports
from gi.repository import Gtk

# Application imports
from .case import DebuggerCase



SERVER: Path = Path(__file__).with_name("fake_server.py")



class FakeAdapter:
    def __init__(self, path: Path):
        super(FakeAdapter, self).__init__()

        self.path: Path   = path
        self.server: dict = {}


    def use(self, mode: str):
        self.server = { "command": [ sys.executable, str(SERVER), mode, str(self.path) ] }

    def get_default_config(self, file, root: str) -> dict:
        return { "program": file.fpath, "folder": root }

    def get_server(self, config) -> dict:
        return self.server

    def get_launch_arguments(self, config) -> dict:
        return {}



class Servers(DebuggerCase):
    """ What happens if a debug server does something wrong, or can do very little. """

    plugins = ["debugger"]

    def setUp(self):
        super(Servers, self).setUp()

        path         = self.open("fake.txt", "a\nb\nc\nd\n")
        self.adapter = FakeAdapter(path)
        self.debugger.add_adapter(
            sys.modules["debugger.dto"].Adapter("fake", "Fake", ["plain"], self.adapter)
        )
        self.addCleanup(self.debugger.remove_adapter, "fake")
        self.toggle(1)

    def run_until_ended(self, mode: str):
        self.adapter.use(mode)
        self.act("start")
        self.wait_until_ended()


    def test_servers_that_fail(self):
        for mode, status in {
            "dead":          "The debug server stopped: cannot open display",
            "refuses":       "Couldn't start: go away",
            "cannot launch": "Couldn't start: no program here",
            "dies":          "The debug server stopped: last words"
        }.items():
            with self.subTest(mode = mode):
                self.run_until_ended(mode)
                self.assertEqual(self.status, status)

        self.run_until_ended("talks nonsense")

    def test_servers_that_are_not_there(self):
        for server in [ { "command": ["/no/such"] }, { "host": "127.0.0.1", "port": 1 } ]:
            self.adapter.server = server
            self.act("start")
            self.wait_until_ended()
            self.assertIn("Couldn't start the debug server", self.status)

    def test_server_that_hangs(self):
        self.adapter.use("hangs")
        self.act("start")
        self.app.wait(300)
        self.assertEqual(self.session.state.name, "STARTING")

        start = time.monotonic()
        self.act("stop")
        self.assertEqual(self.status, "Stopping...")
        self.wait_until_ended()
        self.assertEqual(self.status, "Stopped")
        self.assertLess(time.monotonic() - start, 5)
        self.assert_no_processes("fake_server.py")

    def test_server_that_does_not_end(self):
        self.adapter.use("does not end")
        self.start()
        self.stop()
        self.assertEqual(self.status, "Stopped")
        self.assert_no_processes("fake_server.py")

    def test_what_it_tells(self):
        self.adapter.use("ok")
        self.start(1)
        self.assertTrue( self.get_console().startswith("line one\nline two") )
        self.assertNotIn( "SECRET", self.get_console() )
        self.assertTrue( self.get_breakpoint(1).is_verified )

        # Note: The first two of the calls can't be shown.
        cursor, _ = self.panel.frames_list.tree_view.get_cursor()
        self.assertEqual( cursor, Gtk.TreePath(2) )

        # Note: Some take long to get, so these are only asked for if they're opened.
        names = [ name for _, name, _ in self.get_tree() ]
        self.assertEqual( names[:2], ["Registers", "Loading..."] )
        self.expand("Registers")
        self.assertIn( "500 more...", [ name for _, name, _ in self.get_tree() ] )

    def test_what_it_can_not_do(self):
        self.adapter.use("ok")
        self.start(1)
        dto       = sys.modules["debugger.dto"]
        condition = dto.Breakpoint(line = 1, condition = "x")
        self.assertEqual( self.session.breakpoints._to_dict(condition), { "line": 2 } )

        popover   = sys.modules["debugger.widgets.breakpoint_popover"].BreakpointPopover(condition)
        popover.set_supported(self.session.supports)
        self.assertFalse( popover.condition_entry.get_sensitive() )
        self.assertTrue( popover.enabled_bttn.get_sensitive() )
        popover.destroy()

        self.act("step_over")
        self.assert_soon(lambda: self.status, "Couldn't go on: cannot step")
        self.assertTrue( self.session.is_stopped() )

    def test_unloading_its_plugin(self):
        self.adapter.use("ok")
        self.start(1)
        self.debugger.remove_adapter("fake")
        self.assertTrue( self.is_ended() )
        self.assert_soon(self.get_tree, [])
