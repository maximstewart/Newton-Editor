# Python imports
import argparse
import json
import os
import signal
import subprocess
import sys
import time

from dataclasses import dataclass, field
from pathlib import Path

# Lib imports

# Application imports
from .displays import BroadwayDisplay, Display, DisplayException, XDisplay
from .home import ROOT, Home
from .requirements import OPENBOX, USER_HOME, X_SERVER, XDOTOOL, find_missing, get_hint



# Note: In seconds, for all tests of a module.
TIMEOUT: int = 240
KEYS: str    = "test_keys"
ALL: str     = "all of it"
# Note: These would have Gtk, or the shells we start, look at the user's own.
UNSET        = [ "XDG_CONFIG_HOME", "XDG_DATA_HOME", "WAYLAND_DISPLAY" ]
# Note: Newton would put an icon in the user's panel for each module.
NO_DESKTOP   = { "DBUS_SESSION_BUS_ADDRESS": "disabled:", "NO_AT_BRIDGE": "1" }



@dataclass
class Report:
    """ How the tests of a module went. Failed and skipped ones come with the reason. """
    module: str    = ""
    count: int     = 0
    seconds: float = 0
    failed: list   = field(default_factory = list)
    skipped: list  = field(default_factory = list)
    log: str       = ""
    home: str      = ""



class ModuleRun:
    """ Runs the tests of a module, on a display and in a home folder of their own. """

    def __init__(self, module: str, args: argparse.Namespace):
        super(ModuleRun, self).__init__()

        self.is_stopped: bool            = False

        self._args: argparse.Namespace   = args
        self._report: Report             = Report(module)
        self._needs_keys: bool           = KEYS in module
        self._process: subprocess.Popen  = None


    def run(self) -> Report:
        if self.is_stopped or not self._can_run(): return self._report

        start = time.monotonic()
        # Note: Once more if the display crashed, which broadwayd does at times.
        if not self._run_on_display(): self._run_on_display(is_last = True)

        self._report.seconds = time.monotonic() - start
        return self._report

    def _run_on_display(self, is_last: bool = False) -> bool:
        """ Returns False if the display crashed before the tests were done. """
        is_x    = self._args.show or self._needs_keys
        display = XDisplay(self._args.show) if is_x else BroadwayDisplay()
        home    = Home()

        try:
            display.start()
            is_done = self._run_child(display, home)
            if not is_done and not is_last and not display.is_running():
                self._report.failed.clear()
                return False
        except DisplayException as e:
            self._fail( str(e) )
        finally:
            display.stop()
            home.remove() if not self._args.keep else self._keep(home)

        return True

    def stop(self):
        """ From another thread. 'run' then ends, or doesn't start. """
        self.is_stopped = True
        self._kill()

    def _can_run(self) -> bool:
        if not self._needs_keys: return True

        missing = find_missing([ X_SERVER, OPENBOX, XDOTOOL ])
        if missing:
            self._report.skipped.append([ ALL, f"it needs:\n{get_hint(missing)}" ])

        return not missing

    def _keep(self, home: Home):
        self._report.home = str(home.path)

    def _fail(self, reason: str):
        self._report.failed.append([ ALL, reason ])

    def _run_child(self, display: Display, home: Home) -> bool:
        """ Returns False if it ended before the tests were done. """
        if self.is_stopped: return True

        report_path   = home.path / "report.json"
        self._process = subprocess.Popen(
            [
                sys.executable, "-m", "tests.harness.child",
                f"tests.{self._report.module}", str(report_path), *self._args.k
            ],
            cwd               = ROOT,
            env               = self._get_environment(display, home),
            stdout            = subprocess.PIPE,
            stderr            = subprocess.STDOUT,
            # Note: So that all it starts can be stopped along with it.
            start_new_session = True
        )

        output, is_late  = self._await_child()
        self._report.log = output

        # Note: Enough to see what it did last.
        end              = "\n".join( output.splitlines()[-40:] )

        if report_path.exists():
            self._read( json.loads( report_path.read_text() ) )
            return True

        if is_late:
            self._fail(f"It took longer than {TIMEOUT} seconds\n{end}")
        else:
            self._fail(f"It ended early, with code {self._process.returncode}\n{end}")

        return False

    def _await_child(self) -> tuple[str, bool]:
        """ Returns what it printed, and if it took too long. """
        is_late = False

        try:
            output, _ = self._process.communicate( timeout = None if self._args.show else TIMEOUT )
        except subprocess.TimeoutExpired:
            is_late   = True
            self._kill()
            output, _ = self._process.communicate()

        return output.decode(errors = "replace"), is_late

    def _kill(self):
        if not self._process or not self._process.poll() is None: return
        os.killpg(self._process.pid, signal.SIGKILL)

    def _get_environment(self, display: Display, home: Home) -> dict[str, str]:
        environment = {
            **os.environ,
            **display.environment,
            **NO_DESKTOP,
            "HOME":                    str(home.path),
            # Note: For the few things that are only there, such as podman's settings.
            USER_HOME:                 str( Path.home() ),
            "PYTHONDONTWRITEBYTECODE": "1",
            "NEWTON_TESTS_PAUSE":      str( self._args.pause if self._args.show else 0 )
        }

        return { name: value for name, value in environment.items() if not name in UNSET }

    def _read(self, data: dict):
        self._report.count   = data["count"]
        self._report.failed  = data["failed"]
        self._report.skipped = data["skipped"]
