# Python imports
import os
import subprocess
import time

from unittest import mock

# Lib imports

# Application imports
from ..harness.pause_watch import PauseWatch
from .case import CommandModeCase



def is_running(command: str) -> bool:
    """ Looks for a part of its command line. """
    return subprocess.run([ "pgrep", "-f", command ], capture_output = True).returncode == 0



class ShellCase(CommandModeCase):
    def setUp(self):
        super(ShellCase, self).setUp()

        self.write_project({ "sub/lines.txt": "b\na\n" })
        self.app.open(self.folder / "sub" / "lines.txt")
        # Note: So that tests running at the same time don't find each other's.
        self.seconds: str = f"777{os.getpid()}"



class Shell(ShellCase):
    def get_output(self, command: str) -> list[str]:
        self.panel.output.clear()
        self.run_command(command)

        return self.messages[1:]


    def test_output(self):
        for command, output in [
            ( "!pwd; echo err >&2; exit 3",                 [str(self.folder), "err", "Exit code 3"] ),
            ( "!kill -9 $$",                                ["Ended by signal 9"] ),
            ( "!true",                                      [] ),
            ( r"!printf '\033[31mred\033[0m\r\n10%%\r20%%\n'", ["red", "20%"] )
        ]:
            with self.subTest(command = command): self.assertEqual(self.get_output(command), output)

        self.assertEqual(self.get_output("!nosuchcommand")[-1], "Exit code 127")
        self.assertIn( "<b>&", self.get_output(r"!printf 'bad\xff\0<b>&\tx'")[-1] )

    def test_no_input_and_no_terminal(self):
        self.assertEqual(self.get_output("!cat; tty")[0], "not a tty")

    def test_output_comes_as_it_goes(self):
        self.start("!echo 1; sleep 1; echo 2")
        self.app.wait(500)
        self.assertEqual(self.messages[1:], ["1"])
        self.app.wait_for(lambda: self.messages[-1] == "2", "the rest")

    def test_a_lot_of_output(self):
        with PauseWatch() as watch: self.run_command("!seq 100000")
        self.assertEqual([self.messages[0], self.messages[-1]], ["95001", "100000"])
        self.assertLess(watch.longest, 1)

        with PauseWatch() as watch: self.run_command("!head -c 3000000 /dev/zero | tr '\\0' x")
        self.assertLess(watch.longest, 1)

    def test_escape_stops_it(self):
        with PauseWatch() as watch:
            self.start(f"!yes {self.seconds}")
            self.app.wait(1000)

        self.assertTrue(self.is_busy)
        self.assertLess(watch.longest, 1)

        self.press("Escape")
        self.app.wait(200)
        self.assertFalse( is_running(f"yes {self.seconds}") )
        self.assert_says("Stopped")
        self.assertEqual(self.state, "COMMAND")

    def test_all_it_started_is_stopped(self):
        for stop in [
            lambda: self.start("1"), self.toggle, lambda: self.app.unload_plugin("command_mode")
        ]:
            self.start(f"!sleep {self.seconds} & sleep {self.seconds}; echo x")
            self.app.wait(300)
            self.assertTrue( is_running(f"sleep {self.seconds}") )

            stop()
            self.app.wait(300)
            self.assertFalse( is_running(f"sleep {self.seconds}") )

            self.app.load_plugin("command_mode")
            if not self.mode.view: self.toggle()

        children = subprocess.run(
            [ "ps", "--ppid", str(os.getpid()), "-o", "stat=" ], capture_output = True, text = True
        ).stdout
        self.assertNotIn("Z", children, "No zombies should be left")

    def test_what_runs_in_the_background_goes_on(self):
        self.addCleanup(subprocess.run, [ "pkill", "-f", f"sleep {self.seconds}" ])

        start = time.monotonic()
        self.assertEqual(self.get_output(f"!sleep {self.seconds} & echo hi"), ["hi"])
        self.assertLess(time.monotonic() - start, 3)
        self.assertTrue( is_running(f"sleep {self.seconds}") )

    def test_missing_shell(self):
        with mock.patch.dict( os.environ, { "SHELL": "/nosuch" } ):
            self.assert_error("!ls", "Couldn't start")

        self.assert_error("!", "missing")



class Filters(ShellCase):
    """ They replace lines with the output. """

    def test_sorting(self):
        self.run_command("%!sort")
        self.assert_says("Replaced 2 lines with 2 lines")
        self.assert_one_undo("b\na\n", "a\nb\n")

    def test_failures_leave_the_text_alone(self):
        for command, message in [
            ( "%!sort; echo oops >&2; false", "Nothing was replaced: Exit code 1" ),
            ( "%!nosuchcommand",              "Exit code 127" ),
            ( r"%!printf 'a\xff'",            "isn't UTF-8" ),
            ( r"%!printf 'a\0b'",             "isn't UTF-8" ),
            ( f"%!yes {self.seconds}",        "too much output" )
        ]:
            with self.subTest(command = command): self.assert_error(command, message)

        self.assertFalse( is_running(f"yes {self.seconds}") )

    def test_text_that_changes_meanwhile(self):
        self.start("%!sleep 0.4; cat")
        self.app.buffer.insert_at_cursor("Z")
        self.app.wait_for(lambda: not self.is_busy)
        self.app.wait(50)
        self.assert_says("meanwhile")
        self.assertIn("Z", self.app.text)

    def test_stopping(self):
        self.start(f"%!sleep {self.seconds}; cat")
        self.app.wait(200)
        self.press("Escape")
        self.app.wait(200)
        self.assert_text("b\na\n")
        self.assert_says("Stopped")
        self.assertFalse( is_running(f"sleep {self.seconds}") )
