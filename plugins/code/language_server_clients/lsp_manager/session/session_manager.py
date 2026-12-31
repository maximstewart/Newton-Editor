# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..dto import ClientConfig
from ..lsp.client.lsp_client import LSPClient

from .session import Session



APP_CLOSE_TIMEOUT: int = 3000



class SessionManager:
    """ Creates, looks up, and closes sessions by language. """

    def __init__(self):
        super(SessionManager, self).__init__()

        self._on_response: callable                      = None
        self._on_closed: callable                        = None
        self._on_error: callable                         = None
        self._on_state: callable                         = None
        self._sessions: dict[str, Session]               = {}
        self._client_classes: dict[str, type[LSPClient]] = {}


    def _setup_signals(self, session: Session):
        session.set_callbacks(self._on_response, self._handle_closed, self._on_error)
        session.set_state_callback(self._on_state)

    def set_callbacks(
        self, on_response: callable, on_closed: callable, on_error: callable
    ):
        self._on_response = on_response
        self._on_closed   = on_closed
        self._on_error    = on_error

    def set_state_callback(self, on_state: callable):
        self._on_state = on_state

    def register_client(self, lang_id: str, client_cls: type[LSPClient]):
        self._client_classes[lang_id] = client_cls or LSPClient

    def unregister_client(self, lang_id: str):
        self._client_classes.pop(lang_id, None)

    def create(self, config: ClientConfig) -> Session:
        if config.lang_id in self._sessions:
            logger.info(f"LSP client for '{config.lang_id}' already exists...")
            return None

        client = self._client_classes.get(config.lang_id, LSPClient)()
        client.set_socket( config.get_socket() )
        client.set_language(config.lang_id)
        client.set_workspace_path(config.workspace_path)
        client.set_init_opts(config.init_opts)

        session                        = Session(config, client)
        self._sessions[config.lang_id] = session

        self._setup_signals(session)
        session.start()

        return session

    def get(self, lang_id: str) -> Session:
        return self._sessions.get(lang_id)

    def get_all(self) -> list[Session]:
        return list( self._sessions.values() )

    def close(self, lang_id: str):
        session = self.get(lang_id)
        if not session: return

        session.close()

    def close_all(self):
        for session in self.get_all():
            session.close()

    def close_all_and_wait(self):
        """
            For when the app is closing. Runs the main loop, as responses arrive
            through it, until every server has answered or time runs out.
        """
        self.close_all()
        if not self._sessions: return

        context    = GLib.MainContext.default()
        timeout_id = GLib.timeout_add(APP_CLOSE_TIMEOUT, self._terminate_all)

        while self._sessions:
            context.iteration(True)

        if context.find_source_by_id(timeout_id):
            GLib.source_remove(timeout_id)

    def _terminate_all(self) -> bool:
        for session in self.get_all():
            session.terminate()

        return False

    def _handle_closed(self, session: Session):
        self._sessions.pop(session.lang_id, None)
        self._on_closed(session)
