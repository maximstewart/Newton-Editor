# Python imports
import json
import os
import subprocess
import sys
import threading

from pathlib import Path

# Lib imports
from gi.repository import Gtk
from gi.repository import Vte

# Application imports
from ..harness.cases import NewtonCase



class DebuggerMixin:
    """ What tests need for working with the debugger. Lines start at 0. """

    @property
    def debugger(self):
        return self.app.get_plugin("debugger").debugger

    @property
    def panel(self):
        return self.debugger.panel

    @property
    def session(self):
        return self.debugger.session

    @property
    def status(self) -> str:
        return self.panel.toolbar.status_lbl.get_text()

    @property
    def saved(self) -> dict:
        """ What's there after a restart. """
        return json.loads( (Path.home() / ".config" / "newton" / "debugger.json").read_text() )


    # Breakpoints
    def find_line(self, text: str, path: Path = None) -> int:
        """ The first one with the text, in the file that's shown if there's no path. """
        lines = ( path.read_text() if path else self.app.text ).split("\n")
        return next( number for number, line in enumerate(lines) if text in line )

    def toggle(self, *lines: str | int):
        """ As with a click next to the line numbers. Takes what's in the line too. """
        for line in lines:
            number = self.find_line(line) if isinstance(line, str) else line
            self.debugger._on_column_clicked(self.app.buffer, number)

        self.app.step()

    def get_lines(self, path: Path = None) -> list[int]:
        """ Those with a breakpoint. """
        found = self.debugger.breakpoints.get_all_in( str(path or self.app.file.fpath) )
        return [ breakpoint.line for breakpoint in found ]

    def get_breakpoint(self, line: str | int):
        number = self.find_line(line) if isinstance(line, str) else line
        return self.debugger.breakpoints.get_at(self.app.buffer, number)

    def change(self, line: str | int, **fields):
        """ As when editing it with a right click. """
        breakpoint = self.get_breakpoint(line)
        for name, value in fields.items(): setattr(breakpoint, name, value)

        self.debugger.breakpoints.note_change(breakpoint)
        self.app.wait(100)

    def stop_at(self, adapter: str, filter_id: str, is_enabled: bool = True):
        """ As with the exceptions in the Breakpoints tab. """
        self.debugger._on_exception_toggled(adapter, filter_id, is_enabled)
        self.app.wait(100)


    # The program
    def act(self, name: str):
        """ As with a button of the toolbar. """
        self.debugger._on_action(name)

    def is_stopped(self) -> bool:
        return bool(self.session) and self.session.is_stopped() and len(self.get_tree()) > 1

    def is_ended(self) -> bool:
        return not self.session.is_active()

    def is_running(self) -> bool:
        return bool(self.session) and self.session.state.name == "RUNNING"

    def wait_until_stopped(self, line: str | int = None, seconds: float = 20):
        self._wait_for(self.is_stopped, "it to stop", seconds)
        # Note: Values come in one by one.
        self.app.wait(200)
        self.app.step()
        if line is None: return

        number = self.find_line(line) if isinstance(line, str) else line
        self.assertEqual(self.app.cursor[0], number, self.status)

    def wait_until_ended(self, seconds: float = 20):
        self._wait_for(self.is_ended, "it to end", seconds)
        self.app.wait(200)
        self.app.step()

    def wait_until_running(self):
        self._wait_for(self.is_running, "it to run", 20)

    def _wait_for(self, condition: callable, what: str, seconds: float):
        try:
            self.app.wait_for(condition, what, seconds)
        except AssertionError as e:
            raise AssertionError(f"{e}: {self.status!r}\n{self.get_console()}") from None

    def start(self, line: str | int = None):
        """ Runs what's picked until it stops somewhere. """
        self.act("start")
        self.wait_until_stopped(line)

    def resume(self, line: str | int = None):
        """ Until it stops again. """
        self.go("start", line)

    def go(self, action: str, line: str | int = None):
        """ Such as 'step_over'. """
        count = self._count_stops()
        self.act(action)
        self._wait_for(lambda: self._count_stops() > count or self.is_ended(), "the next stop", 20)
        self.wait_until_stopped(line)

    def _count_stops(self) -> int:
        """ The frames are made anew each time. """
        frames = self.session.frames if self.session.is_stopped() else None
        if frames and not frames is self._frames:
            self._frames  = frames
            self._stops  += 1

        return self._stops

    def finish(self):
        """ Lets it run to its end. """
        self.act("start")
        self.wait_until_ended()

    def stop(self):
        self.act("stop")
        self.wait_until_ended()


    # The panel
    def get_console(self) -> str:
        return self.panel.console.terminal.get_text_format(Vte.Format.TEXT) or ""

    def answer(self, text: str):
        """ Types it in the console, for a program that asks. """
        self.panel.console.terminal.feed_child( f"{text}\n".encode() )

    def wait_for_console(self, text: str):
        # Note: Long lines are wrapped.
        self._wait_for(
            lambda: text in self.get_console().replace("\n", ""), f"{text!r} in the console", 20
        )

    def get_frames(self) -> list[str]:
        return [ row[0] for row in self.panel.frames_list.store ]

    def select_frame(self, index: int):
        self.panel.frames_list.tree_view.set_cursor( Gtk.TreePath(index) )
        self.app.wait(500)

    def get_tree(self) -> list[tuple[int, str, str]]:
        """ How deep each value is, its name, and the value. """
        return [
            ( self.panel.variables_tree.store.iter_depth(itr), row[0], row[1] )
            for itr, row in self._get_rows()
        ]

    def get_value(self, name: str) -> str:
        return next( (value for _, key, value in self.get_tree() if key == name), None )

    def get_inside(self, name: str) -> dict[str, str]:
        """ What's in a value that was expanded. """
        store = self.panel.variables_tree.store
        found = next( itr for itr, row in self._get_rows() if row[0] == name )
        return {
            store[ store.iter_nth_child(found, i) ][0]: store[ store.iter_nth_child(found, i) ][1]
            for i in range( store.iter_n_children(found) )
        }

    def expand(self, name: str):
        store = self.panel.variables_tree.store
        found = next( itr for itr, row in self._get_rows() if row[0] == name )
        self.panel.variables_tree.tree_view.expand_row( store.get_path(found), False )
        self.app.wait(400)

    def set_value(self, name: str, text: str):
        variable = next(
            row[4] for _, row in self._get_rows()
            if row[4] and row[0] == name and row[4].container
        )
        self.panel.variables_tree._callbacks.set_value(variable, text)
        self.app.wait(500)

    def evaluate(self, text: str) -> str:
        self.panel.evaluate_bar.entry.set_text(text)
        self.panel.evaluate_bar.entry.activate()
        self.app.wait_for(
            lambda: self.get_tree() and self.get_tree()[0][1] == text, f"the value of {text}"
        )
        self.app.wait(300)

        return self.get_tree()[0][2]

    def watch(self, text: str):
        self.panel.evaluate_bar.entry.set_text(text)
        self.panel.evaluate_bar.watch_bttn.clicked()
        self.app.wait(400)

    def get_inline_values(self) -> dict[int, str]:
        """ What's shown after the lines. """
        return self.debugger.editor.inline_values._texts

    def _get_rows(self) -> list[tuple]:
        store = self.panel.variables_tree.store
        rows  = []
        store.foreach( lambda model, path, itr: rows.append( (itr.copy(), model[itr]) ) )

        return rows


    # Configurations
    def add_configuration(self, **fields):
        """ Adds and picks one, as with the dialog. """
        dto           = sys.modules["debugger.dto"]
        project       = self.debugger.projects.current
        fields        = { "name": f"c{len(project.configurations)}", **fields }
        configuration = dto.Configuration(**fields)

        project.configurations.append(configuration)
        self.pick(configuration)

        return configuration

    def pick(self, configuration):
        """ 'None' is for the current file. """
        self.debugger.projects.select(configuration)
        self.debugger.launcher._show_configurations()



