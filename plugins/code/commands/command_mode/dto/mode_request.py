# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class ModeRequest:
    """
        What a command gets to run with.
        view:  The source view that's in command mode.
        lines: The first and last line that were given, starting at 0, or None.
        args:  What was typed after the command's name.
        show:  Shows a message in the output.
        fail:  Same, but as an error.
        leave: Leaves command mode, for commands that take the user elsewhere.
    """
    view: any         = None
    lines: tuple      = None
    args: str         = ""
    show: callable    = None
    fail: callable    = None
    leave: callable   = None
