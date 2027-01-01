# Python imports

# Lib imports
import gi

from gi.repository import Gio

# Application imports
from ..dto import Feature
from ..session import Session
from .finder import Finder



KINDS: list[str]          = [
    "Symbol", "File", "Module", "Namespace", "Package", "Class", "Method",
    "Property", "Field", "Constructor", "Enum", "Interface", "Function",
    "Variable", "Constant", "String", "Number", "Boolean", "Array", "Object",
    "Key", "Null", "Enum member", "Struct", "Event", "Operator", "Type parameter"
]
FILE_SYMBOLS: Feature    = Feature(
    name       = "symbols",
    capability = "documentSymbolProvider",
    method     = "textDocument/documentSymbol"
)
PROJECT_SYMBOLS: Feature = Feature(
    name       = "project symbols",
    capability = "workspaceSymbolProvider",
    method     = "workspace/symbol"
)



class SymbolFinder(Finder):
    """ What a file or the whole project defines. """

    methods: list[str] = [ FILE_SYMBOLS.method, PROJECT_SYMBOLS.method ]

    def _get_obstacle(self, session: Session, event) -> str:
        if not session.supports(PROJECT_SYMBOLS if event.is_project else FILE_SYMBOLS):
            return f"The '{session.lang_id}' language server doesn't support this"

        # Note: Unsaved files aren't known to the server.
        is_known = event.is_project or session.documents.get_uri(event.file)
        return "" if is_known else "Save the file first"

    def _send(self, session: Session, event) -> bool:
        # Note: The server must know of the latest edits, or lines won't match.
        session.documents.cancel_completion()
        session.documents.flush()

        if event.is_project:
            return session.send( "_lsp_project_symbols", { "query": event.query } )

        return session.send(
            "_lsp_document_symbols", { "uri": session.documents.get_uri(event.file) }
        )

    def _get_found(self, result: dict | list) -> list[dict]:
        """ Servers may send a tree, or a flat list of locations. """
        if not result or "location" in result[0]:
            return [ self._to_found(symbol) for symbol in result ]

        return self._flatten(result, "")

    def _to_found(self, symbol: dict) -> dict:
        location = symbol["location"]
        # Note: Servers may leave out where in the file it is.
        place    = location.get("range") or { "start": { "line": 0, "character": 0 } }

        return {
            "label": self._join( symbol.get("containerName"), symbol["name"] ),
            "kind":  self._get_kind( symbol.get("kind") ),
            **self._get_place( location["uri"], place["start"] )
        }

    def _flatten(self, symbols: list[dict], parent: str) -> list[dict]:
        uri   = self._session.documents.get_uri(self._event.file)
        found = []

        for symbol in symbols:
            name  = self._join(parent, symbol["name"])
            place = symbol.get("selectionRange") or symbol["range"]

            found.append({
                "label": name,
                "kind":  self._get_kind( symbol.get("kind") ),
                **self._get_place( uri, place["start"] )
            })
            found += self._flatten(symbol.get("children") or [], name)

        return found

    def _get_place(self, uri: str, start: dict) -> dict:
        return {
            "uri":    uri,
            "path":   Gio.File.new_for_uri(uri).get_path(),
            "line":   start["line"],
            "column": start["character"]
        }

    def _join(self, parent: str, name: str) -> str:
        return f"{parent}.{name}" if parent else name

    def _get_kind(self, kind: int) -> str:
        return KINDS[kind] if kind in range( len(KINDS) ) else KINDS[0]
