# Python imports
import enum

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ClientConfig, Feature
from ..lsp.client.lsp_client import LSPClient
from ..lsp.config import get_lsp_connect_timout
from ..lsp.dto.code.lsp.lsp_message_structs import LSPResponseRequest

from .completion import Completion
from .document_sync import DocumentSync
from .file_watch import FileWatch



INITIALIZE_TIMEOUT: int = 60000
SHUTDOWN_TIMEOUT: int   = 5000

# Note: Request cancelled, content modified, and server cancelled. The answer
#       just isn't needed anymore, so nothing is wrong.
IGNORED_ERRORS: list[int] = [-32800, -32801, -32802]



class SessionState(enum.Enum):
    CONNECTING   = 0
    INITIALIZING = 1
    READY        = 2
    CLOSING      = 3
    CLOSED       = 4



class Session:
    """ One language client, its lifecycle, and the documents it has open. """

    def __init__(self, config: ClientConfig, client: LSPClient):
        super(Session, self).__init__()

        self.config: ClientConfig    = config
        self.lang_id: str            = config.lang_id
        self.client: LSPClient       = client
        self.state: SessionState     = SessionState.CONNECTING
        self.documents: DocumentSync = DocumentSync(self)
        self.completion: Completion  = Completion(self)
        self.file_watch: FileWatch   = FileWatch(self)

        self.capabilities: dict      = {}
        self.registered: set[str]    = set()
        self.commands: set[str]      = set()
        # Note: Trigger characters that it registered later on.
        self.triggers: set[str]      = set()

        self._on_response: callable  = None
        self._on_closed: callable    = None
        self._on_error: callable     = None
        self._on_state: callable     = None
        # Note: Why the session ended by itself. Empty if the user closed it.
        self.failure: str            = ""
        self._timeout_id: int        = None

        self._setup_signals()


    def _setup_signals(self):
        self.client.handle_lsp_response    = self._handle_response
        self.client.handle_connection_lost = self._handle_connection_lost

    def set_callbacks(
        self, on_response: callable, on_closed: callable, on_error: callable
    ):
        """
            on_response: Gets responses the session doesn't handle itself.
            on_closed:   Called once the session is done.
            on_error:    Gets the method, message id, and reason of failed requests.
        """
        self._on_response = on_response
        self._on_closed   = on_closed
        self._on_error    = on_error

    def set_state_callback(self, on_state: callable):
        """ Gets the session each time its state changes. """
        self._on_state = on_state

    @property
    def trigger_characters(self) -> set[str]:
        """ Those that completion is wanted after, such as a dot. """
        provider = self.capabilities.get("completionProvider") or {}
        return { *(provider.get("triggerCharacters") or []), *self.triggers }

    def is_ready(self) -> bool:
        return self.state == SessionState.READY

    def supports(self, feature: Feature) -> bool:
        """ Servers either list what they can do up front or register it later. """
        return bool( self.capabilities.get(feature.capability) ) \
            or feature.method in self.registered

    def can_run(self, command: str) -> bool:
        """ Some commands are meant for the editor, which the server can't run. """
        provider = self.capabilities.get("executeCommandProvider") or {}
        return command in self.commands or command in provider.get("commands", [])

    def start(self):
        self.client.start_client()
        self._await_connection()

    def set_ready(self):
        if not self.state == SessionState.INITIALIZING: return

        self._clear_timeout()
        self._set_state(SessionState.READY)

    def send(self, method: str, data: dict) -> bool:
        if not self.is_ready():
            logger.debug(f"LSP client for '{self.lang_id}' isn't ready, skipping '{method}'...")
            return False

        return self._call(method, data)

    def reply(self, request_id: int | str, result: any = None):
        self._call("send_response", request_id, result)

    def reply_error(self, request_id: int | str, code: int, message: str):
        self._call("send_error_response", request_id, code, message)

    def close(self):
        if self.state in [SessionState.CLOSING, SessionState.CLOSED]: return

        is_connected = not self.state == SessionState.CONNECTING

        self._clear_timeout()
        self.documents.reset()
        self._set_state(SessionState.CLOSING)

        if not is_connected or not self._call("send_shutdown_request"):
            self._finish()
            return

        self._set_timeout(SHUTDOWN_TIMEOUT, self._on_shutdown_timeout)

    def terminate(self):
        """ Ends a closing session without waiting on the server any longer. """
        if not self.state == SessionState.CLOSING: return

        self._call("send_exit_notification")
        self._finish()

    def _set_state(self, state: SessionState):
        self.state = state
        self._on_state(self)

    def _call(self, method: str, *args) -> bool:
        try:
            getattr(self.client, method)(*args)
        except Exception as e:
            logger.error(f"LSP client for '{self.lang_id}' failed '{method}': {repr(e)}")
            return False

        return True

    @daemon_threaded
    def _await_connection(self):
        is_connected = self.client.websocket.wait_for_connection(
            timeout = get_lsp_connect_timout()
        )

        GLib.idle_add(self._on_connection_result, is_connected)

    def _on_connection_result(self, is_connected: bool) -> bool:
        if is_connected or not self.state == SessionState.CONNECTING: return False

        self._fail("it couldn't be reached")

        return False

    def _handle_response(self, response) -> bool:
        """ Called through 'GLib.idle_add' so must always return False. """
        logger.debug(f"LSP Response ({self.lang_id}): {response}")

        if self.state == SessionState.CLOSED: return False

        if isinstance(response, dict):
            self._handle_raw_response(response)
            return False

        if self.state == SessionState.CLOSING:
            if self._is_shutdown_response(response):
                self.terminate()

            return False

        self._on_response(self, response)

        return False

    def _handle_raw_response(self, response: dict):
        if "error" in response:
            self._handle_error(response)
            return

        if response.get("type") == "server-stopped":
            self._handle_server_stopped(response)
            return

        if not response.get("type") == "connected":   return
        if self.state == SessionState.CLOSING: return

        self._set_state(SessionState.INITIALIZING)
        self._set_timeout(INITIALIZE_TIMEOUT, self._on_initialize_timeout)
        self._call("send_initialize_message")

    def _handle_connection_lost(self) -> bool:
        """ Called through 'GLib.idle_add' so must always return False. """
        # Note: Nobody is left to answer if we were closing.
        if self.state == SessionState.CLOSING:
            self._finish()
        elif not self.state == SessionState.CLOSED:
            self._fail("the connection to it was lost, check if Newton-LSP still runs")

        return False

    def _handle_server_stopped(self, response: dict):
        # Note: Expected if we asked it to stop.
        if self.state == SessionState.CLOSING:
            self._finish()
            return

        self._fail( response.get("message") or "no reason given" )

    def _handle_error(self, response: dict):
        error  = response["error"] or {}
        method = self.client.get_event_by_id( response.get("id") )

        is_ignored = error.get("code") in IGNORED_ERRORS

        if method == "textDocument/completion":
            self.completion.handle_error(response["id"], is_ignored)

        if is_ignored: return

        reason = str( error.get("message") or "unknown error" ).strip().split("\n")[0]

        if method == "shutdown":
            self.terminate()
        elif self.state == SessionState.CLOSING:
            return
        elif method == "initialize":
            self.failure = reason
            self.close()
        elif method:
            self._on_error(self, method, response["id"], reason)
        else:
            logger.error(f"LSP error for '{self.lang_id}': {reason}")

    def _is_shutdown_response(self, response) -> bool:
        if not isinstance(response, LSPResponseRequest): return False
        return self.client.get_event_by_id(response.id) == "shutdown"

    def _set_timeout(self, delay: int, callback: callable):
        """ Only one is ever needed as each belongs to a different state. """
        self._clear_timeout()
        self._timeout_id = GLib.timeout_add(delay, callback)

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None

    def _on_initialize_timeout(self) -> bool:
        self._timeout_id = None

        self._fail("it never answered 'initialize', check its output")

        return False

    def _on_shutdown_timeout(self) -> bool:
        self._timeout_id = None
        self.terminate()

        return False

    def _fail(self, reason: str):
        self.failure = reason
        self._finish()

    def _finish(self):
        if self.state == SessionState.CLOSED: return

        self._clear_timeout()
        self.documents.reset()
        self._set_state(SessionState.CLOSED)

        self._stop_client()
        self._on_closed(self)

    @daemon_threaded
    def _stop_client(self):
        # Note: Closing a websocket can wait on the server so keep it off the UI thread.
        try:
            self.client.stop_client()
        except Exception as e:
            logger.debug(f"LSP client for '{self.lang_id}' failed to stop: {repr(e)}")
