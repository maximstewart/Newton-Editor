# Python imports
import json
import subprocess
from pathlib import Path

# Lib imports
import gi

from gi.repository import GLib

# Application imports



CHECK_TIMEOUT: int     = 10
LOCAL_HOSTS: list[str] = ["localhost", "127.0.0.1", "::1"]
# Note: What podman calls the computer that a container runs on.
HOST_NAME: str         = "host.containers.internal"
# Note: The state of a socket, as Linux writes it.
LISTENING: str         = "0A"



class Container:
    """ Runs commands where the language server is, which can be a podman container. """

    def __init__(self):
        super(Container, self).__init__()

        # Note: Empty if the server isn't in one.
        self._name: str = ""


    @daemon_threaded
    def find(self, port: int, path: str, on_done: callable):
        """
            Looks for the one that has the port. 'on_done' gets an error if it can't
            see the path, or an empty text.
        """
        name  = self._find_name(port)
        error = ""
        if name and not self._run([ "podman", "exec", name, "test", "-e", path ]) == 0:
            error = f"The container of the language server has no '{path}'"

        GLib.idle_add(self._on_found, name, error, on_done)

    def get_host(self, host: str, port: int) -> str:
        """ Returns what a host of ours is called where the server is. """
        if not self._name or not host in LOCAL_HOSTS: return host

        # Note: The program can also run in the container, next to the server.
        return HOST_NAME if self._is_listening(port) else host

    def wrap(self, arguments: list[str]) -> list[str]:
        """ Returns the command that runs this inside. """
        if not self._name: return arguments
        return [ "podman", "exec", "--interactive", self._name, *arguments ]

    def wrap_program(self, command: dict) -> dict:
        """ Same, but for one that gets a terminal. Has 'args', 'cwd', and 'env'. """
        if not self._name: return command

        # Note: Detaching has keys of its own, which the program should get.
        options = [ "--tty", "--detach-keys=", "--env", "TERM=xterm-256color" ]
        if command.get("cwd"): options += [ "--workdir", command["cwd"] ]

        for name, value in (command.get("env") or {}).items():
            if not value is None: options += [ "--env", f"{name}={value}" ]

        return {
            "args": [
                "podman", "exec", "--interactive", *options, self._name, *command["args"]
            ]
        }

    def end_program(self, mark: str):
        """ It goes on if only the podman that started it is ended. """
        if not self._name: return

        try:
            # Note: Newton may be about to quit, so nothing waits for it.
            subprocess.Popen(
                [ "podman", "exec", self._name, "pkill", "-KILL", "-f", "--", mark ],
                stdin             = subprocess.DEVNULL,
                stdout            = subprocess.DEVNULL,
                stderr            = subprocess.DEVNULL,
                start_new_session = True
            )
        except OSError as e:
            logger.debug(f"Java Debugger: Couldn't end the program: {repr(e)}")

    def _find_name(self, port: int) -> str:
        try:
            result     = subprocess.run(
                [ "podman", "ps", "--format", "json" ],
                capture_output = True, timeout = CHECK_TIMEOUT
            )
            containers = json.loads(result.stdout or "[]")
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            logger.debug(f"Java Debugger: Couldn't list containers: {repr(e)}")
            return ""

        for container in containers:
            for item in container.get("Ports") or []:
                first = item.get("host_port", 0)
                if first <= port < first + item.get("range", 1): return container["Names"][0]

        return ""

    def _is_listening(self, port: int) -> bool:
        """ Connecting to find out would use up the only connection that Java takes. """
        for path in ["/proc/net/tcp", "/proc/net/tcp6"]:
            try:
                lines = Path(path).read_text().splitlines()[1:]
            except OSError:
                continue

            for line in lines:
                _, address, _, state, *_ = line.split()
                if state == LISTENING and int(address.split(":")[1], 16) == port: return True

        return False

    def _run(self, command: list[str]) -> int:
        try:
            return subprocess.run(
                command, capture_output = True, timeout = CHECK_TIMEOUT
            ).returncode
        except (OSError, subprocess.TimeoutExpired):
            return -1

    def _on_found(self, name: str, error: str, on_done: callable) -> bool:
        self._name = name
        on_done(error)

        return False
