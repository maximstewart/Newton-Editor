# Python imports
from pathlib import Path

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.language_server import LanguageServer



class LspCase(NewtonCase):
    """ Tests with a language server of our own, for any language. """

    plugins = ["lsp_manager", "python_lsp_client"]
    server: LanguageServer = None

    @classmethod
    def setUpClass(cls):
        super(LspCase, cls).setUpClass()
        cls.server = cls.create_server()

    @classmethod
    def create_server(cls):
        return LanguageServer()

    @classmethod
    def tearDownClass(cls):
        super(LspCase, cls).tearDownClass()
        cls.app.wait(200)
        cls.server.stop()

    def setUp(self):
        super(LspCase, self).setUp()

        self.server.reset()
        self.addCleanup(self._stop_clients)

    @property
    def manager(self):
        return self.app.get_plugin("lsp_manager").lsp_manager

    @property
    def tabs(self):
        return self.manager.dialog.tabs

    def get_state(self, language: str) -> str:
        """ As shown on the language's tab. """
        tabs = self.tabs
        return tabs.get_tab_label( tabs.get_page(language) ).status_label.get_text()

    def wait_for_state(self, language: str, state: str):
        self.app.wait_for(
            lambda: self.get_state(language) == state, f"{language} to be {state}"
        )
        self.app.step()

    def set_up_page(self, language: str, path: Path):
        page = self.tabs.get_page(language)
        page.path_entry.set_text( str(path) )
        page.address_entry.set_text("127.0.0.1")
        page.port_bttn.set_value(self.server.port)

        return page

    def start_client(self, language: str, path: Path):
        page = self.set_up_page(language, path)
        page.start_bttn.clicked()
        self.wait_for_state(language, "Ready")
        self.app.wait(100)

        return page

    def _stop_clients(self):
        if not self.app.get_plugin("lsp_manager"): return

        self.server.muted.clear()
        for page in self.tabs.get_children():
            if page.stop_bttn.get_visible(): page.stop_bttn.clicked()

        self.app.wait_for(
            lambda: not any( page.stop_bttn.get_visible() for page in self.tabs.get_children() ),
            "the clients to stop"
        )
