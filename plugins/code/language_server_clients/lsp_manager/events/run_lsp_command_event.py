# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class RunLspCommandEvent(LspEvent):
    """
        Has a language's server run one of its commands. 'on_done' gets the
        result, and an error or an empty text.
    """
    lang_id: str      = ""
    command: str      = ""
    arguments: list   = field( default_factory = list )
    on_done: callable = None
