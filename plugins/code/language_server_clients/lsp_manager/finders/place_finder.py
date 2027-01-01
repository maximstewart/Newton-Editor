# Python imports

# Lib imports

# Application imports
from ..dto import Feature, PositionQuery
from ..session import Session
from .finder import Finder



REQUESTS: dict[str, str]     = {
    "definition":      "_lsp_definition",
    "references":      "_lsp_references",
    "implementations": "_lsp_implementation"
}
# Note: All servers are expected to know of definitions.
FEATURES: dict[str, Feature] = {
    "references":      Feature(
        name       = "references",
        capability = "referencesProvider",
        method     = "textDocument/references"
    ),
    "implementations": Feature(
        name       = "implementations",
        capability = "implementationProvider",
        method     = "textDocument/implementation"
    )
}



class PlaceFinder(Finder):
    """ Where something is defined, used, or implemented. """

    methods: list[str] = [
        "textDocument/definition", *[ feature.method for feature in FEATURES.values() ]
    ]

    def _get_obstacle(self, session: Session, event) -> str:
        feature = FEATURES.get(event.kind)
        if feature and not session.supports(feature):
            return f"The server doesn't support finding {feature.name}"

        # Note: Unsaved files aren't known to the server.
        return "" if session.documents.get_uri(event.file) else "Save the file first"

    def _send(self, session: Session, event) -> bool:
        return session.documents.request(
            PositionQuery(
                method = REQUESTS[event.kind],
                file   = event.file,
                line   = event.line,
                column = event.column
            )
        )

    def _get_found(self, result: dict | list) -> list[dict]:
        """ Servers may send a Location, a list of them, or a list of LocationLinks. """
        items     = [ result ] if isinstance(result, dict) else result
        locations = [
            {
                "uri":   item.get("uri") or item.get("targetUri"),
                "range": item.get("range") or item.get("targetSelectionRange")
            } for item in items
        ]

        return [ item for item in locations if item["uri"] and item["range"] ]
