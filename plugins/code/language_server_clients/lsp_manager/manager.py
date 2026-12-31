# Python imports
import logging

# Lib imports

# Application imports
from libs.controllers.controller_base import ControllerBase
from libs.event_factory import Event_Factory, Code_Event_Types

from .diagnostics import Diagnostics
from .dto import ClientConfig, PositionQuery
from .events import (
    GetLspClientEvent, GetLspSourceEvent, GetLspSymbolsEvent, RegisterLspClientEvent,
    RunLspCommandEvent, UnregisterLspClientEvent
)
from .fixes import Fixes
from .log import Log
from .lsp.config import get_file_uri
from .lsp.dto.code.lsp.lsp_message_structs import \
    LSPResponseRequest, LSPResponseNotification, LSPIDResponseNotification
from .response_handlers import ResponseRegistry
from .server_commands import ServerCommands
from .server_requests import ServerRequests
from .session import Session, SessionManager
from .symbols import Symbols
from .ui import Dialog, LocationsDialog



FIX_METHODS: list[str] = [
    "textDocument/codeAction", "codeAction/resolve", "workspace/executeCommand"
]

# Note: What a server logs itself. Its other types are meant for debugging it.
LOG_METHODS: list[str]     = ["window/logMessage", "window/showMessage"]
LOG_LEVELS: dict[int, int] = {
    1: logging.ERROR,
    2: logging.WARNING,
    3: logging.INFO
}



