# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class ServerReply:
    """ If a language server was asked. What it finds comes later. """
    # Note: The project's folder, or None if it wasn't asked.
    root: str        = None
    reason: str      = ""
    is_running: bool = False
    # Note: Opens what isn't in a file, such as the code of Java's libraries.
    open: callable   = None
