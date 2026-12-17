# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class TextInsertedEvent(CodeEvent):
    revision: int = 0
    offset: int   = 0
    line: int     = 0
    column: int   = 0
    text: str             = ""
    length: int           = 0
    from_transaction: bool = False
