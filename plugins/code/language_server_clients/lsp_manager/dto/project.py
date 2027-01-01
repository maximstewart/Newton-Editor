# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Project:
    """ A folder for a language client to work in, and the settings to start it with. """
    path: str    = ""
    address: str = ""
    port: int    = 0
    # Note: Empty if it's the one that the language's plugin comes with, so that
    #       changes to that one are used too.
    config: str  = ""
