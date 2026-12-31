# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



# Note: Two on the same line of different files aren't the same one.
@dataclass(eq = False)
class Breakpoint:
    """ Lines start at 0. The server only knows of it during a session. """
    line: int         = 0

    server_id: int    = None
    is_verified: bool = True
    message: str      = ""

    def reset(self):
        self.server_id   = None
        self.is_verified = True
        self.message     = ""
