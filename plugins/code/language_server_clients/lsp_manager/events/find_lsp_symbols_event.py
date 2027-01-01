# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class FindLspSymbolsEvent(LspEvent):
    """
        Asks the server of a file's language what the file defines, or its project.

        query:   What to look for. Only for projects.
        on_done: Gets a list of dicts with 'label', 'kind', 'uri', 'path', 'line', and
                 'column', and an error or an empty text. The path is None for those that
                 aren't in a file.

        See 'FindLspPlacesEvent' for the rest.
    """
    file: any         = None
    query: str        = ""
    is_project: bool  = False
    on_done: callable = None
    reason: str       = ""
    open: callable    = None
