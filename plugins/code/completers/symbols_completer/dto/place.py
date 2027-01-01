# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Place:
    """ Somewhere in a file. Lines and columns start at 0, and columns count characters. """
    path: str     = ""
    line: int     = 0
    column: int   = 0
    length: int   = 0
    # Note: Without types in the code it can be something else with the same name.
    is_sure: bool = True
