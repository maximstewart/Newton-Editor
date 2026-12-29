# Python imports

# Lib imports

# Application imports
from libs.controllers.controller_base import ControllerBase
from libs.event_factory import Event_Factory, Code_Event_Types

from .events import RegisterLspClientEvent, UnregisterLspClientEvent
from .lsp.config import get_file_uri
from .lsp.dto.code.lsp.lsp_message_structs import \
    LSPResponseRequest, LSPResponseNotification
from .response_handlers import ResponseRegistry
from .session import Session, SessionManager
from .ui import Dialog



class LSPManager(ControllerBase):
    """
        Routes between the parts:
            editor events    -> session documents -> server
            server responses -> language handler  -> response cache
    """

    def __init__(self, provider):
        super(LSPManager, self).__init__()

        self.response_cache               = provider.response_cache
        self.registry: ResponseRegistry   = ResponseRegistry(self.emit, self.emit_to, provider)
        self.sessions: SessionManager     = SessionManager(self._on_response, self._on_closed)
        self.dialog: Dialog               = Dialog()

        self._active_buffer               = None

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

        session = self.sessions.create(
            lang_id,
            form.get_workspace_path(),
            init_opts,
            form.get_address(),
            form.get_port()
        )
        if not session: return

        form.set_client_active(lang_id, True)

    def _on_close_client(self, form, lang_id: str):
        self.sessions.close(lang_id)

    def _on_closed(self, session: Session):
        self.response_cache.clear()
        self.dialog.form.set_client_active(session.lang_id, False)

    def _on_response(self, session: Session, response):
        handler = self.registry.get_handler(session.lang_id)

        if isinstance(response, LSPResponseNotification):
            handler.handle(response.method, response.params, session.client)
            return

        # Note: Requests made by the server are not supported by the client.
        if not isinstance(response, LSPResponseRequest): return

        method = session.client.get_event_by_id(response.id)
        if method == "textDocument/completion" and not self._is_completion_wanted(session):
            return

        handler.handle(method, response.result, session.client)

        if method == "initialize":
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

    def request(self, method: str, file, line: int, column: int):
        session = self.sessions.get(file.ftype)
        if not session or not session.is_ready():
            logger.debug(f"No ready LSP client for '{file.ftype}', skipping '{method}'...")
            return

        session.documents.request(method, file, line, column)

    def tear_down(self):
        self.sessions.close_all()
        self.dialog.unmap_parent()
        self.dialog.destroy()
