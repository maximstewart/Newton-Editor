# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .feature import Feature



@dataclass
class PositionQuery:
    """ Asks a server about a place in a file. """
    method: str      = ""
    file: any        = None
    line: int        = 0
    column: int      = 0
    # Note: Set to have the user told if the server can't do it.
    feature: Feature = None
