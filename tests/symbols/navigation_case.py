# Python imports
import re
import sys

from pathlib import Path

# Lib imports

# Application imports
from .case import SymbolsCase



class NavigationCase(SymbolsCase):
    """
        Lines are told apart by the mark in a comment at their end, such as '@a'.
        The results are their marks, with a '?' for those that aren't sure.
    """

    files: dict[str, str] = {}
    mark: re.Pattern      = re.compile(r"@(\w+)$")

    def setUp(self):
        super(NavigationCase, self).setUp()
        self.open_project( self.files, next( iter(self.files) ) )

    def find(self, kind: str, mark: str, name: str) -> list[str]:
        """ For the last time that the marked line has the name. """
        found = []
        root  = self.ask(kind, mark, name, lambda *result: found.append(result))
        self.assertEqual( root, str(self.folder) )
        self.app.wait_for(lambda: found, "the places")

        places, reason = found[0]
        self.assertEqual(reason, "")
        self.assertEqual( len(found), 1 )
        return [ self.get_mark(place) for place in places ]

    def ask(self, kind: str, mark: str, name: str, on_done: callable):
        path, line, text = self.find_line(mark)
        if not self.app.file.fpath == str(path): self.app.open(path)

        column = [ item.start() for item in re.finditer(rf"\b{name}\b", text.split("@")[0]) ][-1]
        return self.ask_at(kind, line, column + 1, on_done)

    def ask_at(self, kind: str, line: int, column: int, on_done: callable) -> str:
        """ Returns the project's folder, or None if the file can't be read. """
        plugin = self.app.get_plugin("symbols_completer")
        query  = sys.modules["symbols_completer.dto"].PlaceQuery(
            kind, self.app.file, line, column, on_done
        )

        return plugin.navigator.find_places(query)

    def find_line(self, mark: str) -> tuple:
        for path in self.files:
            for line, text in enumerate( self.get_lines(path) ):
                if text.endswith(f"@{mark}"): return self.folder / path, line, text

        raise AssertionError(f"No line is marked with '{mark}'")

    def get_lines(self, path) -> list[str]:
        """ As in the editor, if it's open. """
        for file in self.app.get_files():
            if file.fpath == str(self.folder / path):
                return file.buffer.get_text(*file.buffer.get_bounds(), True).split("\n")

        return (self.folder / path).read_text().split("\n")

    def get_mark(self, place) -> str:
        """ It's the file's name for the start of files. """
        text  = self.get_lines( Path(place.path).relative_to(self.folder) )[place.line]
        found = self.mark.search(text)
        name  = found[1] if found else f"{place.path.rsplit('/', 1)[-1]}:{place.line + 1}"

        return name if place.is_sure else f"{name}?"

    def assert_found(self, kind: str, mark: str, name: str, *marks: str):
        found = self.find(kind, mark, name)
        self.assertEqual( sorted(found), sorted(marks) )
        # Note: Those that aren't sure come last.
        self.assertEqual( found, sorted( found, key = lambda item: item.endswith("?") ) )

    def assert_definition(self, mark: str, name: str, *marks: str):
        self.assert_found("definition", mark, name, *marks)

    def assert_references(self, mark: str, name: str, *marks: str):
        self.assert_found("references", mark, name, *marks)

    def assert_implementations(self, mark: str, name: str, *marks: str):
        self.assert_found("implementations", mark, name, *marks)
