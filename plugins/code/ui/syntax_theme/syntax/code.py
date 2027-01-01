# Python imports
import re

# Lib imports

# Application imports
from ..dto import Edit
from .grammars import Grammar, Grammars



# Note: Code in code blocks of Markdown in code blocks, and so on.
MAX_DEPTH: int          = 3
# Note: It only adds to what Markdown's own grammar found, such as in headings.
INLINE: str             = "markdown_inline"
# Note: For parts of a styled one that look like normal text again.
NONE: str               = "none"
SAME_BYTES: re.Pattern  = re.compile(rb"(.)\1*", re.DOTALL)



class Code:
    """ A text, what tree_sitter made of it, and how it's to be styled. In bytes. """

    def __init__(self, grammar: Grammar, grammars: Grammars):
        super(Code, self).__init__()

        self._grammar: Grammar         = grammar
        self._grammars: Grammars       = grammars
        self._tree                     = None
        self._inner_trees: dict        = {}
        # Note: Styles are painted as single bytes. The first is for normal text.
        self._styles: list[str]        = [""]
        self._is_ascii: bool           = True

        self.text: bytes               = b""


    def set_text(self, text: str) -> tuple[Edit, list[tuple[int, int]]]:
        """ Returns what changed, and the parts that could look different now. """
        old, new       = self.text, text.encode("UTF-8", "replace")
        edit           = self._find_edit(old, new)
        old_tree       = self._tree

        if old_tree:
            old_tree.edit(
                edit.start, edit.old_end, edit.new_end,
                self._get_point(old, edit.start),
                self._get_point(old, edit.old_end),
                self._get_point(new, edit.new_end)
            )

        self.text         = new
        self._is_ascii    = new.isascii()
        self._inner_trees = {}
        self._tree        = self._grammar.parser.parse(new, old_tree) if old_tree \
                            else self._grammar.parser.parse(new)
        if not old_tree: return edit, [ (0, len(new)) ]

        parts = [ (edit.start, edit.new_end) ]
        for found in old_tree.changed_ranges(self._tree):
            parts.append( (found.start_byte, found.end_byte) )

        return edit, [ self._widen(*part) for part in parts ]

    def to_bytes(self, offset: int) -> int:
        """ From characters, as Gtk counts those. """
        if self._is_ascii: return min( offset, len(self.text) )
        return len( self.text.decode("UTF-8")[:offset].encode("UTF-8") )

    def to_offset(self, position: int) -> int:
        if self._is_ascii: return position
        return len( self.text[:position].decode("UTF-8") )

    def align(self, position: int) -> int:
        """ Goes back to where the character starts. """
        while 0 < position < len(self.text) and self.text[position] & 0xC0 == 0x80: position -= 1
        return max( 0, min( position, len(self.text) ) )

    def get_styles(self, start: int, end: int) -> list[tuple[int, int, str]]:
        """ Parts with their style, in characters. Leaves out those of normal text. """
        paint = bytearray(end - start)
        self._paint(paint, start, self._grammar, self._tree, 0)

        parts  = []
        offset = self.to_offset(start)
        for found in SAME_BYTES.finditer(paint):
            part       = self.text[start + found.start():start + found.end()]
            part_start = offset
            offset    += len(part) if self._is_ascii else len( part.decode("UTF-8", "replace") )

            style = self._styles[ paint[found.start()] ]
            if style: parts.append( (part_start, offset, style) )

        return parts

    def _paint(self, paint: bytearray, start: int, grammar: Grammar, tree, depth: int):
        end   = start + len(paint)
        found = []
        for index, captures in self._get_matches(grammar.styles, tree, start, end):
            for name, nodes in captures.items():
                style = self._get_style(name)
                found += [ (node.start_byte, -node.end_byte, index, style) for node in nodes ]

        # Note: What's inside of others comes after them, and later queries win.
        for node_start, node_end, _, style in sorted(found):
            self._fill( paint, node_start - start, -node_end - start, style )

        if not grammar.injections or depth == MAX_DEPTH: return

        for node, inner in self._find_injections(grammar, tree, start, end):
            if not inner.name == INLINE:
                self._fill(paint, node.start_byte - start, node.end_byte - start, 0)

            # Note: What isn't part of the inner code has to stay as it was.
            others = [
                ( max(child.start_byte - start, 0), max(child.end_byte - start, 0) )
                for child in node.named_children
            ]
            kept   = [ paint[child_start:child_end] for child_start, child_end in others ]

            self._paint( paint, start, inner, self._get_inner_tree(node, inner), depth + 1 )
            for (child_start, _), part in zip(others, kept):
                paint[child_start:child_start + len(part)] = part

    def _fill(self, paint: bytearray, start: int, end: int, style: int):
        start = max(start, 0)
        end   = min( end, len(paint) )
        if start < end: paint[start:end] = bytes([style]) * (end - start)

    def _get_style(self, name: str) -> int:
        if name == NONE: return 0
        if not name in self._styles: self._styles.append(name)

        return self._styles.index(name)

    def _get_matches(self, query, tree, start: int, end: int) -> list[tuple[int, dict]]:
        from tree_sitter.libs.tree_sitter import QueryCursor

        cursor = QueryCursor(query)
        cursor.set_byte_range(start, end)
        return cursor.matches(tree.root_node)

    def _find_injections(self, grammar: Grammar, tree, start: int, end: int) -> list[tuple]:
        """ The nodes that are in another language, with the grammar for it. """
        found = []
        for index, captures in self._get_matches(grammar.injections, tree, start, end):
            name = grammar.injections.pattern_settings(index).get("injection.language")
            if not name:
                nodes = captures.get("injection.language")
                name  = nodes[0].text.decode("UTF-8", "replace") if nodes else ""

            inner = self._grammars.find(name)
            if not inner: continue

            for node in captures.get("injection.content", []):
                if node.end_byte > start and node.start_byte < end: found.append( (node, inner) )

        return found

    def _get_inner_tree(self, node, grammar: Grammar):
        key = (node.start_byte, node.end_byte, grammar.name)
        if key in self._inner_trees: return self._inner_trees[key]

        parser                 = grammar.parser
        parser.included_ranges = self._get_inner_ranges(node)
        try:
            self._inner_trees[key] = parser.parse(self.text)
        finally:
            # Note: The parser is used for whole files too.
            parser.included_ranges = []

        return self._inner_trees[key]

    def _get_inner_ranges(self, node) -> list:
        """ Without its children, such as the '>' of quotes in Markdown. """
        from tree_sitter.libs.tree_sitter import Range

        ranges      = []
        start       = node.start_byte
        start_point = node.start_point
        for child in node.named_children:
            if start < child.start_byte:
                ranges.append( Range(start_point, child.start_point, start, child.start_byte) )

            start       = child.end_byte
            start_point = child.end_point

        if start < node.end_byte or not ranges:
            ranges.append( Range(start_point, node.end_point, start, node.end_byte) )

        return ranges

    def _widen(self, start: int, end: int) -> tuple[int, int]:
        """ To whole lines, and all of the code that's in another language. """
        start = self.text.rfind(b"\n", 0, start) + 1
        end   = self.text.find(b"\n", end)
        end   = end if end >= 0 else len(self.text)
        if not self._grammar.injections: return start, end

        nodes = [ node for node, _ in self._find_injections(self._grammar, self._tree, start, end) ]
        return (
            min([ start, *[ node.start_byte for node in nodes ] ]),
            max([ end, *[ node.end_byte for node in nodes ] ])
        )

    def _find_edit(self, old: bytes, new: bytes) -> Edit:
        """
            The smallest part that has all changes in it. It can start or end within a
            character, which is fine as whole lines are colored again.
        """
        size  = min( len(old), len(new) )
        start = self._count_same( size, lambda a, b: old[a:b] == new[a:b] )

        old_size, new_size = len(old), len(new)
        same = self._count_same(
            size - start,
            lambda a, b: old[old_size - b:old_size - a] == new[new_size - b:new_size - a]
        )

        return Edit(start, old_size - same, new_size - same)

    def _count_same(self, size: int, is_same: callable) -> int:
        """ Halves what's left each time, as comparing byte by byte would take long. """
        low, high = 0, size
        while low < high:
            middle = (low + high + 1) // 2
            if is_same(low, middle): low  = middle
            else:                    high = middle - 1

        return low

    def _get_point(self, text: bytes, position: int) -> tuple[int, int]:
        return text.count(b"\n", 0, position), position - text.rfind(b"\n", 0, position) - 1
