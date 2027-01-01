# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .commit import Commit



@dataclass
class BlameResult:
    """
        lines:  The commit of each line, or None for lines that aren't committed.
        status: Why there is nothing to show, if so.
    """
    lines: list[Commit] = field(default_factory = lambda: [])
    status: str         = ""
