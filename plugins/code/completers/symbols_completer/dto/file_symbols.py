# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .class_info import ClassInfo
from .scope import Scope
from .symbol import Symbol, add_symbol



@dataclass
class FileSymbols:
    """ What a file defines, and where the names that it uses come from. """
    path: str                  = ""
    symbols: dict[str, Symbol] = field(default_factory = dict)
    # Note: Also those in other classes and in functions.
    classes: list[ClassInfo]   = field(default_factory = list)
    scopes: list[Scope]        = field(default_factory = list)
    # Note: The module that it's from, and its name in there.
    imports: dict[str, tuple[str, str]] = field(default_factory = dict)
    # Note: The modules that it imports everything from.
    wildcards: list[str]       = field(default_factory = list)

    def add(self, symbol: Symbol):
        add_symbol(self.symbols, symbol)

    def get_class_at(self, line: int) -> ClassInfo:
        """ The innermost one. """
        return self._get_innermost(self.classes, line)

    def get_scope_at(self, line: int) -> Scope:
        return self._get_innermost(self.scopes, line)

    def get_scopes_at(self, line: int) -> list[Scope]:
        """ The innermost one comes first. """
        return self._get_around(self.scopes, line)

    def _get_innermost(self, items: list, line: int):
        return next( iter( self._get_around(items, line) ), None )

    def _get_around(self, items: list, line: int) -> list:
        around = [ item for item in items if item.start <= line <= item.end ]
        return sorted( around, key = lambda item: item.end - item.start )
