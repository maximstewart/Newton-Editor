# Python imports

# Lib imports

# Application imports
from .session import Session



class ServerCommands:
    """ Runs commands of servers for other plugins. """

    def __init__(self):
        super(ServerCommands, self).__init__()

        # Note: By their session and message id.
        self._waiting: dict[tuple, callable] = {}


    def run(self, session: Session, event):
        """ Can be given no session, if there is none for the language. """
        if not session or not session.is_ready():
            event.on_done(None, f"The '{event.lang_id}' client isn't running")
            return

        if not session.can_run(event.command):
            event.on_done(None, f"The server doesn't know the command '{event.command}'")
            return

        is_sent = session.send("_lsp_execute_command", {
            "command":   event.command,
            "arguments": event.arguments
        })
        if not is_sent:
            event.on_done(None, "The server couldn't be asked")
            return

        self._waiting[ (session, session.client._message_id) ] = event.on_done

    def handles(self, session: Session, message_id: int) -> bool:
        return (session, message_id) in self._waiting

    def handle_response(self, session: Session, response):
        self._waiting.pop( (session, response.id) )(response.result, "")

    def handle_error(self, session: Session, message_id: int, reason: str):
        self._waiting.pop( (session, message_id) )(None, reason)

    def handle_closed(self, session: Session):
        for key in list(self._waiting):
            if not key[0] is session: continue
            self._waiting.pop(key)(None, "The language server stopped")
