# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from . import events as partagaz_events
from .diagnostics_search import DiagnosticsSearch
from .events import LogMessageEvent, ReceivedFixesEvent, UpdatedDiagnosticsEvent
from .navigator import Navigator
from .finding import Finding
from .findings import Findings
from .log_entry import LogEntry
from .log_handler import LogHandler
from .partagaz_panel import BINDING, PartagazPanel



REFRESH_DELAY: int = 100



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.findings: Findings        = Findings()
        self.navigator: Navigator      = Navigator()
        self.handler: LogHandler       = LogHandler()
        self.search: DiagnosticsSearch = DiagnosticsSearch(self.findings)
        self.panel: PartagazPanel      = None
        self.command: Handler          = None

        self._reported: set            = set()
        self._timeout_id: int          = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, UpdatedDiagnosticsEvent):
            self.findings.update(event.source, event.uri, event.diagnostics)
            self._reported.add( (event.source, event.uri) )
            self._queue_refresh()
        elif isinstance(event, ReceivedFixesEvent):
            finding = Finding(event.source, event.uri, event.diagnostic)
            self.panel.fixes_list.show_fixes(finding, event.fixes, event.message)
        elif isinstance(event, LogMessageEvent):
            self.panel.add_entry( LogEntry(event.source, event.level, event.message) )

        # Note: Telescope registers its events, so they only exist while it's loaded.
        if not hasattr(Code_Event_Types, "RequestSearchModesEvent"): return
        if isinstance(event, Code_Event_Types.RequestSearchModesEvent):
            self._register_mode()

    def load(self):
        Event_Factory.register_events( partagaz_events.__dict__.items() )

        self.panel   = PartagazPanel()
        self.command = Handler(self.panel)

        self._setup_signals()

        footer = self.request_ui_element("footer-container")
        footer.add(self.panel)

        self._manage_command("register_command")
        logger.addHandler(self.handler)

        if hasattr(Code_Event_Types, "RegisterSearchModeEvent"):
            self._register_mode()

    def unload(self):
        if hasattr(Code_Event_Types, "UnregisterSearchModeEvent"):
            self.emit(
                Event_Factory.create_event("unregister_search_mode", name = "diagnostics")
            )

        self._manage_command("unregister_command")
        logger.removeHandler(self.handler)
        # Note: What was logged right before may still be on its way.
        self.handler.set_callback(None)

        if self._timeout_id:
            GLib.source_remove(self._timeout_id)
            self._timeout_id = None

        self.panel.fixes_list.tear_down()
        self.panel.log_list.tear_down()
        self.panel.destroy()

        Event_Factory.unregister_events( partagaz_events.__dict__.items() )

    def run(self):
        # Note: Queued as events only get to us once we are done loading.
        GLib.idle_add(self._request_diagnostics)

    def _setup_signals(self):
        self.navigator.set_event_hub(self.emit, self.emit_to)
        self.panel.set_callbacks(self._on_select, self.navigator.focus_view)
        self.handler.set_callback(self.panel.add_entry)
        self.panel.fixes_list.set_callbacks(self._on_request_fixes, self._on_apply)

    def _register_mode(self):
        event = Event_Factory.create_event(
            "register_search_mode",
            name    = "diagnostics",
            title   = "Diagnostics",
            is_live = False,
            handler = self.search
        )
        self.emit(event)

    def _manage_command(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_partagaz",
            command      = self.command,
            binding_mode = "released",
            binding      = BINDING
        )
        self.emit_to("source_views", event)

    def _request_diagnostics(self) -> bool:
        self.emit( Event_Factory.create_event("request_diagnostics") )
        return False

    def _queue_refresh(self):
        # Note: Servers can report on a whole project at once, one file at a time.
        if self._timeout_id: return
        self._timeout_id = GLib.timeout_add(REFRESH_DELAY, self._refresh)

    def _refresh(self) -> bool:
        self._timeout_id = None
        self.panel.show_findings( self.findings.get_sorted(), self._reported )
        self._reported = set()

        return False

    def _on_select(self, finding: Finding):
        self._goto(finding)

    def _on_request_fixes(self, finding: Finding):
        event = Event_Factory.create_event(
            "request_fixes",
            source     = finding.source,
            uri        = finding.uri,
            diagnostic = finding.diagnostic
        )
        self.emit(event)

    def _on_apply(self, finding: Finding, fix: dict):
        # Note: Opens the file if needed, and lets the user see what changes.
        if not self._goto(finding): return

        event = Event_Factory.create_event(
            "apply_fix",
            source = finding.source,
            uri    = finding.uri,
            fix    = fix
        )
        self.emit(event)

    def _goto(self, finding: Finding) -> bool:
        if self.navigator.goto(finding): return True

        self.panel.show_message(f"Couldn't open: {finding.fpath}")
        return False



class Handler:
    def __init__(self, panel: PartagazPanel):
        super(Handler, self).__init__()

        self.panel = panel


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Partagaz")
        self.panel.toggle()
