# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RegisterModeCommandEvent(CodeEvent):
    """
        Adds a command to command mode.
        name:    What to type after the ':'. Letters only.
        help:    What ':help' says about it.
        handler: An object with:
            run(request): Runs the command. See 'ModeRequest' for what it has.
    """
    name: str       = ""
    help: str       = ""
    handler: object = None
