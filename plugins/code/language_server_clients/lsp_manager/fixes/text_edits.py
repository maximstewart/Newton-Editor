# Python imports
import re

# Lib imports

# Application imports



class TextEditsException(Exception):
    ...



class TextEdits:
    """
        Applies a server's edits to a buffer as one undo step.
        All edits refer to the text as it was before any of them.
    """

    def __init__(self, edits: list[dict]):
        super(TextEdits, self).__init__()

        self._edits: list[dict] = edits


    def apply(self, buffer):
        """ Raises TextEditsException if they can't be applied. """
        text   = buffer.get_text(*buffer.get_bounds(), True)
        ranges = self._to_ranges(text)

        # Note: Errors only get logged there, and it returns None then.
        if not buffer.buffer_action_as_user(self._replace, buffer, ranges):
            raise TextEditsException("Editing the text failed, undo takes back what was changed")

    def _replace(self, buffer, ranges: list[tuple[int, int, str]]) -> bool:
        # Note: From the bottom up so that offsets still to be used stay right.
        for start, end, new_text in reversed(ranges):
            if not start == end:
                buffer.delete(
                    buffer.get_iter_at_offset(start), buffer.get_iter_at_offset(end)
                )

            if new_text:
                buffer.insert(buffer.get_iter_at_offset(start), new_text, -1)

        return True

    def _to_ranges(self, text: str) -> list[tuple[int, int, str]]:
        lines  = self._get_lines(text)
        ranges = [
            (
                self._to_offset(lines, edit["range"]["start"]),
                self._to_offset(lines, edit["range"]["end"]),
                edit["newText"].replace("\r\n", "\n")
            ) for edit in self._edits
        ]

        # Note: Sorting is stable, so inserts at the same place keep their order.
        ranges.sort( key = lambda item: item[:2] )

        for (_, end, _), (start, _, _) in zip(ranges, ranges[1:]):
            if start < end: raise TextEditsException("Edits overlap...")

        return ranges

    def _get_lines(self, text: str) -> list[tuple[int, str]]:
        """ Each line's offset and text, split how the LSP does and not Gtk. """
        lines = []
        start = 0

        for match in re.finditer(r"\r\n|\n|\r", text):
            lines.append( (start, text[start:match.start()]) )
            start = match.end()

        lines.append( (start, text[start:]) )

        return lines

    def _to_offset(self, lines: list[tuple[int, str]], position: dict) -> int:
        if position["line"] >= len(lines):
            start, line = lines[-1]
            return start + len(line)

        start, line = lines[ position["line"] ]

        # Note: Servers count in UTF-16 units, where an emoji takes up two.
        units       = line.encode("UTF-16-LE")[ : position["character"] * 2 ]

        return start + len( units.decode("UTF-16-LE", errors = "ignore") )
