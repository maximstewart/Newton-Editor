# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .class_info import ClassInfo



MEMBER: str  = "member"
# Note: Of a file, so a function or variable that isn't in a class.
GLOBAL: str  = "global"
# Note: Also those that are in another class.
TYPE: str    = "type"
MODULE: str  = "module"
# Note: Something that isn't the project's.
LIBRARY: str = "library"
UNKNOWN: str = "unknown"



@dataclass
class Target:
    """ What a name stands for, and where that is defined. """
    kind: str        = UNKNOWN
    name: str        = ""
    path: str        = ""
    line: int        = 0
    column: int      = 0
    # Note: The class that has the member, or that it is itself. For unknown members
    #       it's the class that should have it, if that's known.
    info: ClassInfo  = None
    # Note: Only for what's unknown. If it's after a dot.
    is_member: bool  = False

    def is_same(self, other) -> bool:
        return (self.path, self.line, self.column) == (other.path, other.line, other.column)
