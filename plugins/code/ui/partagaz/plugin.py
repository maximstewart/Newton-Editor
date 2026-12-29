# Python imports

# Lib imports
import gi

from gi.repository import GLib

# Application imports
from libs.event_factory import Event_Factory, Code_Event_Types

from plugins.plugin_types import PluginCode

from .navigator import Navigator
from .finding import Finding
from .findings import Findings
from .partagaz_panel import PartagazPanel



REFRESH_DELAY: int = 100



class Plugin(PluginCode):
    def __init__(self):
        super(Plugin, self).__init__()

        self.findings: Findings   = Findings()
        self.navigator: Navigator = Navigator()
        self.panel: PartagazPanel = None
        self.command: Handler     = None

        self._timeout_id: int     = None


    def _controller_message(self, event: Code_Event_Types.CodeEvent):
        if isinstance(event, Code_Event_Types.UpdatedDiagnosticsEvent):
            self.findings.update(event.source, event.uri, event.diagnostics)
            self._queue_refresh()

    def load(self):
        self.panel   = PartagazPanel()
        self.command = Handler(self.panel)

        self._setup_signals()

        footer = self.request_ui_element("footer-container")
        footer.add(self.panel)

        self._manage_command("register_command")

    def unload(self):
        self._manage_command("unregister_command")

        if self._timeout_id:
            GLib.source_remove(self._timeout_id)
            self._timeout_id = None

        self.panel.destroy()

    def run(self):
        # Note: Queued as events only get to us once we are done loading.
        GLib.idle_add(self._request_diagnostics)

    def _setup_signals(self):
        self.navigator.set_event_hub(self.emit, self.emit_to)
        self.panel.set_callbacks(self._on_select)

    def _manage_command(self, action: str):
        event = Event_Factory.create_event(
            action,
            command_name = "toggle_partagaz",
            command      = self.command,
            binding_mode = "released",
            binding      = "<Control>n"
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
        self.panel.show_findings( self.findings.get_sorted() )

        return False

    def _on_select(self, finding: Finding):
        if self.navigator.goto(finding): return
        self.panel.show_message(f"Couldn't open: {finding.fpath}")



class Handler:
    def __init__(self, panel: PartagazPanel):
        super(Handler, self).__init__()

        self.panel = panel


    def execute(self, view: any, *args, **kwargs):
        logger.debug("Command: Toggle Partagaz")
        self.panel.toggle()
