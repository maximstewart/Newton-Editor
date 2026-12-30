# Python imports
import os

# Lib imports
import gi

from gi.repository import Gio

# Application imports
from ..dto import Feature



KINDS: list[str] = [
    "Symbol", "File", "Module", "Namespace", "Package", "Class", "Method",
    "Property", "Field", "Constructor", "Enum", "Interface", "Function",
    "Variable", "Constant", "String", "Number", "Boolean", "Array", "Object",
    "Key", "Null", "Enum member", "Struct", "Event", "Operator", "Type parameter"
]



class SymbolSearch:
    """ Base for searches that Telescope runs and a language server answers. """

    name: str        = ""
    title: str       = ""
    is_live: bool    = False
    feature: Feature = None

    def __init__(self):
        super(SymbolSearch, self).__init__()

        self._get_active: callable = None
        self._goto: callable       = None

        self._request              = None
        self._session              = None
        self._file                 = None
        self._message_id: int      = -1


    def set_callbacks(self, get_active: callable, goto: callable):
        self._get_active = get_active
        self._goto       = goto

    def search(self, request):
        file, session = self._get_active()
        reason        = self._get_obstacle(file, session)
        if reason:
            request.finish(reason)
            return

        # Note: The server must know of the latest edits, or lines won't match.
        session.documents.cancel_completion()
        session.documents.flush()

        if not self._send(session, file, request.query):
            request.finish("Couldn't ask the language server")
            return

        self._request    = request
        self._session    = session
        self._file       = file
        self._message_id = session.client._message_id

    def stop(self):
        self._request = None

    def handle_response(self, session, response):
        if not self._is_current(session, response.id): return

        self._request.add([
            self._to_item(symbol, self._request.root)
            for symbol in self._get_symbols(response.result or [])
        ])
        self._finish()

    def handle_error(self, session, message_id: int, reason: str):
        if not self._is_current(session, message_id): return
        self._finish(f"The server failed: {reason}")

    def handle_closed(self, session):
        if not self._request or not self._session is session: return
        self._finish("The language server stopped")

    def _finish(self, message: str = ""):
        self._request.finish(message)
        self._request = None

    def _is_current(self, session, message_id: int) -> bool:
        """ Only the last request matters as the user has moved on from others. """
        if not self._request or not self._session is session: return False
        return message_id == self._message_id

    def _get_obstacle(self, file, session) -> str:
        """ Returns an empty text if we can ask the server. """
        if not file: return "No file is open"
        if not session or not session.is_ready():
            return f"No language client is running for '{file.ftype}'"

        if not session.supports(self.feature):
            return f"The '{session.lang_id}' language server doesn't support this"

        return ""

    def _send(self, session, file, query: str) -> bool:
        raise NotImplementedError

    def _get_symbols(self, symbols: list[dict]) -> list[dict]:
        """ Returns them as dicts with 'name', 'kind', 'uri', and 'start'. """
        return [
            {
                "name":  self._join( symbol.get("containerName"), symbol["name"] ),
                "kind":  symbol.get("kind"),
                "uri":   symbol["location"]["uri"],
                "start": self._get_start( symbol["location"] )
            }
            for symbol in symbols
        ]

    def _to_item(self, symbol: dict, root: str) -> dict:
        raise NotImplementedError

    def _join(self, parent: str, name: str) -> str:
        return f"{parent}.{name}" if parent else name

    def _get_start(self, location: dict) -> dict:
        # Note: Servers may leave out where in the file it is.
        if not location.get("range"): return { "line": 0, "character": 0 }
        return location["range"]["start"]

    def _get_kind(self, kind: int) -> str:
        return KINDS[kind] if kind in range( len(KINDS) ) else KINDS[0]



class DocumentSymbols(SymbolSearch):
    """ Everything the active file defines. """

    name: str        = "symbols"
    title: str       = "Symbols"
    feature: Feature = Feature(
        name       = "symbols",
        capability = "documentSymbolProvider",
        method     = "textDocument/documentSymbol"
    )

    def _get_obstacle(self, file, session) -> str:
        reason = super()._get_obstacle(file, session)
        if reason: return reason

        # Note: Unsaved files aren't known to the server.
        return "" if session.documents.get_uri(file) else "Save the file first"

    def _send(self, session, file, query: str) -> bool:
        return session.send(
            "_lsp_document_symbols", { "uri": session.documents.get_uri(file) }
        )

    def _get_symbols(self, symbols: list[dict]) -> list[dict]:
        """ Servers may send a tree, or a flat list of locations. """
        if symbols and "location" in symbols[0]:
            return super()._get_symbols(symbols)

        return self._flatten(symbols, "")

    def _flatten(self, symbols: list[dict], parent: str) -> list[dict]:
        found = []

        for symbol in symbols:
            name  = self._join(parent, symbol["name"])
            place = symbol.get("selectionRange") or symbol["range"]

            found.append({
                "name":  name,
                "kind":  symbol.get("kind"),
                "start": place["start"]
            })
            found += self._flatten(symbol.get("children") or [], name)

        return found

    def _to_item(self, symbol: dict, root: str) -> dict:
        start = symbol["start"]

        return {
            "label":  symbol["name"],
            "detail": f"{self._get_kind( symbol['kind'] )}, line {start['line'] + 1}",
            "buffer": self._file.buffer,
            "line":   start["line"],
            "column": start["character"]
        }



class ProjectSymbols(SymbolSearch):
    """ What the whole project defines, for the language of the active file. """

    name: str        = "project_symbols"
    title: str       = "Project Symbols"
    is_live: bool    = True
    feature: Feature = Feature(
        name       = "project symbols",
        capability = "workspaceSymbolProvider",
        method     = "workspace/symbol"
    )

    def _send(self, session, file, query: str) -> bool:
        return session.send( "_lsp_project_symbols", { "query": query } )

    def _get_symbols(self, symbols: list[dict]) -> list[dict]:
        # Note: Servers may also send what libraries define.
        return sorted( super()._get_symbols(symbols), key = self._get_rank )

    def _get_rank(self, symbol: dict) -> int:
        """ The project's own go first, and what isn't in a file goes last. """
        path = self._get_path(symbol)
        if not path: return 2

        return 0 if self._is_inside(path, self._request.root) else 1

    def _get_path(self, symbol: dict) -> str:
        return Gio.File.new_for_uri( symbol["uri"] ).get_path()

    def _is_inside(self, path: str, root: str) -> bool:
        return bool(root) and path.startswith(f"{root}{os.sep}")

    def _to_item(self, symbol: dict, root: str) -> dict:
        start = symbol["start"]
        path  = self._get_path(symbol)
        place = path or symbol["uri"]

        if path and self._is_inside(path, root):
            place = os.path.relpath(path, root)

        return {
            "label":  symbol["name"],
            "detail": f"{self._get_kind( symbol['kind'] )}, {place}:{start['line'] + 1}",
            "path":   path,
            "line":   start["line"],
            "column": start["character"],
            "data":   { "uri": symbol["uri"], "range": { "start": start, "end": start } }
        }

    def activate(self, item: dict) -> bool:
        # Note: Not every symbol is in a file, such as those of Java's libraries.
        self._goto( self._session, item["data"] )
        return True
