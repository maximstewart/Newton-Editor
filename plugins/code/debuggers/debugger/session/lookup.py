# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..client import DAPClient
from ..dto import Frame, Variable
from .stop_guard import StopGuard



class Lookup:
    """
        Looks into the stopped program, and changes values in it. Asks for one
        thing at a time, as debugpy takes five times as long for each otherwise.
    """

    def __init__(self, client: DAPClient, guard: StopGuard, capabilities: dict):
        super(Lookup, self).__init__()

        self._client: DAPClient  = client
        self._guard: StopGuard   = guard
        self._capabilities: dict = capabilities
        self._frame_id: int      = None
        self._waiting: list      = []
        self._is_busy: bool      = False
        self._stop_count: int    = 0
        # Note: By their reference, as several parts of the panel want the same.
        self._variables: dict    = {}


    def get_scopes(self, frame: Frame, on_variables: callable):
        """
            'on_variables' gets the groups of variables that the frame has. What's
            asked for later is about this frame too.
        """
        self._frame_id = frame.id
        self._variables.clear()

        def on_body(body: dict):
            if not frame.id == self._frame_id: return

            on_variables([
                Variable(
                    name         = scope["name"],
                    reference    = scope["variablesReference"],
                    is_expensive = scope.get("expensive", False),
                    is_local     = scope.get("presentationHint") in ["locals", "arguments"]
                )
                for scope in body.get("scopes") or []
            ])

        self._ask( "scopes", { "frameId": frame.id }, on_body )

    def get_variables(self, reference: int, on_variables: callable):
        def on_body(body: dict):
            self._variables[reference] = body

            if body.get("error"):
                # Note: Such as for a thread that's busy outside of the language.
                on_variables([ Variable(name = "Not available", value = body["error"]) ])
                return

            on_variables([
                Variable(
                    name       = variable["name"],
                    value      = variable.get("value") or "",
                    type       = variable.get("type") or "",
                    reference  = variable.get("variablesReference", 0),
                    expression = variable.get("evaluateName") or "",
                    container  = reference
                )
                for variable in body.get("variables") or []
            ])

        self._ask( "variables", { "variablesReference": reference }, on_body )

    def evaluate(self, expression: str, context: str, on_variable: callable):
        """ 'context' is 'watch', or 'repl' which can also run statements. """
        def on_body(body: dict):
            error = self._shorten( body.get("error") or "" )

            on_variable(
                Variable(
                    name       = expression,
                    value      = error or body.get("result") or "",
                    type       = body.get("type") or "",
                    reference  = body.get("variablesReference", 0),
                    expression = "" if error else expression
                )
            )

        self._ask(
            "evaluate",
            { "expression": expression, "frameId": self._frame_id, "context": context },
            on_body
        )

    def can_set(self, variable: Variable) -> bool:
        if variable.container:
            return bool( self._capabilities.get("supportsSetVariable") )

        return bool( variable.expression and self._capabilities.get("supportsSetExpression") )

    def set_value(self, variable: Variable, value: str, on_done: callable):
        """ 'on_done' gets an error or an empty text. """
        on_body = lambda body: on_done( self._shorten( body.get("error") or "" ) )

        if variable.container:
            self._ask(
                "setVariable",
                {
                    "variablesReference": variable.container,
                    "name":               variable.name,
                    "value":              value
                },
                on_body
            )
            return

        self._ask(
            "setExpression",
            {
                "expression": variable.expression,
                "value":      value,
                "frameId":    self._frame_id
            },
            on_body
        )

    def _ask(self, command: str, arguments: dict, on_body: callable):
        # Note: What's left from an earlier stop may never get an answer.
        if not self._stop_count == self._guard.count:
            self._stop_count = self._guard.count
            self._is_busy    = False
            self._waiting.clear()

        self._waiting.append( (command, arguments, on_body) )
        if not self._is_busy: self._ask_next()

    def _ask_next(self):
        self._is_busy = bool(self._waiting)
        if not self._is_busy: return

        command, arguments, on_body = self._waiting.pop(0)

        def on_answer(body: dict):
            on_body(body)
            self._ask_next()

        known = self._variables.get( arguments.get("variablesReference") )
        if command == "variables" and known:
            # Note: Queued as callers expect to be done by the time of an answer.
            GLib.idle_add( self._answer, self._guard.wrap(on_answer), known )
            return

        self._client.request( command, arguments, self._guard.wrap(on_answer) )

    def _answer(self, on_response: callable, body: dict) -> bool:
        on_response(body, "")
        return False

    def _shorten(self, error: str) -> str:
        """ Errors can come with where in the server they happened. """
        return next( iter( error.strip().splitlines()[-1:] ), "" )
