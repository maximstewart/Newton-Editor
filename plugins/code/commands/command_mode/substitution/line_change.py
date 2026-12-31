# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class LineChange:
    """ What gets replaced in a line. Edits are as in 'FileChange'. """
    line: int          = 0
    start: int         = 0
    text: str          = ""
    edits: list[tuple] = field(default_factory = lambda: [])
