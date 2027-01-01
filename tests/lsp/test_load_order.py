# Python imports

# Lib imports

# Application imports
from ..harness.language_server import CLOSED
from .case import LspCase



MANAGER: str            = "lsp_manager"
CLIENTS: dict[str, str] = {
    "python_lsp_client": "python", "java_lsp_client": "java", "godot_lsp_client": "gdscript"
}



class LoadOrder(LspCase):
    """ The manager and its clients can be loaded in any order, and unloaded at any time. """

    plugins = []

    def setUp(self):
        super(LoadOrder, self).setUp()

        self.count: int = len( self.app.get_views() )
        self.addCleanup(self._unload_all)

    def _unload_all(self):
        for name in [ MANAGER, *CLIENTS ]: self.app.unload_plugin(name)

    def toggle(self, *names: str):
        """ At once, unlike when loading them one by one. """
        for name in names: self.app.toggle_plugin(name)
        self.app.wait(300)

    def assert_tabs(self, languages: list[str]):
        self.assertCountEqual(self.tabs._pages, languages)
        self.assertEqual( self.tabs.get_n_pages(), len(languages) )
        self.assertEqual( len(self.app.get_views()) - self.count, len(languages) )


    def test_clients_first(self):
        for name in CLIENTS: self.app.load_plugin(name)
        self.app.load_plugin(MANAGER)
        self.assert_tabs( list( CLIENTS.values() ) )

    def test_each_order_of_loading(self):
        for name in [ MANAGER, *CLIENTS ]: self.app.load_plugin(name)

        for client, language in CLIENTS.items():
            for order in [ (MANAGER, client), (client, MANAGER) ]:
                with self.subTest(order = order):
                    self.app.unload_plugin(MANAGER)
                    self.app.unload_plugin(client)
                    for name in order: self.app.load_plugin(name)
                    self.assert_tabs( list( CLIENTS.values() ) )

            self.app.unload_plugin(client)
            self.assert_tabs([ name for name in CLIENTS.values() if not name == language ])
            self.app.load_plugin(client)

    def test_off_and_on_at_once(self):
        for name in [ MANAGER, *CLIENTS ]: self.app.load_plugin(name)

        for client in CLIENTS:
            self.toggle(MANAGER, client, MANAGER, client)
            self.assert_tabs( list( CLIENTS.values() ) )

    def test_manager_alone(self):
        self.app.load_plugin(MANAGER)
        self.assert_tabs([])

    def test_reloading_while_running(self):
        for name in ["python_lsp_client", MANAGER]: self.app.load_plugin(name)
        self.start_client("python", self.folder)

        self.app.unload_plugin(MANAGER)
        self.app.wait_for(
            lambda: self.server.get_methods("python")[-3:] == ["shutdown", "exit", CLOSED],
            "it to close"
        )

        self.app.load_plugin(MANAGER)
        page = self.tabs.get_page("python")
        self.assertEqual( page.path_entry.get_text(), str(self.folder) )
        self.assertEqual(page.port_bttn.get_value_as_int(), self.server.port)

        self.start_client("python", self.folder)
        self.toggle(MANAGER, MANAGER)
        self.start_client("python", self.folder)

    def test_python_files_keep_their_type(self):
        """ Files that name python3 in their first line get that as their type. """
        self.app.open( self.write("tool.py", "#!/usr/bin/env python3\nx = 1\n") )
        self.assertEqual(self.app.file.ftype, "python3")

        self.app.load_plugin("python_lsp_client")
        self.app.wait(100)
        self.assertEqual(self.app.file.ftype, "python")

        self.app.open( self.write("later.py", "#!/usr/bin/env python3\nx = 1\n") )
        self.app.wait(100)
        self.assertEqual(self.app.file.ftype, "python")
