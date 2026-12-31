# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class JavaProgram:
    """ What the language server knows about a program, and where to debug it. """
    main_class: str         = ""
    project_name: str       = ""
    # Note: Come before those of the user.
    arguments: list[str]    = field( default_factory = list )
    module_paths: list[str] = field( default_factory = list )
    class_paths: list[str]  = field( default_factory = list )
    port: int               = 0
