# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class PlaceQuery:
    """
        Asks where the project has something.

        kind:    'definition', 'references', or 'implementations'.
        line:    Where its name is, starting at 0. Same for the column.
        on_done: Gets what was found, and why it failed or an empty text.
    """
    kind: str         = ""
    file: any         = None
    line: int         = 0
    column: int       = 0
    on_done: callable = None
