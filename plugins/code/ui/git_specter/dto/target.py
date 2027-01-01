# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class Target:
    """ The commit to start at, and the number of the line in it, or 0. """
    commit_id: str = ""
    line: int      = 0
