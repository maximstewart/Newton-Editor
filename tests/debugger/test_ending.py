# Python imports
import os

from unittest import mock

# Lib imports

# Application imports
from ..harness.requirements import DEBUGPY
from .case import DebuggerCase



ENDLESS: str = """
import signal
signal.signal(signal.SIGTERM, signal.SIG_IGN)
signal.signal(signal.SIGHUP, signal.SIG_IGN)
n = 0
while True:
    n += 1
"""

CAUGHT: str = """
try:
    int("a")
except ValueError:
    pass
last = 1
1 / 0
"""

THREADS: str = """
import threading
import time

def work():
    time.sleep(60)

threading.Thread(target = work, daemon = True, name = "worker").start()
time.sleep(0.3)
print("x")
"""



class Ending(DebuggerCase):
    requires = [DEBUGPY]

    def test_exceptions(self):
        self.open("caught.py", CAUGHT)
        self.start("1 / 0")
        self.assertIn("Stopped by an exception", self.status)
        self.assertIn("division", self.status)
        self.finish()
        self.assertEqual(self.status, "Ended with exit code 1")

        self.addCleanup(self.stop_at, "python", "raised", False)
        self.stop_at("python", "raised")
        self.start('int("a")')
        self.assertIn("ValueError", self.status)
        self.stop()

        self.addCleanup(self.stop_at, "python", "uncaught", True)
        for name in ("raised", "uncaught"): self.stop_at("python", name, False)
        self.act("start")
        self.wait_until_ended()
        self.assertEqual(self.status, "Ended with exit code 1")

    def test_endless_program(self):
        """ It also ignores being told to end. """
        self.open("endless.py", ENDLESS)
        self.act("start")
        self.wait_until_running()
        self.app.wait(500)
        self.go("pause")
        self.assertEqual(self.status, "Stopped as asked")
        self.assertGreater( int( self.get_value("n") ), 0 )

        self.act("start")
        self.wait_until_running()
        self.stop()
        self.assertEqual(self.status, "Stopped")
        self.assert_no_processes("endless.py")

    def test_closing_newton(self):
        self.open("endless.py", ENDLESS)
        for end in [ self.debugger.shut_down, lambda: self.app.unload_plugin("debugger") ]:
            self.act("start")
            self.wait_until_running()
            self.app.wait(500)
            self.assertTrue( self.find_processes("endless.py") )
            end()
            self.assert_no_processes("endless.py")

        self.app.load_plugin("debugger")

    def test_threads(self):
        self.open("threads.py", THREADS)
        self.toggle('print("x")')
        self.start('print("x")')
        threads = self.panel.frames_list.threads
        self.assertTrue( threads.get_visible() )

        worker = next( key for key, name in self.session.threads.items() if "worker" in name )
        threads.set_active_id( str(worker) )
        # Note: debugpy can't tell its variables, as it's not the one that stopped.
        self.assert_soon( self.get_frames, ["work"] )

    def test_syntax_error(self):
        self.open("broken.py", "def x(:\n")
        self.act("start")
        self.app.wait_for(lambda: self.session.is_stopped() or self.is_ended(), "the error", 20)
        self.assertIn( "yntax", self.status + self.get_console() )

    def test_exit_code(self):
        self.open("quick.py", "import sys\nsys.exit(3)\n")
        self.start()
        self.assertEqual(self.status, "Stopped by an exception: SystemExit: 3")
        self.finish()
        self.assertEqual(self.status, "Ended with exit code 3")

    def test_what_can_not_be_started(self):
        self.app.view.command.exec("new_file")
        self.app.wait(50)
        self.act("start")
        self.assertEqual(self.status, "Save the file first")

        self.open("note.txt", "hi")
        self.act("start")
        self.assertIn("No debugger is loaded", self.status)

        self.open("main.py", "a = 1\n")
        with mock.patch.dict( os.environ, { "PATH": "/nope" } ):
            self.act("start")
            self.app.wait(100)

        self.assertIn("debugpy is missing", self.status)
        self.assertTrue( self.panel.toolbar.start_bttn.get_sensitive() )
