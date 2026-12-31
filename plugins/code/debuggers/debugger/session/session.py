# Python imports
import os
import signal

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..client import DAPClient
from ..dto import Adapter, Breakpoint, Frame, RunConfig, SessionCallbacks, SessionState, Variable



MAX_FRAMES: int   = 200
STOP_TIMEOUT: int = 3000

REASONS: dict[str, str] = {
    "breakpoint":          "at a breakpoint",
    "function breakpoint": "at a breakpoint",
    "step":                "after a step",
    "pause":               "as asked",
    "entry":               "at the start",
    "goto":                "after a jump"
}



class Session:
    """ One run of a program that's being debugged. """

    def __init__(self, adapter: Adapter, config: RunConfig):
        super(Session, self).__init__()

        self.adapter: Adapter             = adapter
        self.config: RunConfig            = config
        self.state: SessionState          = SessionState.STARTING
        self.message: str                 = ""
        self.threads: dict[int, str]      = {}
        self.thread_id: int               = None
        self.frames: list[Frame]          = []

        self._client: DAPClient           = DAPClient()
        self._callbacks: SessionCallbacks = None
        self._capabilities: dict          = {}
        self._breakpoints: dict           = {}
        self._is_configured: bool         = False
        self._is_stopping: bool           = False
        self._exit_code: int              = None
        self._process_id: int             = None
        self._terminal_id: int            = None
        self._stop_timeout_id: int        = None
        # Note: Answers that are about an earlier stop are of no use.
        self._stop_count: int             = 0

        self._client.set_callbacks(self._on_event, self._on_request, self._on_lost)


    def set_callbacks(self, callbacks: SessionCallbacks):
        self._callbacks = callbacks

    def start(self, breakpoints: dict[str, list[Breakpoint]]):
        """ Breakpoints are by the path of their file. """
        self._breakpoints = breakpoints
        self._set_state(SessionState.STARTING, "Starting...")

        server = self.adapter.handler.get_server(self.config)
        if server.get("error"):
            self._end( server["error"] )
            return

        try:
            self._client.start(server)
        except OSError as e:
            self._end(f"Couldn't start the debug server: {e}")
            return

        self._client.request(
            "initialize",
            {
                "clientID":                     "newton",
                "clientName":                   "Newton",
                "adapterID":                    self.adapter.name,
                "pathFormat":                   "path",
                "linesStartAt1":                True,
                "columnsStartAt1":              True,
                "supportsVariableType":         True,
                "supportsRunInTerminalRequest": True
            },
            self._on_initialize
        )

    def is_active(self) -> bool:
        return not self.state == SessionState.ENDED

    def is_stopped(self) -> bool:
        return self.state == SessionState.STOPPED

    def supports(self, capability: str) -> bool:
        return bool( self._capabilities.get(capability) )

    def resume(self):
        self._run("continue")

    def step_over(self):
        self._run("next")

    def step_into(self):
        self._run("stepIn")

    def step_out(self):
        self._run("stepOut")

    def pause(self):
        if not self.state == SessionState.RUNNING: return

        def on_threads(body: dict, error: str):
            self._set_threads(body)
            if not self.threads or not self.state == SessionState.RUNNING: return

            self._client.request("pause", { "threadId": next( iter(self.threads) ) })

        self._client.request("threads", {}, on_threads)

    def stop(self):
        """ Ends the program. It's killed if that takes too long. """
        if not self.is_active() or self._is_stopping: return

        self._is_stopping = True
        self._set_state(self.state, "Stopping...")
        self._stop_timeout_id = GLib.timeout_add(STOP_TIMEOUT, self._on_stop_timeout)
        self._client.request(
            "disconnect", { "terminateDebuggee": True }, lambda body, error: self._finish()
        )

    def kill(self):
        """ Ends everything right now, as Newton may be about to quit. """
        if not self.is_active(): return

        self._kill_program()
        self._client.kill()
        self._end("Stopped")

    def select_thread(self, thread_id: int):
        if not self.is_stopped() or not thread_id in self.threads: return

        self.thread_id = thread_id
        self._request_frames()

    def set_breakpoints(self, path: str, breakpoints: list[Breakpoint]):
        self._breakpoints[path] = breakpoints
        # Note: All of them get sent once the server is ready for them.
        if self._is_configured: self._send_breakpoints(path)

    def get_scopes(self, frame: Frame, on_variables: callable):
        """ 'on_variables' gets the groups of variables that the frame has. """
        def on_body(body: dict):
            on_variables([
                Variable(
                    name         = scope["name"],
                    reference    = scope["variablesReference"],
                    is_expensive = scope.get("expensive", False)
                )
                for scope in body.get("scopes") or []
            ])

        self._client.request(
            "scopes", { "frameId": frame.id }, self._while_stopped(on_body)
        )

    def get_variables(self, reference: int, on_variables: callable):
        def on_body(body: dict):
            if body.get("error"):
                # Note: Such as for a thread that's busy outside of the language.
                on_variables([ Variable(name = "Not available", value = body["error"]) ])
                return

            on_variables([
                Variable(
                    name      = variable["name"],
                    value     = variable.get("value") or "",
                    type      = variable.get("type") or "",
                    reference = variable.get("variablesReference", 0)
                )
                for variable in body.get("variables") or []
            ])

        self._client.request(
            "variables",
            { "variablesReference": reference },
            self._while_stopped(on_body)
        )

    def _while_stopped(self, on_body: callable) -> callable:
        """
            Drops the answer if the program has gone on by then. The body only
            has an 'error' if it failed.
        """
        stop_count = self._stop_count

        def on_response(body: dict, error: str):
            if not stop_count == self._stop_count: return
            on_body({ "error": error } if error else body)

        return on_response

    def _run(self, command: str):
        if not self.is_stopped(): return

        stop_count = self._stop_count + 1

        def on_response(body: dict, error: str):
            if not error or not stop_count == self._stop_count: return
            self._set_state(SessionState.STOPPED, f"Couldn't go on: {error}")
            self._request_frames()

        # Note: Set at once, as the next stop can be told before the answer.
        self._set_running()
        self._client.request(command, { "threadId": self.thread_id }, on_response)

    def _set_running(self):
        self._stop_count += 1
        self.frames       = []
        self._set_state(SessionState.RUNNING, "Running...")

    def _set_state(self, state: SessionState, message: str):
        self.state   = state
        self.message = message
        self._callbacks.on_state()

    def _set_threads(self, body: dict):
        self.threads = {
            thread["id"]: thread["name"] for thread in body.get("threads") or []
        }

    def _on_initialize(self, body: dict, error: str):
        if error:
            self._fail(error)
            return

        self._capabilities.update(body)

        # Note: It's answered once the breakpoints are in, or the program would
        #       be past them.
        self._client.request(
            "launch",
            self.adapter.handler.get_launch_arguments(self.config),
            lambda body, error: self._fail(error) if error else None
        )

    def _on_event(self, name: str, body: dict):
        match name:
            case "initialized":
                self._configure()
            case "stopped":
                self._on_stopped(body)
            case "continued":
                if self.is_stopped(): self._set_running()
            case "output":
                self._on_output(body)
            case "process":
                self._process_id = body.get("systemProcessId")
            case "capabilities":
                self._capabilities.update( body.get("capabilities") or {} )
            case "breakpoint":
                self._on_breakpoint(body)
            case "exited":
                self._exit_code = body.get("exitCode")
            case "terminated":
                self._finish()

    def _on_request(self, request: dict):
        if not request["command"] == "runInTerminal":
            self._client.respond(request, error = "Not supported")
            return

        def on_started(process_id: int, error: str):
            self._terminal_id = process_id
            self._client.respond(request, { "shellProcessId": process_id }, error)

        self._callbacks.on_terminal( request["arguments"], on_started )

    def _on_lost(self, reason: str):
        self._kill_program()
        self._end( f"The debug server stopped: {reason}" if reason else "The debug server stopped" )

    def _on_output(self, body: dict):
        if body.get("category") == "telemetry": return
        self._callbacks.on_output( body.get("output") or "" )

    def _on_stopped(self, body: dict):
        reason = body.get("reason", "")
        # Note: Such as the exception's type and message.
        detail = ": ".join( dict.fromkeys( filter(None, [body.get("text"), body.get("description")]) ) )

        self._stop_count += 1
        self.thread_id    = body.get("threadId", self.thread_id)

        if reason == "exception":
            text = f"Stopped by an exception: {detail}" if detail else "Stopped by an exception"
        else:
            text = f"Stopped {REASONS.get(reason, reason)}"

        self._set_state(SessionState.STOPPED, text)
        self._request_threads()

    def _on_breakpoint(self, body: dict):
        """ The server changed its mind, as it does once a file gets loaded. """
        result = body.get("breakpoint") or {}

        for breakpoints in self._breakpoints.values():
            for breakpoint in breakpoints:
                if breakpoint.server_id is None:                  continue
                if not breakpoint.server_id == result.get("id"): continue

                self._update_breakpoint(breakpoint, result)
                self._callbacks.on_breakpoints()
                return

    def _on_stop_timeout(self) -> bool:
        self._stop_timeout_id = None
        self._finish()

        return False

    def _configure(self):
        for path in self._breakpoints:
            self._send_breakpoints(path)

        self._client.request(
            "setExceptionBreakpoints",
            {
                "filters": [
                    item["filter"]
                    for item in self._capabilities.get("exceptionBreakpointFilters") or []
                    if item.get("default")
                ]
            }
        )

        self._is_configured = True
        if self.supports("supportsConfigurationDoneRequest"):
            self._client.request("configurationDone")

        # Note: It may have stopped already, if the server is that fast.
        if self.state == SessionState.STARTING: self._set_running()

    def _send_breakpoints(self, path: str):
        breakpoints = list( self._breakpoints[path] )

        def on_response(body: dict, error: str):
            results = body.get("breakpoints") or []
            if error: results = [ { "message": error } ] * len(breakpoints)

            for breakpoint, result in zip(breakpoints, results):
                self._update_breakpoint(breakpoint, result)

            self._callbacks.on_breakpoints()

        self._client.request(
            "setBreakpoints",
            {
                "source":      { "name": os.path.basename(path), "path": path },
                "breakpoints": [ { "line": item.line + 1 } for item in breakpoints ]
            },
            on_response
        )

    def _update_breakpoint(self, breakpoint: Breakpoint, result: dict):
        breakpoint.server_id   = result.get("id")
        breakpoint.is_verified = result.get("verified", False)
        breakpoint.message     = result.get("message") or ""

    def _request_threads(self):
        def on_body(body: dict):
            self._set_threads(body)
            if self.thread_id is None: self.thread_id = next( iter(self.threads), None )

            self._request_frames()

        self._client.request("threads", {}, self._while_stopped(on_body))

    def _request_frames(self):
        thread_id = self.thread_id

        def on_body(body: dict):
            if not thread_id == self.thread_id: return

            self.frames = [ self._to_frame(frame) for frame in body.get("stackFrames") or [] ]
            self._callbacks.on_frames()

        self._client.request(
            "stackTrace",
            { "threadId": thread_id, "startFrame": 0, "levels": MAX_FRAMES },
            self._while_stopped(on_body)
        )

    def _to_frame(self, frame: dict) -> Frame:
        return Frame(
            id     = frame["id"],
            name   = frame["name"],
            path   = ( frame.get("source") or {} ).get("path") or "",
            line   = max(frame.get("line", 1)   - 1, 0),
            column = max(frame.get("column", 1) - 1, 0)
        )

    def _fail(self, error: str):
        self._kill_program()
        self._client.close()
        self._end(f"Couldn't start: {error}")

    def _finish(self):
        """ The program is done, so the server isn't needed anymore. """
        if not self.is_active(): return

        if self._is_stopping: self._kill_program()

        self._client.close()
        self._end( self._get_end_message() )

    def _get_end_message(self) -> str:
        if self._is_stopping:       return "Stopped"
        if self._exit_code is None: return "Ended"

        return f"Ended with exit code {self._exit_code}"

    def _end(self, message: str):
        if self._stop_timeout_id:
            GLib.source_remove(self._stop_timeout_id)
            self._stop_timeout_id = None

        if not self.is_active(): return

        self._stop_count += 1
        self.frames       = []
        self.threads      = {}
        self._set_state(SessionState.ENDED, message)

    def _kill_program(self):
        """ Only what runs in our terminal, as servers take care of the rest. """
        if not self._terminal_id: return

        for process_id in [self._process_id, self._terminal_id]:
            try:
                # Note: An id could belong to something else by now.
                if not process_id or not os.getsid(process_id) == self._terminal_id: continue
                os.kill(process_id, signal.SIGKILL)
            except OSError:
                ...
