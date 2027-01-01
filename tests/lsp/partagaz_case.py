# Python imports

# Lib imports

# Application imports
from .case import LspCase
from .messages import to_uri



SOURCE: str = "import os\nprint(\"é\")\n"
LOOKING: str = "Looking for fixes..."



class PartagazMixin:
    """ What tests need for working with Partagaz. """

    @property
    def partagaz(self):
        return self.app.get_plugin("partagaz").panel

    def get_findings(self) -> list[str]:
        """ The message of each. """
        return [ row[2] for row in self.partagaz.store ]

    def get_fixes(self) -> list[tuple[str, bool]]:
        """ What's listed, and if it can be picked. """
        return [
            ( row.get_child().get_label(), row.get_sensitive() )
            for row in self.partagaz.fixes_list.list_box.get_children()
        ]

    def get_log(self) -> list[tuple[str, str, str]]:
        """ The source, level, and message of each entry. """
        return [ (row[3], row[1], row[4]) for row in self.partagaz.log_list.store ]

    def clear_log(self):
        # Note: Entries come in later than they're made.
        self.app.wait(50)
        self.partagaz.log_list.clear()

    def select_finding(self, message: str):
        self.partagaz.tree_view.set_cursor( self.get_findings().index(message) )

    def assert_logged(self, *entries: tuple[str, str, str]):
        """ That these are all since the log was cleared. """
        self.assert_soon( self.get_log, list(entries) )
        self.app.wait(50)
        self.assertEqual( self.get_log(), list(entries) )



class PartagazCase(PartagazMixin, LspCase):
    """ Each test starts with an open Python file that a server knows of. """

    plugins = ["lsp_manager", "python_lsp_client", "java_lsp_client", "partagaz"]
    capabilities: dict = {}

    @property
    def panel(self):
        return self.partagaz

    def setUp(self):
        super(PartagazCase, self).setUp()

        self.path  = self.write("main.py", SOURCE)
        self.other = self.write("other.py", "x = 1\ny = 2\n")
        self.server.capabilities = self.capabilities

        self.app.open(self.path)
        self.start_client("python", self.folder)
        self.addCleanup(self._close_panel)

        self.panel.stack.set_visible_child(self.panel.paned)
        self.clear_log()

    def _close_panel(self):
        if self.app.get_plugin("partagaz"): self.panel.close()

    def report(self, *diagnostics: dict, path = None, language: str = "python"):
        """ Also waits for it to arrive, if there is something new. """
        before = self.get_findings()
        self.server.report( language, to_uri(path or self.path), list(diagnostics) )
        self.app.wait(50)

        try:
            self.app.wait_for(lambda: not self.get_findings() == before, seconds = 0.3)
        except AssertionError:
            ...
