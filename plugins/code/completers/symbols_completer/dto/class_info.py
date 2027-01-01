# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .symbol import Symbol, add_symbol



@dataclass
class ClassInfo:
    name: str                  = ""
    bases: list[str]           = field(default_factory = list)
    members: dict[str, Symbol] = field(default_factory = dict)
    # Note: The lines it's in, with the last one included.
    start: int                 = 0
    end: int                   = 0
    path: str                  = ""
    # Note: Where its name is.
    line: int                  = 0
    column: int                = 0

    def add(self, symbol: Symbol):
        """ The first one counts, unless only a later one tells what it is. """
        add_symbol(self.members, symbol)
