# Python imports
from dataclasses import dataclass, field

# Lib imports

# Application imports
from .class_info import ClassInfo
from .scope import Scope
from .symbol import Symbol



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

    def add(self, symbol: Symbol):
        known = self.symbols.get(symbol.name)
        if not known or symbol.type and not known.type:
            self.symbols[symbol.name] = symbol

    def get_class_at(self, line: int) -> ClassInfo:
        """ The innermost one. """
        return self._get_innermost(self.classes, line)

    def get_scope_at(self, line: int) -> Scope:
        return self._get_innermost(self.scopes, line)

    def _get_innermost(self, items: list, line: int):
        around = [ item for item in items if item.start <= line <= item.end ]
        return min( around, key = lambda item: item.end - item.start, default = None )
