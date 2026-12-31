# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class ShellResult:
    """
        How a shell command ended.
        code:   The exit code, or a negative signal number.
        output: All of it if it wasn't listed, or None if it was or is too much.
        errors: What it complained about, if it wasn't listed.
    """
    code: int     = 0
    output: bytes = None
    errors: str   = ""
