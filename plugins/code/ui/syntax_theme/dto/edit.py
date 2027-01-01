# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Edit:
    """ What was replaced in a text, in bytes. """
    start: int   = 0
    old_end: int = 0
    new_end: int = 0
