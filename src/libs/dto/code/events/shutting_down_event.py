# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .code_event import CodeEvent



@dataclass
class ShuttingDownEvent(CodeEvent):
    """ Newton is closing. Clean up before returning as the app quits right after. """
    ...
