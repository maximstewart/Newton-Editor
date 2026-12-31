# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Variable:
    """ A variable, or a group of them. It has some inside if 'reference' isn't 0. """
    name: str          = ""
    value: str         = ""
    type: str          = ""
    reference: int     = 0
    # Note: What to evaluate to get it. Empty if the server doesn't tell.
    expression: str    = ""
    # Note: The reference of what it's in.
    container: int     = 0
    # Note: Such as registers, which take long to get.
    is_expensive: bool = False
    is_local: bool     = False
    is_watch: bool     = False
