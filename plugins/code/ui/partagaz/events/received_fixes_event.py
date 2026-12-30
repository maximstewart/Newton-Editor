# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class ReceivedFixesEvent(CodeEvent):
    """
        The fixes a source has for a diagnostic. Fixes are dicts in the shape of
        the LSP's 'CodeAction'. Only 'title', 'isPreferred', and 'disabled' matter
        to others. The rest is for the source, which gets it back to apply it.
        A 'message' can say why there are none.
    """
    source: str      = ""
    uri: str         = ""
    diagnostic: dict = field(default_factory = lambda: {})
    fixes: list      = field(default_factory = lambda: [])
    message: str     = ""
