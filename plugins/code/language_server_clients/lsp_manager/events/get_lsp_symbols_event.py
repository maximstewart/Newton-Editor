# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class GetLspSymbolsEvent(LspEvent):
    """
        Asks a language's server for what a file defines. 'on_done' gets the
        symbols as the server sent them, and an error or an empty text.
    """
    lang_id: str      = ""
    path: str         = ""
    on_done: callable = None
