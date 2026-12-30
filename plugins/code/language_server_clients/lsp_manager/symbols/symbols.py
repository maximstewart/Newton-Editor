# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory

from .symbol_search import DocumentSymbols, ProjectSymbols, SymbolSearch



class Symbols:
    """ Lets the user search the symbols that servers know of, through Telescope. """

    def __init__(self, log):
        super(Symbols, self).__init__()

        self._log                          = log
        self._emit: callable               = None
        self._searches: list[SymbolSearch] = [ DocumentSymbols(), ProjectSymbols() ]


    def set_event_hub(self, emit: callable):
        self._emit = emit

    def set_callbacks(self, get_active: callable, goto: callable):
        """
            get_active: Returns the active file and its session, or None for either.
            goto:       Gets the session and location to show.
        """
        for search in self._searches:
            search.set_callbacks(get_active, goto)

    def register_modes(self):
        for search in self._searches:
            event = Event_Factory.create_event(
                "register_search_mode",
                name    = search.name,
                title   = search.title,
                is_live = search.is_live,
                handler = search
            )
            self._emit(event)

    def unregister_modes(self):
        for search in self._searches:
            event = Event_Factory.create_event(
                "unregister_search_mode", name = search.name
            )
            self._emit(event)

    def handles(self, method: str) -> bool:
        return any( search.feature.method == method for search in self._searches )

    def handle_response(self, session, response):
        for search in self._searches:
            search.handle_response(session, response)

    def handle_error(self, session, method: str, message_id: int, reason: str):
        self._log.error(session.lang_id, f"'{method}' failed: {reason}")

        for search in self._searches:
            search.handle_error(session, message_id, reason)

    def handle_closed(self, session):
        for search in self._searches:
            search.handle_closed(session)
