# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class RunConfig:
    """ What to debug, and how to start it. """
    name: str                   = ""
    program: str                = ""
    arguments: list[str]        = field( default_factory = list )
    folder: str                 = ""
    environment: dict[str, str] = field( default_factory = dict )
    # Note: Runs before the program, if there is one.
    build: str                  = ""
    # Note: The path of one, if the server wants to have it.
    terminal: str               = ""
