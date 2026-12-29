# Python imports

# Lib imports
import gi
gi.require_version('Gtk', '3.0')

from gi.repository import Gdk
from gi.repository import GLib
from gi.repository import Gtk

# Application imports
from .finding import Finding



ANSWER_TIMEOUT: int = 5000



class FixesMenu(Gtk.Menu):
    """
        Lists fixes for a finding. Opens once they arrive, as Gtk doesn't resize
        a menu that is already open.
    """

    def __init__(self):
        super(FixesMenu, self).__init__()

        self._on_apply: callable  = None
        self._on_open: callable   = None

        self._finding: Finding    = None
        self._rect: Gdk.Rectangle = None
        self._trigger: Gdk.Event  = None
        self._timeout_id: int     = None

        self._setup_styling()
        self._setup_signals()
        self._subscribe_to_events()
        self._load_widgets()


    def _setup_styling(self):
        ...

    def _setup_signals(self):
        ...

    def _subscribe_to_events(self):
        ...

    def _load_widgets(self):
        ...

    def _on_item_activate(self, item, finding: Finding, fix: dict):
        self._on_apply(finding, fix)

    def _on_answer_timeout(self) -> bool:
        self._timeout_id = None
        self._show_text("No answer from the server...")

        return False

    def set_callbacks(self, on_apply: callable, on_open: callable):
        self._on_apply = on_apply
        self._on_open  = on_open

    def wait_for(self, finding: Finding, rect: Gdk.Rectangle):
        """ 'rect' is where to open at, relative to the attached widget. """
        self._clear_timeout()

        self._finding    = finding
        self._rect       = rect
        # Note: Gtk wants the event that led to a menu, which is gone by then.
        self._trigger    = Gtk.get_current_event()
        self._timeout_id = GLib.timeout_add(ANSWER_TIMEOUT, self._on_answer_timeout)

    def show_fixes(self, finding: Finding, fixes: list[dict], message: str = ""):
        if not finding == self._finding: return

        if not fixes:
            self._show_text(message or "No fixes available...")
            return

        self._clear()
        for fix in sorted(fixes, key = lambda fix: not fix.get("isPreferred")):
            self.append( self._to_item(finding, fix) )

        self._open()

    def tear_down(self):
        self._clear_timeout()
        self.destroy()

    def _to_item(self, finding: Finding, fix: dict) -> Gtk.MenuItem:
        title    = fix.get("title", "")
        disabled = fix.get("disabled")

        if not disabled:
            item = Gtk.MenuItem(label = title)
            item.connect("activate", self._on_item_activate, finding, fix)
            return item

        item = Gtk.MenuItem( label = f"{title}  ({disabled.get('reason', '')})" )
        item.set_sensitive(False)

        return item

    def _show_text(self, text: str):
        item = Gtk.MenuItem(label = text)
        item.set_sensitive(False)

        self._clear()
        self.append(item)
        self._open()

    def _clear(self):
        for child in self.get_children():
            child.destroy()

    def _open(self):
        self._clear_timeout()
        self._finding = None
        self._on_open()

        # Note: Don't get in the way if the user moved on while waiting.
        widget = self.get_attach_widget()
        if not widget.get_mapped() or not widget.is_focus(): return

        self.show_all()
        self.popup_at_rect(
            widget.get_window(), self._rect,
            Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, self._trigger
        )

    def _clear_timeout(self):
        if self._timeout_id is None: return

        GLib.source_remove(self._timeout_id)
        self._timeout_id = None
