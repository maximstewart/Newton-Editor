# Python imports
from dataclasses import dataclass

# Lib imports

# Application imports
from .file_symbols import FileSymbols



@dataclass
class Source:
    """ A file's code, along with what it defines. """
    file: FileSymbols = None
    text: str         = ""
