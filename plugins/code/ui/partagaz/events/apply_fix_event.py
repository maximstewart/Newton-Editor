# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class ApplyFixEvent(CodeEvent):
    """ Has a source apply one of the fixes it offered. """
    source: str = ""
    uri: str    = ""
    fix: dict   = field(default_factory = lambda: {})
