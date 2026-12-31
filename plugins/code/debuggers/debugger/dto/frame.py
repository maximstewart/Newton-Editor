# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Frame:
    """ One call of the call stack. Lines and columns start at 0. """
    id: int     = 0
    name: str   = ""
    path: str   = ""
    line: int   = 0
    column: int = 0
