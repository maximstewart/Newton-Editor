# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from ..lsp.client.lsp_client import LSPClient
from ..response_handlers.base_handler import BaseHandler

from .lsp_event import LspEvent



@dataclass
class RegisterLspClientEvent(LspEvent):
    lang_id: str               = ""
    lang_config: str           = "{}"
    handler: type[BaseHandler] = None
    # Note: For a server that needs another way to connect.
    client: type[LSPClient]    = None
