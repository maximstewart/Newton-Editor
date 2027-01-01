# Python imports
import json
import os
import sys
import time

# Lib imports

# Application imports



class FakeServer:
    """ A debug server that goes wrong in the way it's told to, or works with 'ok'. """

    def __init__(self, mode: str, path: str):
        super(FakeServer, self).__init__()

        self.mode: str  = mode
        # Note: Of a file, which one of the calls is in.
        self.path: str  = path
        self._seq: int  = 0


    def run(self):
        if self.mode == "dead":
            print("cannot open display", file = sys.stderr)
            sys.exit(1)

        while request := self._read():
            handle = getattr(self, f"on_{request['command']}", None)
            handle(request) if handle else self.respond(request)

    def respond(self, request: dict, body: dict = None, error: str = ""):
        answer = {
            "type":    "response",       "request_seq": request["seq"],
            "command": request["command"], "success":   not error, "body": body or {}
        }
        if error: answer["message"] = error

        self._send(answer)

    def tell(self, event: str, **body):
        self._send({ "type": "event", "event": event, "body": body })

    def on_initialize(self, request: dict):
        if self.mode == "hangs": return
        if self.mode == "refuses":
            self.respond(request, error = "go away")
            return

        self.respond(request)
        self.tell("initialized")

    def on_launch(self, request: dict):
        if not self.mode == "cannot launch":
            self.respond(request)
            return

        error = { "format": "no {x} here", "variables": { "x": "program" } }
        self.respond(request, { "error": error }, "e")

    def on_setBreakpoints(self, request: dict):
        self.respond(request, { "breakpoints": [
            { "id": 7 + i, "verified": False, "message": "pending" }
            for i, _ in enumerate( request["arguments"]["breakpoints"] )
        ] })

    def on_setExceptionBreakpoints(self, request: dict):
        self.respond(request)
        self.tell("output", category = "stdout", output = "line one\nline two\n")
        self.tell("output", category = "telemetry", output = "SECRET")

        if self.mode == "talks nonsense": self._write(b"hello\r\n\r\n")
        if self.mode == "dies":
            time.sleep(0.3)
            print("Segfault\nlast words", file = sys.stderr, flush = True)
            os._exit(3)

        self.tell("breakpoint", reason = "changed", breakpoint = { "id": 7, "verified": True })
        self.tell("stopped", reason = "breakpoint")

    def on_threads(self, request: dict):
        self.respond(request, { "threads": [ { "id": 1, "name": "one" } ] })

    def on_stackTrace(self, request: dict):
        self.respond(request, { "stackFrames": [
            { "id": 1, "name": "no source", "line": 0, "column": 0 },
            { "id": 2, "name": "gone", "line": 3, "column": 1, "source": { "path": "/no/x.py" } },
            { "id": 3, "name": "real", "line": 2, "column": 1, "source": { "path": self.path } }
        ] })

    def on_scopes(self, request: dict):
        self.respond(request, { "scopes": [
            { "name": "Registers", "variablesReference": 5, "expensive": True },
            { "name": "Locals",    "variablesReference": 6, "expensive": False }
        ] })

    def on_variables(self, request: dict):
        count = 1500 if request["arguments"]["variablesReference"] == 5 else 0
        self.respond(request, { "variables": [
            { "name": f"v{i}", "value": "x", "variablesReference": 0 } for i in range(count)
        ] })

    def on_next(self, request: dict):
        self.respond(request, error = "cannot step")

    def on_disconnect(self, request: dict):
        if self.mode in ("hangs", "does not end"): time.sleep(60)

        self.respond(request)
        sys.exit(0)

    def _read(self) -> dict:
        """ Returns None at the end. """
        length = 0
        while line := sys.stdin.buffer.readline().strip():
            name, _, value = line.decode().partition(":")
            if name.lower() == "content-length": length = int(value)

        return json.loads( sys.stdin.buffer.read(length) ) if length else None

    def _send(self, message: dict):
        self._seq += 1
        data       = json.dumps({ "seq": self._seq, **message }).encode()
        self._write( b"Content-Length: %d\r\n\r\n" % len(data) + data )

    def _write(self, data: bytes):
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()



if __name__ == "__main__":
    FakeServer( sys.argv[1], sys.argv[2] ).run()
