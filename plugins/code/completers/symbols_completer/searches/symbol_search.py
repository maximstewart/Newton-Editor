# Python imports

# Lib imports

# Application imports
from ..dto import ServerReply, SymbolQuery
from ..editor import Editor
from ..language_server import LanguageServer
from ..navigation import Navigator



class SymbolSearch:
    """
        Base for searches that Telescope runs. A language server answers if one runs, and
        we do if there's none, or if it fails or finds nothing.
    """

    name: str     = ""
    title: str    = ""
    is_live: bool = False

    def __init__(self, navigator: Navigator, editor: Editor, language_server: LanguageServer):
        super(SymbolSearch, self).__init__()

        self._navigator: Navigator            = navigator
        self._editor: Editor                  = editor
        self._language_server: LanguageServer = language_server

        self._request                         = None
        self._file                            = None
        self._reply: ServerReply              = None


    def search(self, request):
        self._request = None
        self._file    = self._editor.get_active_file()
        if not self._file:
            request.finish("No file is open")
            return

        def on_done(symbols: list[dict], error: str):
            if not self._request is request: return

            if symbols or not self._ask_ourselves(request, error): self._show(symbols, error)

        self._request = request
        self._reply   = self._language_server.find_symbols( self._get_query(request, on_done) )
        if not self._reply.root is None: return

        if not self._ask_ourselves(request): self._show([], self._reply.reason)

    def stop(self):
        self._request = None

    def _ask_ourselves(self, request, error: str = "") -> bool:
        """ The error is why a server couldn't tell. Returns False if we can't read the file. """
        def on_done(symbols: list[dict], reason: str):
            if self._request is request: self._show( symbols, reason or ("" if symbols else error) )

        return bool( self._navigator.find_symbols( self._get_query(request, on_done) ) )

    def _get_query(self, request, on_done: callable) -> SymbolQuery:
        return SymbolQuery(self._file, request.query, self.is_live, on_done)

    def _show(self, symbols: list[dict], message: str):
        self._request.add( self._to_items(symbols, self._request.root) )
        self._request.finish(message)
        self._request = None

    def _to_items(self, symbols: list[dict], root: str) -> list[dict]:
        raise NotImplementedError
