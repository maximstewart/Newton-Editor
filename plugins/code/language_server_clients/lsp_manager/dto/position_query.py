# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class PositionQuery:
    """ Asks a server about a place in a file. """
    method: str = ""
    file: any   = None
    line: int   = 0
    column: int = 0
