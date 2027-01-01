# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .commit import Commit



@dataclass
class History:
    """
        folder:  Where git has to run.
        text:    What's in the editor.
        head:    The file in the last commit, or None if it isn't there.
        commits: Newest first.
        status:  Why there are no commits, if so.
    """
    folder: str           = ""
    text: str             = ""
    head: bytes           = None
    commits: list[Commit] = field(default_factory = lambda: [])
    status: str           = ""
