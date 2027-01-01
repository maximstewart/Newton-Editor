# Python imports
import re

# Lib imports

# Application imports
from ..dto import FileSymbols, NameUse



MAX_LABEL: int = 80



class ReaderException(Exception):
    ...



class Reader:
    """ Finds what the files of a language define. """

    extension: str                 = ""
    # Note: After these something new is named, or there's no name at all.
    naming_words: tuple[str, ...]  = ()
    keywords: frozenset[str]       = frozenset()
    # Note: Names of the object that the code is in, and of its base class.
    self_names: tuple[str, ...]    = ()
    super_names: tuple[str, ...]   = ()
    # Note: Members can be used without naming the object.
    has_implicit_self: bool        = False
    # Note: What a file uses of others has to be imported.
    needs_imports: bool            = False

    def read(self, path: str, text: str) -> FileSymbols:
        """ Raises ReaderException if it can't read any. """
        raise NotImplementedError

    def find_names(self, text: str, name: str) -> list[NameUse]:
        """ Where it's used or defined, but not in comments and strings. """
        raise NotImplementedError

    def _get_label(self, name: str, parameters: str) -> str:
        label = name + re.sub(r"\s+", " ", parameters).replace("( ", "(").replace(" )", ")")
        return label if len(label) <= MAX_LABEL else f"{label[:MAX_LABEL - 1]}…"
