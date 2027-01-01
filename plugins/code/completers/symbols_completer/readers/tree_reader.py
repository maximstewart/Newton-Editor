# Python imports
import re

# Lib imports

# Application imports
from ..dto import FileSymbols, NameUse
from .reader import Reader, ReaderException



class TreeReader(Reader):
    """ For languages that the tree_sitter plugin knows. """

    language: str               = ""
    name_types: tuple[str, ...] = ("identifier",)

    def __init__(self):
        super(TreeReader, self).__init__()

        self._parser             = None
        self._file: FileSymbols  = None
        # Note: Empty if each character is one byte, as it then doesn't matter.
        self._lines: list[bytes] = []


    def read(self, path: str, text: str) -> FileSymbols:
        root       = self._parse( text.encode("UTF-8", "replace") )
        self._file = FileSymbols(path)
        self._read_tree(root)

        return self._file

    def find_names(self, text: str, name: str) -> list[NameUse]:
        code  = text.encode("UTF-8", "replace")
        word  = re.escape( name.encode("UTF-8", "replace") )
        found = list( re.finditer(rb"(?<![\w\x80-\xff])" + word + rb"(?![\w\x80-\xff])", code) )
        if not found: return []

        root  = self._parse(code)
        lines = text.split("\n")
        uses  = []
        for match in found:
            node = root.descendant_for_byte_range( match.start(), match.end() )
            if not node or not node.type in self.name_types: continue

            line, column = self._get_position(node)
            use          = NameUse(name, line, column, lines[line][:column])
            self._describe(use, node)
            uses.append(use)

        return uses

    def _describe(self, use: NameUse, node):
        """ Sets what the code around the name tells. """
        raise NotImplementedError

    def _parse(self, code: bytes):
        self._lines = [] if code.isascii() else code.split(b"\n")
        return self._get_parser().parse(code).root_node

    def _get_position(self, node) -> tuple[int, int]:
        """ With the column in characters, as tree_sitter counts bytes. """
        line, column = node.start_point
        if self._lines:
            column = len( self._lines[line][:column].decode("UTF-8", "replace") )

        return line, column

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
