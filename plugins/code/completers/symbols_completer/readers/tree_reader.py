# Python imports

# Lib imports

# Application imports
from ..dto import FileSymbols
from .reader import Reader, ReaderException



class TreeReader(Reader):
    """ For languages that the tree_sitter plugin knows. """

    language: str = ""

    def __init__(self):
        super(TreeReader, self).__init__()

        self._parser             = None
        self._file: FileSymbols  = None


    def read(self, path: str, text: str) -> FileSymbols:
        tree       = self._get_parser().parse( text.encode("UTF-8", "replace") )
        self._file = FileSymbols(path)
        self._read_tree(tree.root_node)

        return self._file

    def _read_tree(self, root):
        raise NotImplementedError

    def _get_parser(self):
        if self._parser: return self._parser

        # Note: The plugin could be loaded after us, or not at all.
        try:
            from tree_sitter.tree_sitter import get_parser
        except ImportError as e:
            raise ReaderException("the tree_sitter plugin isn't loaded") from e

        self._parser = get_parser(self.language)
        if not self._parser: raise ReaderException(f"tree_sitter has no '{self.language}'")

        return self._parser

    def _get_text(self, node) -> str:
        return node.text.decode("UTF-8", "replace") if node else ""

    def _get_field(self, node, name: str) -> str:
        return self._get_text( node.child_by_field_name(name) )
