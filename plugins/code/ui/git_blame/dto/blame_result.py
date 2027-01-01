# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .blame_line import BlameLine



@dataclass
class BlameResult:
    """
        lines:  Where each line is from, or None for those that aren't committed.
        status: Why there is nothing to show, if so.
    """
    lines: list[BlameLine] = field(default_factory = lambda: [])
    status: str            = ""
