# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class CommandEntry:
    """ A command that's registered. """
    name: str       = ""
    help: str       = ""
    handler: object = None
