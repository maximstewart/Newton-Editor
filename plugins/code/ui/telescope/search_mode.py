# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class SearchMode:
    """ A search that a plugin has registered. """
    name: str       = ""
    title: str      = ""
    binding: str    = ""
    is_live: bool   = False
    handler: object = None
