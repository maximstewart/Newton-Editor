# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class AutopairEvent(CodeEvent):
    left_block: str  = ""
    right_block: str = ""
    reason: str      = "autopair"
