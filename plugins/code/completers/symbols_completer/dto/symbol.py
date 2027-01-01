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
