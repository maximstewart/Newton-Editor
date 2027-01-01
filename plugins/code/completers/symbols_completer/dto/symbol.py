# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



CLASS: str    = "class"
FUNCTION: str = "function"
# Note: Is written as a function, but used without being called.
PROPERTY: str = "property"
VARIABLE: str = "variable"



@dataclass
class Symbol:
    name: str  = ""
    kind: str  = VARIABLE
    label: str = ""
    # Note: The name of its class as it's written, or of what functions return.
    type: str  = ""
    # Note: Where its name is, both starting at 0.
    line: int   = 0
    column: int = 0



def add_symbol(symbols: dict[str, Symbol], symbol: Symbol):
    """ The first one counts, unless only a later one tells what it is. """
    known = symbols.get(symbol.name)
    if known and ( known.type or not symbol.type ): return

    if known: symbol.line, symbol.column = known.line, known.column
    symbols[symbol.name] = symbol
