# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class FileTypeChangedEvent(CodeEvent):
    """ Such as when a new file gets saved. The file has its new type already. """
    ...