class DebuggerCase(DebuggerMixin, NewtonCase):
    """ Each test starts without breakpoints, and ends what it has started. """

    plugins = ["python_debugger", "debugger"]

    def setUp(self):
        super(DebuggerCase, self).setUp()

        self._frames          = None
        self._stops: int      = 0
        self._programs: list  = []

        (self.folder / ".git").mkdir()
        self.addCleanup(self._clean_up)

    def _clean_up(self):
        for program in self._programs: program.stop()
        if not self.app.get_plugin("debugger"): return

        if self.session and self.session.is_active(): self.session.kill()
        for path, breakpoint in self.debugger.breakpoints.get_all():
            self.debugger.breakpoints.remove(path, breakpoint)

        self.debugger.launcher.shut_down()
        self.panel.close()
        self.app.wait(300)

    def open(self, name: str, content: str) -> Path:
        path = self.write(name, content)
        self.app.open(path)
        self.app.wait(50)

        return path

    def run_program(self, *command: str):
        program = Program(*command)
        self._programs.append(program)

        return program

    def find_processes(self, text: str) -> list[int]:
        """ Those of this test with the text in their command. """
        home  = f"HOME={Path.home()}".encode()
        found = []

        for folder in Path("/proc").glob("[0-9]*"):
            try:
                command = (folder / "cmdline").read_bytes().replace(b"\0", b" ").decode()
                if text in command and home in (folder / "environ").read_bytes().split(b"\0"):
                    found.append( int(folder.name) )
            except OSError:
                continue

        return [ pid for pid in found if not pid == os.getpid() ]

    def assert_no_processes(self, text: str):
        self.assert_soon(lambda: self.find_processes(text), [])



class Program:
    """ One that runs by itself, and keeps what it prints. """

    def __init__(self, *command: str):
        super(Program, self).__init__()

        self.lines: list[str]  = []
        self._process          = subprocess.Popen(
            command, stdout = subprocess.PIPE, stderr = subprocess.STDOUT, text = True,
            start_new_session = True
        )

        threading.Thread(target = self._read, daemon = True).start()


    @property
    def pid(self) -> int:
        return self._process.pid

    def is_running(self) -> bool:
        return self._process.poll() is None

    def stop(self):
        try:
            os.killpg(self._process.pid, 9)
        except ProcessLookupError:
            ...

        self._process.wait()

    def count(self, text: str) -> int:
        return sum( text in line for line in self.lines )

    def _read(self):
        for line in self._process.stdout: self.lines.append(line)
