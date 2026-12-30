# Python imports

# Lib imports

# Application imports
from libs.controllers.controller_base import ControllerBase
from libs.event_factory import Event_Factory, Code_Event_Types

from .diagnostics import Diagnostics
from .dto import ClientConfig, PositionQuery
from .events import RegisterLspClientEvent, UnregisterLspClientEvent
from .fixes import Fixes
from .lsp.config import get_file_uri
from .lsp.dto.code.lsp.lsp_message_structs import \
    LSPResponseRequest, LSPResponseNotification, LSPIDResponseNotification
from .response_handlers import ResponseRegistry
from .server_requests import ServerRequests
from .session import Session, SessionManager
from .ui import Dialog, LocationsDialog



FIX_METHODS: list[str] = [
    "textDocument/codeAction", "codeAction/resolve", "workspace/executeCommand"
]

# Note: What the user asked for and waits on. The last is part of going to a definition.
NAVIGATION_METHODS: list[str] = [
    "textDocument/definition", "textDocument/references",
    "textDocument/implementation", "java/classFileContents"
]



class LSPManager(ControllerBase):
    """
        Routes between the parts:
            editor events    -> session documents -> server
            server responses -> language handler  -> response cache
    """

    def __init__(self, provider):
        super(LSPManager, self).__init__()

        self.response_cache             = provider.response_cache
        self.dialog: Dialog             = Dialog()
        self.locations: LocationsDialog = LocationsDialog()
        self.sessions: SessionManager   = SessionManager()
        self.diagnostics: Diagnostics   = Diagnostics()
        self.fixes: Fixes               = Fixes(self.locations)
        self.requests: ServerRequests   = ServerRequests(self.fixes)
        self.registry: ResponseRegistry = ResponseRegistry(
            provider, self.locations, self.diagnostics
        )

        self._active_buffer             = None

        self._setup_signals()


    def _setup_signals(self):
        self.sessions.set_callbacks(self._on_response, self._on_closed, self._on_error)
        self.registry.set_event_hub(self.emit, self.emit_to)
        self.diagnostics.set_event_hub(self.emit)
        self.fixes.set_event_hub(self.emit)

        self.dialog.form.connect("create-client", self._on_create_client)
        self.dialog.form.connect("close-client", self._on_close_client)

    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, RegisterLspClientEvent):
            self.registry.register_handler(event.lang_id, event.handler)
            self.dialog.form.add_client_listing(event.lang_id, event.lang_config)
        elif isinstance(event, UnregisterLspClientEvent):
            self.sessions.close(event.lang_id)
            self.registry.unregister_handler(event.lang_id)
            self.dialog.form.remove_client_listing(event.lang_id)
        elif isinstance(event, Code_Event_Types.ShuttingDownEvent):
            self.sessions.close_all_and_wait()
        elif isinstance(event, Code_Event_Types.FocusedViewEvent):
            self._set_active_buffer( event.view.get_buffer() )
        elif isinstance(event, Code_Event_Types.SetActiveFileEvent):
            self._set_active_buffer(event.buffer)
        elif isinstance(event, Code_Event_Types.LoadedNewFileEvent):
            self._sync(event.file, "open")
        elif isinstance(event, Code_Event_Types.SavedFileEvent):
            self._sync(event.file, "save")
        elif isinstance(event, Code_Event_Types.RemovedFileEvent):
            self._sync(event.file, "close")
        elif isinstance(event, Code_Event_Types.FilePathSetEvent):
            self._sync(event.file, "rename")
        elif isinstance(
            event,
            (
                Code_Event_Types.TextChangedEvent,
                Code_Event_Types.TextInsertedEvent,
                Code_Event_Types.DeleteRangeEvent
            )
        ):
            self._sync(event.file, "change")
        else:
            self._handle_findings_event(event)

    def _handle_findings_event(self, event: Code_Event_Types.CodeEvent):
        # Note: Partagaz registers these, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestDiagnosticsEvent"): return

        if isinstance(event, Code_Event_Types.RequestDiagnosticsEvent):
            self.diagnostics.resend()
        elif isinstance(event, Code_Event_Types.RequestFixesEvent):
            session = self.sessions.get(event.source)
            if session: self.fixes.request(session, event)
        elif isinstance(event, Code_Event_Types.ApplyFixEvent):
            session = self.sessions.get(event.source)
            if session: self.fixes.apply(session, event.fix)

    def _sync(self, file, action: str):
        session = self.sessions.get(file.ftype)
        if not session or not session.is_ready(): return

        getattr(session.documents, action)(file)

    def _set_active_buffer(self, buffer):
        if buffer == self._active_buffer: return
        self._active_buffer = buffer

        self.response_cache.clear()
        for session in self.sessions.get_all():
            session.documents.completion_uri = ""

    def _get_active_uri(self) -> str:
        event = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", event)
        if not event.response: return ""

        event = Event_Factory.create_event(
            "get_file",
            buffer = event.response.get_buffer()
        )
        self.emit_to("files", event)
        if not event.response: return ""

        return get_file_uri(event.response.fpath)

    def _on_create_client(self, form, lang_id: str):
        try:
            init_opts = form.get_init_opts()
        except ValueError as e:
            logger.error(f"Invalid JSON for '{lang_id}': {e}")
            return

        config = ClientConfig(
            lang_id        = lang_id,
            workspace_path = form.get_workspace_path(),
            init_opts      = init_opts,
            address        = form.get_address(),
            port           = form.get_port()
        )
        if not self.sessions.create(config): return

        form.set_client_active(lang_id, True)

    def _on_close_client(self, form, lang_id: str):
        self.sessions.close(lang_id)

    def _on_closed(self, session: Session):
        self.diagnostics.clear(session.lang_id)
        self.response_cache.clear()
        self.dialog.form.set_client_active(session.lang_id, False)

        if not session.failure: return
        self.locations.show_notice(
            f"The '{session.lang_id}' language server stopped: {session.failure}"
        )

    def _on_error(self, session: Session, method: str, message_id: int, reason: str):
        if method in FIX_METHODS:
            self.fixes.handle_error(session, method, message_id, reason)
        elif method in NAVIGATION_METHODS:
            self.locations.show_message(
                f"The '{session.lang_id}' language server failed: {reason}"
            )

    def _on_response(self, session: Session, response):
        handler = self.registry.get_handler(session.lang_id)

        if isinstance(response, LSPResponseNotification):
            handler.handle(response.method, response.params, session.client)
            return

        if isinstance(response, LSPIDResponseNotification):
            self.requests.handle(session, response)
            return

        if not isinstance(response, LSPResponseRequest): return

        method = session.client.get_event_by_id(response.id)
        if method == "textDocument/completion" and not self._is_completion_wanted(session):
            return

        if method in FIX_METHODS:
            self.fixes.handle_response(session, method, response)
            return

        handler.handle(method, response.result, session.client)

        if method == "initialize":
            # Note: A restarted server reports anew.
            self.diagnostics.clear(session.lang_id)
            session.capabilities = (response.result or {}).get("capabilities") or {}
            session.set_ready()
            self._open_loaded_files(session)

    def _is_completion_wanted(self, session: Session) -> bool:
        uri = session.documents.completion_uri
        return bool(uri) and uri == self._get_active_uri()

    def _open_loaded_files(self, session: Session):
        event = Event_Factory.create_event("get_files")
        self.emit_to("files", event)

        for file in event.response or []:
            session.documents.open(file)

    def request(self, query: PositionQuery):
        lang_id = query.file.ftype
        session = self.sessions.get(lang_id)
        if not session or not session.is_ready():
            logger.debug(f"No ready LSP client for '{lang_id}', skipping '{query.method}'...")
            return

        if query.feature and not session.supports(query.feature):
            self.locations.show_message(
                f"The '{lang_id}' language server doesn't support finding {query.feature.name}..."
            )
            return

        session.documents.request(query)

    def map_parent(self, parent):
        self.dialog.map_parent(parent)
        self.locations.map_parent(parent)

    def tear_down(self):
        self.sessions.close_all()
        self.diagnostics.clear_all()

        for dialog in [self.dialog, self.locations]:
            dialog.unmap_parent()
            dialog.destroy()
