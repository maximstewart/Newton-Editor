# Python imports
import os
import signal

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from ..client import DAPClient
from ..dto import (
    Adapter, Breakpoint, Frame, RunConfig, SessionCallbacks, SessionState, Variable
)
from ..utils.addresses import is_address
from .breakpoint_sync import BreakpointSync
from .lookup import Lookup
from .stop_guard import StopGuard



MAX_FRAMES: int   = 200
STOP_TIMEOUT: int = 3000

REASONS: dict[str, str] = {
    "breakpoint":          "at a breakpoint",
    "function breakpoint": "at a breakpoint",
    "step":                "after a step",
    "pause":               "as asked",
    "paused":              "as asked",
    "entry":               "at the start",
    "goto":                "after a jump",
    "signal":              "by a signal"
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
        self._guard: StopGuard            = StopGuard()
        self._is_connected: bool          = False
        self._is_stopping: bool           = False
        self._is_initialized: bool        = False
        # Note: Only until it's known what to tell about the stop.
        self._stop_reason: str            = ""
        self._exit_code: int              = None
        self._process_id: int             = None
        self._terminal_id: int            = None
        self._stop_timeout_id: int        = None

        self.breakpoints: BreakpointSync  = BreakpointSync(adapter, self._client, self._capabilities)
        self.lookup: Lookup               = Lookup(
            adapter, self._client, self._guard, self._capabilities
        )

        self._client.set_callbacks(self._on_event, self._on_request, self._on_lost)


    def set_callbacks(self, callbacks: SessionCallbacks):
        self._callbacks = callbacks
        self.breakpoints.set_callback(callbacks.on_breakpoints)

    def start(self, breakpoints: dict[str, list[Breakpoint]], exceptions: dict[str, bool]):
        """ By the path of their file, and by the id of their kind. """
        self.breakpoints.load(breakpoints, exceptions)
        self._set_state(
            SessionState.STARTING,
            "Attaching..." if self.config.is_attached() else "Starting..."
        )

        prepare = self.adapter.get("prepare", None)
        if prepare:
            prepare(self.config, self._on_prepared)
            return

        self._connect()

    def _on_prepared(self, error: str):
        # Note: The user may have stopped it in the meantime.
        if not self.is_active(): return

        if error:
            self._end(error)
            return

        self._connect()

    def _connect(self):
        server = self.adapter.handler.get_server(self.config)
        if server.get("error"):
            self._end( server["error"] )
            return

        try:
            self._client.start(server)
        except OSError as e:
            self._end( server.get("help") or f"Couldn't start the debug server: {e}" )
            return

        self._is_connected = True
        if self.adapter.get("has_earlier_runs", False):
            self._end_earlier_run()
        else:
            self._initialize()

    def is_active(self) -> bool:
        return not self.state == SessionState.ENDED

    def is_stopped(self) -> bool:
        return self.state == SessionState.STOPPED

    def is_where_asked(self) -> bool:
        """
            If the user wanted it to stop right there, unlike for exceptions. Only
            until it's known what to tell about the stop.
        """
        return self._stop_reason in ["step", "breakpoint"]

    def supports(self, capability: str) -> bool:
        return bool( self._capabilities.get(capability) )

    def can_step_out(self) -> bool:
        return not "stepOut" in self.adapter.get("unsupported", [])

    def resume(self):
        self._run("continue")

    def step_over(self):
        self._run("next")

    def step_into(self):
        self._run("stepIn")

    def step_out(self):
        self._run("stepOut")

    def run_to(self, path: str, line: int):
        if not self.is_stopped(): return

        self.breakpoints.set_target(path, line)
        self.resume()

    def pause(self):
        if not self.state == SessionState.RUNNING: return

        def on_threads(body: dict, error: str):
            self._set_threads(body)
            if not self.threads or not self.state == SessionState.RUNNING: return

            self._client.request("pause", { "threadId": next( iter(self.threads) ) })

        self._client.request("threads", {}, on_threads)

    def stop(self):
        """
            Ends the program. It's killed if that takes too long. One that we only
            attached to goes on without us.
        """
        if not self.is_active() or self._is_stopping: return

        if not self._is_connected:
            self._end( self._get_stop_message() )
            return

        is_attached       = self.config.is_attached()
        self._is_stopping = True
        self._set_state(self.state, "Disconnecting..." if is_attached else "Stopping...")
        self._stop_timeout_id = GLib.timeout_add(STOP_TIMEOUT, self._on_stop_timeout)
        self._client.request(
            "disconnect",
            { "terminateDebuggee": not is_attached },
            lambda body, error: self._finish()
        )

    def kill(self):
        """ Ends everything right now, as Newton may be about to quit. """
        if not self.is_active(): return

        self._kill_program()
        # Note: Killing would have the server end the program too.
        self._client.leave() if self.config.is_attached() else self._client.kill()
        self._end( self._get_stop_message() )

    def select_thread(self, thread_id: int):
        if not self.is_stopped() or not thread_id in self.threads: return

        self.thread_id = thread_id
        self._request_frames()

    def _end_earlier_run(self):
        """ It would take ours down with it, if that starts in the meantime. """
        def on_attach(body: dict, error: str):
            if error:
                # Note: There is none.
                self._initialize()
                return

            self._client.request("terminate")

        self._client.request("attach", {}, on_attach)

    def _initialize(self):
        self._is_initialized = True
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
                "supportsVariablePaging":       True,
                "supportsRunInTerminalRequest": True
            },
            self._on_initialize
        )

    def _run(self, command: str):
        if not self.is_stopped(): return

        stop_count = self._guard.count + 1

        def on_response(body: dict, error: str):
            if not error or not stop_count == self._guard.count: return

            self.breakpoints.clear_target()
            self._set_state(SessionState.STOPPED, f"Couldn't go on: {error}")
            self._request_frames()

        # Note: Set at once, as the next stop can be told before the answer.
        self._set_running()
        self._client.request(command, { "threadId": self.thread_id }, on_response)

    def _set_running(self):
        self._guard.advance()
        self.frames = []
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

        self._update_capabilities(body)
        self._callbacks.on_exceptions( self.breakpoints.get_filters() )

        # Note: It's answered once the breakpoints are in, or the program would
        #       be past them.
        handler            = self.adapter.handler
        is_attached        = self.config.is_attached()
        command, arguments = \
            ( "attach", handler.get_attach_arguments(self.config) ) if is_attached else \
            ( "launch", handler.get_launch_arguments(self.config) )

        self._client.request(
            command, arguments, lambda body, error: self._fail(error) if error else None
        )

    def _update_capabilities(self, capabilities: dict):
        self._capabilities.update(capabilities)
        for name in self.adapter.get("unsupported", []):
            self._capabilities[name] = False

    def _on_event(self, name: str, body: dict):
        if not self._is_initialized:
            # Note: The earlier program is done.
            if name == "terminated": self._initialize()
            return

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
                self._update_capabilities( body.get("capabilities") or {} )
            case "breakpoint":
                self.breakpoints.handle_event(body)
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

        adapt = self.adapter.get("adapt_command", lambda command: command)
        self._callbacks.on_terminal( adapt( request["arguments"] ), on_started )

    def _on_lost(self, reason: str):
        self._kill_program()
        self._end( f"The debug server stopped: {reason}" if reason else "The debug server stopped" )

    def _on_output(self, body: dict):
        if body.get("category") == "telemetry": return

        text  = body.get("output") or ""
        adapt = self.adapter.get("adapt_output", lambda category, text: text)
        self._callbacks.on_output( adapt( body.get("category", ""), text ) )

    def _on_stopped(self, body: dict):
        reason = body.get("reason", "")
        if reason == "attach":
            # Note: Some servers stop the program for that, but nobody asked for it.
            self._client.request("continue", { "threadId": body.get("threadId") })
            return

        # Note: Such as the exception's type and message. Some only repeat the reason.
        detail = ": ".join( dict.fromkeys(
            text for text in [body.get("text"), body.get("description")]
            if text and not text.lower() == reason
        ))

        self._guard.advance()
        self.breakpoints.clear_target()
        self.thread_id = body.get("threadId", self.thread_id)

        if self.is_stopped() and not detail:
            # Note: Godot tells about a pause twice, but the calls come with the second.
            text = self.message
        elif reason == "exception":
            text = f"Stopped by an exception: {detail}" if detail else "Stopped by an exception"
        else:
            text = f"Stopped {REASONS.get(reason, reason)}"

        self._stop_reason = reason
        self._set_state(SessionState.STOPPED, text)
        if reason == "exception" and not detail: self._request_exception()

        self._request_threads()

    def _on_stop_timeout(self) -> bool:
        self._stop_timeout_id = None
        self._finish()

        return False

    def _configure(self):
        self.breakpoints.configure()
        if self.supports("supportsConfigurationDoneRequest"):
            self._client.request("configurationDone")

        # Note: It may have stopped already, if the server is that fast.
        if self.state == SessionState.STARTING: self._set_running()

    def _request_threads(self):
        def on_body(body: dict):
            self._set_threads(body)
            if self.thread_id is None: self.thread_id = next( iter(self.threads), None )

            self._request_frames()

        self._client.request("threads", {}, self._guard.wrap(on_body))

    def _request_exception(self):
        """ Some servers only tell which one it is if asked. """
        if not self.supports("supportsExceptionInfoRequest"): return

        def on_body(body: dict):
            text = body.get("description") or body.get("exceptionId") or ""
            # Note: Java shows it as a text, with the quotes.
            if text.startswith('"') and text.endswith('"'): text = text[1:-1]
            if text: self._set_state(self.state, f"Stopped by an exception: {text}")

        self._client.request(
            "exceptionInfo", { "threadId": self.thread_id }, self._guard.wrap(on_body)
        )

    def _request_frames(self):
        thread_id = self.thread_id

        def on_body(body: dict):
            if not thread_id == self.thread_id: return

            self.frames = [ self._to_frame(frame) for frame in body.get("stackFrames") or [] ]
            self._callbacks.on_frames()
            self._describe_stop()

        self._client.request(
            "stackTrace",
            { "threadId": thread_id, "startFrame": 0, "levels": MAX_FRAMES },
            self._guard.wrap(on_body)
        )

    def _describe_stop(self):
        """ Some servers tell little about why, but can be asked. """
        reason            = self._stop_reason
        self._stop_reason = ""
        describe          = self.adapter.get("describe_stop", None)
        if not reason or not describe or not self.frames: return

        call  = self.frames[0].name
        query = self.adapter.get("get_stop_query", lambda reason: "")(reason)

        def on_variable(variable: Variable):
            text = describe(call, variable.value)
            if text: self._set_state(self.state, text)

        if not query:
            on_variable( Variable() )
            return

        self.lookup.evaluate(query, "watch", on_variable)

    def _to_frame(self, frame: dict) -> Frame:
        source  = frame.get("source") or {}
        path    = source.get("path") or ""
        address = ""
        # Note: Code of libraries can have an address that only the server knows.
        if is_address(path):
            address = path if self.adapter.get("get_source", None) else ""
            path    = ""

        return Frame(
            id          = frame["id"],
            name        = frame["name"],
            path        = path,
            line        = max(frame.get("line", 1)   - 1, 0),
            column      = max(frame.get("column", 1) - 1, 0),
            address     = address,
            source_name = source.get("name") or ""
        )

    def _fail(self, error: str):
        self._kill_program()
        self._close_client()
        what = f"attach to '{self.config.host}:{self.config.port}'" \
                    if self.config.is_attached() else "start"
        self._end(f"Couldn't {what}: {error}")

    def _finish(self):
        """ The program is done, so the server isn't needed anymore. """
        if not self.is_active(): return

        if self._is_stopping: self._kill_program()

        self._close_client()
        self._end( self._get_end_message() )

    def _close_client(self):
        self._client.leave() if self.config.is_attached() else self._client.close()

    def _get_end_message(self) -> str:
        if self._is_stopping:       return self._get_stop_message()
        if self._exit_code is None: return "Ended"

        text = self.adapter.get("describe_end", lambda exit_code: "")(self._exit_code)
        return text or f"Ended with exit code {self._exit_code}"

    def _get_stop_message(self) -> str:
        return "Disconnected" if self.config.is_attached() else "Stopped"

    def _end(self, message: str):
        if self._stop_timeout_id:
            GLib.source_remove(self._stop_timeout_id)
            self._stop_timeout_id = None

        if not self.is_active(): return

        self._guard.advance()
        self.frames  = []
        self.threads = {}
        self._set_state(SessionState.ENDED, message)

    def _kill_program(self):
        """ Only what runs in our terminal, as servers take care of the rest. """
        if not self._terminal_id: return

        self.adapter.get("end_program", lambda: None)()

        for process_id in [self._process_id, self._terminal_id]:
            try:
                # Note: An id could belong to something else by now.
                if not process_id or not os.getsid(process_id) == self._terminal_id: continue
                os.kill(process_id, signal.SIGKILL)
            except OSError:
                ...
