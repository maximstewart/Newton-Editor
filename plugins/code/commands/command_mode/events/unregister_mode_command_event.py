# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class UnregisterModeCommandEvent(CodeEvent):
    name: str = ""
