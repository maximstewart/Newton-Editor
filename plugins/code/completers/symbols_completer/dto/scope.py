# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class Scope:
    """ What's known of a function's parameters and variables. """
    start: int            = 0
    end: int              = 0
    types: dict[str, str] = field(default_factory = dict)
