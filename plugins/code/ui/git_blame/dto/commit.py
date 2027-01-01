# Python imports
from dataclasses import dataclass
from datetime import datetime

# Lib imports

# Application imports



@dataclass
class Commit:
    """ The time is when the change was written, in the user's time zone. """
    id: str        = ""
    author: str    = ""
    time: datetime = None
    message: str   = ""
