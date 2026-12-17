# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class EditRangesEvent(CodeEvent):
    ranges: list = field(default_factory = list)
    cursor_offset: int | None       = None
    selection: tuple | None         = None
    reason: str                     = "command"
