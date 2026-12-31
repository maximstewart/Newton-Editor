# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from libs.dto.code.events import CodeEvent



@dataclass
class RegisterDebugAdapterEvent(CodeEvent):
    """
        Adds a language that can be debugged.

        The handler needs these. A config has 'name', 'program', 'arguments',
        'folder', and 'environment'.
            get_default_config(file, root): Returns a dict of what to set in the
                config to debug the file, or 'error' with why it can't be.
            get_server(config):             Returns a dict with a 'command' that
                speaks the Debug Adapter Protocol, or a 'host' and 'port', or an
                'error' with what the user must do to have it.
            get_launch_arguments(config):   Returns the server's launch arguments.
    """
    name: str             = ""
    title: str            = ""
    file_types: list[str] = field( default_factory = list )
    handler: object       = None
