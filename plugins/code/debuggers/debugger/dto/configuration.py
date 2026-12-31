# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



# Note: Two that were filled in the same way still aren't the same one.
@dataclass(eq = False)
class Configuration:
    """ How to start a program, as the user wrote it. """
    name: str        = ""
    adapter: str     = ""
    program: str     = ""
    arguments: str   = ""
    folder: str      = ""
    # Note: Has a 'NAME=value' per line.
    environment: str = ""
    build: str       = ""
    # Note: Of a program that runs already. The rest is about starting one.
    address: str     = ""
