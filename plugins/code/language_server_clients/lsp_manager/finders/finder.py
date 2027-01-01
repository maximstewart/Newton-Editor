# Python imports

# Lib imports

# Application imports
from ..session import Session



class Finder:
    """ Base for what asks a server to find something for another plugin. """

    methods: list[str] = []

    def __init__(self):
        super(Finder, self).__init__()

        # Note: There's only one at a time, as the user has moved on from others.
        self._event            = None
        self._session: Session = None
        self._message_id: int  = -1


    def find(self, session: Session, event):
        """ See the events for what they get in return. """
        event.reason = self._get_obstacle(session, event)
        if event.reason: return

        if event.on_done and not self._send(session, event):
            event.reason = "Couldn't ask the language server"
            return

        event.response = session.client._workspace_path
        if not event.on_done: return

        self._event      = event
        self._session    = session
        self._message_id = session.client.get_last_id()

    def handle_response(self, session: Session, response):
        if not self._is_current(session, response.id): return
        self._finish( self._get_found(response.result or []) )

    def handle_error(self, session: Session, message_id: int, reason: str):
        if not self._is_current(session, message_id): return
        self._finish([], f"The server failed: {reason}")

    def handle_closed(self, session: Session):
        if self._session is session: self._finish([], "The language server stopped")

    def close(self):
        if self._event: self._finish([], "The LSP manager was unloaded")

    def _finish(self, found: list[dict], error: str = ""):
        event         = self._event
        self._event   = None
        self._session = None

        event.on_done(found, error)

    def _is_current(self, session: Session, message_id: int) -> bool:
        return self._session is session and message_id == self._message_id

    def _get_obstacle(self, session: Session, event) -> str:
        """ Returns an empty text if the server can be asked. """
        raise NotImplementedError

    def _send(self, session: Session, event) -> bool:
        raise NotImplementedError

    def _get_found(self, result: dict | list) -> list[dict]:
        raise NotImplementedError
