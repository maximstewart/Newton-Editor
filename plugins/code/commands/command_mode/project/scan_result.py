# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from ..dto import FileChange
from ..substitution import LineChange



@dataclass
class ScanResult:
    """ What to replace, the changed lines of each file, and how many weren't searched. """
    files: list[FileChange]       = field(default_factory = lambda: [])
    lines: list[list[LineChange]] = field(default_factory = lambda: [])
    skipped: int                  = 0
    error: str                    = "The search ended unexpectedly"
