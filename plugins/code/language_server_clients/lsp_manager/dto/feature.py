# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Feature:
    """ Something a server may not support, and how it tells us if it does. """
    name: str       = ""
    capability: str = ""
    method: str     = ""
