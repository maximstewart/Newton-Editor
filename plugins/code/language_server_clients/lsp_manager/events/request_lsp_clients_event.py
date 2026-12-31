# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .lsp_event import LspEvent



@dataclass
class RequestLspClientsEvent(LspEvent):
    """ Has language clients that were loaded before the LSP manager register. """
    ...
