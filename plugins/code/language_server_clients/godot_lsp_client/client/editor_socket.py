# Python imports
import json
import os
import socket
import threading

# Lib imports

# Application imports
from lsp_manager.lsp.client.websocket import Websocket



EDITOR_HOST: str     = "127.0.0.1"
EDITOR_PORT: int     = 6005
CHECK_ID: str        = "editor-check"
# Note: Godot parses the whole project before it answers the first time.
CHECK_TIMEOUT: float = 10.0



class EditorSocket(Websocket):
    """
        Talks to an open Godot editor that has the workspace open. If there is
        none, it's a normal websocket and the bridge starts a Godot of its own.
    """

    def __init__(self, workspace_path: str):
        super(EditorSocket, self).__init__()

        self._workspace_path: str   = os.path.realpath( os.path.expanduser(workspace_path) )
        self._editor: socket.socket = None
        self._reader                = None
        self._checked               = threading.Event()
        self._send_lock             = threading.Lock()


    def send(self, message: str):
        editor = self._editor
        if not editor:
            super(EditorSocket, self).send(message)
            return

        data = message.encode()
        with self._send_lock:
            editor.sendall(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)

    def wait_for_connection(self, timeout: float = 5.0) -> bool:
        self._checked.wait()
        return super(EditorSocket, self).wait_for_connection(timeout)

    def close_client(self):
        super(EditorSocket, self).close_client()
        self._close_editor()

    @daemon_threaded
    def start_client(self):
        is_editor = self._connect_to_editor()

        if is_editor: self._connected.set()
        self._checked.set()

        if self._closing.is_set(): return
        if not is_editor:
            super(EditorSocket, self).start_client()
            return

        logger.info(f"Using the open Godot editor on port {EDITOR_PORT}...")
        self._respond_with("connected", "Connected to the Godot editor...")
        self._read_messages()

    def _connect_to_editor(self) -> bool:
        try:
            editor       = socket.create_connection(
                (EDITOR_HOST, EDITOR_PORT), CHECK_TIMEOUT
            )
            self._editor = editor
            self._reader = editor.makefile("rb")
            path         = self._get_editor_workspace()
            editor.settimeout(None)
        except (OSError, EOFError, ValueError) as e:
            logger.debug(f"No open Godot editor to use: {repr(e)}")
            self._close_editor()
            return False

        if os.path.realpath(path) == self._workspace_path: return True

        logger.info(f"The open Godot editor has another project: {path}")
        self._close_editor()

        return False

    def _get_editor_workspace(self) -> str:
        """ Godot answers any workspace, but first tells if it has another one open. """
        path = self._workspace_path

        self.send(
            json.dumps({
                "jsonrpc": "2.0",
                "id":      CHECK_ID,
                "method":  "initialize",
                "params":  {
                    "processId":    None,
                    "rootPath":     path,
                    "rootUri":      f"file://{path}",
                    "capabilities": {}
                }
            })
        )

        while True:
            message = json.loads( self._read_message() )
            if message.get("method") == "gdscript_client/changeWorkspace":
                path = message["params"]["path"]

            if message.get("id") == CHECK_ID: return path

    def _read_messages(self):
        try:
            while True:
                self.respond( self._read_message() )
        except (OSError, EOFError, ValueError) as e:
            logger.debug(f"Godot editor connection ended: {repr(e)}")

        if self._closing.is_set(): return

        self._close_editor()
        self._respond_with("server-stopped", "the Godot editor was closed")

    def _read_message(self) -> str:
        size = 0

        while line := self._reader.readline().strip():
            name, _, value = line.partition(b":")
            if name.lower() == b"content-length": size = int(value)

        data = self._reader.read(size)
        if not size or len(data) < size: raise EOFError("Connection closed...")

        return data.decode()

    def _respond_with(self, message_type: str, message: str):
        self.respond( json.dumps({ "type": message_type, "message": message }) )

    def _close_editor(self):
        editor, self._editor = self._editor, None
        if not editor: return

        # Note: Closing alone doesn't wake up a thread that is reading.
        try:
            editor.shutdown(socket.SHUT_RDWR)
        except OSError:
            ...

        editor.close()
