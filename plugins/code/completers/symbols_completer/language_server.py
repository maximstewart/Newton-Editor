# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from .dto import PlaceQuery, ServerReply, SymbolQuery



class LanguageServer:
    """ Has a language server look for something, if the LSP manager has one running. """

    def __init__(self):
        super(LanguageServer, self).__init__()

        self._emit_to: callable = None


    def set_event_hub(self, emit_to: callable):
        self._emit_to = emit_to

    def find_places(self, query: PlaceQuery, on_done: callable = None) -> ServerReply:
        """
            'on_done' gets a list of locations as servers send them, and an error or an
            empty text. Leave it out to only ask if it could.
        """
        return self._ask(
            "find_lsp_places", query.file,
            kind = query.kind, line = query.line, column = query.column, on_done = on_done
        )

    def find_symbols(self, query: SymbolQuery) -> ServerReply:
        return self._ask(
            "find_lsp_symbols", query.file,
            query = query.query, is_project = query.is_project, on_done = query.on_done
        )

    def _ask(self, event_type: str, file, **details) -> ServerReply:
        reason = f"No language client is running for '{file.ftype}'"
        # Note: The LSP manager registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "FindLspPlacesEvent"): return ServerReply(reason = reason)

        event = Event_Factory.create_event(event_type, file = file, **details)
        self._emit_to("lsp_manager", event)

        is_running = not event.response is None or bool(event.reason)
        return ServerReply(event.response, event.reason or reason, is_running, event.open)
