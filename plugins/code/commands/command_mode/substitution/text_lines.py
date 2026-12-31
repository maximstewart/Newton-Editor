# Python imports
import re

# Lib imports

# Application imports



# Note: The same ones as Gtk, as line numbers have to match.
LINE         = re.compile(r"([^\n\r\u2029]*)(\r\n|[\n\r\u2029]|\Z)")
BOM: str     = "\ufeff"



class TextLines:
    """
        The lines of a text, and what edits change them. Edits are as in 'FileChange'.
        A text that doesn't end with a line end is kept that way.
    """

    def __init__(self, text: str):
        super(TextLines, self).__init__()

        # Note: Isn't part of the first line.
        self._first: int      = 1 if text.startswith(BOM) else 0
        self._size: int       = len(text)
        self.texts: list[str] = []
        self._ends: list[str] = []
        self._starts: list    = []

        self._split(text)

        self.line_end: str    = self._ends[0] or "\n"
        self._is_ended: bool  = bool(self._ends[-1])


    def _split(self, text: str):
        for match in LINE.finditer(text, self._first):
            if self.texts and match.start() == len(text): break

            self.texts.append(match[1])
            self._ends.append(match[2])
            self._starts.append( match.start() )

    def __len__(self) -> int:
        return len(self.texts)

    def get_start(self, line: int) -> int:
        """ Where a line starts in the text. The one after the last is its end. """
        return self._starts[line] if line < len(self) else self._size

    def get_deletes(self, lines: list[int]) -> list[tuple]:
        """ What deletes these lines, which have to be in order. """
        runs = []
        for line in lines:
            if runs and runs[-1][1] == line:
                runs[-1][1] = line + 1
            else:
                runs.append([ line, line + 1 ])

        edits = []
        for first, end in runs:
            start = self.get_start(first)
            # Note: The line before becomes the last one, and has to end like it did.
            if end == len(self) and first and not self._is_ended:
                start -= len(self._ends[first - 1])

            edits.append( (start, self.get_start(end), "") )

        return edits

    def get_insert(self, line: int, texts: list[str]) -> list[tuple]:
        """ What puts lines before this one. """
        if not texts: return []

        start = self.get_start(line)
        text  = self.line_end.join(texts)

        if line == len(self) and not self._is_ended:
            return [ (start, start, self.line_end + text) ]

        return [ (start, start, text + self.line_end) ]

    def get_replace(self, first: int, last: int, texts: list[str]) -> list[tuple]:
        """ What puts lines in place of the ones from the first to the last. """
        if texts == self.texts[first:last + 1]: return []
        if not texts: return self.get_deletes( list(range(first, last + 1)) )

        end = self.get_start(last + 1) - len(self._ends[last])
        return [ (self.get_start(first), end, self.line_end.join(texts)) ]
