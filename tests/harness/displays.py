# Python imports
import os
import random
import shutil
import socket
import subprocess
import time

# Lib imports

# Application imports



SIZE: str            = "1300x800"
START_TIMEOUT: float = 10



class DisplayException(Exception):
    ...



class Display:
    """ A display of its own for Newton, so that tests don't get in the user's way. """

    def __init__(self):
        super(Display, self).__init__()

        self.environment: dict[str, str]             = {}
        self._processes: list[subprocess.Popen]      = []


    def start(self):
        ...

    def stop(self):
        for process in reversed(self._processes):
            process.terminate()

            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        self._processes.clear()

    def is_running(self) -> bool:
        return all( process.poll() is None for process in self._processes )

    def _run(self, command: list[str], **options) -> subprocess.Popen:
        process = subprocess.Popen(
            command, stdout = subprocess.DEVNULL, stderr = subprocess.DEVNULL, **options
        )
        self._processes.append(process)

        return process



class BroadwayDisplay(Display):
    """ Gtk's own hidden display. It's the fastest, but has no real keys or focus. """

    def start(self):
        for _ in range(20):
            number  = random.randint(100, 900)
            process = self._run([ "broadwayd", "--address", "127.0.0.1", f":{number}" ])
            if self._is_up(number, process):
                self.environment = {
                    "GDK_BACKEND": "broadway", "BROADWAY_DISPLAY": f":{number}"
                }
                return

            # Note: Another one has that number.
            self.stop()

        raise DisplayException("broadwayd didn't start")

    def _is_up(self, number: int, process: subprocess.Popen) -> bool:
        end = time.monotonic() + START_TIMEOUT
        while time.monotonic() < end and process.poll() is None:
            try:
                # Note: It listens there for browsers, once it's ready for programs.
                socket.create_connection( ("127.0.0.1", 8080 + number), 1 ).close()
                return process.poll() is None
            except OSError:
                time.sleep(0.05)

        return False



class XDisplay(Display):
    """ An X server with a window manager, for real keys and clicks. """

    def __init__(self, is_shown: bool = False):
        """ It's in a window if it has to be shown, or if there is no way to hide it. """
        super(XDisplay, self).__init__()

        self._is_shown: bool = is_shown


    def start(self):
        number           = self._start_server()
        self.environment = { "GDK_BACKEND": "x11", "DISPLAY": f":{number}" }

        self._run(
            [ "openbox", "--sm-disable" ], env = { **os.environ, **self.environment }
        )
        time.sleep(1)

    def _start_server(self) -> int:
        reader, writer = os.pipe()
        command        = self._get_command(writer)

        self._run(command, pass_fds = [writer])
        os.close(writer)

        # Note: The server picks a number that's free, and tells us once it's ready.
        with os.fdopen(reader) as file: number = file.readline().strip()
        if not number:
            raise DisplayException(
                f"{command[0]} didn't start. Xephyr needs a display itself, and Xvfb doesn't"
            )

        return int(number)

    def _get_command(self, writer: int) -> list[str]:
        if not self._is_shown and shutil.which("Xvfb"):
            return [ "Xvfb", "-displayfd", str(writer), "-screen", "0", f"{SIZE}x24" ]

        return [
            "Xephyr", "-displayfd", str(writer), "-screen", SIZE,
            "-no-host-grab", "-title", "Newton Tests"
        ]
