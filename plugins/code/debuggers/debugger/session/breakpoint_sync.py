# Python imports
import os

# Lib imports

# Application imports
from ..client import DAPClient
from ..dto import Adapter, Breakpoint, ExceptionFilter



class BreakpointSync:
    """ Keeps the server's breakpoints matched to ours. """

    def __init__(self, adapter: Adapter, client: DAPClient, capabilities: dict):
        super(BreakpointSync, self).__init__()

        self._adapter: Adapter                   = adapter
        self._client: DAPClient                  = client
        self._capabilities: dict                 = capabilities
        self._files: dict[str, list[Breakpoint]] = {}
        self._exceptions: dict[str, bool]        = {}
        self._is_configured: bool                = False
        # Note: Where to stop just once, as path and line.
        self._target: tuple[str, int]            = None
        self._on_changed: callable               = None


    def set_callback(self, on_changed: callable):
        self._on_changed = on_changed

    def load(self, files: dict[str, list[Breakpoint]], exceptions: dict[str, bool]):
        """ These get sent once the server is ready for them. """
        self._files      = files
        self._exceptions = exceptions

    def configure(self):
        for path in self._files:
            self._send(path)

        self._send_exceptions()
        self._is_configured = True

    def set_breakpoints(self, path: str, breakpoints: list[Breakpoint]):
        self._files[path] = breakpoints
        if self._is_configured: self._send(path)

    def set_exceptions(self, exceptions: dict[str, bool]):
        self._exceptions = exceptions
        if self._is_configured: self._send_exceptions()

    def get_filters(self) -> list[ExceptionFilter]:
        filters = self._capabilities.get("exceptionBreakpointFilters") or []
        kinds   = self._adapter.get( "exception_kinds", [ item["filter"] for item in filters ] )

        return [
            ExceptionFilter(
                id         = item["filter"],
                label      = item.get("label") or item["filter"],
                is_enabled = self._exceptions.get( item["filter"], item.get("default", False) )
            )
            for item in filters if item["filter"] in kinds
        ]

    def set_target(self, path: str, line: int):
        self._target = (path, line)
        self._send(path)

    def clear_target(self):
        if not self._target: return

        path, line   = self._target
        self._target = None
        self._send(path)

    def handle_event(self, body: dict):
        """ The server changed its mind, as it does once a file gets loaded. """
        result = body.get("breakpoint") or {}

        for breakpoints in self._files.values():
            for breakpoint in breakpoints:
                if breakpoint.server_id is None:                 continue
                if not breakpoint.server_id == result.get("id"): continue

                self._update(breakpoint, result)
                self._on_changed()
                return

    def _send(self, path: str):
        breakpoints = self._get_active(path)

        def on_response(body: dict, error: str):
            results = body.get("breakpoints") or []
            if error: results = [ { "message": error } ] * len(breakpoints)

            for breakpoint, result in zip(breakpoints, results):
                self._update(breakpoint, result)

            self._on_changed()

        self._client.request(
            "setBreakpoints",
            {
                # Note: Godot logs an error if there are no checksums.
                "source":      { "name": os.path.basename(path), "path": path, "checksums": [] },
                "breakpoints": [ self._to_dict(item) for item in breakpoints ]
            },
            on_response
        )

    def _send_exceptions(self):
        self._client.request(
            "setExceptionBreakpoints",
            { "filters": [ item.id for item in self.get_filters() if item.is_enabled ] }
        )

    def _get_active(self, path: str) -> list[Breakpoint]:
        active = []
        target = self._target[1] if self._target and self._target[0] == path else None

        for breakpoint in self._files.get(path, []):
            breakpoint.reset()
            # Note: Its own condition could have the program run past the target.
            if breakpoint.is_enabled and not breakpoint.line == target:
                active.append(breakpoint)

        if not target is None: active.append( Breakpoint(line = target) )

        return active

    def _to_dict(self, breakpoint: Breakpoint) -> dict:
        data = { "line": breakpoint.line + 1 }

        for name, value, capability in [
            ("condition",    breakpoint.condition,     "supportsConditionalBreakpoints"),
            ("hitCondition", breakpoint.hit_condition, "supportsHitConditionalBreakpoints"),
            ("logMessage",   breakpoint.log_message,   "supportsLogPoints")
        ]:
            if value and self._capabilities.get(capability): data[name] = value

        return self._adapter.get("adapt_breakpoint", lambda breakpoint: breakpoint)(data)

    def _update(self, breakpoint: Breakpoint, result: dict):
        breakpoint.server_id   = result.get("id")
        breakpoint.is_verified = result.get("verified", False)
        breakpoint.message     = result.get("message") or ""
