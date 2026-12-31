# Python imports
import json

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from .process_connection import ProcessConnection
from .socket_connection import SocketConnection



class DAPClient:
    """ Speaks the Debug Adapter Protocol. Callbacks run in the main thread. """

    def __init__(self):
        super(DAPClient, self).__init__()

        self._connection                    = None
        self._is_closed: bool               = False
        self._sequence: int                 = 0
        self._waiting: dict[int, callable]  = {}

        self._on_event: callable            = None
        self._on_request: callable          = None
        self._on_lost: callable             = None


    def set_callbacks(self, on_event: callable, on_request: callable, on_lost: callable):
        """
            on_event:   Gets the name and body.
            on_request: Gets the request, which must be answered.
            on_lost:    Gets the reason. Isn't called if we close.
        """
        self._on_event   = on_event
        self._on_request = on_request
        self._on_lost    = on_lost

    def start(self, server: dict):
        """ Raises an OSError if the server can't be started or reached. """
        if server.get("command"):
            self._connection = ProcessConnection( server["command"] )
        else:
            self._connection = SocketConnection( server["host"], server["port"] )

        self._read_messages()

    def request(
        self, command: str, arguments: dict = None, on_response: callable = None
    ) -> int:
        """ 'on_response' gets the body, and an error or an empty text. Returns an id. """
        self._sequence += 1
        if on_response: self._waiting[self._sequence] = on_response

        self._send({
            "seq":       self._sequence,
            "type":      "request",
            "command":   command,
            "arguments": arguments or {}
        })

        return self._sequence

    def respond(self, request: dict, body: dict = None, error: str = ""):
        self._sequence += 1

        response = {
            "seq":         self._sequence,
            "type":        "response",
            "request_seq": request["seq"],
            "command":     request["command"],
            "success":     not error,
            "body":        body or {}
        }
        if error: response["message"] = error

        self._send(response)

    def close(self):
        if self._is_closed: return

        self._is_closed = True
        self._waiting.clear()
        if self._connection: self._connection.close()

    def leave(self):
        """ Same, but the server can take its time to let go of a program that goes on. """
        if self._is_closed: return

        self._is_closed = True
        self._waiting.clear()
        if self._connection: self._connection.leave()

    def kill(self):
        """ Same, but doesn't leave the server time to clean up. """
        self._is_closed = True
        self._waiting.clear()
        if not self._connection: return

        self._connection.kill( self._encode({
            "seq":       1,
            "type":      "request",
            "command":   "disconnect",
            "arguments": { "terminateDebuggee": True }
        }) )

    def _send(self, message: dict):
        if self._is_closed: return

        logger.debug(f"Debugger, sent: {message}")

        try:
            self._connection.send( self._encode(message) )
        except (OSError, ValueError) as e:
            # Note: The thread that reads notices too, and tells why.
            logger.debug(f"Debugger: Couldn't send: {repr(e)}")

    def _encode(self, message: dict) -> bytes:
        data = json.dumps(message).encode()
        return f"Content-Length: {len(data)}\r\n\r\n".encode() + data

    @daemon_threaded
    def _read_messages(self):
        try:
            while True:
                GLib.idle_add( self._handle_message, self._read_message() )
        except (OSError, EOFError, ValueError) as e:
            logger.debug(f"Debugger: Connection ended: {repr(e)}")

        self._connection.wait()
        GLib.idle_add(self._handle_lost)

    def _read_message(self) -> dict:
        size   = 0
        reader = self._connection.reader

        while line := reader.readline().strip():
            name, _, value = line.partition(b":")
            if name.lower() == b"content-length": size = int(value)

        data = reader.read(size)
        if not size or len(data) < size: raise EOFError("Connection closed...")

        return json.loads(data)

    def _handle_message(self, message: dict) -> bool:
        if self._is_closed: return False

        logger.debug(f"Debugger, received: {message}")
        match message.get("type"):
            case "response":
                self._handle_response(message)
            case "event":
                self._on_event( message["event"], message.get("body") or {} )
            case "request":
                self._on_request(message)

        return False

    def _handle_response(self, message: dict):
        on_response = self._waiting.pop( message["request_seq"], None )
        if not on_response: return

        error = "" if message.get("success") else self._get_error(message)
        on_response( message.get("body") or {}, error )

    def _get_error(self, message: dict) -> str:
        details = ( message.get("body") or {} ).get("error") or {}
        text    = details.get("format") or message.get("message") or "Unknown error"

        for name, value in (details.get("variables") or {}).items():
            text = text.replace(f"{{{name}}}", value)

        return text

    def _handle_lost(self) -> bool:
        if self._is_closed: return False

        self._is_closed = True
        self._waiting.clear()
        self._on_lost( self._connection.get_error() )

        return False
