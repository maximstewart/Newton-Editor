# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class EditCommittedEvent(CodeEvent):
    revision: int             = 0
    reason: str               = "programmatic"
    operations: tuple         = ()
    cursor_offset: int | None = None
    selection: tuple | None   = None
    modified: bool            = False
    modified_changed: bool    = False
