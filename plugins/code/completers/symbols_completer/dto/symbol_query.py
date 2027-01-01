# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class SymbolQuery:
    """
        Asks what a file defines, or its whole project.

        query:   What names have to start with, or have the letters of. Only for projects.
        on_done: Gets a list of dicts with 'label', 'kind', 'path', 'line', and 'column',
                 and why it failed or an empty text.
    """
    file: any         = None
    query: str        = ""
    is_project: bool  = False
    on_done: callable = None
