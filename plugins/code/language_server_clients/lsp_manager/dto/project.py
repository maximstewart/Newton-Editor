# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Project:
    """ A folder that a language client was started for, and the settings used. """
    path: str    = ""
    address: str = ""
    port: int    = 0
    # Note: Empty if it's the one that the language's plugin comes with, so that
    #       changes to that one are used too.
    config: str  = ""
