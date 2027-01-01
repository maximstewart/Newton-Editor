# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .commit import Commit



@dataclass
class BlameLine:
    """ The number is the one it has in the commit, which starts at 1. """
    commit: Commit = None
    number: int    = 0
