# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Spot:
    """ Where the word at the cursor starts, and what there is of it up to the cursor. """
    buffer: any      = None
    line: int        = 0
    column: int      = 0
    prefix: str      = ""
    # Note: The one before the word. It's empty at the start of the file.
    char_before: str = ""

    def is_same_word(self, spot) -> bool:
        return bool(spot) and self.buffer == spot.buffer \
            and (self.line, self.column) == (spot.line, spot.column)
