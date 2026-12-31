# Python imports
import codecs
import os
import re
import select
import signal
import subprocess
import tempfile
import threading
import time

from collections import deque

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ShellResult



# Note: In seconds.
SHOW_EVERY: float = 0.05
MAX_LINES: int    = 5000
MAX_LINE: int     = 100_000
MAX_OUTPUT: int   = 50 * 1024 * 1024
CHUNK: int        = 64 * 1024
# Note: Colors, titles and such, which only a terminal can show.
CODES             = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")



class ShellProcess:
    """ Runs a shell command, and stops it with all that it started. """

    def __init__(self, command: str, folder: str, text: str = None):
        """ 'text' is what it gets to read. It has nothing to read without one. """
        super(ShellProcess, self).__init__()

        self._command: str              = command
        self._folder: str               = folder
        self._text: str                 = text

        self._is_stopped: bool          = False
        self._process: subprocess.Popen = None
        self._errors                    = None
        self._on_lines: callable        = None
        self._on_done: callable         = None


    def set_callbacks(self, on_lines: callable, on_done: callable):
        """
            'on_lines' gets the lines of output as they come, or is None to have all of
            it at the end. 'on_done' gets a 'ShellResult'.
        """
        self._on_lines = on_lines
        self._on_done  = on_done

    def start(self):
        """ Raises OSError if it can't. """
        is_listing = bool(self._on_lines)
        # Note: Files can't block it, as a pipe would while nobody reads or writes.
        source     = tempfile.TemporaryFile()
        source.write( (self._text or "").encode() )
        source.seek(0)

        if not is_listing: self._errors = tempfile.TemporaryFile()

        with source:
            self._process = subprocess.Popen(
                [ os.environ.get("SHELL") or "/bin/sh", "-c", self._command ],
                cwd               = self._folder or None,
                stdin             = source,
                stdout            = subprocess.PIPE,
                stderr            = subprocess.STDOUT if is_listing else self._errors,
                start_new_session = True
            )

        self._list() if is_listing else self._collect()

    def stop(self):
        self._is_stopped = True
        self._kill()

    def _kill(self):
        # Note: It leads a group with all that it started, also once it has ended.
        try:
            os.killpg(self._process.pid, signal.SIGKILL)
        except ProcessLookupError:
            ...

    def _read(self):
        """ Yields output as it comes, and an empty one if there was none for a moment. """
        output = self._process.stdout

        while not self._is_stopped:
            # Note: Something left in the background can keep the output open.
            is_over = not self._process.poll() is None
            if select.select([output], [], [], SHOW_EVERY)[0]:
                data = os.read(output.fileno(), CHUNK)
                if not data: return
                yield data
                continue

            if is_over: return
            yield b""

    @daemon_threaded
    def _list(self):
        decoder = codecs.getincrementaldecoder("UTF-8")(errors = "replace")
        lines   = deque(maxlen = MAX_LINES)
        rest    = ""
        shown   = time.monotonic()

        for data in self._read():
            *ended, rest = ( rest + decoder.decode(data) ).split("\n")
            lines.extend(ended)

            if len(rest) > MAX_LINE:
                lines.append(rest)
                rest = ""

            if lines and time.monotonic() - shown > SHOW_EVERY:
                self._show(lines)
                shown = time.monotonic()

        rest += decoder.decode(b"", True)
        if rest: lines.append(rest)
        if lines: self._show(lines)

        self._finish()

    def _show(self, lines: deque):
        """ Waits for it, so that endless output can't pile up. """
        is_shown = threading.Event()
        cleaned  = [ self._clean(line) for line in lines ]
        lines.clear()

        def show() -> bool:
            if not self._is_stopped: self._on_lines(cleaned)
            is_shown.set()
            return False

        # Note: Below redrawing, so that keys and drawing always get their turn.
        GLib.idle_add(show, priority = GLib.PRIORITY_LOW)
        while not is_shown.wait(SHOW_EVERY) and not self._is_stopped: ...

    def _clean(self, line: str) -> str:
        # Note: Progress is shown by writing over the same line.
        return CODES.sub( "", line.rstrip("\r").rpartition("\r")[2] )

    @daemon_threaded
    def _collect(self):
        output = bytearray()

        for data in self._read():
            output += data
            if len(output) > MAX_OUTPUT:
                output = None
                break

        self._errors.seek(0)
        errors = self._errors.read(MAX_LINE).decode(errors = "replace").strip()

        self._errors.close()

        if output is None: self._kill()
        self._finish( None if output is None else bytes(output), CODES.sub("", errors) )

    def _finish(self, output: bytes = None, errors: str = ""):
        result = ShellResult( self._process.wait(), output, errors )
        self._process.stdout.close()

        def finish() -> bool:
            if not self._is_stopped: self._on_done(result)
            return False

        GLib.idle_add(finish, priority = GLib.PRIORITY_LOW)
