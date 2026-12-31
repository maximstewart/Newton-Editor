# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class FileChange:
    """
        What to replace in a file. It only fits if the file still has the text.
        Edits are tuples of: start, end, new text. They're in order, and refer to
        the text as it was before any of them.
    """
    path: str          = ""
    text: str          = ""
    edits: list[tuple] = field(default_factory = lambda: [])

    def get_new_text(self) -> str:
        parts = []
        end   = 0

        for start, next_end, new in self.edits:
            parts += [ self.text[end:start], new ]
            end    = next_end

        return "".join([ *parts, self.text[end:] ])

    def get_reverse(self) -> "FileChange":
        edits = []
        moved = 0

        for start, end, new in self.edits:
            new_start = start + moved
            edits.append( (new_start, new_start + len(new), self.text[start:end]) )
            moved    += len(new) - (end - start)

        return FileChange( self.path, self.get_new_text(), edits )
