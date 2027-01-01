# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class NameUse:
    """ A place in code that has a name, also where it's defined. """
    name: str      = ""
    line: int      = 0
    column: int    = 0
    # Note: The line up to the name.
    before: str    = ""
    # Note: If it gets its value there, such as parameters and variables do.
    is_bound: bool  = False
    # Note: If it's the name of a function or class that's defined there.
    is_naming: bool = False
    # Note: If it's said to be from outside of the function.
    is_global: bool = False
    # Note: What gets called, if it's the name of an argument: 'Spot' of 'Spot(line = 1)'.
    callee: str     = ""

    def is_member(self) -> bool:
        before = self.before.rstrip()
        return before.endswith(".") and not before.endswith("...")
