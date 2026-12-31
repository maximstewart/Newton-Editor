# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..client import DAPClient
from ..dto import Adapter, Frame, Variable
from .stop_guard import StopGuard



ASK_TIMEOUT: int   = 5000
RETRY_DELAY: int   = 50
MAX_RETRIES: int   = 20
MAX_VARIABLES: int = 1000
MAX_SIZE: int      = 500000



class Lookup:
    """
        Looks into the stopped program, and changes values in it. Asks for one
        thing at a time, as debugpy takes five times as long for each otherwise.
    """

    def __init__(
        self, adapter: Adapter, client: DAPClient, guard: StopGuard, capabilities: dict
    ):
        super(Lookup, self).__init__()

        self._adapter: Adapter   = adapter
        self._client: DAPClient  = client
        self._guard: StopGuard   = guard
        self._capabilities: dict = capabilities
        self._frame_id: int      = None
        self._waiting: list      = []
        self._is_busy: bool      = False
        self._timeout_id: int    = None
        self._stop_count: int    = 0
        # Note: By their reference, as several parts of the panel want the same.
        self._variables: dict    = {}
        self._sizes: dict        = {}
        self._locals: list[int]  = []


    def get_scopes(self, frame: Frame, on_variables: callable):
        """
            'on_variables' gets the groups of variables that the frame has. What's
            asked for later is about this frame too.
        """
        self._frame_id = frame.id
        self._variables.clear()

        def on_body(body: dict):
            if not frame.id == self._frame_id: return

            scopes = [
                Variable(
                    name         = scope["name"],
                    reference    = scope["variablesReference"],
                    is_expensive = scope.get("expensive", False),
                    is_local     = scope.get("presentationHint") in ["locals", "arguments"]
                )
                for scope in body.get("scopes") or []
            ]

            self._locals = [ scope.reference for scope in scopes if scope.is_local ]
            on_variables(scopes)

        self._ask( "scopes", { "frameId": frame.id }, on_body )

    def get_variables(self, reference: int, on_variables: callable):
        size = self._sizes.get(reference, 0)
        if size > MAX_SIZE:
            # Note: Servers can take minutes for these. In C++, they're mostly
            #       ones that aren't set yet, so that their size is random.
            on_variables([ Variable(name = "Too many to load", value = str(size)) ])
            return

        def on_body(body: dict):
            self._variables[reference] = body
            found                      = self._adapt( body.get("variables") or [] )

            if body.get("error"):
                # Note: Such as for a thread that's busy outside of the language.
                error = "Took too long" if body["error"] == "cancelled" else body["error"]
                on_variables([ Variable(name = "Not available", value = error) ])
                return

            variables = [
                Variable(
                    name       = variable["name"],
                    value      = variable.get("value") or "",
                    type       = variable.get("type") or "",
                    reference  = variable.get("variablesReference", 0),
                    expression = self._get_expression(reference, variable),
                    container  = reference
                )
                for variable in found[:MAX_VARIABLES]
            ]
            self._note_sizes(found)

            count = max( size, len(found) ) - len(variables)
            if count > 0: variables.append( Variable(name = f"{count} more...") )

            on_variables(variables)

        arguments = { "variablesReference": reference }
        if size > MAX_VARIABLES: arguments.update({ "start": 0, "count": MAX_VARIABLES })

        self._ask("variables", arguments, on_body)

    def evaluate(self, expression: str, context: str, on_variable: callable):
        """ 'context' is 'watch', or 'repl' which can also run statements. """
        def on_body(body: dict):
            error = self._shorten( body.get("error") or "" )
            body  = next( iter( self._adapt([{
                **body, "name": expression, "value": body.get("result") or ""
            }]) ), {} )
            self._note_sizes([body])

            on_variable(
                Variable(
                    name       = expression,
                    value      = error or body.get("value") or "",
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
            self._sizes.clear()
            self._clear_timeout()

        self._waiting.append( (command, arguments, on_body) )
        if not self._is_busy: self._ask_next()

    def _ask_next(self):
        self._is_busy = bool(self._waiting)
        if not self._is_busy: return

        command, arguments, on_body = self._waiting.pop(0)

        def on_answer(body: dict):
            nonlocal retries

            self._clear_timeout()
            if command == "variables" and body.get("error") and retries:
                retries -= 1
                GLib.timeout_add( RETRY_DELAY, self._answer, self._guard.wrap(send), {} )
                return

            on_body(body)
            self._ask_next()

        def send(body: dict):
            self._send( command, arguments, self._guard.wrap(on_answer) )

        retries = MAX_RETRIES if self._adapter.get("has_late_answers", False) else 0
        known   = self._variables.get( arguments.get("variablesReference") )
        if command == "variables" and known:
            # Note: Queued as callers expect to be done by the time of an answer.
            GLib.idle_add( self._answer, self._guard.wrap(on_answer), known )
            return

        send({})

    def _send(self, command: str, arguments: dict, on_response: callable):
        request_id = self._client.request(command, arguments, on_response)

        if self._capabilities.get("supportsCancelRequest"):
            self._timeout_id = GLib.timeout_add(ASK_TIMEOUT, self._cancel, request_id)

    def _cancel(self, request_id: int) -> bool:
        """ It still gets answered, with an error. """
        self._timeout_id = None
        self._client.request( "cancel", { "requestId": request_id } )

        return False

    def _clear_timeout(self):
        if self._timeout_id: GLib.source_remove(self._timeout_id)
        self._timeout_id = None

    def _answer(self, on_response: callable, body: dict) -> bool:
        on_response(body, "")
        return False

    def _adapt(self, variables: list[dict]) -> list[dict]:
        adapt = self._adapter.get("adapt_variable", lambda variable: variable)
        return [ item for item in map(adapt, variables) if item ]

    def _note_sizes(self, variables: list[dict]):
        for variable in variables:
            self._sizes[ variable.get("variablesReference", 0) ] = \
                variable.get("indexedVariables", 0) + variable.get("namedVariables", 0)

    def _get_expression(self, container: int, variable: dict) -> str:
        # Note: Locals can be evaluated by their name, if the server doesn't tell how.
        name = variable["name"] if container in self._locals else ""
        return variable.get("evaluateName") or name

    def _shorten(self, error: str) -> str:
        """ Errors can come with where in the server they happened. """
        return next( iter( error.strip().splitlines()[-1:] ), "" )
