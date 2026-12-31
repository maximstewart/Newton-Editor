# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class Adapter:
    """ A language that a plugin has registered. """
    name: str             = ""
    title: str            = ""
    file_types: list[str] = field( default_factory = list )
    handler: object       = None
