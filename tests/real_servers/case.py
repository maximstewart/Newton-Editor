# Python imports
from pathlib import Path

# Lib imports

# Application imports
from ..lsp.partagaz_case import PartagazMixin
from ..lsp.case import LspCase
from .newton_lsp import NewtonLsp



class ServerCase(PartagazMixin, LspCase):
    """ Tests with the language servers that are in Newton-LSP. """

    @classmethod
    def create_server(cls) -> NewtonLsp:
        return NewtonLsp()

    def start_server(self, language: str, seconds: float = 60):
        """ For the test's folder, with what's in it by now. """
        self.server.copy(self.folder)
        page = self.set_up_page(language, self.folder)
        page.start_bttn.clicked()
        self.app.wait_for(
            lambda: self.get_state(language) in ("Ready", "Failed"), f"{language}'s server", seconds
        )
        self.assertEqual( self.get_state(language), "Ready", self.get_log() )

    def find(self, command: str, text: str, offset: int = 0):
        """ Runs a command, such as 'goto_definition', at the text. """
        buffer = self.app.buffer
        buffer.place_cursor( buffer.get_iter_at_offset( self.app.text.index(text) + offset ) )
        self.app.view.command.exec(command)

    def wait_for_cursor(self, path: Path, line: int):
        self.assert_soon( lambda: (self.app.file.fpath, self.app.cursor[0]), (str(path), line) )
