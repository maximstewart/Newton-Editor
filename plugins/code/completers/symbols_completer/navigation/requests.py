# Python imports

# Lib imports

# Application imports
from ..dto import Place, PlaceQuery, ServerReply
from ..editor import Editor
from ..language_server import LanguageServer
from ..log import Log
from .navigator import Navigator, DEFINITION, IMPLEMENTATIONS, REFERENCES
from .place_opener import PlaceOpener



TITLES: dict[str, str] = {
    DEFINITION:      "Definitions",
    REFERENCES:      "References",
    IMPLEMENTATIONS: "Implementations"
}



class Requests:
    """
        Takes the user to what they ask for. A language server answers if one runs, and
        we do if there's none, or if it fails or finds nothing.
    """

    def __init__(self, navigator: Navigator, editor: Editor, log: Log):
        super(Requests, self).__init__()

        self._navigator: Navigator            = navigator
        self._editor: Editor                  = editor
        self._log: Log                        = log
        self._language_server: LanguageServer = None
        self.opener: PlaceOpener              = PlaceOpener(editor, log)

        # Note: There's only one at a time, as the user has moved on from others.
        self._query: PlaceQuery               = None


    def set_language_server(self, language_server: LanguageServer):
        self._language_server = language_server

    def get_obstacle(self, query: PlaceQuery) -> str:
        """ Why nobody can answer it, or an empty text. """
        if not query.file: return "No file is open"
        if self._navigator.can_read(query.file): return ""

        reply = self._language_server.find_places(query)
        return "" if not reply.root is None else self._get_reason(query, reply)

    def start(self, query: PlaceQuery):
        self._query = query

        def on_done(locations: list[dict], error: str):
            if not self._is_current(query): return

            if locations:
                self._show_found(query, reply, locations)
            elif not self._ask_ourselves(query, reply) and not error:
                self._log.info( query.file.ftype, f"No {TITLES[query.kind].lower()} found..." )

        reply = self._language_server.find_places(query, on_done)
        if not reply.root is None: return

        if not self._ask_ourselves(query, reply):
            self._log.warning( query.file.ftype, self._get_reason(query, reply) )

    def close(self):
        self._query = None
        self.opener.dialog.unmap_parent()
        self.opener.dialog.destroy()

    def _show_found(self, query: PlaceQuery, reply: ServerReply, locations: list[dict]):
        locations = sorted(
            locations,
            key = lambda location: (location["uri"], location["range"]["start"]["line"])
        ) if not query.kind == DEFINITION else locations[:1]

        self.opener.show( TITLES[query.kind], locations, reply.root, reply.open )

    def _get_reason(self, query: PlaceQuery, reply: ServerReply) -> str:
        return "Save the file first" if query.file.fpath == "buffer" else reply.reason

    def _ask_ourselves(self, query: PlaceQuery, reply: ServerReply) -> bool:
        """ Returns False if we can't read the file. """
        title = TITLES[query.kind]

        def on_done(places: list[Place], reason: str):
            if not self._is_current(query): return

            if reason:
                self._log.warning(query.file.ftype, f"Couldn't look for {title.lower()}: {reason}")
                return

            if not places:
                hint = "" if reply.is_running else " Libraries need a language server."
                self._log.info(query.file.ftype, f"No {title.lower()} found...{hint}")
                return

            self.opener.show(
                title, [ self.opener.to_location(place) for place in places ], root
            )

        query.on_done = on_done
        root          = self._navigator.find_places(query)

        return not root is None

    def _is_current(self, query: PlaceQuery) -> bool:
        """ If the user is still where it was asked for. """
        if not self._query is query: return False
        if not self._editor.get_active_file() == query.file: return False

        buffer = query.file.buffer
        itr    = buffer.get_iter_at_mark( buffer.get_insert() )
        return (itr.get_line(), itr.get_line_offset()) == (query.line, query.column)
