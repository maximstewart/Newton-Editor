# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class GetLspSourceEvent(LspEvent):
    """
        Asks a language's server for code that isn't in a file, such as of a library.
        'on_done' gets the text, and an error or an empty text. Only Java's can.
    """
    lang_id: str      = ""
    uri: str          = ""
    on_done: callable = None
