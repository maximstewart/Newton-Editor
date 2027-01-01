# Python imports

# Lib imports

# Application imports
from ..harness.requirements import NEWTON_LSP, PODMAN
from .case import ServerCase



LIBRARY: str = """
def helper(name):
    return name
"""
SOURCE: str  = """
import os
from library import helper

value = helper("a")
other = helper("b")
print(valu)
"""



class Python(ServerCase):
    plugins  = ["lsp_manager", "python_lsp_client", "partagaz", "tree_sitter", "symbols_completer"]
    requires = [PODMAN, NEWTON_LSP]

    def test_code(self):
        library = self.write("library.py", LIBRARY)
        path    = self.write("main.py", SOURCE)
        self.app.open(path)
        self.start_server("python")

        self.app.wait_for(
            lambda: any( "valu" in text for text in self.get_findings() ), "its findings", 30
        )

        self.find("goto_definition", 'helper("a")', 2)
        self.wait_for_cursor(library, 1)

        locations = self.app.get_plugin("symbols_completer").requests.opener.dialog
        self.find("find_references", "helper", 2)
        self.app.wait_for(locations.get_visible, "the list", 20)
        places = [ row[0] for row in locations.store ]
        self.assertEqual( places, ["main.py:5", "main.py:6"] )
        locations.hide()
