# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class FindLspPlacesEvent(LspEvent):
    """
        Asks the server of a file's language where something is.

        kind:    'definition', 'references', or 'implementations'.
        line:    Where its name is, starting at 0. Same for the column.
        on_done: Gets a list of dicts with 'uri' and 'range' as the server sent them, and
                 an error or an empty text. Leave it out to only ask if it could.

        It's only the last one that gets an answer. In return, there is:
        response: The project's folder, or None if no server was asked.
        reason:   Why one that runs couldn't be.
        open:     Opens one that isn't in a file, such as the code of Java's libraries.
    """
    kind: str         = ""
    file: any         = None
    line: int         = 0
    column: int       = 0
    on_done: callable = None
    reason: str       = ""
    open: callable    = None
