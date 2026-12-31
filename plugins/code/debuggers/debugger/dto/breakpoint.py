# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



# Note: Two on the same line of different files aren't the same one.
@dataclass(eq = False)
class Breakpoint:
    """ Lines start at 0. The server only knows of it during a session. """
    line: int          = 0
    is_enabled: bool   = True
    # Note: What the program must fulfill for it to stop.
    condition: str     = ""
    hit_condition: str = ""
    # Note: Gets written instead of stopping.
    log_message: str   = ""

    server_id: int     = None
    is_verified: bool  = True
    message: str       = ""

    def reset(self):
        self.server_id   = None
        self.is_verified = True
        self.message     = ""

    def get_details(self) -> str:
        """ Everything but the line, for showing it. """
        details = {
            "Condition": self.condition,
            "Hits":      self.hit_condition,
            "Log":       self.log_message
        }

        return ", ".join( f"{name}: {text}" for name, text in details.items() if text )
