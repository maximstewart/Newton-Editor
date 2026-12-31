# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class ExceptionFilter:
    """ A kind of exceptions that a server can stop at. """
    id: str          = ""
    label: str       = ""
    is_enabled: bool = False
