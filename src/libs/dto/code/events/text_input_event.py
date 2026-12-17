# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class TextInputEvent(CodeEvent):
    text: str           = ""
    reason: str         = "user_input"
    mirror_markers: bool = True
