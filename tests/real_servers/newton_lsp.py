# Python imports
import os
import shlex
import socket
import subprocess
import time

from pathlib import Path

# Lib imports

# Application imports
from ..harness.requirements import BUNDLES, IMAGE, USER_HOME



HOST: str     = "127.0.0.1"
# Note: In seconds. So that it's gone for sure, even if the tests get killed.
LIFETIME: int = 600
TIMEOUT: int  = 30
# Note: Tests have a home folder of their own, but podman needs its settings.
WRAPPER: str  = """#!/bin/sh
HOME={home} exec {podman} "$@"
"""



def get_bundles() -> Path:
    """ The folder with the jars that the user has. """
    return Path( os.environ[USER_HOME] ) / BUNDLES



class NewtonLsp:
    """
        Runs Newton-LSP in a container of its own, so the user's isn't touched. It has
        the same home folder as the tests. Files have to be copied into it.
    """

    def __init__(self):
        super(NewtonLsp, self).__init__()

        self.name: str = f"newton-tests-{os.getpid()}"
        self.port: int = self._find_port()

        # Note: Tests stop clients the same way with this as with a LanguageServer.
        self.muted: list = []

        self._wrap_podman()
        self._start()


    def reset(self):
        ...

    def stop(self):
        subprocess.run([ "podman", "stop", "--time", "1", self.name ], capture_output = True)

    def copy(self, path: Path):
        """ To the same place, with all that's in it if it's a folder. """
        name = shlex.quote( str(path).lstrip("/") )
        subprocess.run(
            f"tar -C / -chf - {name} | "
            f"podman exec -i {self.name} tar --no-same-owner -C / -xf -",
            shell = True, check = True, timeout = TIMEOUT
        )

    def get_command(self, *command: str) -> list[str]:
        """ For running something inside. """
        return [ "podman", "exec", self.name, *command ]

    def get_output(self, *command: str) -> str:
        return subprocess.run(
            self.get_command(*command), capture_output = True, text = True, timeout = TIMEOUT
        ).stdout

    def add_bundles(self):
        """ What jdtls needs for debugging. """
        target = Path.home() / BUNDLES
        target.parent.mkdir(parents = True, exist_ok = True)
        if not target.exists(): target.symlink_to( get_bundles() )

        self.copy(target)

    def _find_port(self) -> int:
        with socket.create_server( (HOST, 0) ) as free:
            return free.getsockname()[1]

    def _wrap_podman(self):
        # Note: The Java debugger runs it too.
        folder = Path.home() / "bin"
        if folder.exists(): return

        podman = subprocess.run([ "which", "podman" ], capture_output = True, text = True).stdout
        folder.mkdir()
        (folder / "podman").write_text( WRAPPER.format(
            home = shlex.quote( os.environ[USER_HOME] ), podman = shlex.quote( podman.strip() )
        ) )
        (folder / "podman").chmod(0o755)

        os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ['PATH']}"

    def _start(self):
        home   = Path.home()
        config = home / ".config" / "lsps" / "jdtls"
        values = {
            "HOME":              home,
            "MAVEN_OPTS":        f"-Duser.home={home}",
            "JAVA_TOOL_OPTIONS": f"-Duser.home={home}",
            "JDTLS_CONFIG_PATH": config,
            "JDTLS_DATA_PATH":   config / "data"
        }

        subprocess.run(
            [
                "podman", "run", "--rm", "--detach", "--name", self.name,
                "--timeout", str(LIFETIME), "--memory", "4G",
                "--publish", f"{HOST}:{self.port}:9999",
                *[ part for key, value in values.items() for part in ("--env", f"{key}={value}") ],
                f"{IMAGE}:latest"
            ],
            check = True, capture_output = True, timeout = TIMEOUT
        )
        self._wait_until_ready()

    def _wait_until_ready(self):
        # Note: The port takes connections before there is something behind it.
        request = b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n"
        end     = time.monotonic() + TIMEOUT
        while time.monotonic() < end:
            try:
                with socket.create_connection( (HOST, self.port), 1 ) as connection:
                    connection.sendall(request)
                    if connection.recv(1): return
            except OSError:
                ...

            time.sleep(0.2)

        raise AssertionError("Newton-LSP didn't start")
