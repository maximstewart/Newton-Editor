# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .configuration import Configuration



@dataclass
class Project:
    """ What's kept per project. The current file is debugged if nothing is selected. """
    configurations: list[Configuration] = field( default_factory = list )
    selected: Configuration             = None
    watches: list[str]                  = field( default_factory = list )
