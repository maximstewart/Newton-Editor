# Python imports

# Lib imports

# Application imports
from .lsp.config import get_file_uri
from .session import Session



class ServerCommands:
    """ Runs commands of servers, and asks them things, for other plugins. """

    def __init__(self):
        super(ServerCommands, self).__init__()

        # Note: By their session and message id.
        self._waiting: dict[tuple, callable] = {}
        # Note: Those that wait until the server knows of changed files.
        self._pending: list[tuple]           = []
        self._get_handler: callable          = None


    def set_callback(self, get_handler: callable):
        """ Gets a language, and returns its response handler. """
        self._get_handler = get_handler

    def run(self, session: Session, event):
        """ Can be given no session, if there is none for the language. """
        if not self._is_running(session, event): return

        if not session.can_run(event.command):
            event.on_done(None, f"The server doesn't know the command '{event.command}'")
            return

        if event.needs_files:
            self._update_files(session, event)
            return

        self._run(session, event)

    def get_symbols(self, session: Session, event):
        """ Same as for commands, but asks for the symbols of a file. """
        if not self._is_running(session, event): return

        is_sent = session.send(
            "_lsp_document_symbols", { "uri": get_file_uri(event.path) }
        )
        self._await_answer(session, event, is_sent)

    def get_source(self, session: Session, event):
        """ Same as for commands, but asks for code that isn't in a file. """
        if not self._is_running(session, event): return

        is_sent = session.send("_lsp_java_class_file_contents", event.uri)
        self._await_answer(session, event, is_sent)

    def _is_running(self, session: Session, event) -> bool:
        if session and session.is_ready(): return True

        event.on_done(None, f"The '{event.lang_id}' client isn't running")
        return False

    def _update_files(self, session: Session, event):
        pending = (session, event)

        def on_checked():
            if not pending in self._pending: return
            self._get_handler(session.lang_id).wait_for_files(session.client, on_known)

        def on_known():
            # Note: The session was closed in the meantime.
            if not pending in self._pending: return

            self._pending.remove(pending)
            self._run(session, event)

        self._pending.append(pending)
        session.file_watch.check(on_checked)

    def _run(self, session: Session, event):
        is_sent = session.send("_lsp_execute_command", {
            "command":   event.command,
            "arguments": event.arguments
        })
        self._await_answer(session, event, is_sent)

    def _await_answer(self, session: Session, event, is_sent: bool):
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
        stopped       = [ item for item in self._pending if item[0] is session ]
        self._pending = [ item for item in self._pending if not item[0] is session ]
        for _session, event in stopped:
            event.on_done(None, "The language server stopped")

        for key in list(self._waiting):
            if not key[0] is session: continue
            self._waiting.pop(key)(None, "The language server stopped")
