# Python imports

# Lib imports

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types



class Diagnostics:
    """ Remembers what each server reported and tells the rest of the app. """

    def __init__(self):
        super(Diagnostics, self).__init__()

        self._emit: callable                       = None
        self._reports: dict[tuple[str, str], list] = {}


    def set_event_hub(self, emit: callable):
        self._emit = emit

    def update(self, lang_id: str, uri: str, diagnostics: list[dict]):
        key = (lang_id, uri)
        if not diagnostics and not key in self._reports: return

        self._reports[key] = diagnostics
        self._send(key)

        if not diagnostics:
            self._reports.pop(key)

    def clear(self, lang_id: str):
        for _lang_id, uri in list(self._reports):
            if not _lang_id == lang_id: continue
            self.update(lang_id, uri, [])

    def clear_all(self):
        for lang_id, uri in list(self._reports):
            self.update(lang_id, uri, [])

    def resend(self):
        for key in list(self._reports):
            self._send(key)

    def _send(self, key: tuple[str, str]):
        # Note: Partagaz registers this, and asks for what we have once it's loaded.
        if not hasattr(Code_Event_Types, "UpdatedDiagnosticsEvent"): return

        lang_id, uri = key

        event = Event_Factory.create_event(
            "updated_diagnostics",
            source      = lang_id,
            uri         = uri,
            diagnostics = self._reports[key]
        )
        self._emit(event)
