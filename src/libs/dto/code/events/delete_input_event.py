# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class DeleteInputEvent(CodeEvent):
    direction: str        = "BACKSPACE"
    selection_only: bool  = False
    reason: str           = "user_input"
    mirror_markers: bool  = True
