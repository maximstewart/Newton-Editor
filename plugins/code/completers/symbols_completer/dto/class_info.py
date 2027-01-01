# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .symbol import Symbol



@dataclass
class ClassInfo:
    name: str                  = ""
    bases: list[str]           = field(default_factory = list)
    members: dict[str, Symbol] = field(default_factory = dict)
    # Note: The lines it's in, with the last one included.
    start: int                 = 0
    end: int                   = 0
    path: str                  = ""

    def add(self, symbol: Symbol):
        """ The first one counts, unless only a later one tells what it is. """
        known = self.members.get(symbol.name)
        if not known or symbol.type and not known.type:
            self.members[symbol.name] = symbol
