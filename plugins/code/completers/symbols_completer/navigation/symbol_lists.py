# Python imports

# Lib imports

# Application imports
from ..dto import ClassInfo, FileSymbols, Symbol, CLASS, FUNCTION
from ..index import ProjectIndex
from ..matching import get_matches



# Note: More than that isn't looked through, but makes each letter slower.
MAX_SYMBOLS: int = 500



class SymbolLists:
    """ What files define, as dicts with 'text', 'kind', 'path', 'line', and 'column'. """

    def list_file(self, file: FileSymbols) -> list[dict]:
        found = [ self._to_item(file, symbol) for symbol in file.symbols.values() ]

        for info in file.classes:
            found += [
                self._to_item(file, symbol, info) for symbol in info.members.values()
            ]

        return sorted( found, key = lambda item: (item["line"], item["column"]) )

    def list_project(self, index: ProjectIndex, query: str) -> list[dict]:
        """ Those that start with the query are first. """
        found = []
        for file in index.get_files(): found += self.list_file(file)

        # Note: With a class in front, it's meant to be looked for too.
        key = "label" if "." in query else "text"
        for item in found: item["text"] = item.pop("name") if key == "text" else item["label"]

        first, others = get_matches(found, query)
        first.sort( key = lambda item: len( item["text"] ) )

        return (first + others)[:MAX_SYMBOLS]

    def _to_item(self, file: FileSymbols, symbol: Symbol, owner: ClassInfo = None) -> dict:
        return {
            "name":   symbol.name,
            "label":  f"{owner.name}.{symbol.name}" if owner else symbol.name,
            "kind":   self._get_kind(symbol, owner),
            "path":   file.path,
            "line":   symbol.line,
            "column": symbol.column
        }

    def _get_kind(self, symbol: Symbol, owner: ClassInfo) -> str:
        if symbol.kind == CLASS:    return "Class"
        if symbol.kind == FUNCTION: return "Method" if owner else "Function"

        return "Property" if owner else "Variable"
