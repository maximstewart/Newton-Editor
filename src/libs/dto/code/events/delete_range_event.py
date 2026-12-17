# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class DeleteRangeEvent(CodeEvent):
    revision: int     = 0
    start_offset: int = 0
    end_offset: int   = 0
    start_line: int   = 0
    start_column: int = 0
    end_line: int     = 0
    end_column: int   = 0
    text: str         = ""
