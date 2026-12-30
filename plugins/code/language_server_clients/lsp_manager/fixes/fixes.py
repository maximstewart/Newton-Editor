# Python imports
from dataclasses import replace

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from ..dto import Feature, FixRequest

from .text_edits import TextEdits, TextEditsException



FEATURE: Feature = Feature(
    name       = "fixes",
    capability = "codeActionProvider",
    method     = "textDocument/codeAction"
)



class Fixes:
    """ Asks servers how to fix a diagnostic and applies what the user picks. """

    def __init__(self, log):
        super(Fixes, self).__init__()

        self._log                 = log
        self._emit: callable      = None
        self._request: FixRequest = None
        # Note: Kept apart as listing fixes goes on while one is being applied.
        self._running: FixRequest = None


    def set_event_hub(self, emit: callable):
        self._emit = emit

    def request(self, session, event: Code_Event_Types.CodeEvent):
        self._request = FixRequest(
            session    = session,
            uri        = event.uri,
            diagnostic = event.diagnostic
        )

        if not session.is_ready() or not session.supports(FEATURE):
            self._send_fixes(
                [], f"The '{session.lang_id}' language server doesn't support fixes..."
            )
            return

        session.documents.cancel_completion()
        session.documents.flush()

        self._request.versions = dict(session.client.doc_vers)
        self._send(self._request, "_lsp_code_action", {
            "uri":        event.uri,
            "diagnostic": event.diagnostic
        })

    def apply(self, session, fix: dict):
        if not self._request or not self._request.session is session: return

        self._running = replace(self._request, message_id = -1)
        if fix.get("edit") or fix.get("command"):
            self._run(fix)
            return

        self._send(self._running, "_lsp_resolve_code_action", fix)

    def apply_server_edit(self, session, edit: dict) -> str:
        """ For edits made by a command. Returns why not if it can't be applied. """
        running = self._running
        if not running or not running.session is session or not running.is_command_sent:
            return "The user didn't ask for it"

        reason = self._apply_edit(edit)
        if reason: self._show_failure(reason)

        return reason

    def handle_response(self, session, method: str, response):
        if not self._is_current(session, method, response.id): return

        if method == "workspace/executeCommand":
            # Note: Its edits were sent separately, and no more are to come.
            self._running = None
            return

        if method == "codeAction/resolve":
            self._run(response.result or {})
            return

        self._send_fixes(
            [ self._to_fix(session, action) for action in response.result or [] ]
        )

    def handle_error(self, session, method: str, message_id: int, reason: str):
        is_current = self._is_current(session, method, message_id)

        if not is_current or method == "textDocument/codeAction":
            self._log.error(session.lang_id, f"'{method}' failed: {reason}")
            if not is_current: return

            self._send_fixes([], f"The server failed: {reason}")
            return

        self._show_failure(reason)
        self._running = None

    def _is_current(self, session, method: str, message_id: int) -> bool:
        """ Only the last request matters as the user has moved on from others. """
        is_list = method == "textDocument/codeAction"
        request = self._request if is_list else self._running
        if not request or not request.session is session: return False

        return request.message_id == message_id

    def _send(self, request: FixRequest, method: str, data: dict):
        session = request.session
        if not session.send(method, data): return

        request.message_id = session.client._message_id

    def _send_fixes(self, fixes: list[dict], message: str = ""):
        # Note: Partagaz registers this, and can be unloaded before we get an answer.
        if not hasattr(Code_Event_Types, "ReceivedFixesEvent"): return

        event = Event_Factory.create_event(
            "received_fixes",
            source     = self._request.session.lang_id,
            uri        = self._request.uri,
            diagnostic = self._request.diagnostic,
            fixes      = fixes,
            message    = message
        )
        self._emit(event)

    def _to_fix(self, session, action: dict) -> dict:
        if action.get("disabled"): return action

        command   = self._get_command(action)
        is_usable = action.get("edit") or command or self._is_resolvable(session, action)
        if is_usable and (not command or session.can_run( command["command"] )):
            return action

        return { **action, "disabled": { "reason": "not supported" } }

    def _get_command(self, action: dict) -> dict:
        """ Servers may send a command by itself or as a part of a CodeAction. """
        command = action.get("command")
        return action if isinstance(command, str) else command

    def _is_resolvable(self, session, action: dict) -> bool:
        provider = session.capabilities.get("codeActionProvider")
        if not isinstance(provider, dict): return False

        return bool( provider.get("resolveProvider") ) and "data" in action

    def _run(self, fix: dict):
        session = self._running.session
        command = self._get_command(fix)

        if not fix.get("edit") and not command:
            self._show_failure("the server didn't say what to change")
            return

        if command and not session.can_run( command["command"] ):
            self._show_failure("this kind of fix isn't supported")
            return

        if fix.get("edit"):
            reason = self._apply_edit( fix["edit"] )
            if reason:
                self._show_failure(reason)
                return

        if not command: return

        # Note: The server makes a command's edits by asking us to apply them.
        self._running.is_command_sent = True
        self._send(self._running, "_lsp_execute_command", command)

    def _apply_edit(self, edit: dict) -> str:
        """ Returns why not if it can't be applied. """
        documents = self._running.session.documents
        edits     = self._get_edits(edit)
        if edits is None: return "it creates, renames, or deletes files"

        # Note: All must be known to be fine before changing any.
        targets = []
        documents.flush()
        for uri, text_edits in edits.items():
            file = documents.get_file(uri)
            if not file: return f"it also changes a file that isn't open: {uri}"
            if self._is_outdated(file): return "the file has changed since, try again"

            targets.append( (file, text_edits) )

        try:
            for file, text_edits in targets:
                TextEdits(text_edits).apply(file.buffer)
        except TextEditsException as e:
            return str(e)

        # Note: Sent right away so that the server's findings catch up, and so
        #       that the edit isn't taken for typing, which pops up completion.
        documents.cancel_completion()
        documents.flush()

        # Note: A command can send more than one edit, each based on the last.
        self._running.versions = dict(self._running.session.client.doc_vers)

        return ""

    def _get_edits(self, edit: dict) -> dict[str, list[dict]]:
        """ Returns None if it does more than change text. """
        if not edit.get("documentChanges"):
            return edit.get("changes") or {}

        edits = {}
        for change in edit["documentChanges"]:
            if "kind" in change: return None

            uri = change["textDocument"]["uri"]
            edits.setdefault(uri, []).extend( change["edits"] )

        return edits

    def _is_outdated(self, file) -> bool:
        session = self._running.session
        uri     = session.documents.get_uri(file)
        version = self._running.versions.get(uri)

        # Note: No version means that it was opened after, so it's as it is on disk.
        if version is None: return False
        return not version == session.client.doc_vers.get(uri)

    def _show_failure(self, reason: str):
        self._log.error(self._running.session.lang_id, f"Couldn't apply fix, {reason}")
