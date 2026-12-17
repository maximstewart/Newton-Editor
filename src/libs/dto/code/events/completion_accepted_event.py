# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class CompletionAcceptedEvent(CodeEvent):
    text: str   = ""
    reason: str = "completion"
