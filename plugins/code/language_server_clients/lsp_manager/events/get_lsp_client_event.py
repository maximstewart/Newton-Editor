# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class GetLspClientEvent(LspEvent):
    """ The response is the client's 'ClientConfig', or None if it isn't ready. """
    lang_id: str = ""