class LSPManager(ControllerBase):
    """
        Routes between the parts:
            editor events    -> session documents -> server
            server responses -> language handler  -> response cache
    """

    def __init__(self, provider):
        super(LSPManager, self).__init__()

        self.response_cache             = provider.response_cache
        self.log: Log                   = Log()
        self.dialog: Dialog             = Dialog()
        self.locations: LocationsDialog = LocationsDialog()
        self.sessions: SessionManager   = SessionManager()
        self.diagnostics: Diagnostics   = Diagnostics()
        self.fixes: Fixes               = Fixes(self.log)
        self.symbols: Symbols           = Symbols(self.log)
        self.commands: ServerCommands   = ServerCommands()
        self.requests: ServerRequests   = ServerRequests(self.fixes)
        self.registry: ResponseRegistry = ResponseRegistry(
            provider, self.locations, self.diagnostics
        )

        self._active_buffer             = None

        self._setup_signals()


    def _setup_signals(self):
        self.sessions.set_callbacks(self._on_response, self._on_closed, self._on_error)
        self.log.set_event_hub(self.emit)
        self.registry.set_log(self.log)
        self.registry.set_event_hub(self.emit, self.emit_to)
        self.diagnostics.set_event_hub(self.emit)
        self.fixes.set_event_hub(self.emit)
        self.commands.set_callback(self.registry.get_handler)
        self.symbols.set_event_hub(self.emit)
        self.symbols.set_callbacks(self._get_active, self._goto)

        self.dialog.form.connect("create-client", self._on_create_client)
        self.dialog.form.connect("close-client", self._on_close_client)

    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, RegisterLspClientEvent):
            self.registry.register_handler(event.lang_id, event.handler)
            self.sessions.register_client(event.lang_id, event.client)
            self.dialog.form.add_client_listing(event.lang_id, event.lang_config)
        elif isinstance(event, UnregisterLspClientEvent):
            self.sessions.close(event.lang_id)
            self.registry.unregister_handler(event.lang_id)
            self.sessions.unregister_client(event.lang_id)
            self.dialog.form.remove_client_listing(event.lang_id)
        elif isinstance(event, GetLspClientEvent):
            session        = self.sessions.get(event.lang_id)
            event.response = session.config if session and session.is_ready() else None
        elif isinstance(event, GetLspSourceEvent):
            self.commands.get_source( self.sessions.get(event.lang_id), event )
        elif isinstance(event, GetLspSymbolsEvent):
            self.commands.get_symbols( self.sessions.get(event.lang_id), event )
        elif isinstance(event, RunLspCommandEvent):
            self.commands.run( self.sessions.get(event.lang_id), event )
        elif isinstance(event, Code_Event_Types.ShuttingDownEvent):
            self.sessions.close_all_and_wait()
        elif isinstance(event, Code_Event_Types.FocusedViewEvent):
            self._set_active_buffer( event.view.get_buffer() )
            self._check_files()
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
        elif isinstance(event, Code_Event_Types.FileTypeChangedEvent):
            self._reopen(event.file)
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

    def _reopen(self, file):
        """ Another type can mean that another server takes care of the file. """
        for session in self.sessions.get_all():
            session.documents.close(file)

        self._sync(file, "open")

    def _check_files(self):
        """ The user comes back to the editor, and could have changed files elsewhere. """
        for session in self.sessions.get_all():
            session.file_watch.check()

    def _set_active_buffer(self, buffer):
        if buffer == self._active_buffer: return
        self._active_buffer = buffer

        self.response_cache.clear()
        for session in self.sessions.get_all():
            session.documents.completion_uri = ""

    def _get_active_file(self):
        event = Event_Factory.create_event("get_active_view")
        self.emit_to("source_views", event)
        if not event.response: return

        event = Event_Factory.create_event(
            "get_file",
            buffer = event.response.get_buffer()
        )
        self.emit_to("files", event)

        return event.response

    def _get_active_uri(self) -> str:
        file = self._get_active_file()
        return get_file_uri(file.fpath) if file else ""

    def _get_active(self) -> tuple:
        file = self._get_active_file()
        return file, self.sessions.get(file.ftype) if file else None

    def _goto(self, session: Session, location: dict):
        # Note: Goes through the handler as languages can have special uris (Java).
        handler = self.registry.get_handler(session.lang_id)
        handler._handle_definition([ location ], session.client)

    def _on_create_client(self, form, lang_id: str):
        try:
            init_opts = form.get_init_opts()
        except ValueError as e:
            self.log.error(lang_id, f"The config isn't valid JSON: {e}")
            return

        config = ClientConfig(
            lang_id        = lang_id,
            workspace_path = form.get_workspace_path(),
            init_opts      = init_opts,
            address        = form.get_address(),
            port           = form.get_port()
        )
        if not self.sessions.create(config): return

        self.log.info(lang_id, f"Client is connecting to {config.address}:{config.port}")
        form.set_client_active(lang_id, True)

    def _on_close_client(self, form, lang_id: str):
        self.sessions.close(lang_id)

    def _on_closed(self, session: Session):
        self.diagnostics.clear(session.lang_id)
        self.symbols.handle_closed(session)
        self.commands.handle_closed(session)
        self.response_cache.clear()
        self.dialog.form.set_client_active(session.lang_id, False)

        if session.failure:
            self.log.error(session.lang_id, f"Language server stopped: {session.failure}")
            return

        self.log.info(session.lang_id, "Client is closed")

    def _on_error(self, session: Session, method: str, message_id: int, reason: str):
        if self.commands.handles(session, message_id):
            self.commands.handle_error(session, message_id, reason)
            return

        if method in FIX_METHODS:
            self.fixes.handle_error(session, method, message_id, reason)
            return

        if self.symbols.handles(method):
            self.symbols.handle_error(session, method, message_id, reason)
            return

        self.log.error(session.lang_id, f"'{method}' failed: {reason}")

    def _on_server_log(self, session: Session, params: dict):
        level = LOG_LEVELS.get( params.get("type") )
        if not level: return

        self.log.add( session.lang_id, level, params.get("message") or "" )

    def _on_response(self, session: Session, response):
        handler = self.registry.get_handler(session.lang_id)

        if isinstance(response, LSPResponseNotification):
            if response.method in LOG_METHODS:
                self._on_server_log(session, response.params)
                return

            handler.handle(response.method, response.params, session.client)
            return

        if isinstance(response, LSPIDResponseNotification):
            self.requests.handle(session, response)
            return

        if not isinstance(response, LSPResponseRequest): return

        if self.commands.handles(session, response.id):
            self.commands.handle_response(session, response)
            return

        method = session.client.get_event_by_id(response.id)
        if method == "textDocument/completion" and not self._is_completion_wanted(session):
            return

        if method in FIX_METHODS:
            self.fixes.handle_response(session, method, response)
            return

        if self.symbols.handles(method):
            self.symbols.handle_response(session, response)
            return

        handler.handle(method, response.result, session.client)

        if method == "initialize":
            session.capabilities = (response.result or {}).get("capabilities") or {}
            session.set_ready()
            self.log.info(session.lang_id, "Client is ready")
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
            self.log.warning(
                lang_id, f"The server doesn't support finding {query.feature.name}"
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
