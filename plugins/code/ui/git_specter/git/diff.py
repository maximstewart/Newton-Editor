# Python imports
import os
import re
import tempfile

# Lib imports

# Application imports
from ..dto import Diff, DiffLine, LineKind



DIFF: list[str]      = [
    "diff", "--no-index", "--unified=0", "--inter-hunk-context=0", "--text",
    "--no-color", "--no-ext-diff", "--no-textconv", "--"
]
HUNK                 = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
# Note: Very long lines, as in minified files, freeze the view.
MAX_LINE_LENGTH: int = 1000



def compare(run_git: callable, left: str, right: str) -> Diff:
    """ By git, as Python's own way takes very long for big files. """
    with tempfile.TemporaryDirectory(prefix = "newton-git-specter-") as folder:
        for name, text in [("left", left), ("right", right)]:
            with open(os.path.join(folder, name), "w", encoding = "utf-8", newline = "") as file:
                file.write(text)

        output = run_git(folder, *DIFF, "left", "right") or b""

    return _DiffBuilder( _split(left), _split(right) ).build(output)

def _split(text: str) -> list[str]:
    lines = text.split("\n")
    # Note: What's after the last line end isn't a line.
    if not lines[-1]: lines.pop()

    return [ line[:MAX_LINE_LENGTH] for line in lines ]



class _DiffBuilder:
    """ Puts the lines of both texts next to each other. """

    def __init__(self, left: list[str], right: list[str]):
        super(_DiffBuilder, self).__init__()

        self._left: list[str]  = left
        self._right: list[str] = right
        # Note: How many lines are done.
        self._left_at: int     = 0
        self._right_at: int    = 0
        self._diff: Diff       = Diff()


    def build(self, output: bytes) -> Diff:
        for match in HUNK.finditer(output):
            left, removed, right, added = [
                1 if number is None else int(number) for number in match.groups()
            ]
            # Note: Without removed lines, it's the line that the added ones come after.
            self._add_same( left - (1 if removed else 0) )
            self._add_change(removed, added)

        self._add_same( len(self._left) )
        return self._diff

    def _add_same(self, end: int):
        for _ in range(self._left_at, end):
            self._add_left(LineKind.SAME)
            self._add_right(LineKind.SAME)

    def _add_change(self, removed: int, added: int):
        start = len(self._diff.left)

        for i in range( max(removed, added) ):
            left_span, right_span = None, None
            if i < removed and i < added:
                left_span, right_span = _get_spans(
                    self._left[self._left_at], self._right[self._right_at]
                )

            if i < removed: self._add_left(LineKind.CHANGED, left_span)
            else:           self._diff.left.append( DiffLine() )

            if i < added: self._add_right(LineKind.CHANGED, right_span)
            else:         self._diff.right.append( DiffLine() )

        self._diff.changes.append( (start, len(self._diff.left)) )

    def _add_left(self, kind: LineKind, span: tuple[int, int] = None):
        text           = self._left[self._left_at]
        self._left_at += 1
        self._diff.left.append( DiffLine(text, self._left_at, kind, span) )

    def _add_right(self, kind: LineKind, span: tuple[int, int] = None):
        text            = self._right[self._right_at]
        self._right_at += 1
        self._diff.right.append( DiffLine(text, self._right_at, kind, span) )



def _get_spans(left: str, right: str) -> tuple:
    """ Without what's the same at the start and end. None if the lines have little in common. """
    start = len( os.path.commonprefix([left, right]) )
    end   = len( os.path.commonprefix([ left[start:][::-1], right[start:][::-1] ]) )
    same  = left[:start] + left[len(left) - end:]
    if not same.strip(): return None, None

    return (start, len(left) - end), (start, len(right) - end)
