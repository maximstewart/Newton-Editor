# Python imports
from pathlib import Path

# Lib imports

# Application imports
from ..harness.cases import NewtonCase
from ..harness.requirements import RIPGREP, TREE_SITTER



class SymbolsCase(NewtonCase):
    """ Lists what the project defines at a place that's marked with '^'. """

    plugins  = ["tree_sitter", "symbols_completer"]
    requires = [TREE_SITTER, RIPGREP]

    @property
    def cache(self):
        return self.app.get_plugin("symbols_completer").provider.response_cache

    @property
    def indexes(self):
        return self.app.get_plugin("symbols_completer").indexes

    def open_project(self, files: dict[str, str], name: str):
        """ Opens one of its files, and waits until all are read. """
        self.write_project({ path: text.replace("^", "") for path, text in files.items() })
        self.open_marked(self.folder / name, files[name])

    def open_marked(self, path: Path, text: str):
        self.app.open(path)
        self.wait_until_read()
        if "^" in text: self.set_marked(text)

    def wait_until_read(self):
        # Note: It starts with finding the files.
        self.app.wait(150)
        self.app.wait_for(
            lambda: not any( index.is_reading() for index in self.indexes.get_all() ),
            "the project to be read"
        )

    def set_marked(self, text: str):
        before = text.partition("^")[0]
        self.app.set_text( text.replace("^", "") )
        self.app.set_cursor( before.count("\n"), len( before.rpartition("\n")[2] ) )

    def get_entries(self) -> list[dict]:
        return self.cache.filter_with_context( self.app.view.get_completion().create_context() )

    def get_names(self) -> list[str]:
        return [ entry["text"] for entry in self.get_entries() ]

    def assert_names(self, *names: str):
        self.assertEqual( self.get_names(), list(names) )

    def assert_at(self, text: str, *names: str):
        """ In the open file, with the text instead of its own. """
        self.set_marked(text)
        self.assert_names(*names)
