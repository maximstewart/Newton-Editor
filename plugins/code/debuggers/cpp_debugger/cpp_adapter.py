# Python imports
import hashlib
import os
import re
import shlex
import shutil
import signal
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports



HEADER_TYPES: list[str]  = ["chdr", "c++hdr"]
FLAGS: str               = "-g -O0 -Wall"
HIT_COUNT: re.Pattern    = re.compile(r"(>=|>|)\s*(\d+)")
# Note: The rest is what gdb tells about its own work.
WORTH_SHOWING: list[str] = ["warning:", "During startup", "Program terminated"]
# Note: The code of the C++ library, which nobody wants to step into.
SKIPPED: list[str]       = ["/usr/include/c++/*/*", "/usr/include/c++/*/*/*"]
# Note: Its server would show the old values until the program goes on.
FORGET_VALUES: str       = (
    "python import gdb.dap.scopes; "
    "gdb.events.memory_changed.connect(gdb.dap.scopes.clear_scopes); "
    "gdb.events.register_changed.connect(gdb.dap.scopes.clear_scopes)"
)
# Note: How long to wait for 'gdbserver', in seconds. It tries again for 15 otherwise.
ATTACH_TIMEOUT: int      = 3
KEEP_PROGRAM: Path       = Path(__file__).with_name("keep_program.py")
CRASHES: list[int]       = [
    signal.SIGSEGV, signal.SIGABRT, signal.SIGFPE, signal.SIGILL, signal.SIGBUS
]



class CppAdapter:
    """ Debugs C and C++ with gdb. """

    # Note: It would have the program read its input from '/dev/null'.
    needs_terminal: bool       = True
    attach_help: str           = \
        "Start the program with: gdbserver localhost:2345 ./program"
    # Note: The other one is for gdb's own commands.
    evaluate_context: str      = "watch"
    # Note: The others are for Ada.
    exception_kinds: list[str] = ["throw", "rethrow", "catch"]

    def __init__(self):
        super(CppAdapter, self).__init__()

        self._last_signal: int = 0


    def get_default_config(self, file, root: str) -> dict:
        if file.ftype in HEADER_TYPES:
            return { "error": "Headers can't be run. Pick a configuration or a source file" }

        source   = os.path.realpath(file.fpath)
        # Note: Files of other folders can have the same name.
        name     = f"{os.path.basename(source)}-{hashlib.md5( source.encode() ).hexdigest()[:8]}"
        folder   = os.path.join(GLib.get_user_cache_dir(), "newton", "debugger")
        program  = os.path.join(folder, name)
        compiler = "${CC:-gcc}" if file.ftype == "csrc" else "${CXX:-g++}"

        return {
            "program": program,
            "folder":  os.path.dirname(source),
            "build":   (
                f"mkdir -p {shlex.quote(folder)} && "
                f"{compiler} {FLAGS} {shlex.quote(source)} -o {shlex.quote(program)} -lm"
            )
        }

    def get_server(self, config) -> dict:
        self._last_signal = 0

        if not shutil.which("gdb"):
            return { "error": "gdb is missing. Install it with: sudo pacman -S gdb" }

        # Note: It would otherwise download debug symbols of libraries for minutes.
        command = [
            "gdb", "-q", "-iex", "set debuginfod enabled off", "-i", "dap", "-ex", FORGET_VALUES
        ]
        for pattern in SKIPPED:
            command += ["-ex", f"skip -gfi {pattern}"]

        if config.is_attached():
            command += [
                "-ex", f"set tcp connect-timeout {ATTACH_TIMEOUT}",
                # Note: It couldn't be paused, or get breakpoints, while it runs.
                "-ex", "maint set target-non-stop on",
                "-ex", f"source {KEEP_PROGRAM}"
            ]
        else:
            command += ["-ex", f"set inferior-tty {config.terminal}"]

        return { "command": command }

    def get_attach_arguments(self, config) -> dict:
        # Note: IPv6 addresses need brackets, to tell them from the port.
        host = f"[{config.host}]" if ":" in config.host else config.host
        return { "target": f"{host}:{config.port}" }

    def get_launch_arguments(self, config) -> dict:
        return {
            "program": config.program,
            "args":    config.arguments,
            "cwd":     config.folder,
            # Note: It gets nothing but these.
            "env":     { **os.environ, "TERM": "xterm-256color", **config.environment }
        }

    def adapt_breakpoint(self, breakpoint: dict) -> dict:
        """ gdb wants to know how often to run past it instead. """
        hits = HIT_COUNT.fullmatch( breakpoint.get("hitCondition", "").strip() )
        if not hits: return breakpoint

        count = int( hits.group(2) ) - (0 if hits.group(1) == ">" else 1)
        return { **breakpoint, "hitCondition": str( max(count, 0) ) }

    def adapt_output(self, category: str, text: str) -> str:
        # Note: Only gdb writes here, as the program has the terminal.
        if category == "stdout":
            return text if any(part in text for part in WORTH_SHOWING) else ""

        # Note: Log messages of breakpoints come without an end.
        return text if text.endswith("\n") else f"{text}\n"

    def get_stop_query(self, reason: str) -> str:
        return "$_siginfo.si_signo" if reason == "signal" else ""

    def describe_stop(self, call: str, value: str) -> str:
        self._last_signal = int(value) if value.isdigit() else 0

        if call == "__cxa_throw":       return "Stopped by an exception: thrown"
        if call == "__cxa_rethrow":     return "Stopped by an exception: thrown again"
        if call == "__cxa_begin_catch": return "Stopped by an exception: caught"
        if not self._last_signal:       return ""

        return f"Stopped by a signal: {signal.strsignal(self._last_signal)}"

    def describe_end(self, exit_code: int) -> str:
        # Note: gdb tells the same as if it had ended well.
        if exit_code or not self._last_signal in CRASHES: return ""
        return f"Crashed: {signal.strsignal(self._last_signal)}"
