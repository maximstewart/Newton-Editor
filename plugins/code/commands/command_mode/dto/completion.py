# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports



@dataclass
class CompletionRow:
    """ Something that what's typed can become. Folders can be completed further. """
    text: str       = ""
    label: str      = ""
    detail: str     = ""
    is_folder: bool = False



@dataclass
class Completion:
    """
        What fits to what's typed.
        before: The part of the line that stays. The text of a row goes after it.
        title:  Optional. The folder that the rows are in.
        rows:   The first ones, if there are many.
        count:  How many there are in all.
    """
    before: str               = ""
    title: str                = ""
    rows: list[CompletionRow] = field(default_factory = lambda: [])
    count: int                = 0
