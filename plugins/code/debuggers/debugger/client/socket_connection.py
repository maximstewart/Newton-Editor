# Python imports
import socket

# Lib imports

# Application imports



CONNECT_TIMEOUT: float = 2.0



class SocketConnection:
    """ Talks to a server that is already running. """

    def __init__(self, host: str, port: int):
        super(SocketConnection, self).__init__()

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

    def kill(self):
        self.close()
