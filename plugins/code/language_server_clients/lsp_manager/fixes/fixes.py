# Python imports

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

    def __init__(self, locations_ui):
        super(Fixes, self).__init__()

        self._locations_ui        = locations_ui
        self._emit: callable      = None
        self._request: FixRequest = None


    def set_event_hub(self, emit: callable):
        self._emit = emit

    def request(self, session, event: Code_Event_Types.RequestFixesEvent):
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
        self._send("_lsp_code_action", {
            "uri":        event.uri,
            "diagnostic": event.diagnostic
        })

    def apply(self, session, fix: dict):
        if not self._request or not self._request.session is session: return

        if fix.get("edit"):
            self._apply_edit(fix)
            return

        self._send("_lsp_resolve_code_action", fix)

    def handle_response(self, session, method: str, response):
        """ Only the last request matters as the user has moved on from others. """
        request = self._request
        if not request or not request.session is session: return
        if not request.message_id == response.id:         return

        if method == "codeAction/resolve":
            self._apply_edit(response.result or {})
            return

        self._send_fixes(
            [ self._to_fix(session, action) for action in response.result or [] ]
        )

    def _send(self, method: str, data: dict):
        session = self._request.session
        if not session.send(method, data): return

        self._request.message_id = session.client._message_id

    def _send_fixes(self, fixes: list[dict], message: str = ""):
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

        # Note: Commands are run by the server, which then asks us to make the
        #       edits. We can't reply to servers yet so those can't be offered.
        is_usable = action.get("edit") or self._is_resolvable(session, action)
        if is_usable and not action.get("command"): return action

        return { **action, "disabled": { "reason": "not supported yet" } }

    def _is_resolvable(self, session, action: dict) -> bool:
        provider = session.capabilities.get("codeActionProvider")
        if not isinstance(provider, dict): return False

        return bool( provider.get("resolveProvider") ) and "data" in action

    def _apply_edit(self, fix: dict):
        if not fix.get("edit") or fix.get("command"):
            self._show_failure("this kind of fix isn't supported yet")
            return

        documents = self._request.session.documents
        edits     = self._get_edits( fix["edit"] )
        if edits is None:
            self._show_failure("it creates, renames, or deletes files")
            return

        # Note: All must be known to be fine before changing any.
        targets = []
        documents.flush()
        for uri, text_edits in edits.items():
            file = documents.get_file(uri)
            if not file:
                self._show_failure(f"it also changes a file that isn't open: {uri}")
                return

            if self._is_outdated(file):
                self._show_failure("the file has changed since, try again")
                return

            targets.append( (file, text_edits) )

        try:
            for file, text_edits in targets:
                TextEdits(text_edits).apply(file.buffer)
        except TextEditsException as e:
            self._show_failure( str(e) )
            return

        # Note: Sent right away so that the server's findings catch up, and so
        #       that the edit isn't taken for typing, which pops up completion.
        documents.cancel_completion()
        documents.flush()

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
        session = self._request.session
        uri     = session.documents.get_uri(file)
        version = self._request.versions.get(uri)

        # Note: No version means that it was opened after, so it's as it is on disk.
        if version is None: return False
        return not version == session.client.doc_vers.get(uri)

    def _show_failure(self, reason: str):
        self._locations_ui.show_message(f"Couldn't apply fix, {reason}...")
