# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class FixRequest:
    """ What fixes were last asked for, and what the server knew at the time. """
    session: any             = None
    uri: str                 = ""
    diagnostic: dict         = field(default_factory = lambda: {})
    message_id: int          = -1
    is_command_sent: bool    = False
    versions: dict[str, int] = field(default_factory = lambda: {})
