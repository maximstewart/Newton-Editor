# Python imports

# Lib imports

# Application imports
from .symbol_search import SymbolSearch



class DocumentSymbols(SymbolSearch):
    """ Everything the active file defines. """

    name: str  = "symbols"
    title: str = "Symbols"

    def _to_items(self, symbols: list[dict], root: str) -> list[dict]:
        return [
            {
                "label":  symbol["label"],
                "detail": f"{symbol['kind']}, line {symbol['line'] + 1}",
                "buffer": self._file.buffer,
                "line":   symbol["line"],
                "column": symbol["column"]
            }
            for symbol in symbols
        ]
