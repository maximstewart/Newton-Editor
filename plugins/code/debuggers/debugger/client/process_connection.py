# Python imports
import subprocess
import tempfile

# Lib imports
import gi

from gi.repository import GLib

# Application imports



# Note: In milliseconds, and seconds.
EXIT_TIMEOUT: int = 2000
WAIT_TIMEOUT: int = 2
MAX_ERROR: int    = 2000



class ProcessConnection:
    """ Talks to a server that we start. """

    def __init__(self, command: list[str]):
        super(ProcessConnection, self).__init__()

        # Note: A pipe that nobody reads would block the server once it's full.
        self._errors   = tempfile.TemporaryFile()
        self._process  = subprocess.Popen(
            command,
            stdin             = subprocess.PIPE,
            stdout            = subprocess.PIPE,
            stderr            = self._errors,
            start_new_session = True
        )
        self.reader    = self._process.stdout


    def send(self, data: bytes):
        self._process.stdin.write(data)
        self._process.stdin.flush()

    def get_error(self) -> str:
        """ Returns the last line that the server complained with. """
        self._errors.seek(0)
        lines = self._errors.read()[-MAX_ERROR:].decode(errors = "replace").strip().splitlines()

        return lines[-1] if lines else ""

    def wait(self):
        """ Only for the thread that reads, once there is nothing more to read. """
        try:
            self._process.wait(WAIT_TIMEOUT)
        except subprocess.TimeoutExpired:
            # Note: It sent something we can't read, or stopped talking to us.
            self.kill()
            self._process.wait()

    def close(self):
        """ Lets the server clean up, and ends it if it takes too long. """
        if not self._process.poll() is None: return

        self._process.terminate()
        GLib.timeout_add(EXIT_TIMEOUT, self._on_exit_timeout)

    def leave(self):
        """ Has the server end by itself, which also works if Newton is about to quit. """
        try:
            self._process.stdin.close()
        except OSError:
            ...

        GLib.timeout_add(EXIT_TIMEOUT, self._on_exit_timeout)

    def kill(self, last_message: bytes = b""):
        if self._process.poll() is None: self._process.kill()

    def _on_exit_timeout(self) -> bool:
        self.kill()
        return False
