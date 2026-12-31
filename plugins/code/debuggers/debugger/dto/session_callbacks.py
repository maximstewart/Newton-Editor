# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class SessionCallbacks:
    """
        on_state:       Something about the session changed.
        on_frames:      The program stopped, or another thread was picked.
        on_output:      Gets text that didn't come from the program's terminal.
        on_terminal:    Gets a command to run in a terminal, and what to call
            with its process id or an error.
        on_breakpoints: The server told what it made of the breakpoints.
        on_exceptions:  Gets the kinds of exceptions that the server can stop at.
    """
    on_state: callable       = None
    on_frames: callable      = None
    on_output: callable      = None
    on_terminal: callable    = None
    on_breakpoints: callable = None
    on_exceptions: callable  = None
