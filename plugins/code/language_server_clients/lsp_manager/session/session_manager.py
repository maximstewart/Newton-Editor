# Python imports

# Lib imports

# Application imports
from ..lsp.client.lsp_client import LSPClient

from .session import Session



class SessionManager:
    """ Creates, looks up, and closes sessions by language. """

    def __init__(self, on_response: callable, on_closed: callable):
        super(SessionManager, self).__init__()

        self._on_response: callable        = on_response
        self._on_closed: callable          = on_closed
        self._sessions: dict[str, Session] = {}


    def create(
        self,
        lang_id: str,
        workspace_path: str,
        init_opts: dict,
        address: str,
        port: int
    ) -> Session:
        if lang_id in self._sessions:
            logger.info(f"LSP client for '{lang_id}' already exists...")
            return None

        client = LSPClient()
        client.set_socket(f"ws://{address}:{port}/{lang_id}?workspace={workspace_path}")
        client.set_language(lang_id)
        client.set_workspace_path(workspace_path)
        client.set_init_opts(init_opts)

        session                 = Session(lang_id, client)
        session.on_response     = self._on_response
        session.on_closed       = self._handle_closed
        self._sessions[lang_id] = session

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

    def _handle_closed(self, session: Session):
        self._sessions.pop(session.lang_id, None)
        self._on_closed(session)
