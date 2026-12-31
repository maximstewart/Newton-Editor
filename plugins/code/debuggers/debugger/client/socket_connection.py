# Python imports
import socket

# Lib imports

# Application imports



CONNECT_TIMEOUT: float = 2.0
KILL_TIMEOUT: float    = 1.0



class SocketConnection:
    """ Talks to a server that is already running. """

    def __init__(self, host: str, port: int):
        super(SocketConnection, self).__init__()

        self._address: tuple[str, int] = (host, port)

        self._socket = socket.create_connection( (host, port), CONNECT_TIMEOUT )
        self._socket.settimeout(None)

        self.reader  = self._socket.makefile("rb")


    def send(self, data: bytes):
        self._socket.sendall(data)

    def get_error(self) -> str:
        return ""

    def wait(self):
        ...

    def close(self):
        # Note: Closing alone doesn't wake up a thread that is reading.
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            ...

        self._socket.close()

    def leave(self):
        self.close()

    def kill(self, last_message: bytes):
        """
            The server isn't ours, so it goes on, and has to be told to end the
            program. It could be busy with what else we asked for, so that's done
            with a connection of its own.
        """
        self.close()

        try:
            with socket.create_connection(self._address, KILL_TIMEOUT) as connection:
                connection.sendall(last_message)
                connection.recv(1)
        except OSError:
            ...
