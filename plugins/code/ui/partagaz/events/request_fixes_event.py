# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RequestFixesEvent(CodeEvent):
    """
        Asks a diagnostic's source how to fix it.
        The source answers with a 'ReceivedFixesEvent'.
    """
    source: str      = ""
    uri: str         = ""
    diagnostic: dict = field(default_factory = lambda: {})
