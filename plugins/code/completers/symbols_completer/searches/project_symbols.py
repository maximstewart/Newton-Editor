# Python imports
import os

# Lib imports

# Application imports
from .symbol_search import SymbolSearch



class ProjectSymbols(SymbolSearch):
    """ What the whole project defines, for the language of the active file. """

    name: str     = "project_symbols"
    title: str    = "Project Symbols"
    is_live: bool = True

    def activate(self, item: dict) -> bool:
        if item["path"]: return False

        # Note: Not every symbol is in a file, such as those of Java's libraries.
        self._reply.open( item["data"] )
        return True

    def _to_items(self, symbols: list[dict], root: str) -> list[dict]:
        # Note: Servers may also send what libraries define.
        symbols = sorted( symbols, key = lambda symbol: self._get_rank(symbol["path"], root) )
        return [ self._to_item(symbol, root) for symbol in symbols ]

    def _to_item(self, symbol: dict, root: str) -> dict:
        path, line, column = symbol["path"], symbol["line"], symbol["column"]
        place              = path or symbol["uri"]
        start              = { "line": line, "character": column }

        if self._is_inside(path, root): place = os.path.relpath(path, root)

        return {
            "label":  symbol["label"],
            "detail": f"{symbol['kind']}, {place}:{line + 1}",
            "path":   path,
            "line":   line,
            "column": column,
            "data":   { "uri": symbol.get("uri"), "range": { "start": start, "end": start } }
        }

    def _get_rank(self, path: str, root: str) -> int:
        """ The project's own go first, and what isn't in a file goes last. """
        if not path: return 2
        return 0 if self._is_inside(path, root) else 1

    def _is_inside(self, path: str, root: str) -> bool:
        return bool(path and root) and path.startswith(f"{root}{os.sep}")
