# Python imports
import base64
import hashlib
import json
import socket
import struct
import threading

# Lib imports

# Application imports



GUID: bytes        = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
TEXT: int          = 1
CLOSE: int         = 8
LINE_END: bytes    = b"\r\n"
# Note: Shows up among the messages once a client closed its connection.
CLOSED: str        = "closed"



class LanguageServer:
    """
        A language server for any language, which answers with what a test tells it to,
        and remembers what it got. As with Newton-LSP, clients name their language in
        the path that they connect to.
    """

    def __init__(self, port: int = 0):
        """ Picks a free port if there is none. """
        super(LanguageServer, self).__init__()

        self.capabilities: dict                     = {}
        # Note: By method. Callables get the params. It's None for all others.
        self.answers: dict[str, any]                = {}
        self.errors: dict[str, dict]                = {}
        # Note: Methods that get no answer. See 'answer' for giving it later.
        self.muted: set[str]                        = set()

        # Note: Language, method, and params.
        self.messages: list[tuple[str, str, dict]]  = []
        self.documents: dict[str, str]              = {}

        # Note: What clients answered to our requests, by their id.
        self.replies: dict[str, dict]               = {}

        self._connections: list[tuple]              = []
        self._unanswered: dict[str, list]           = {}
        self._count: int                            = 0
        self._socket: socket.socket                 = socket.create_server( ("127.0.0.1", port) )
        self.port: int                              = self._socket.getsockname()[1]

        threading.Thread(target = self._accept, daemon = True).start()


    @property
    def connection_count(self) -> int:
        """ Of all there ever were. """
        return len(self._connections)

    def stop(self):
        # Note: Only closing it would leave it listening, as we're waiting on it.
        self._socket.shutdown(socket.SHUT_RDWR)
        self._socket.close()
        for _, connection in self._connections: connection.close()

    def reset(self):
        """ Forgets what it got and was told, but keeps the connections. """
        self.capabilities = {}
        for item in [
            self.answers, self.errors, self.muted, self.messages,
            self.documents, self.replies, self._unanswered
        ]:
            item.clear()

    def get_methods(self, language: str = None) -> list[str]:
        return [
            method for name, method, _ in self.messages if language in (None, name)
        ]

    def get_params(self, method: str) -> list[dict]:
        return [ params for _, name, params in self.messages if name == method ]

    def answer(self, method: str, result: any = None, error: dict = None, index: int = -1):
        """ For a request of a method that was muted, which is the last one by default. """
        connection, request_id = self._unanswered[method].pop(index)
        answer                 = { "error": error } if error else { "result": result }
        self._send(connection, { "jsonrpc": "2.0", "id": request_id, **answer })

    def notify(self, language: str, method: str, params: any):
        self.send(language, { "jsonrpc": "2.0", "method": method, "params": params })

    def ask(self, language: str, method: str, params: any) -> str:
        """ Returns the id that the reply will have. """
        self._count += 1
        request_id   = f"request-{self._count}"
        self.send(
            language,
            { "jsonrpc": "2.0", "id": request_id, "method": method, "params": params }
        )

        return request_id

    def send(self, language: str, message: dict):
        self._send( self._get_connection(language), message )

    def report(self, language: str, uri: str, diagnostics: list[dict]):
        self.notify(
            language, "textDocument/publishDiagnostics",
            { "uri": uri, "diagnostics": diagnostics }
        )

    def drop_connection(self, language: str):
        """ As if the server had crashed. """
        self._get_connection(language).shutdown(socket.SHUT_RDWR)

    def close_connection(self, language: str):
        """ As if the server had been stopped. """
        self._get_connection(language).sendall(b"\x88\x02\x03\xe9")

    def _get_connection(self, language: str) -> socket.socket:
        return [ item for name, item in self._connections if name == language ][-1]

    def _accept(self):
        while True:
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return

            threading.Thread(target = self._serve, args = (connection,), daemon = True).start()

    def _serve(self, connection: socket.socket):
        try:
            language = self._shake_hands(connection)
            self._connections.append( (language, connection) )
            self._send(connection, { "type": "connected" })

            while True:
                kind, data = self._read_frame(connection)
                if kind == TEXT: self._handle( connection, language, json.loads(data) )
                if not kind == CLOSE: continue

                self.messages.append( (language, CLOSED, None) )
                connection.sendall(b"\x88\x00")
                connection.close()
                return
        except (EOFError, OSError):
            ...

    def _shake_hands(self, connection: socket.socket) -> str:
        request = b""
        while not LINE_END * 2 in request: request += self._read(connection, 1)

        first, *lines = request.split(LINE_END)
        headers       = {
            name.lower(): value
            for name, value in ( line.split(b": ", 1) for line in lines if line )
        }
        accept        = base64.b64encode(
            hashlib.sha1(headers[b"sec-websocket-key"] + GUID).digest()
        )

        connection.sendall( LINE_END.join([
            b"HTTP/1.1 101 Switching Protocols",
            b"Upgrade: websocket",
            b"Connection: Upgrade",
            b"Sec-WebSocket-Accept: " + accept,
            b"", b""
        ]) )

        return first.split(b" ")[1].decode().split("?")[0].strip("/")

    def _read(self, connection: socket.socket, count: int) -> bytes:
        data = b""
        while len(data) < count:
            part = connection.recv(count - len(data))
            if not part: raise EOFError

            data += part

        return data

    def _read_frame(self, connection: socket.socket) -> tuple[int, bytes]:
        first, second = self._read(connection, 2)
        size          = second & 127

        if size == 126: size = struct.unpack( ">H", self._read(connection, 2) )[0]
        if size == 127: size = struct.unpack( ">Q", self._read(connection, 8) )[0]

        mask = self._read(connection, 4)
        data = self._read(connection, size)

        return first & 15, bytes( byte ^ mask[i % 4] for i, byte in enumerate(data) )

    def _send(self, connection: socket.socket, message: dict):
        data = json.dumps(message).encode()

        if len(data) < 126:
            size = bytes([ len(data) ])
        elif len(data) < 65536:
            size = b"\x7e" + struct.pack( ">H", len(data) )
        else:
            size = b"\x7f" + struct.pack( ">Q", len(data) )

        connection.sendall(b"\x81" + size + data)

    def _handle(self, connection: socket.socket, language: str, message: dict):
        if not "method" in message:
            self.replies[ message["id"] ] = message
            return

        method = message["method"]
        params = message["params"]

        self._track_document(method, params)
        self.messages.append( (language, method, params) )
        if not "id" in message: return

        if method in self.muted:
            self._unanswered.setdefault(method, []).append( (connection, message["id"]) )
            return

        reply = { "jsonrpc": "2.0", "id": message["id"] }
        if method in self.errors:
            self._send(connection, { **reply, "error": self.errors[method] })
            return

        default = { "capabilities": self.capabilities } if method == "initialize" else None
        result  = self.answers.get(method, default)
        self._send(
            connection, { **reply, "result": result(params) if callable(result) else result }
        )

    def _track_document(self, method: str, params: dict):
        if not method.startswith("textDocument/did"): return

        document = params["textDocument"]
        match method:
            case "textDocument/didOpen":
                self.documents[ document["uri"] ] = document["text"]
            case "textDocument/didChange":
                self.documents[ document["uri"] ] = params["contentChanges"][0]["text"]
            case "textDocument/didClose":
                self.documents.pop(document["uri"], None)
