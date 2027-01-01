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
    plugins  = ["lsp_manager", "python_lsp_client", "partagaz"]
    requires = [PODMAN, NEWTON_LSP]

    def test_code(self):
        library = self.write("library.py", LIBRARY)
        path    = self.write("main.py", SOURCE)
        self.app.open(path)
        self.start_server("python")

        self.app.wait_for(
            lambda: any( "valu" in text for text in self.get_findings() ), "its findings", 30
        )

        self.find("lsp_definition", 'helper("a")', 2)
        self.wait_for_cursor(library, 1)

        self.find("lsp_references", "helper", 2)
        self.app.wait_for(self.manager.locations.get_visible, "the list", 20)
        places = [ row[0] for row in self.manager.locations.store ]
        self.assertEqual( places, ["main.py:5", "main.py:6"] )
        self.manager.locations.hide()
