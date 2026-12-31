# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports



@dataclass
class OutputRow:
    """ A line of the output. It can be opened if it has an item, as 'FileOpener' takes. """
    markup: str = ""
    item: dict  = None
