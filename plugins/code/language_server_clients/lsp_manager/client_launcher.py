# Python imports

# Lib imports

# Application imports
from .dto import ClientCallbacks, ClientConfig
from .log import Log
from .project_history import ProjectHistory
from .session import Session, SessionManager, SessionState
from .ui import ClientTabs



STATUSES: dict[SessionState, str] = {
    SessionState.CONNECTING:   "Connecting",
    SessionState.INITIALIZING: "Starting",
    SessionState.READY:        "Ready",
    SessionState.CLOSING:      "Stopping",
    SessionState.CLOSED:       "Stopped"
}



class ClientLauncher:
    """ Starts and stops clients from their tabs, and shows there how they're doing. """

    def __init__(self, sessions: SessionManager, tabs: ClientTabs, log: Log):
        super(ClientLauncher, self).__init__()

        self.sessions: SessionManager = sessions
        self.tabs: ClientTabs         = tabs
        self.log: Log                 = log
        self.history: ProjectHistory  = ProjectHistory()

        self._setup_signals()


    def _setup_signals(self):
        self.sessions.set_state_callback(self._show_status)
        self.tabs.set_callbacks( ClientCallbacks(
            on_start  = self._start,
            on_stop   = self.sessions.close,
            on_add    = self._add,
            on_forget = self._forget
        ) )

    def register(self, lang_id: str, lang_config: str):
        self.tabs.add_client(lang_id, lang_config)
        self.tabs.get_page(lang_id).set_projects( self.history.get(lang_id) )

        # Note: One from before its plugin was reloaded can still be stopping.
        session = self.sessions.get(lang_id)
        if session: self._show_status(session)

    def unregister(self, lang_id: str):
        self.tabs.remove_client(lang_id)

    def _start(self, lang_id: str):
        page = self.tabs.get_page(lang_id)

        try:
            init_opts = page.get_init_opts()
        except ValueError as e:
            message = f"The config isn't valid JSON: {e}"

            page.show_message(message)
            self.log.error(lang_id, message)
            return

        project = page.get_project()
        config  = ClientConfig(
            lang_id        = lang_id,
            workspace_path = project.path,
            init_opts      = init_opts,
            address        = project.address,
            port           = project.port
        )
        session = self.sessions.create(config)
        if not session: return

        self.log.info(lang_id, f"Client is connecting to {config.address}:{config.port}")
        self.history.add(lang_id, project)
        page.set_projects( self.history.get(lang_id) )
        self._show_status(session)

    def _add(self, lang_id: str, path: str):
        """ Lists it without starting its client. One that's listed keeps its settings. """
        page = self.tabs.get_page(lang_id)
        page.show_project(path)
        if self.history.has(lang_id, path): return

        self.history.add( lang_id, page.get_project() )
        page.set_projects( self.history.get(lang_id) )

    def _forget(self, lang_id: str, path: str):
        self.history.remove(lang_id, path)
        self.tabs.get_page(lang_id).set_projects( self.history.get(lang_id) )

    def _show_status(self, session: Session):
        is_active = not session.state == SessionState.CLOSED
        status    = "Failed" if session.failure and not is_active else STATUSES[session.state]
        detail    = session.failure if status == "Failed" else session.config.workspace_path

        self.tabs.set_status(session.lang_id, status, detail, is_active)
