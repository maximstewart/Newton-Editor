# Python imports
from dataclasses import dataclass, field
from enum import Enum

# Lib imports

# Application imports



class LineKind(Enum):
    SAME    = 0
    CHANGED = 1
    # Note: Only there so that both sides line up.
    FILLER  = 2



@dataclass
class DiffLine:
    """
        number: Starts at 1, and is 0 for fillers.
        span:   Optional. The columns of what differs from the line on the other side.
    """
    text: str             = ""
    number: int           = 0
    kind: LineKind        = LineKind.FILLER
    span: tuple[int, int] = None



@dataclass
class Diff:
    """
        Both sides have the same number of lines.
        changes: The first line of each, and the line after its last one.
        status:  Why there is nothing to show, if so.
    """
    left: list[DiffLine]           = field(default_factory = lambda: [])
    right: list[DiffLine]          = field(default_factory = lambda: [])
    changes: list[tuple[int, int]] = field(default_factory = lambda: [])
    status: str                    = ""
