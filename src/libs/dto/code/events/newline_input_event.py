# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class NewlineInputEvent(CodeEvent):
    reason: str           = "user_input"
    mirror_markers: bool  = True
